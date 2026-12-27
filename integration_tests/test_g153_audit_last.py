"""G153 (P18.17 and P12.6, the last pieces) - ONE ENTITY GENERATED UNDER THE RELEASE CAPS, IVVA'S JOB LIMITS SET FROM WHAT WAS
MEASURED, AND A CASE OUT OF TIME SAID AS THAT.

FU-3435 the capacity check establishes one made-up entity and writes its website, web app, phone app and repository on a
        server held to the release machine's caps, keeping each step's seconds, the memory's peak and what was refused; one
        that does not finish is a finding. Each IVVA job kind's time limit is its slowest measured run times a stated
        margin, in one place (agentic_core/ivva/job_limits.py), equal to the kept record's own figures.
FU-3442 the four supply-chain checks G126 named are in IVVA's registry, and a landed lock change files them.
FU-3423 AE02 on a model slot: one request that asks the model several times in a row, held to a cap one answer may
        spend alone. A case out of time is "timeout", with its seconds and the model answers the arm had finished.

Made-up records only; no model is called and nothing connects outward (one stand-in local model runtime answers on the
loopback literal). Blinds: S/plan/G153.blinds.md.
"""
from __future__ import annotations

import http.server
import json
import math
import pathlib
import re
import sys
import threading
import time
import urllib.error

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g119a_ivva import _claim_run, _start, iv  # noqa: E402,F401
from test_g127_capacity_units import _stub_drill  # noqa: E402


def _record():
    from agentic_core.ivva import job_limits as JL
    return json.loads((ROOT / JL.RECORD).read_text(encoding="utf-8"))


# ══ FU-3435: one made-up entity, generated end to end ═════════════════════════════════════════════════════════════
def test_g153_fu3435_the_capped_run_generates_one_made_up_entity_through_the_platforms_own_routes(client):
    """generate_entity drives the real routes (in this process here; under the caps in the kept record): every step
    answers, each stage of its journey has text and the entity's website, web app, phone app and repository are written."""
    from agentic_core.ivva import capacity as K

    def post(path, body=None):
        t0 = time.monotonic()
        r = client.post(path, json=body or {})
        return r.status_code, time.monotonic() - t0, r.json()
    gen = K.generate_entity(post, lambda p: (200, 0.01), lambda: 300.0)
    assert [s["step"] for s in gen["steps"]] == ["journey", "establish", "app-archetype", "website", "webapp", "mobile",
                                                "repo"], gen
    assert [s.get("kit") for s in gen["steps"] if s["step"] in ("webapp", "mobile")] == ["catalogue_orders"] * 2, gen
    assert gen["finished"] is True and gen["refused"] == [] and gen["seconds"] > 0, gen
    assert {w["step"] for w in gen["writes_at_once"]} == set(K.WRITES)
    from agentic_core.api import vsb
    root = vsb._REPO_STORE / gen["vsb_id"]
    for f in ("web/index.html", "webapp/index.html", "mobile/index.html", "README.md"):
        assert (root / f).is_file(), f
    assert K.generation_findings(gen) == []
    #  G153 review - each of the entity's own checks can start on it, or its job is not measured and sets no limit
    from agentic_core.ivva import entity_ivva as E
    for check in E.ENTITY_CHECKS:
        E._startable(E._load(gen["vsb_id"]), check)


