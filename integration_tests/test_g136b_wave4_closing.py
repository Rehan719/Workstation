"""G136b (a wave-4 closing round): rows FU-3106, FU-3108, FU-3183, FU-3211 closed; FU-3131 and FU-3210 narrowed.

FU-3106 the packages pinned for the separate worker environments and the CI heavy tools carry a licence row in the
        census (the Owner's pip record's word, else unknown), marked outside the product, and the pack carries them.
FU-3108 the touch census's check is a registered check of the Regulatory Applicability Analyst's seat; its problems
        become findings; nothing it finds signs off or releases anything.
FU-3131 (narrowed) the register's first read: one score per row per read and the tracked files indexed by name; the
        response's bytes unchanged; measured again by the capped run on this machine (never the release machine), 48 s
        before and 16 s after; no bound is stated here (a person states it: G127 review 2), so the row stays open.
FU-3183 workflow coverage gates the content score: an app missing a required module is held, said with the module
        named; a whole kit passes.
FU-3210 (narrowed) business development by stage is read into a vital sign from the entity's own commissions.
FU-3211 every IVVA run, finding (row and QMS record), request, re-verification and audit-intake entry carries one
        honest model line (none: fixed rules), never a model id.

Made-up records only, in this test's own folders. Nothing connects outward, no switch is flipped, nothing is decided.
Blinds: S/plan/G136b.blinds.md.
"""
from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g119a_ivva import iv  # noqa: E402,F401
from test_g119b_ivva_triggers import _audit_records, _run_all, sw  # noqa: E402,F401

KEPT = ROOT / "docs" / "capacity_2026-12-25_g136b.json"
BEFORE = ROOT / "docs" / "capacity_2026-12-25.json"


# ══ FU-3106: the packages outside the product, each with a licence row, and the pack carries them ═════════════════
def test_g136b_fu3106_every_worker_and_heavy_tool_pin_has_a_licence_row_outside_the_product():
    from scripts import capability_census as cc
    rows = cc.outside_product_licences(ROOT)
    want = set()
    for folder, pattern, _what in cc.OUTSIDE_PINS:
        for p in (ROOT / folder).glob(pattern):
            for ln in p.read_text(encoding="utf-8").splitlines():
                m = re.match(r"^([A-Za-z0-9][A-Za-z0-9._\-]*)(?:\[[^\]]*\])?==", ln.strip())
                n = re.match(r"^#\s*pending:\s*(\S+)\s*$", ln.strip())
                if m or n:
                    want.add((p.relative_to(ROOT).as_posix(), cc._norm((m or n).group(1))))
    assert len(want) > 200 and {(r["environment"], r["package"]) for r in rows} == want
    for r in rows:
        assert r["outside_product"] is True and r["licence_declared"] and r["licence_class"], r
        assert r["licence_declared"] == "unknown" or "pip record" in r["licence_basis"], r
    held = json.loads((ROOT / "docs" / "CAPABILITY_CENSUS.json").read_text(encoding="utf-8"))
    assert held["supply_chain"]["licences"]["outside_product"] == rows, "the census is not what the pin files hold"
    pack = json.loads((ROOT / "docs" / "IP_LICENCE_PACK.json").read_text(encoding="utf-8"))["third_party"]
    assert [(r["environment"], r["package"]) for r in pack["outside_product"]] == \
        [(r["environment"], r["package"]) for r in rows]
    assert "locks/worker/" not in pack["not_covered"], "the pack still says the worker environments are not covered"
    md = (ROOT / "docs" / "IP_LICENCE_PACK.md").read_text(encoding="utf-8")
    assert f"Outside the product ({len(rows)} packages" in md


# ══ FU-3108: the touch census's check, registered on the Regulatory Applicability Analyst's seat ════════════════
TOUCH_DOCS = ("HOLDS_REGISTER.json", "REGULATORY_APPLICABILITY.json", "BEFORE_PUBLIC_RELEASE.json",
              "SCHOLAR_REVIEW_LIST.json", "DEPENDENCY_AUDIT.json", "FOLLOWUPS.json", "TOUCH_CENSUS.json",
              "RELEASE_MATRIX.md", "OWNER_CONFIRM_REGULATORY_FIELDS.md")       # G137b: the Owner's list, rendered


