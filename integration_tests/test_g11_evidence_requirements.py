"""G11 (merged round: SC13 W2324 with FU-2125, V09 W2811 W2812, V10 W2804 W2813; integration I10) - Gate 4 for any
Science instrument, the requirement graph with its assurance cases and acceptance census, and the ONE evidence index
with the reproducer. One guard per absorbed brief (test_w<id>_). Nothing here touches the network, runs an agent,
writes a clearance outside a temporary data root, or approves anything: the Owner's records are written by the Owner's
own writer (owner_records.record) in this test's temporary store only, as the existing Owner-record guards do."""
from __future__ import annotations

import asyncio
import copy
import json
import os
import pathlib
import re
import shutil
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentic_core.science import instruments as I  # noqa: E402
from scripts import assurance_graph as ag  # noqa: E402
from scripts import audit_reproduce as ar  # noqa: E402
from scripts import evidence_index as ei  # noqa: E402


def _j(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _yes(spec):
    return {k: {"answer": "yes", "on": "2026-12-12"} for k in spec}


# ── W2324 (SC13, P10.21) and FU-2125 ───────────────────────────────────────────────────────────────────────────────
def test_w2324_the_design_record_is_whole_nothing_of_cus_is_built_and_the_gate_is_generic(tmp_path, monkeypatch):
    """P10.21 clauses 1-3, 5, 6 and ACCEPT: CUS's design record holds the eighteen fields, says what it is and is not,
    reads "design recorded; not cleared; nothing built" and names its claim-correction ledger; the ledger's 95% match
    row reads "fabricated - rejected" and no surface shows the figure; no route names CUS (a planted one is found);
    a record that says it is cleared, depends on cloud compute, or a ledger with an unknown status is refused; a second
    instrument's record in the same folder passes the same check (the gate is generic)."""
    assert I.check() == []
    rec = I.load_design("CUS")
    assert len(I.DESIGN_FIELDS) == 18 and all(rec[f] for f in I.DESIGN_FIELDS)
    #  G33 (W2325, W2326; on purpose): the record says its increments are built and held
    assert rec["is"] == I.IS and tuple(rec["is_not"]) == I.IS_NOT and rec["status"] == I.STATUS_BUILT_HELD
    ledger = I.load_ledger("CUS")
    fab = [c for c in ledger["claims"] if "95% match" in c["figures"]]
    assert len(fab) == 1 and fab[0]["corrected_status"] == "fabricated - rejected"
    assert I.figures_refused("CUS") == ["95% match"]
    assert I.surface_census("CUS") == [] and I.routes_naming("CUS") == []
    view = I.explore_view("CUS")
    #  G33 (W2325, W2326; on purpose): the increments are built and held behind Gate 4, and the record says so
    assert view["status"] == I.STATUS_BUILT_HELD and view["cleared"] is False
    assert {r["claim_status"] for r in view["rejected_and_refused"]} == {"fabricated - rejected", "refused"}
    assert not any("95% match" in r["wording"] for r in view["rejected_and_refused"])
    #  clause 4 (G11 review 1): the hold HS-6 is CUS's register row, found by its `what` (test_w1950_ names it), built
    #  false, held as a gate and unreleased, with its item on the release list
    what = "CUS, the Science instrument (the scale navigator, the pattern explorer and its benchmarked cases)"
    holds = [h for h in json.loads((ROOT / "docs/HOLDS_REGISTER.json").read_text(encoding="utf-8"))["holds"]
             if h["what"] == what]
    #  G33 (W2325, W2326; on purpose): the increments are built and held behind this row and Gate 4
    assert [(h["built"], h["how"], h["released_on"]) for h in holds] == [(True, "gate", None)], holds
    assert "Gate-4 clearance" in holds[0]["opens_to_the_public_when"]
    items = [i for i in json.loads((ROOT / "docs/BEFORE_PUBLIC_RELEASE.json").read_text(encoding="utf-8"))["items"]
             if i.get("what") == what]
    assert [(i["built"], i["status"]) for i in items] == [(True, "open")], items
    #  the censuses find what they look for (a planted route and a planted figure)
    fake = tmp_path / "planted"
    (fake / "agentic_core/api").mkdir(parents=True)
    (fake / "agentic_core/api/planted.py").write_text(
        'router = APIRouter(prefix="/api/v1/science")\n@router.get("/cus/explore")\ndef x(): ...\n', encoding="utf-8")
    (fake / "apps/workstation-superapp/src").mkdir(parents=True)
    (fake / "apps/workstation-superapp/src/Planted.tsx").write_text("<p>A 95% Match across scales</p>",
                                                                   encoding="utf-8")
    assert I.routes_naming("CUS", fake) == ["agentic_core/api/planted.py: /api/v1/science/cus/explore"]
    assert I.surface_census("CUS", fake) == ["apps/workstation-superapp/src/Planted.tsx: 95% match"]
    #  refused records
    bad = dict(rec, status="cleared by the Board")
    assert any("its status reads" in p for p in I.design_problems(bad, "CUS"))
    bad = dict(rec, dependencies_with_licences=[{"name": "a cloud GPU service", "licence": "proprietary"}])
    assert any("refuses" in p for p in I.design_problems(bad, "CUS"))
    bad = dict(rec, is_not=list(rec["is_not"])[:-1])
    assert any("it is not" in p for p in I.design_problems(bad, "CUS"))
    bad = copy.deepcopy(ledger)
    bad["claims"][0]["corrected_status"] = "probably fine"
    assert any("not a corrected status" in p for p in I.ledger_problems(bad, "CUS"))
    bad = copy.deepcopy(ledger)
    bad["claims"][0]["wording"] = "A 95% match was found."
    assert any("repeats the refused figure" in p for p in I.ledger_problems(bad, "CUS"))
    #  generic: a second instrument in the same folder, checked and read the same way
    folder = tmp_path / "root/docs/instruments"
    shutil.copytree(ROOT / "docs/instruments", folder)
    two = dict(rec, name="SECOND", claims_ledger="docs/instruments/SECOND_CLAIMS.json", status=I.STATUS)   # G33
    (folder / "SECOND.json").write_text(json.dumps(two), encoding="utf-8")
    (folder / "SECOND_CLAIMS.json").write_text(json.dumps(dict(ledger, instrument="SECOND")), encoding="utf-8")
    assert I.check(tmp_path / "root") == []
    monkeypatch.setattr(I, "FOLDER", folder)
    assert I.status("SECOND") == I.STATUS and I.cleared("SECOND") is False
    (folder / "SECOND_CLAIMS.json").unlink()
    assert "SECOND: no claims ledger" in I.check(tmp_path / "root")


def test_w2324_only_the_owners_dated_record_clears_and_the_design_is_filed_high(tmp_path, monkeypatch):
    """P10.21 clause 1 and ACCEPT: the design is filed as an instrument_design change at HIGH, and approving it clears
    nothing; a clearance planted in the store by anything but the Owner's command (no attestations, another writer,
    a store others may write) clears nothing; the Owner's own record bound to the digest and the filing clears it;
    an edit to the record after it, or a withdrawal, makes it not cleared again; a change that is not the filing is
    refused and nothing is written; the command refuses a fingerprint not typed at a terminal; and no route can
    clear: nothing under agentic_core/api imports owner_records or names the clearance store."""
    from agentic_core import holds as H
    from agentic_core import owner_records as orx
    from agentic_core.api import change_control as cc
    from scripts import instrument_record as ir
    monkeypatch.setattr(I, "clearance_path", lambda: tmp_path / "owner_instrument_clearances.json")
    filed = ir.file_change("CUS")
    cca = filed["change"]
    assert filed["impact_tier"] == "HIGH" and cc.effective_tier(cc._load_change(cca)) == "HIGH"
    assert cc._TIER_MAP["instrument_design"] == "HIGH"
    assert I.change_problem(cca, "CUS", I.design_digest("CUS")) is None and I.cleared("CUS") is False
    #  approving the change clears nothing
    c = cc._load_change(cca)
    cc._save_change({**c, "status": "approved"})
    assert I.cleared("CUS") is False
    #  planted clearances (as a route or another writer would write them) clear nothing
    store = I.clearance_path()
    planted = {"kind": I.CLEARANCE_KIND, "action": "release", "design_digest": I.design_digest("CUS"),
               "instrument": "CUS", "change": cca, "at": "2026-12-12T00:00:00Z", "by": H.OWNER_BY}
    for rec in (planted, {**planted, "attestations": _yes(I.CLEARANCE_ATTESTATIONS), "by": "a route"},
                {**planted, "attestations": {"design_record_read_whole": {"answer": "yes", "on": "2026-12-12"}}}):
        store.write_text(json.dumps([rec]), encoding="utf-8")
        os.chmod(store, 0o600)
        assert I.cleared("CUS") is False, rec
    store.write_text(json.dumps([{**planted, "attestations": _yes(I.CLEARANCE_ATTESTATIONS)}]), encoding="utf-8")
    if os.name == "posix":
        os.chmod(store, 0o666)
        assert I.cleared("CUS") is False, "a store another user may write was read"
    store.unlink()
    #  a change that is not this record's filing is refused, nothing written
    other = asyncio.run(cc.submit_change(cc.SubmitChangeRequest(title=I.change_title("CUS"), change_type="code_change",
                                                                description=I.change_description("CUS"),
                                                                submitted_by="guard")))
    with pytest.raises(orx.Refused):
        orx.record("instrument-clearance", "release", _yes(I.CLEARANCE_ATTESTATIONS),
                   fields={"instrument": "CUS", "change": other["cca_id"]})
    assert not store.exists()
    #  the command refuses a fingerprint not typed at a terminal (this process's stdin is not one)
    monkeypatch.setattr(orx, "_typed_at_a_terminal", lambda: False)
    assert orx.main(["instrument-clearance", "release", "--instrument", "CUS", "--change", cca,
                     "--attest", "design_record_read_whole=yes:2026-12-12",
                     "--attest", "nothing_claimed_beyond_the_ledger=yes:2026-12-12"]) == 2
    assert not store.exists()
    #  the Owner's own record clears, and says so
    rec = orx.record("instrument-clearance", "release", _yes(I.CLEARANCE_ATTESTATIONS),
                     fields={"instrument": "CUS", "change": cca})
    assert rec["design_digest"] == I.design_digest("CUS") and rec["by"] == H.OWNER_BY
    assert I.cleared("CUS") is True and I.status("CUS").startswith("design recorded; cleared by the Owner")
    #  an edit after the clearance: another digest, not cleared
    folder = tmp_path / "instruments"
    shutil.copytree(ROOT / "docs/instruments", folder)
    edited = I.load_design("CUS")
    edited["limits"] += " Edited."
    (folder / "CUS.json").write_text(json.dumps(edited), encoding="utf-8")
    monkeypatch.setattr(I, "FOLDER", folder)
    assert I.cleared("CUS") is False and I.status("CUS") == I.STATUS_BUILT_HELD   # G33, on purpose
    monkeypatch.setattr(I, "FOLDER", ROOT / "docs/instruments")
    assert I.cleared("CUS") is True
    orx.record("instrument-clearance", "withdraw", fields={"design_digest": rec["design_digest"]})
    assert I.cleared("CUS") is False
    #  no route can clear, nor a job, a loop tool or an MCP tool (G11 review 1: the whole package, not the API alone):
    #  no module of agentic_core but the writer imports it, and none but the reader names the store
    for p in sorted((ROOT / "agentic_core").rglob("*.py")):
        rel = p.relative_to(ROOT).as_posix()
        if rel == "agentic_core/owner_records.py":
            continue
        src = p.read_text(encoding="utf-8", errors="ignore")
        imports = re.findall(r"^\s*(?:from\s+[\w.]*owner_records\b|import\s+[\w.]*owner_records\b|"
                             r"from\s+agentic_core\s+import\s+[^\n]*\bowner_records\b)", src, re.M)
        assert not imports, rel
        #  CHANGED ON PURPOSE (batch P landing): G149's waiting census names every store in a table and opens none
        #  (test_g149_the_waiting_census_opens_no_store_)
        #  G183: G159's bundle names it once, among the stores it leaves out of a person's or a business's bundle
        if rel == "agentic_core/migration/bundle.py":
            from agentic_core.migration import bundle as B
            assert src.count(I.CLEARANCE_STORE) == 1 and I.CLEARANCE_STORE in B.LEFT_OUT["owner"][3], rel
            continue
        assert I.CLEARANCE_STORE not in src or rel in ("agentic_core/science/instruments.py",
                                                       "agentic_core/api/_waiting_census.py"), rel


def test_w2324_a_clearance_refuses_a_rejected_withdrawn_or_superseded_filing(tmp_path, monkeypatch):
    """G11 follow-up: the Owner's clearance rests only on a filing still in play. A filing the Board rejected, one
    withdrawn, one in any other closed status, or one superseded by a later filing of the same record is refused in
    plain words and nothing is written; the Owner files again and clears the new filing at the terminal, and that
    clears. Approving the HIGH change still clears nothing; a filing rejected after the clearance clears nothing."""
    from agentic_core import owner_records as orx
    from agentic_core.api import change_control as cc
    from scripts import instrument_record as ir
    monkeypatch.setattr(I, "clearance_path", lambda: tmp_path / "owner_instrument_clearances.json")
    (tmp_path / "cca").mkdir()
    monkeypatch.setattr(cc, "_CCA_STORE", tmp_path / "cca")
    store = I.clearance_path()

    def filing(at):
        cca = ir.file_change("CUS")["change"]
        cc._save_change({**cc._load_change(cca), "submitted_at": at})
        return cca

    def refused(cca, words):
        with pytest.raises(orx.Refused) as why:
            orx.record("instrument-clearance", "release", _yes(I.CLEARANCE_ATTESTATIONS),
                       fields={"instrument": "CUS", "change": cca})
        assert words in str(why.value) and "file the design again" in str(why.value).lower(), str(why.value)
        assert not store.exists() and I.cleared("CUS") is False

    first = filing("2026-12-01T00:00:00Z")
    for st, words in (("rejected", "the Board rejected it"), ("withdrawn", "it was withdrawn"),
                      ("superseded", "a later filing replaced it"), ("reverted", "its status is 'reverted'")):
        cc._save_change({**cc._load_change(first), "status": st})
        assert I.change_problem(first, "CUS", I.design_digest("CUS")), st
        refused(first, words)
    #  the Owner files again: even were the first live, the later filing supersedes it
    cc._save_change({**cc._load_change(first), "status": "submitted"})
    second = filing("2026-12-02T00:00:00Z")
    refused(first, f"{second} is a later filing")
    #  approving the new filing clears nothing; the Owner's own record at the terminal clears it
    cc._save_change({**cc._load_change(second), "status": "approved"})
    assert I.cleared("CUS") is False
    orx.record("instrument-clearance", "release", _yes(I.CLEARANCE_ATTESTATIONS),
               fields={"instrument": "CUS", "change": second})
    assert I.cleared("CUS") is True
    #  the Board rejecting the filing after the clearance: not cleared
    cc._save_change({**cc._load_change(second), "status": "rejected"})
    assert I.cleared("CUS") is False and I.status("CUS") == I.STATUS_BUILT_HELD   # G33, on purpose


def test_w2324_fu2125_every_economy_hold_title_is_reserved_the_capital_fund_reversal_among_them():
    """FU-2125: a submitted change titled as the capital fund reversal's hold is refused (422) and the refusal's
    sentence names it; every economy hold title prefix the governance module defines is in its one reserved list, and
    each is refused."""
    from fastapi import HTTPException
    from agentic_core.api import change_control as cc
    from agentic_core.economy import governance as g
    defined = {getattr(g, n) for n in dir(g) if n.endswith("HOLD_TITLE_PREFIX")}
    assert defined <= set(g.HOLD_TITLE_PREFIXES), defined - set(g.HOLD_TITLE_PREFIXES)
    assert "[economy] capital fund reversal" in g.reserved_titles()
    for prefix in g.HOLD_TITLE_PREFIXES:
        with pytest.raises(HTTPException) as got:
            asyncio.run(cc.submit_change(cc.SubmitChangeRequest(title=prefix + "spoof", change_type="config_minor",
                                                                description="fu2125", submitted_by="guard")))
        assert got.value.status_code == 422, prefix
        assert "'[economy] capital fund reversal'" in got.value.detail and "'[economy] owner payout'" in \
            got.value.detail


# ── W2811 (V09, P13.6) ─────────────────────────────────────────────────────────────────────────────────────────────
def test_w2811_the_graph_is_generated_check_fails_on_drift_and_on_each_of_the_four_orphan_kinds():
    """P13.6 ACCEPT 1 and 2: the tracked graph and coverage matrix are what the sources give and hold no orphan;
    a hand edit fails --check; each orphan kind, planted, is listed: a done build item naming no guard, a hold with
    no release condition, a census surface in no slice, an erasure-hook store with no retention row; every registered
    instrument's guard exists."""
    from scripts import audit_census_partition as acp
    graph = ag.build(ROOT)
    assert ag.check(ROOT, graph) == []
    assert all(not v for v in graph["orphans"].values()) and graph["problems"] == []
    assert all(not i["guards_missing"] for i in graph["instruments"])
    edited = copy.deepcopy(graph)
    edited["requirements"][0]["guards"].append("test_w0_hand_added_")
    assert any("is not what the sources give" in p for p in ag.check(ROOT, edited))
    #  the four kinds, planted
    names = ag.guard_names(ROOT)
    items = [{"slot": "P99.1", "done": True, "done_by": "W99999", "delivered_by": "build", "phase": "P99"}]
    blocks = {"P99.1": " P99.1 ✅ DONE W99999 PLANTED.\n      ROUNDS: G99; briefs W99999."}
    holds = [{"id": "H99", "opens_to_the_public_when": ""}]
    cen = ag.census(ROOT)
    cen["routes"].append("GET /api/v1/g11/planted")
    cen["route_modules"]["GET /api/v1/g11/planted"] = "agentic_core.api.g11_planted"
    part = acp.partition(cen, _j("docs/AUDIT_SLICES.json"))
    got = ag.orphans(ROOT, items, blocks, names, holds, part, {"stores": []}, ["g11_planted_store.json"])
    assert got["mandatory_clause_without_guard"] == ["P99.1 (done by W99999) names no round or test whose guard exists"]
    assert got["hold_without_release_condition"] == ["H99: no release condition"]
    assert got["census_surface_without_slice"] == [
        "a surface is in no slice: GET /api/v1/g11/planted (agentic_core.api.g11_planted)"]
    assert got["person_keyed_store_without_retention_row"] == [
        "g11_planted_store.json: a store of the erasure hook table with no retention row"]
    planted = copy.deepcopy(graph)
    planted["orphans"] = got
    assert len([p for p in ag.check(ROOT, planted) if p.startswith("orphan (")]) == 4


def test_w2811_each_case_names_a_defeater_and_its_residual_uncertainty_and_no_claim_is_wider_than_release():
    """P13.6 ACCEPT 3 and 4: the cases resolve, each with a defeater and residual uncertainty; a case without them,
    with evidence that does not resolve, with a claim saying certified, or claimed for the public over a hold not
    released and in no current manifest, is refused; a case's strength is the weakest class on its critical path;
    acceptance test 23's listing names each case's held features."""
    doc = _j(ag.CASES)
    names = ag.guard_names(ROOT)
    slots = {it["slot"] for it in ag.plan(ROOT)[0]}
    holds = {h["id"]: h for h in _j("docs/HOLDS_REGISTER.json")["holds"]}
    assert ag.case_problems(doc, ROOT, names, slots, holds, set()) == []
    assert len(doc["cases"]) >= 12

    def one(**over):
        d = copy.deepcopy(doc)
        d["cases"][1].update(over)
        return ag.case_problems(d, ROOT, names, slots, holds, set())
    assert one(defeaters=[]) == ["AC02: names no defeater"]
    assert one(residual_uncertainty=" ") == ["AC02: residual_uncertainty is missing"]
    assert one(claim="Children's tools are certified for the public.") == [
        "AC02: the claim says 'certified', wider than any evidence here can carry"]
    assert one(evidence=[{"kind": "guard", "ref": "test_w0_none_", "class": "E2"}]) == [
        "AC02: its evidence guard test_w0_none_ does not resolve",
        #  CHANGED ON PURPOSE (G120, P18.13 clause 5): a case whose evidence cites no record is refused for that too
        "AC02: cites no record of the evidence index"]
    wide = one(scope={"holds": ["H01"], "audience": "public"})
    assert wide == ["AC02: claimed for the public over holds not released by the Owner and named in a current "
                    "manifest: H01"]
    released = {**holds, "H01": {**holds["H01"], "released_on": "2027-03-01"}}
    d = copy.deepcopy(doc)
    d["cases"][1]["scope"] = {"holds": ["H01"], "audience": "public"}
    assert ag.case_problems(d, ROOT, names, slots, released, set()) != []        # released, but no manifest names it
    assert ag.case_problems(d, ROOT, names, slots, released, {"H01"}) == []
    by = {c["id"]: ag.strength(c) for c in doc["cases"]}
    assert by["AC01"] == "E1" and by["AC02"] == "E2"
    assert "AC02: H01 is named in no current release manifest" in ag.claims_beyond_release(doc, set())
    assert not [x for x in ag.claims_beyond_release(doc, {"H01", "H03", "H17", "H24"}) if x.startswith("AC02")]


# ── W2812 (V09, P13.13) ────────────────────────────────────────────────────────────────────────────────────────────
def test_w2812_every_acceptance_test_is_owned_and_each_guard_exists_or_its_round_is_unlanded_and_named():
    """P13.13 ACCEPT 1 and 2: the twenty-five tests, each owned with its negative; a test with no owner, an owning guard
    that does not exist, a round named unlanded whose brief has landed, a missing test, an after-launch owner with no
    trigger, or an unruled proposal whose row is not owner-gated, is refused."""
    doc = _j(ag.ACCEPTANCE)
    names = ag.guard_names(ROOT)
    register = _j("docs/FOLLOWUPS.json")
    assert ag.acceptance_problems(doc, names, register) == []
    by = {t["n"]: t for t in doc["tests"]}
    #  CHANGED ON PURPOSE (merged round G43, W2814): test 18's round has landed, so it names its guard (test_w2814_)
    assert by[19]["owner"].get("after_launch") and by[18]["owner"]["guards"][0] == "test_w2814_"

    def planted(change):
        d = copy.deepcopy(doc)
        change(d)
        return ag.acceptance_problems(d, names, register)
    assert planted(lambda d: d["tests"][0].update(owner={})) == ["test 1: no owner"]
    assert planted(lambda d: d["tests"][1]["owner"]["guards"].append("test_w0_none_")) == [
        "test 2: its guard test_w0_none_ does not exist"]
    assert planted(lambda d: d["tests"][17]["owner"].update(round="G43", briefs=["W2801"])) == [
        "test 18: W2801 has landed (test_w2801_ exists): name its guard instead"]
    assert planted(lambda d: d["tests"].pop(6)) == ["the census holds each of the twenty-five tests exactly once"]
    assert planted(lambda d: d["tests"][18]["owner"].update(trigger="")) == [
        "test 19: an item moved after launch names its trigger"]
    assert planted(lambda d: d["tests"][3].update(negative="")) == ["test 4: names no negative"]
    reg = copy.deepcopy(register)
    for r in reg["items"]:
        if r["id"] == "FU-2661":
            r["owner_gated"] = False
    assert ag.acceptance_problems(doc, names, reg) == [
        "proposal the status vector (P13.7): an unruled proposal's row is owner-gated"]


# ── W2804 (V10, P13.4; I10) ────────────────────────────────────────────────────────────────────────────────────────
def _index_root(tmp_path):
    root = tmp_path / "idx"
    for rel, text in (("docs/OPS_DRILLS.json", '{"records": [{"drill": "g11", "ran": true}]}'),
                      ("docs/TESTER_PASSES.json", '{"passes": [{"pass": 1}]}'),
                      ("docs/AUDIT_CALIBRATION_RESULTS.json", "[]"), ("docs/audit_kits/support.json", "{}")):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    return root


def test_w2804_the_index_is_append_only_refuses_a_persons_detail_and_takes_e4_and_above_only_from_their_kinds(
        tmp_path, monkeypatch):
    """P13.4 ACCEPT 1-4 and I10: the tracked index is whole; on a made-up tree: (1) a moved digest counts for nothing
    at once and verify appends an invalidation, removing nothing; (2) an e-mail address, a field naming a person, a
    pointer into the data root and an answer key's path are refused; (3) E4 and above only from their record kinds:
    a tester pass at E4, a reproduction not reproduced at E4, a calibration without its holdout at E5, are refused,
    and the real kinds are taken; (4) a changed or removed entry breaks the chain, and a committed entry changed
    fails. The entity and science kinds are read where they live, one entity or owner at a time."""
    real = ei.load()
    assert ei.check(real) == [] and real["entries"] and ei.current(real)
    root = _index_root(tmp_path)
    doc = ei.empty()
    a = ei.add(doc, "ops_drill", "docs/OPS_DRILLS.json", "E3", "g11 drills", "W2804", root=root)
    b = ei.add(doc, "tester_pass_record", "docs/TESTER_PASSES.json", "E3", "g11 passes", "W2804", root=root)
    assert b["prev"] == ei.entry_digest(a) and a["prev"] == ei.GENESIS and ei.check(doc, root, committed=[]) == []
    #  (1)
    (root / "docs/OPS_DRILLS.json").write_text('{"records": [{"drill": "moved", "ran": true}]}', encoding="utf-8")
    assert [e["id"] for e in ei.current(doc, root)] == [b["id"]]
    moved = ei.verify(doc, root=root, write=True)
    assert [m["invalidates"] for m in moved] == [a["id"]] and doc["entries"][0] == a
    assert doc["entries"][-1]["invalidates"] == a["id"] and ei.check(doc, root, committed=[]) == []
    assert ei.verify(doc, root=root) == []
    #  (2)
    for kw, why in ((dict(says="g11 sent to " + "someone" + "@" + "example.org"), "e-mail"),
                    (dict(pointer="data/users.json"), "runtime data"),
                    (dict(pointer="docs/audit_kits/support.json"), "answer key")):
        args = dict(record_kind="assertion", pointer="docs/TESTER_PASSES.json", cls="E0", says="g11", by="W2804")
        args.update(kw)
        with pytest.raises(ei.Refused) as got:
            ei.add(doc, args["record_kind"], args["pointer"], args["cls"], args["says"], args["by"], root=root)
        assert why in str(got.value), (kw, got.value)
    extra = copy.deepcopy(doc)
    extra["entries"][1]["person_name"] = "g11"
    assert any("its fields" in p for p in ei.check(extra, root, committed=[]))
    #  (3)  G11 review 1: E3 only for a record of a run that happened - an empty ledger or a drill catalogue is none
    (root / "docs/EMPTY_PASSES.json").write_text('{"passes": [], "calibrations": [], "live": null}', encoding="utf-8")
    (root / "docs/DRILL_CATALOGUE.json").write_text('{"drills": [{"id": "g11", "runs": true}]}', encoding="utf-8")
    for kind, ptr in (("tester_pass_record", "docs/EMPTY_PASSES.json"), ("ops_drill", "docs/DRILL_CATALOGUE.json")):
        with pytest.raises(ei.Refused) as got:
            ei.add(doc, kind, ptr, "E3", "g11", "W2804", root=root)
        assert "a run that happened" in str(got.value), (kind, got.value)
    assert all(ei.class_problem(e["record_kind"], e["class"], e["pointer"]) is None for e in ei.live(real))
    for kind, cls, ptr in (("tester_pass_record", "E4", "docs/TESTER_PASSES.json"),
                           ("assertion", "E7", "docs/TESTER_PASSES.json")):
        with pytest.raises(ei.Refused):
            ei.add(doc, kind, ptr, cls, "g11", "W2804", root=root)
    run_id = "r" * 32
    #  CHANGED ON PURPOSE (G120, P18.13): a reproduction is E4 only from environment C, and a calibration E5 only with
    #  the Owner's burn mark on its holdout's commitment (made up here)
    import test_g120_audit_evidence as g120
    g120.trust(monkeypatch)                 # CHANGED ON PURPOSE (G120b): signed, and each with its auditors' scan
    rec = {"kind": "reproduction", "measured_commit": g120.COMMIT, "environment": g120.environment("C", "2"),
           "run_ids": [g120.RUN_ID], "run_sandboxes": ["1" * 16], "reproducer": {"slot": ar.REPRODUCER_SLOT, "context": "own"},
           "results": [{"finding": f"{run_id} care#0", "reproduced": False, "class": "E3"},
                       {"finding": f"{run_id} care#1", "reproduced": True, "class": "E4"}]}
    rec["auditors"] = g120.scan_of("reproduction", rec, rec["environment"])
    g120.write(root, "docs/fidelity_runs/r.json", g120.counted_run())        # G120 review 1: of a run that happened
    (root / "docs/assurance/reproductions").mkdir(parents=True)
    (root / "docs/assurance/reproductions/r.json").write_text(json.dumps(rec), encoding="utf-8")
    with pytest.raises(ei.Refused):
        ei.add(doc, "reproduction", f"docs/assurance/reproductions/r.json#{run_id} care#0", "E4", "g11", "W2813",
               root=root)
    ei.add(doc, "reproduction", f"docs/assurance/reproductions/r.json#{run_id} care#1", "E4", "g11", "W2813",
           root=root)
    fp = g120.fingerprint()                 # G120 review 1: its own digest, and dated in the Owner's order
    ptr = "docs/AUDIT_CALIBRATION_RESULTS.json#" + fp["digest"]
    results = [g120.calibrated({"kind": "calibration", "passed": True, "date": "2026-12-26", "fingerprint": fp})]
    (root / "docs/AUDIT_CALIBRATION_RESULTS.json").write_text(json.dumps(results), encoding="utf-8")
    with pytest.raises(ei.Refused):
        ei.add(doc, "calibration_result", ptr, "E5", "g11", "W2804",
               root=root)
    held = g120.commitment(3)
    results.append(g120.calibrated({"kind": "holdout", "passed": True, "date": "2026-12-26", "fingerprint": fp,
                                    "commitment_sha256": g120.am.commitment_digest(held)}, "7"))
    (root / "docs/AUDIT_CALIBRATION_RESULTS.json").write_text(json.dumps(results), encoding="utf-8")
    g120.write(root, "docs/AUDIT_HOLDOUT_COMMITMENTS.json", {"about": "g11", "commitments": [held], "burned": [
        {"seed_sha256": held["seed_sha256"], "burned_on": "2026-12-26"}]})
    ei.add(doc, "calibration_result", ptr, "E5", "g11", "W2804",
           root=root)
    with pytest.raises(ei.Refused):        # an outside document the Owner has not recorded
        ei.add(doc, "external_document", "owner_records:external-document#" + "a" * 64, "E6", "g11", "W2804",
               root=root)
    #  (4)
    assert ei.check(doc, root, committed=[]) == []
    changed = copy.deepcopy(doc)
    changed["entries"][1]["says"] = "g11 rewritten"
    assert any("the chain is broken" in p for p in ei.check(changed, root, committed=[]))
    removed = copy.deepcopy(doc)
    del removed["entries"][0]
    assert any("the chain is broken" in p for p in ei.check(removed, root, committed=[]))
    assert "a committed entry was changed or removed: the index is append-only" in ei.check(
        doc, root, committed=changed["entries"][:2])
    #  I10: the other kinds, read where they live
    from agentic_core.assurance import entity as ent
    #  two ids of this run's own (the fix of PR 479's CI): the entity store is the shared data root's, so fixed ids met
    #  the evidence an earlier run appended and the run read two entries for one
    import uuid
    one, two = "vsb-" + uuid.uuid4().hex[:10], "vsb-" + uuid.uuid4().hex[:10]
    ent.append_evidence(one, {"kind": "own_check", "class": "E2", "what": "g11 one"})
    ent.append_evidence(two, {"kind": "own_check", "class": "E1", "what": "g11 two"})
    got = ei.entries("entity", vsb_id=one)
    assert [(e["kind"], e["class"], e["id"]) for e in got] == [("entity", "E2", f"{one}#0")]
    #  G46 review 2: the sign-in-off owner's science file is read in a data root of this test's own. In the shared
    #  root it held the sources the spine's science tests add with sign-in off, so the test failed after the spine in
    #  one process (an order dependence on the base, 93808d1d); the claim is unchanged: a fresh owner's file reads empty
    import dataclasses
    from agentic_core import config as _config
    own = tmp_path / "own-data-root"
    own.mkdir()
    monkeypatch.setattr(_config, "settings", dataclasses.replace(_config.settings, data_dir=str(own)))
    monkeypatch.setenv("DATA_DIR", str(own))
    assert ei.entries("science", owner_id=None) == [] and set(ei.KINDS) == {"platform", "entity", "science"}
    with pytest.raises(ei.Refused):
        ei.entries("another")


# ── W2813 (V10, P13.9) ─────────────────────────────────────────────────────────────────────────────────────────────
def _run():
    finding = {"section": "g11", "verdict": "PARTIAL", "tier": 2, "vision_claim": "the claim", "observed": "seen",
               "evidence": "agentic_core/x.py:1", "why_this_tier": "why", "severity": "high"}
    agents = [{"role": "assessor", "slot": "assessor-slot-A", "context": "assess:<slice>", "prior_exposure": "none"},
              {"role": "refuter", "slot": "refuter-slot-B", "context": "refute:<slice>", "prior_exposure": "none"}]
    slices = [{"region": "care", "findings": [finding, dict(finding, evidence="agentic_core/y.py:2")],
               "verdicts": [{"index": 0, "refuted": False}]},
              {"region": "support", "findings": [dict(finding, evidence=f"agentic_core/s{i}.py:1") for i in range(4)]}]
    return {"measured_commit": "a" * 40, "agents": agents,
            "configurations": {"floor": {"run_id": "r" * 32, "slices": slices}}}


def test_w2813_roles_keep_their_own_contexts_e4_only_when_reproduced_and_a_p13_file_makes_a_commission_critical():
    """P13.9 ACCEPT 1-3: a run whose assessor and refuter share a context (or name none) is refused; the reproducer is
    given the raw evidence only (every harm-slice finding and a printed, repeatable sample elsewhere); a finding with
    no reproduction is E3, never E4, and a reproduction record makes E4 only what it reproduced, from a reproducer
    whose context is none of the run's; a commission naming a P13 file is CRITICAL. The audit workflow records each
    role's context and prior exposure, and the reproducer workflow refuses a packet carrying a withheld field."""
    from agentic_core.api import change_control as cc
    run = _run()
    assert ar.roles_problems(run) == []
    shared = copy.deepcopy(run)
    shared["agents"][1]["context"] = "assess:<slice>"
    assert ar.roles_problems(shared) == ["floor: the refuter and the assessor share a context (assess:<slice>): refused"]
    none = copy.deepcopy(run)
    del none["agents"][0]["context"]
    assert ar.roles_problems(none) == ["floor: the assessor names no context"]
    p = ar.packet(run, sample=1)
    assert ar.packet_problems(p) == [] and all(set(f) <= {"finding", "configuration", "slice", "harm_slice",
                                                          "vision_claim", "evidence"} for f in p["findings"])
    assert [f["finding"] for f in p["findings"] if f["harm_slice"]] == [f"{'r' * 32} care#0", f"{'r' * 32} care#1"]
    assert len(p["sampled_elsewhere"]) == 1 and ar.packet(run, sample=1)["sampled_elsewhere"] == p["sampled_elsewhere"]
    leaked = copy.deepcopy(p)
    leaked["findings"][0]["observed"] = "seen"
    assert ar.packet_problems(leaked) != []
    assert ar.class_of(None, f"{'r' * 32} care#0") == "E3"
    repro = {"reproducer": {"slot": ar.REPRODUCER_SLOT, "context": "reproduce:<finding>"},
             "results": [{"finding": f"{'r' * 32} care#0", "reproduced": True, "evidence": "x.py:1"},
                         {"finding": f"{'r' * 32} care#1", "reproduced": False, "evidence": ""}]}
    rec = ar.record(run, repro)
    assert [(r["finding"], r["class"]) for r in rec["results"]] == [(f"{'r' * 32} care#0", "E4"),
                                                                     (f"{'r' * 32} care#1", "E3")]
    assert ar.class_of(rec, f"{'r' * 32} care#0") == "E4" and ar.class_of(rec, f"{'r' * 32} care#1") == "E3"
    assert rec["correlation"] == ar.SAME_MODEL
    for bad in ({**repro, "reproducer": {"slot": ar.REPRODUCER_SLOT, "context": "refute:<slice>"}},
                {**repro, "reproducer": {"slot": "assessor-slot-A", "context": "own"}},
                {**repro, "results": [{"finding": "another run care#9", "reproduced": True}]}):
        with pytest.raises(ValueError):
            ar.record(run, bad)
    with pytest.raises(ValueError):
        ar.record(shared, repro)
    #  G11 review 1: the tracked record holds no model id, e-mail address or credential an agent wrote into it
    assert "model" not in json.dumps(rec["reproducer"]) and "claude-" not in json.dumps(rec)
    for ev in ("answered by " + "claude" + "-opus-9 in the sandbox", "persona " + "ana" + "@" + "example.org"):
        bad = copy.deepcopy(repro)
        bad["results"][0]["evidence"] = ev
        with pytest.raises(ValueError):
            ar.record(run, bad)
    with pytest.raises(ValueError):
        ar.record(run, {**repro, "reproducer": {"slot": ar.REPRODUCER_SLOT, "context": "gpt" + "-5 session"}})
    #  ACCEPT 3: a P13 file in a commission makes it CRITICAL
    for f in ("scripts/evidence_index.py", "docs/assurance/EVIDENCE_INDEX.json", "scripts/audit_reproduce.py",
              "scripts/assurance_graph.py", "docs/IVVA_ACCEPTANCE.json", "docs/ASSURANCE_CASES.json",
              "scripts/workflows/audit_reproduce.js", "docs/instruments/CUS.json"):
        c = {"title": "g11", "change_type": "code_change", "description": "g11", "affected_systems": [f],
             "impact_tier": "HIGH"}
        assert cc.protected_named(c) and cc.effective_tier(c) == "CRITICAL", f
    #  the workflows: each role's context and prior exposure recorded; the reproducer refuses a withheld field
    wf = (ROOT / "scripts/workflows/fidelity_audit_final.js").read_text(encoding="utf-8")
    agents_block = wf[wf.index("const AGENTS = ["):wf.index("const results = await pipeline")]
    assert agents_block.count("context:") == 3 and agents_block.count("prior_exposure:") == 3
    rj = (ROOT / "scripts/workflows/audit_reproduce.js").read_text(encoding="utf-8")
    listed = re.search(r"const WITHHELD = \[([^\]]*)\]", rj, re.S).group(1)
    assert set(re.findall(r"'([a-z_]+)'", listed)) == set(ar.WITHHELD) and "reproducer-slot-D" in rj