def test_g153_fu3435_an_entity_not_generated_is_not_finished_and_is_a_finding(monkeypatch, tmp_path):
    from agentic_core.ivva import capacity as K

    def post(path, body=None):
        if path.endswith("/webapp"):
            return 503, 0.2, {"detail": "a made-up refusal"}
        return 200, 0.1, {"vsb_id": "vsb-0000000000", "kit": "made_up", **stages}
    stages = {"phase_1_conceptualisation": {"concept": "a"}, "stage_3_innovate_research": "b",
              "phase_2_design_development": "c", "stage_7_operational_intelligence": "d", "phase_3_commercialisation": "e"}
    gen = K.generate_entity(post, lambda p: (200, 0.01), lambda: 300.0)
    assert gen["finished"] is False and any("503" in x and "made-up refusal" in x for x in gen["refused"]), gen
    f = K.generation_findings(gen)
    assert len(f) == 1 and "never the release machine" in f[0]["detail"] and "webapp" in f[0]["detail"], f
    #  G153 review - a stage the journey left empty, or an app with no kit, is not a finished entity
    stages["stage_7_operational_intelligence"] = " "
    part = K.generate_entity(post, lambda p: (200, 0.01), lambda: 300.0)
    assert part["finished"] is False and len(part["steps"]) == 1 and "operations" in part["refused"][0], part
    stages["stage_7_operational_intelligence"] = "d"
    bare = K.generate_entity(lambda p, b=None: (200, 0.1, {"vsb_id": "vsb-0000000000", **stages}), lambda p: (200, 0.01),
                             lambda: 300.0)
    assert bare["finished"] is False and any("without its archetype's kit" in x for x in bare["refused"]), bare
    #  no answer at all: not finished, no other step asked, never a pass
    none = K.generate_entity(lambda p, b=None: (None, 1.0, "no answer"), lambda p: (None, 1.0), lambda: None)
    assert none["finished"] is False and len(none["steps"]) == 1 and len(K.generation_findings(none)) == 1
    #  and the check itself files it, with the figures on the run
    _stub_drill(monkeypatch, tmp_path)
    monkeypatch.setattr(K, "generate_entity", lambda *a: dict(none))
    got = K.capacity_check(ROOT)
    assert [x for x in got["findings"] if "not generated end to end" in x["title"]], got["findings"]
    assert got["measured"]["generation"]["finished"] is False


def test_g153_fu3435_the_kept_record_is_a_real_capped_run_of_this_machine_said_as_busy():
    from agentic_core.ivva import capacity as K
    rec = _record()
    assert K.label_problems(rec) == [] and rec["machine"] == K.THIS_MACHINE and K.caps_held(rec["caps"])
    load = rec["machine_load"]
    assert load["cpus"] and load["before"] and load["after"], load
    gen = rec["generation"]
    assert gen["finished"] is (len(gen["steps"]) == 7 and all(200 <= (s["status"] or 0) < 300 for s in gen["steps"]))
    assert gen["finished"] is True and gen["oom_kills"] == 0 and 0 < gen["memory_peak_mib"] <= 1024, gen
    dep = (ROOT / "docs" / "DEPLOYMENT.md").read_text(encoding="utf-8")
    part = dep[dep.index("ONE ENTITY GENERATED UNDER THE CAPS"):][:4000]
    assert f"{gen['seconds']:.1f} s" in part and f"{gen['memory_peak_mib']} MiB" in part and "busy" in part
    #  G153 review - every stage was generated, none handed in, and what a model would change is said
    assert gen["steps"][0]["step"] == "journey" and gen["model_said"] == K.MODEL_WOULD and "What a model would change" in part
    assert [s["kit"] for s in gen["steps"] if s["step"] in ("webapp", "mobile")] == ["catalogue_orders"] * 2