def _tree_with(tmp: pathlib.Path, change=None) -> pathlib.Path:
    """A tree holding the touch census script and the files it reads, copied (agentic_core is read from the
    repository through PYTHONPATH): with `change`, the census record is planted out of step with the registers."""
    (tmp / "scripts").mkdir(parents=True)
    (tmp / "docs").mkdir()
    shutil.copy(ROOT / "scripts" / "touch_census.py", tmp / "scripts" / "touch_census.py")
    #  (batch H landing) G136a's FU-3110/FU-3111: the census renders a supply-chain item's words with the dependency
    #  audit's own writer, imported from its scripts directory, so the copied tree carries that script too
    shutil.copy(ROOT / "scripts" / "dependency_audit.py", tmp / "scripts" / "dependency_audit.py")
    for name in TOUCH_DOCS:
        shutil.copy(ROOT / "docs" / name, tmp / "docs" / name)
    if change:
        doc = json.loads((ROOT / "docs" / "TOUCH_CENSUS.json").read_text(encoding="utf-8"))
        change(doc)
        (tmp / "docs" / "TOUCH_CENSUS.json").write_text(json.dumps(doc, indent=1), encoding="utf-8")
    return tmp


def test_g136b_fu3108_the_touch_census_is_a_registered_check_whose_problems_are_findings(tmp_path, iv, sw,
                                                                                          monkeypatch):
    from agentic_core.ivva import agency, checks as C, worker
    spec = C.CHECKS.get("touch_census")
    assert spec and C.registered("touch_census"), "the touch census's check is not registered"
    assert spec["seat"] == "ivva_regulatory_analyst" and spec["class"] == "E1"
    assert spec["script"] == ("scripts/touch_census.py", ("--check",))
    assert any(c["id"] == "touch_census" for c in agency.record()["checks"])
    from agentic_core.api import swarm
    assert any(s.get("seat_id") == spec["seat"] for s in swarm.catalogue()), "the seat is not in the one catalogue"
    assert worker.run_check(spec, ROOT) == [], "the touch census's check is red on the tree as it stands"
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    assert worker.run_check(spec, _tree_with(tmp_path / "same")) == [], "the copied tree is not the tree"
    bad = _tree_with(tmp_path / "t", lambda d: d.update({"g136b_planted": "out of step"}))
    found = worker.run_check(spec, bad)
    assert found and all(f["title"].startswith("PROBLEM - ") for f in found), found
    #  a person's start runs it as the ivva identity; its problems become rows; nothing is signed off or released
    monkeypatch.setitem(C.CHECKS, "touch_census", {**spec, "run": lambda root: list(found)})
    from agentic_core.ivva import agency as A
    sw.add("auto_ivva")
    got = A.start(None, {"kind": "check", "check": "touch_census"})
    assert got["run"]["started_by"]["kind"] == "person"
    _run_all(iv["jobs"])
    run = A.run_of(got["run"]["id"])
    assert run["state"] == "ran" and run["seat"] == "ivva_regulatory_analyst" and run["findings"], run
    reg = {r["id"]: r for r in json.loads(iv["rows"].read_text(encoding="utf-8"))["items"]}
    for f in run["findings"]:
        assert reg[f["row"]]["status"] == "open" and "touch_census" in reg[f["row"]]["why"]
    assert "release" not in A.MAY and "sign" in A.NEVER and "release" in A.NEVER


# ══ FU-3131: the register's first read, fast, its bytes unchanged ═════════════════════════════════════════════════
def _scan_resolve(name, tracked):
    name = name.lstrip("./")
    if name in tracked:
        return name
    hits = [f for f in tracked if f.endswith("/" + name)]
    return hits[0] if len(hits) == 1 else None