# ══ FU-3435: IVVA's job limits, from the figures ══════════════════════════════════════════════════════════════════
def test_g153_fu3435_each_ivva_kinds_limit_is_its_measured_figure_times_the_margin_in_one_place():
    from agentic_core.ivva import capacity as K
    from agentic_core.ivva import job_limits as JL
    from agentic_core.organism import jobs
    recs = [json.loads((ROOT / f).read_text(encoding="utf-8")) for f in JL.RECORDS]
    assert set(JL.MEASURED) == set(jobs.IVVA_KINDS), "an IVVA kind has no measured figure"
    slowest = {}
    for r in recs:
        assert r["job_limits_from"] == K.slowest_of(r), "a kept record's figures are not its own"
        for kind, m in K.slowest_of(r).items():
            slowest[kind] = max(slowest.get(kind) or m, m, key=lambda x: x["seconds"])
    assert slowest == JL.MEASURED, "the figures are not the kept record's own"
    assert JL.MARGIN >= 1.5
    for kind, m in JL.MEASURED.items():
        got = jobs.JOB_KINDS[kind]["limits"]["seconds"]
        assert got == math.ceil(m["seconds"] * JL.MARGIN / JL.ROUND_TO) * JL.ROUND_TO or m["seconds"] == 0, kind
        assert got >= m["seconds"] * JL.MARGIN and got == JL.seconds(kind), (kind, got, m)
    #  every work of the kinds was driven and finished, and none of the registered checks was left out
    rec = recs[-1]
    works = {(r["kind"], r["work"]) for r in rec["jobs"]}
    assert works == set(K.job_works("vsb-0000000000")), works ^ set(K.job_works("vsb-0000000000"))
    assert all(isinstance(r["seconds"], (int, float)) and r["oom_kills"] == 0 for x in recs for r in x["jobs"]), rec["jobs"]
    #  one place: the job registry types none of them
    src = (ROOT / "agentic_core/organism/jobs.py").read_text(encoding="utf-8")
    for kind in jobs.IVVA_KINDS:
        body = src[src.index(f'"{kind}": _kind('):][:420]
        assert f'_limits(_ivva_s("{kind}")' in body, kind
    assert K.DEADLINE_S < JL.seconds("ivva.check")


def test_g153_fu3435_a_work_that_did_not_finish_sets_no_limit(monkeypatch, tmp_path):
    from agentic_core.ivva import capacity as K
    #  a job's work is driven only in the capacity check's own temporary stores, never beside the Owner's switch
    monkeypatch.setattr(K, "drive_job", lambda *a: pytest.fail("a job was driven outside the check's temporary stores"))
    monkeypatch.setenv("WORKSTATION_FOLLOWUPS_ROOT", str(tmp_path))
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "the_owners"))
    assert K.main(["--drive", "ivva.ingest", "one sealed record", ""]) == 2
    def row(kind, work, seconds, state="ran"):
        return {"kind": kind, "work": work, "seconds": seconds, "state": state}
    rows = [row("ivva.check", "a", 5.0), row("ivva.check", "b", 9.0), row("ivva.check", K.REVERIFY_COPY, 2.0),
            row("ivva.ingest", "c", None), row("ivva.request", "d", 0.1, "refused"), row("ivva.cadence", "e", 0.1, "done")]
    got = K.slowest_of({"jobs": rows, "whole_run_seconds": 3.0})
    assert got["ivva.check"]["seconds"] == 11.0 and got["ivva.check"]["of"].startswith("b, with")
    assert set(got) == {"ivva.check", "ivva.cadence"}, "a limit is set from a work that did not finish"
    assert K.slowest_of({"jobs": rows, "whole_run_seconds": 30.0})["ivva.check"]["seconds"] == 30.0


# ══ G153 review: a job that reaches its limit ══════════════════════════════════════════════════════════════════════
def _limit(monkeypatch, jobs, kind, seconds):
    monkeypatch.setitem(jobs.JOB_KINDS, kind, {**jobs.JOB_KINDS[kind], "limits": {**jobs.JOB_KINDS[kind]["limits"],
                                                                                   "seconds": seconds}})


def test_g153_review_a_job_at_its_limit_says_so_on_its_run_and_names_what_it_filed(client, iv, monkeypatch):
    """The job failed "seconds" while its run read "queued" for ever, and a row filed before the limit was named nowhere."""
    from agentic_core.ivva import checks as C, worker
    jobs, real = iv["jobs"], worker.F.file_finding

    def slow(*a, **k):
        got = real(*a, **k)
        time.sleep(1.5)
        return got
    monkeypatch.setattr(worker.F, "file_finding", slow)
    monkeypatch.setitem(C.CHECKS, "g153_slow", {"what": "a made-up slow check", "seat": "ivva_reproducer", "class": "E1",
                                                "run": lambda root: [{"title": f"made up {i}", "detail": "d"} for i in range(4)]})
    _limit(monkeypatch, jobs, "ivva.check", 1)
    out = _start(client, {"kind": "check", "check": "g153_slow"})
    end = _claim_run(jobs)                                   # it returns when the thread has ended too
    run = iv["agency"].run_of(out["run"]["id"])
    assert end["state"] == "failed" and end["reason"] == "seconds"
    assert run["state"] == "not finished" and "limit of 1 seconds" in run["said"] and run["finished_at"], run
    rows = [x["id"] for x in json.loads(iv["rows"].read_text(encoding="utf-8"))["items"]
            if "IVVA check g153_slow" in str(x.get("source"))]
    assert len(rows) == 1 and [f["row"] for f in run["findings"]] == rows, (rows, run)


def test_g153_review_an_entitys_run_past_its_limit_writes_no_evidence_and_the_box_ends_inside_the_limit(monkeypatch):
    import asyncio
    from agentic_core.ivva import entity_ivva as E, job_limits as JL, worker
    assert 2 * E.BOX_SECONDS < JL.seconds("ivva.entity_check"), "the two box runs outlast the job, so their verdict is never said"
    said, wrote = [], []
    monkeypatch.setattr(worker.A, "_update", lambda rid, **k: said.append(k))

    def work(tick):
        time.sleep(0.6)
        tick()
        wrote.append("evidence")

    async def go():
        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(worker._in_time({"limits": {"seconds": 60}}, {"id": "r"}, lambda: None, work), 0.1)
    asyncio.run(go())
    assert wrote == [] and said[0]["state"] == "not finished" and "60 seconds" in said[0]["said"], (wrote, said)
    #  and the entity's own check reads the tick before it writes its evidence
    from agentic_core.auth import entity_service as es
    monkeypatch.setattr(es, "acting", lambda: {"kind": es.IVVA_KIND, "scope": "vsb-0"})
    monkeypatch.setattr(E, "own_records", lambda v: {})
    monkeypatch.setattr(E, "in_scope", lambda a, b: None)
    monkeypatch.setattr(E, "record_evidence", lambda *a: pytest.fail("evidence was written past the limit"))
    monkeypatch.setitem(E.ENTITY_CHECKS, "g153", {"seat": "s", "run": lambda v: [], "plant": lambda v: v})

    def ended():
        raise RuntimeError("its job has ended")
    with pytest.raises(RuntimeError):
        E.run({"id": "r", "scope": "vsb-0", "check": "g153"}, ended)


def test_g153_review_the_cadence_names_the_checks_it_leaves_to_a_locks_change(client, iv, monkeypatch):
    from agentic_core.ivva import triggers as T
    monkeypatch.setattr(T, "_switch", lambda name: True)
    iv["jobs"].enqueue("ivva.cadence")
    end = _claim_run(iv["jobs"])
    assert end["state"] == "done" and all(k in end["result"] for k in SUPPLY), end


# ══ FU-3442: the four supply-chain checks are IVVA's, and run on a lock's change ═══════════════════════════════════
SUPPLY = {"supply_chain_sbom", "supply_chain_dependency_audit", "supply_chain_image_contents",
          "supply_chain_release_register"}