def test_g136b_fu3131_the_registers_read_is_byte_for_byte_what_the_unshortened_read_gives(monkeypatch):
    """Blind: a score kept past a change of its row, or a name resolved to a file several end with."""
    from agentic_core import plan_priority as pp
    from agentic_core.api import living_plan as lp
    pp._SCORE_MEMO.clear()
    fast = json.dumps(lp._followups_read(), sort_keys=True, default=str).encode("utf-8")
    with monkeypatch.context() as m:
        m.setattr(pp, "score_row", pp._score_row)
        m.setattr(pp, "_resolve", _scan_resolve)
        slow = json.dumps(lp._followups_read(), sort_keys=True, default=str).encode("utf-8")
    assert fast == slow, "the shortened read does not answer the same bytes"
    #  every name the register's text cites resolves as the scan does
    cfg, _ = pp.load_config(ROOT)
    tracked = cfg["_tracked"]
    reg = json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))
    names = {n for r in reg["items"] for n in pp._NAME_IN_TEXT.findall(str(r.get("title")) + " " + str(r.get("why")))}
    names |= {"api.py", "genesis.py", "agentic_core/api/genesis.py", "./scripts/followups.py", "nothing_here.py"}
    assert all(pp._resolve(n, tracked) == _scan_resolve(n, tracked) for n in names)
    #  a row changed in a field its score reads is scored afresh
    row = {"id": "FU-0", "title": "a made-up row", "why": "made up", "files": ["agentic_core/api/genesis.py"],
           "severity": "low", "tier": 3, "slot": "P3.30", "status": "open"}
    a = pp.score_row(row, cfg, "P3")
    b = pp.score_row(dict(row, tier=1), cfg, "P3")
    c = pp.score_row(dict(row, files=["apps/workstation-superapp/src/App.tsx"]), cfg, "P3")
    assert a == pp._score_row(row, cfg, "P3") and b == pp._score_row(dict(row, tier=1), cfg, "P3")
    assert a["score"] != b["score"] and c["basis"]["reach"] != a["basis"]["reach"]


def _first_read(rec):
    """The slowest caller of the register's first read, four together and one alone."""
    from agentic_core.ivva import capacity as K
    got = [f for key in ("first_read_together", "first_read_alone") for f in rec[key] if f["route"] == K.REGISTER]
    assert len(got) == 2 and all(s == 200 for f in got for s in f["statuses"]), got
    return max(max(f["seconds"]) for f in got)


def test_g136b_fu3131_measured_again_by_the_capped_run_on_this_machine_before_and_after():
    """The figures are this machine's under the caps, never the release machine's; no bound is stated here (the row
    stays open until a person states one: G127 review 2)."""
    from agentic_core.ivva import capacity as K
    rec = json.loads(KEPT.read_text(encoding="utf-8"))
    assert K.label_problems(rec) == [] and rec["machine"] == K.THIS_MACHINE, K.label_problems(rec)
    assert (rec["caps"]["memory_limit_mib"], rec["caps"]["cpu_share"], rec["caps"]["oom_kills"]) == (1024.0, 0.25, 0)
    assert rec["verdict"] == K.verdict(rec) and rec["verdict"]["fu2994_accept"]["met"] is not True
    before, after = _first_read(json.loads(BEFORE.read_text(encoding="utf-8"))), _first_read(rec)
    assert before > 45 and after < before / 2, (before, after)


# ══ FU-3183: workflow coverage gates the content score ══════════════════════════════════════════════════════════
def _cov(missing, required=("records", "reporting", "organisation")):
    return {"archetype": "general", "required": list(required), "missing": list(missing),
            "covered": f"{len(required) - len(missing)} of {len(required)}",
            "modules": [{"module": m, "label": m.title()} for m in required]}