def test_g153_fu3442_the_four_supply_chain_checks_are_ivvas_and_filed_when_a_landed_commit_changes_a_lock(client, iv,
                                                                                                         monkeypatch):
    from agentic_core.ivva import agency, checks as C, triggers as T, worker
    from scripts import supply_chain_checks as sc
    mine = {k: v for k, v in C.CHECKS.items() if v.get("on_lock_change")}
    assert set(mine) == SUPPLY and {v["script"][1][1] for v in mine.values()} == set(sc.CHECKS), mine
    assert {v["seat"] for v in mine.values()} == {"ivva_supply_chain_verifier"}
    assert not SUPPLY & set(T.cadence_checks()) and all((ROOT / f).is_file() for f in C.LOCKS)
    nothing = lambda a, b: []                                                                    # noqa: E731
    lock = lambda a, b: ["docs/README.md", "package-lock.json"]                                    # noqa: E731
    #  the Owner's switch off: nothing is read or filed
    assert worker.on_landing("a" * 40, "b" * 40, changed=lock, closed=nothing)["filed"] == []
    monkeypatch.setattr(T, "_switch", lambda name: True)
    assert worker.on_landing("a" * 40, "b" * 40, changed=lambda a, b: ["docs/README.md"], closed=nothing)["filed"] == []
    got = worker.on_landing("a" * 40, "b" * 40, changed=lock, closed=nothing)
    runs = [r for r in agency.runs() if r["id"] in got["filed"]]
    assert {r["check"] for r in runs} == SUPPLY and all(r["cause"]["locks"] == ["package-lock.json"] for r in runs), runs
    assert all(r["started_by"]["trigger"] == "on_change" and r["state"] == "queued" for r in runs)


def test_g153_fu3442_a_person_starts_one_and_its_problem_is_a_finding(client, iv, monkeypatch, tmp_path):
    out = _start(client, {"kind": "check", "check": "supply_chain_release_register"})
    assert _claim_run(iv["jobs"])["state"] == "done"
    run = iv["agency"].run_of(out["run"]["id"])
    assert run["state"] == "ran" and run["found"] == 0 and run["seat"] == "ivva_supply_chain_verifier", run
    #  a script that prints its summary and one problem: the problem alone is the finding
    from agentic_core.ivva import worker
    (tmp_path / "s.py").write_text('import sys\nprint(\'supply_chain.sbom: FAIL {"exit": 1}\')\n'
                                   'print("  a made-up unclassed licence")\nsys.exit(1)\n', encoding="utf-8")
    assert [f["title"] for f in worker.run_script(tmp_path, "s.py", ())] == ["a made-up unclassed licence"]


# ══ FU-3423: AE02 out of time ═════════════════════════════════════════════════════════════════════════════════════
class _SlowModel(http.server.BaseHTTPRequestHandler):
    """A stand-in local runtime: each answer takes EACH seconds, streaming all the while (slow, never hung)."""
    each, asked = 0.6, []

    def do_GET(self):                                                  # noqa: N802
        self._send(json.dumps({"models": [{"name": "made-up"}], "version": "0"}).encode())

    def do_POST(self):                                                 # noqa: N802
        n = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(n)
        self.asked.append(time.monotonic())
        time.sleep(self.each)
        self._send(json.dumps({"response": "a made-up answer", "done": True}).encode() + b"\n")

    def _send(self, raw):
        self.send_response(200)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *a):
        pass


def test_g153_fu3423_the_cause_one_tree_request_is_several_model_answers_and_its_cap_is_under_one_of_them(client,
                                                                                                         monkeypatch):
    """AE02's own request, served by a stand-in local model that is slow and never hung: several answers, at least three
    one after another; the platform lets each take longer than the case waits for all of them."""
    import importlib
    from agentic_core.ai.native import model_resource as MR
    O = importlib.import_module("agentic_core.ai.native.orchestrator")       # the package names its instance the same
    from agentic_core.lab import fixtures
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _SlowModel)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    _SlowModel.asked = []
    try:
        monkeypatch.delenv("AI_DISABLE_LOCAL", raising=False)
        monkeypatch.setenv("OLLAMA_URL", f"http://127.0.0.1:{srv.server_address[1]}/api/generate")
        monkeypatch.setenv("OLLAMA_MODEL", "made-up")
        monkeypatch.setattr(MR, "ollama_up", lambda *a, **k: True)
        #  G138 review 2 (landing): the coverage gate holds an unsized model, so the stand-in reports a small one's size
        monkeypatch.setattr(MR, "local_model_size_facts", lambda n: {"parameter_size": "1.2B", "size_bytes": None})
        monkeypatch.setattr(O.registry, "select", lambda **k: ["ollama", "native"])
        monkeypatch.setattr(O, "_breaker_open", lambda name: False)
        ae02 = next(e for e in fixtures.environments() if e["id"] == "AE02")
        t0 = time.monotonic()
        r = client.post(ae02["request"]["path"], json=ae02["request"]["body"])
        took = time.monotonic() - t0
    finally:
        srv.shutdown()
        srv.server_close()
    assert r.status_code == 200 and {n["served_by"] for n in r.json()["nodes"]} == {"ollama"}, r.text[:400]
    assert len(_SlowModel.asked) >= 1 + len(r.json()["nodes"]) >= 4, _SlowModel.asked
    assert took >= 3 * _SlowModel.each, "the answers were not one after another"
    assert O.local_model_budget_s() > ae02["caps"]["seconds"], "one answer may no longer outlast the whole case"


def _env_run(monkeypatch, tmp_path, transport, **kw):
    from agentic_core.lab import runner
    monkeypatch.delenv("AI_ALLOW_" + "EXTERNAL", raising=False)
    data = tmp_path / "arm"
    data.mkdir(exist_ok=True)
    env = {"id": "AE02", "set": "core", "initial_state": {"stores": {}},
           "request": {"method": "POST", "path": "/api/v1/native-ai/tree", "body": {"goal": "made up"}},
           "reads": [], "caps": kw.pop("caps", {"seconds": 120})}
    from agentic_core.lab import fixtures
    env.update({k: next(e for e in fixtures.environments() if e["id"] == "AE02")[k] for k in ("drive", "verifier")})
    waits = []

    def maker(root, arm, setting, seed, serve=False, model_tag=None, wait_seconds=None):
        waits.append(wait_seconds)
        return {"root": tmp_path, "data": data, "base": "http://127.0.0.1:9", "headers": None, "transport": transport}
    rec = runner.run_environments("all", tmp_path, maker=maker, teardown=lambda m: True, envs=[env], keep=False,
                                  worker=lambda: {"available": True}, **kw)
    return rec, waits, data


def _outcomes(data):
    rows = [{"kind": "model_attempt", "served_by": "ollama", "duration_ms": ms, "success": ok}
            for ms, ok in ((61200, True), (47900, True), (3000, False))]
    (data / "operations_outcomes.json").write_text(json.dumps(rows + [{"kind": "swarm", "served_by": "ollama",
                                                                       "duration_ms": 9, "success": True}]))


@pytest.mark.parametrize("raised", [TimeoutError("timed out"), urllib.error.URLError(TimeoutError("timed out"))])
def test_g153_fu3423_a_case_out_of_time_is_a_stated_verdict_with_what_was_done(monkeypatch, tmp_path, raised):
    (tmp_path / "arm").mkdir()
    _outcomes(tmp_path / "arm")

    def transport(*a):
        raise raised
    rec, _w, _d = _env_run(monkeypatch, tmp_path, transport)
    arm = rec["arms"]["environments"]
    c = arm["cases"][0]
    assert c["outcome"] == "timeout" and c["why"].startswith("not finished in 120 seconds: 2 model answer(s)"), c
    assert "61.2, 47.9 s" in c["why"] and "1 failed" in c["why"] and "Error" not in c["why"]
    assert arm["passing"] == 0 and arm["denominator"] == 0 and arm["of"] == 1 and arm["not_finished"] == ["AE02"]
    t = rec["trials"][0]
    assert t["outcome"] == "timeout" and t["measures"]["model_answer_seconds"] == [61.2, 47.9], t
    #  G153 review - with a longer wait the record keeps the case's own cap, and the wait beside it
    rec, _w, _d = _env_run(monkeypatch, tmp_path, transport, wait_seconds=900)
    assert rec["trials"][0]["measures"]["cap_seconds"] == 120 and rec["wait_seconds"] == 900.0, rec["trials"][0]
    #  no answer finished is said as that (a wait with no progress reads differently from a slow model)
    (tmp_path / "arm" / "operations_outcomes.json").unlink()
    rec, _w, _d = _env_run(monkeypatch, tmp_path, transport)
    assert "no model answer finished by then" in rec["arms"]["environments"]["cases"][0]["why"]
    (tmp_path / "arm" / "operations_outcomes.json").write_text("{not json")
    rec, _w, _d = _env_run(monkeypatch, tmp_path, transport)
    assert "could not be read" in rec["arms"]["environments"]["cases"][0]["why"]