def test_g136b_fu3183_an_app_missing_a_required_module_is_held_and_a_whole_kit_passes(client):
    """Blind: the gate ignoring coverage (an app missing a module still passes)."""
    from agentic_core.vbs.quality import gate_on_workflow_coverage
    qa = {"quality": {"qms_gate_passed": True}}
    assert gate_on_workflow_coverage(qa, _cov(["reporting"])) is False
    q = qa["quality"]
    assert q["qms_gate_passed"] is False and q["content_gate_passed"] is True
    assert "Reporting" in q["workflow_coverage_gate"]["said"] and q["workflow_coverage_gate"]["missing"] == ["reporting"]
    whole = {"quality": {"qms_gate_passed": True}}
    assert gate_on_workflow_coverage(whole, _cov([])) is True and whole["quality"]["qms_gate_passed"] is True
    assert gate_on_workflow_coverage({"quality": {"qms_gate_passed": True}}, {}) is None
    #  a content gate that was not assessable: the hold is said, and seals no verdict for it (W616 P2.22(a))
    na = {"quality": {"qms_gate_passed": None, "qms_basis": "not assessable: templated by construction"}}
    assert gate_on_workflow_coverage(na, _cov(["reporting"])) is False and na["quality"]["qms_gate_passed"] is None
    assert na["quality"]["workflow_coverage_gate"]["held"] is True and "Reporting" in na["quality"]["qms_basis"], na
    #  through the generator: a whole kit is not held; the general archetype (no kit) is held, its modules named
    from test_g115b_kits import STUDIO, _establish, _gen
    kit = _gen(client, _establish(client, STUDIO), "webapp")
    assert kit["coverage"]["missing"] == [] and kit["quality_assurance"]["workflow_coverage"]["passed"] is True
    g = kit["quality_assurance"]["quality"]
    assert g["workflow_coverage_gate"]["held"] is False and g["qms_gate_passed"] == g["content_gate_passed"], g
    gv = _establish(client, {"problem": "Allotment holders cannot see who has the rotavator.", "domain": "enterprise",
                             "concept": "", "design": "", "commercialisation": ""})
    for surface in ("webapp", "mobile"):
        q = _gen(client, gv, surface)["quality_assurance"]["quality"]
        #  CHANGED ON PURPOSE (PR 501 CI fix, 2026-12-25): the app's content gate is over headings its template writes
        #  (not assessable, W616 P2.22(a)), so the hold seals no verdict: the gate stays None, held, the hold in the basis
        assert q["content_gate_passed"] is None and q["qms_gate_passed"] is None, (surface, q)
        assert q["workflow_coverage_gate"]["held"] is True and "held by workflow coverage" in q["qms_basis"], (surface, q)
        assert all(w in q["workflow_coverage_gate"]["said"] for w in ("Records", "Reporting")), q


# ══ FU-3210 (narrowed): business development by stage, from the entity's own commissions ══════════════════════════
def test_g136b_fu3210_business_development_by_stage_is_a_vital_sign_of_the_entitys_own_records(monkeypatch,
                                                                                                 tmp_path):
    from agentic_core.api import commissions as cm
    from agentic_core.org import assignments
    from agentic_core.organism import jobs, vitals
    monkeypatch.setattr(assignments, "_path", lambda v: tmp_path / "org" / v / "assignments.json")
    monkeypatch.setattr(cm, "_store", lambda: tmp_path / "commissions.json")
    monkeypatch.setattr(jobs, "jobs_dir", lambda: tmp_path / "jobs")
    a, b = "vsb-g136b-a", "vsb-g136b-b"
    comms = {"c1": {"id": "c1", "scope": a, "state": "open", "bd": {"step": "research"}},
             "c2": {"id": "c2", "scope": a, "state": "open", "bd": {"step": "research"}},
             "c3": {"id": "c3", "scope": a, "state": "open", "bd": {"step": "opportunity"}},
             "c4": {"id": "c4", "scope": a, "state": "verified"},
             "c5": {"id": "c5", "scope": b, "state": "open", "bd": {"step": "signals"}}}
    (tmp_path / "commissions.json").write_text(json.dumps({"commissions": comms, "cycle_log": []}), encoding="utf-8")
    s = {x["sign"]: x for x in vitals.vitals(a)["signs"]}["bd_opportunities_by_stage"]
    assert s["assessable"] is True and s["value"] == {"opportunity": 1, "research": 2}, s
    assert all(b not in src["source"] for src in s["measured_from"])
    empty = {x["sign"]: x for x in vitals.vitals("vsb-g136b-none")["signs"]}["bd_opportunities_by_stage"]
    assert empty["assessable"] is False and empty["value"] is None


# ══ FU-3211: the honest model line in every IVVA record ════════════════════════════════════════════════════════
def _model_lines(x, path="", out=None):
    """Every record of a run that must carry the line: the run, its request, re-verification, ingest and findings."""
    out = [] if out is None else out
    out.append((path or "run", x.get("model")))
    for k in ("request", "reverified", "ingested"):
        if isinstance(x.get(k), dict):
            out.append((f"{path}.{k}", x[k].get("model")))
    for i, f in enumerate(x.get("findings") or []):
        out.append((f"{path}.findings[{i}]", f.get("model")))
    return out


def test_g136b_fu3211_every_ivva_record_carries_the_honest_model_line_and_no_model_id(iv, sw, monkeypatch, tmp_path):
    """Blind: a record that omits the line, or a line naming a model id."""
    from agentic_core.ivva import agency as A, checks as C, evidence as E
    from agentic_core.vbs.registry import qms
    assert E.model_line() == E.MODEL_NONE and E.model_line_problem(E.MODEL_NONE) == ""
    assert E.model_line_problem(None) and E.model_line_problem("model: " + "gp" + "t-4o (its kind only")
    with pytest.raises(ValueError):
        E.model_line("g" + "pt-4o")
    found = [{"title": "a made-up gap for the model line", "detail": "made up"}]
    monkeypatch.setitem(C.CHECKS, "g136b_made_up", {"what": "a made-up check", "seat": "ivva_reproducer",
                                                    "class": "E1", "run": lambda root: list(found)})
    sw.add("auto_ivva")
    from agentic_core.ivva import worker
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    monkeypatch.setattr(worker, "builder_sessions", lambda at, packet: (set(), True))
    ids = [A.start(None, {"kind": "check", "check": "g136b_made_up"})["run"]["id"],
           A.start(None, {"kind": "request", "request": {
               "kind": "assess", "commit": head, "slices": ["governance"], "packet": ["docs/IVVA_ACCEPTANCE.json"],
               "checks": ["ivva_acceptance"]}})["run"]["id"]]
    _run_all(iv["jobs"])
    assert A.run_of(ids[1])["state"] == "prepared" and A.run_of(ids[1])["request"]["model"] == E.MODEL_NONE
    runs = A.runs()
    assert runs, "no run was recorded"
    for r in runs:
        for where, line in _model_lines(r, r["id"]):
            assert E.model_line_problem(line) == "", (where, line)
    run = A.run_of(ids[0])
    row = next(x for x in json.loads(iv["rows"].read_text(encoding="utf-8"))["items"]
               if x["id"] == run["findings"][0]["row"])
    assert "Model: none - fixed rules" in row["why"], row["why"][-400:]
    rec = next(d for d in qms.defects if d["id"] == run["findings"][0]["qms"])
    assert E.model_line_problem(rec["meta"]["model"]) == "", rec["meta"]
    #  a re-verification and a prepared request, recorded through the one writer, carry it too
    A._write(lambda rows: rows.append({"id": "ivva-run-g136b-rv", "kind": "check", "reverified": {"row": "FU-1"},
                                       "request": {"kind": "made up"}}))
    made = A.run_of("ivva-run-g136b-rv")
    assert all(E.model_line_problem(line) == "" for _w, line in _model_lines(made))
    #  the audit's records read in: each entry says it, and so does the intake's answer
    from agentic_core.ivva import audit_intake as AI
    _audit_records(tmp_path, monkeypatch)
    idx = tmp_path / "docs" / "assurance" / "EVIDENCE_INDEX.json"
    got = AI.intake(root=tmp_path, index=idx, write=True, changed_since=lambda c, r: [])
    assert got["added"] and E.model_line_problem(got["model"]) == ""
    for e in json.loads(idx.read_text(encoding="utf-8"))["entries"]:
        #  review: the audit's records were made by its agents (an outside model), so their entries never say none
        want = E.MODEL_AGENTS if e["record_kind"] in E.AGENT_MADE else E.MODEL_NONE
        assert e["says"].endswith("; " + want) and E.model_line_problem(want) == "", e["says"]
    assert {e["record_kind"] for e in json.loads(idx.read_text(encoding="utf-8"))["entries"]} >= \
        {"fidelity_run_record", "reproduction", "calibration_result"}
    later = AI.intake(root=tmp_path, index=idx, write=True, changed_since=lambda c, r: ["agentic_core/api/ivva.py"])
    assert later["invalidated"] and all(x["reason"].endswith(E.MODEL_NONE) for x in later["invalidated"])
    #  no model id anywhere in what IVVA recorded
    from agentic_core.model_tag import MODEL_ID
    assert not MODEL_ID.search(json.dumps(A.runs())) and not MODEL_ID.search(idx.read_text(encoding="utf-8"))