def test_g153_fu3423_any_other_fault_stays_an_error_and_a_longer_wait_never_makes_a_pass(monkeypatch, tmp_path):
    from agentic_core.lab import runner

    def broken(*a):
        raise ConnectionResetError("a made-up reset")
    rec, _w, _d = _env_run(monkeypatch, tmp_path, broken)
    c = rec["arms"]["environments"]["cases"][0]
    assert c["outcome"] == "error" and c["why"].startswith("ConnectionResetError")
    good = {"nodes": [{"id": "a", "served_by": "ollama"}, {"id": "b", "served_by": "ollama"}], "any_external": False}

    def slow(*a):
        time.sleep(1.2)
        return 200, good
    rec, waits, _d = _env_run(monkeypatch, tmp_path, slow, caps={"seconds": 1}, wait_seconds=900)
    c = rec["arms"]["environments"]["cases"][0]
    assert waits == [900.0] and rec["wait_seconds"] == 900.0
    assert c["outcome"] == "timeout" and "it finished in 1.2" in c["why"] and "PASS" in c["why"], c
    assert "no model answer finished in it, 0 failed" in c["why"], "a slow model reads the same as its fallback"
    assert rec["arms"]["environments"]["passing"] == 0, "a case past its cap is counted as passing"
    #  inside its cap it passes, as before
    rec, waits, _d = _env_run(monkeypatch, tmp_path, slow)
    assert rec["arms"]["environments"]["cases"][0]["outcome"] == "pass" and waits == [None]
    for bad in (0, -1, 3601, "900"):
        with pytest.raises(runner.Refused):
            _env_run(monkeypatch, tmp_path, slow, wait_seconds=bad)


def test_g153_fu3423_one_environment_is_run_by_its_id_and_the_signed_set_is_unchanged(monkeypatch, capsys):
    from agentic_core.lab import __main__ as cli, runner
    got = {}

    def fake(set_name, root, **kw):
        got.update(set=set_name, **kw)
        return {"run_id": "lab-env-0", "arms": {"environments": {"passing": 0, "denominator": 0, "of": 1, "cases": [
            {"environment": "AE02", "outcome": "timeout", "why": "not finished in 120 seconds: made up"}]}}}
    monkeypatch.setattr(runner, "run_environments", fake)
    assert cli.main(["env", "AE02", "--root", "x", "--model", "lead_model_8", "--wait", "1800"]) == 0
    assert got == {"set": "AE02", "model": "lead_model_8", "wait_seconds": 1800.0}
    assert json.loads(capsys.readouterr().out)["not_finished"]["AE02"].startswith("not finished in 120")
    d = json.loads((ROOT / "docs" / "AGENT_ENVIRONMENTS.json").read_text(encoding="utf-8"))
    text = json.dumps(d)
    assert re.search(r'"version": 4\b', text) and next(e for e in d["environments"] if e["id"] == "AE02")["caps"][
        "seconds"] == 120


def test_g153_review_the_owners_command_is_written_whole_for_his_machine():
    text = (ROOT / "docs" / "RESUME_ON_MY_MACHINE.md").read_text(encoding="utf-8")
    part = text[text.index("AE02 measured once"):][:2600]
    for need in ('$env:WS_LOOP_WORKER = "on"', "$env:WS_MODEL_SLOT_LEAD_MODEL_8", "env AE02 --root", "--model lead_model_8 --wait 1800",
                 "requests_signature.json", "$env:DATA_DIR", "not_finished", "hangs"):
        assert need in part, need