def test_g136b_the_rows_and_nothing_outward():
    reg = {r["id"]: r for r in json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    for rid in ("FU-3106", "FU-3108", "FU-3183", "FU-3211"):
        assert reg[rid]["status"] == "done" and reg[rid]["closed_by"] == "W3478", rid       # a placeholder id
        assert "G136b" in json.dumps(reg[rid]), rid
    #  CHANGED ON PURPOSE (G147): FU-3210 and FU-3240 are built and closed by it; what G136b said on each is kept
    #  CHANGED ON PURPOSE (2026-12-26, the review of G147): FU-3131 is closed by the Owner's recorded bound (FU-3434)
    for rid, now in (("FU-3131", "done"), ("FU-3210", "done")):
        assert reg[rid]["status"] == now and "G136b" in str(reg[rid]["note"]) and "narrowed" in reg[rid]["note"]
    assert reg["FU-3240"]["status"] == "done" and "G136b" in str(reg["FU-3240"]["note"])
    for f in ("agentic_core/plan_priority.py", "agentic_core/ivva/evidence.py", "agentic_core/vbs/quality.py"):
        src = (ROOT / f).read_text(encoding="utf-8")
        assert not re.search(r"\b(requests\.post|httpx|urllib\.request|socket\.)", src), f


def test_g136b_review_a_record_the_audits_agents_made_never_says_no_model_served_it(monkeypatch, tmp_path):
    """G136b review (FU-3211's ACCEPT: an honest line). Blind: an ingest or an intake entry of a reproduction, a counted
    run or a calibration result saying "model: none", when the audit's agents (a model outside the product) made it."""
    import hashlib
    from agentic_core.ivva import checks as C, evidence as E, worker
    #  CHANGED ON PURPOSE (G120, P18.13): a sealed reproduction or calibration is taken back only when the audit's own
    #  record in the tree carries its class (made up here), never on the class word alone
    import test_g120_audit_evidence as g120
    g120.trust(monkeypatch)
    g120.audit_records(tmp_path / "tree")
    monkeypatch.setattr(C, "ROOT", tmp_path / "tree")
    rep = "docs/assurance/reproductions/g45_made_up.json#governance-1"
    cal = f"docs/AUDIT_CALIBRATION_RESULTS.json#{g120.fingerprint('1')['digest']}"
    assert E.model_line_problem(E.MODEL_AGENTS) == "" and "none" not in E.MODEL_AGENTS
    monkeypatch.setattr(worker, "returns_dir", lambda: tmp_path / "returns")
    (tmp_path / "returns").mkdir()

    def sealed(rec):
        raw = json.dumps({**rec, "commit": "c" * 40}).encode()
        dg = hashlib.sha256(raw).hexdigest()
        (tmp_path / "returns" / f"{dg}.json").write_bytes(raw)
        return dg
    got = worker.ingest(sealed({"record_kind": "reproduction", "class": "E4", "pointer": rep}))
    assert got["model"] == E.MODEL_AGENTS, got
    assert worker.ingest(sealed({"record_kind": "calibration_result", "class": "E5", "pointer": cal}))["model"] == \
        E.MODEL_AGENTS
    #  a record no agent of the audit made (the Owner's outside document, an attack census) keeps none
    assert worker.ingest(sealed({"record_kind": "attack_census", "class": "E2"}))["model"] == E.MODEL_NONE

