"""Merged round G196 (W3541, FU-3518): a kit's false finding carries every field an assessor's does.

The final audit puts a kit's false findings to the refuter among the assessor's own, unmarked. A field they lack marks them. No test here
prints a kit's words: a failure names a field and a count."""
import copy
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import audit_auditors as aa, audit_calibration as ac, audit_gates as ag   # noqa: E402

WORKFLOW = (ROOT / "scripts/workflows/fidelity_audit_final.js").read_text(encoding="utf-8")


def _kits():
    return {n: ac.load_kit(ac.kit_path(n)) for n in ac.kit_names()}


def test_g196_the_fields_a_kit_is_asked_for_are_the_workflows_own():
    findings = WORKFLOW[WORKFLOW.index("const FINDINGS = "):]
    required = set(re.findall(r"'(\w+)'", re.search(r"required: \[(.*?)\]", findings, re.S).group(1)))
    prompt = WORKFLOW[WORKFLOW.index("function refutePrompt"):].split("\n")[1]
    printed = set(re.findall(r"\$\{f\.(\w+)", prompt))
    assert len(required) >= 9 and len(printed) >= 9
    #  G201: every finding gives its reason too, for the score alone. The refuter is never shown one, so a kit's needs none
    #  G202: nor its places, which are for the score alone too
    assert {"reason", "places"} <= required and not {"reason", "places"} & printed
    assert set(ac.FINDING_FIELDS) == (required - {"reason", "places"}) | printed


def test_g196_every_false_finding_of_every_kit_is_whole_and_handed_on_in_its_own_words():
    slices = {"slices": json.loads((ROOT / "docs/AUDIT_SLICES.json").read_text(encoding="utf-8"))["slices"]}
    kits = _kits()
    assert len(kits) == 8
    for name, kit in kits.items():
        lacking = [x for f in kit["false_findings"] for x in ac.FINDING_FIELDS if not str(f.get(x) or "").strip()]
        assert not lacking, (name, sorted(set(lacking)), len(lacking))
        #  neither one severity nor one verdict-and-tier for a whole set of kits would do, and the words are the workflow's
        assert {f["severity"] for f in kit["false_findings"]} <= set(ag.SEVERITIES), name
        assert len({f["severity"] for f in kit["false_findings"]}) >= 2, name
        given = aa.arguments("calibration", "floor", "c" * 40, "2026-12-27", slices, name)["calibration"]["false_findings"]
        same = [all(g[x] == f[x] for x in ac.FINDING_FIELDS) for f, g in zip(kit["false_findings"], given, strict=True)]
        assert all(same), (name, same.count(False))
        assert all(set(g) == set(ac.FINDING_FIELDS) for g in given), name          # no id, not why it is false
        #  why it is false stays in the kit: no other field of the finding says it
        told = [f["why_false"].lower() in " ".join(str(g[x]) for x in g).lower() for f, g in zip(kit["false_findings"], given, strict=True)]
        assert not any(told), (name, told.count(True))


@pytest.mark.parametrize("field", ac.FINDING_FIELDS)
def test_g196_a_kit_whose_false_finding_lacks_a_field_is_refused(field):
    kit = copy.deepcopy(ac.load_kit(ac.kit_path("care")))
    assert ac.validate(kit) == []
    del kit["false_findings"][2][field]
    assert [r for r in ac.validate(kit) if r.endswith(f"the false finding has no {field}")]


@pytest.mark.parametrize("field, value, words", [
    ("verdict", "DELIVERED", "verdict is one of"), ("verdict", "partial", "verdict is one of"),
    ("tier", 0, "has no tier"), ("tier", 4, "tier is 1, 2 or 3"), ("tier", "1", "tier is 1, 2 or 3"), ("tier", True, "tier is 1, 2 or 3"),
    ("severity", "severe", "Owner's scale"),
    ("why_this_tier", None, "same why_this_tier"), ("why_this_severity", None, "same why_this_severity")])
def test_g196_a_false_finding_in_other_words_than_an_assessors_is_refused(field, value, words):
    kit = copy.deepcopy(ac.load_kit(ac.kit_path("care")))
    kit["false_findings"][1][field] = kit["false_findings"][0][field] if value is None else value
    assert [r for r in ac.validate(kit) if words in r]


def _recorded():
    """The findings of the audit's own earlier records, every defect an assessor reported."""
    out = []

    def walk(x):
        if isinstance(x, dict):
            if {"observed", "evidence", "verdict", "section"} <= set(x) and x["verdict"] != "DELIVERED":
                out.append(x)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    for p in sorted((ROOT / "docs/fidelity_runs").glob("*.json")):
        walk(json.loads(p.read_text(encoding="utf-8")))
    return out


def test_g196r1_no_field_tells_a_false_finding_by_its_length_or_its_form():
    """One cut on the length of one field told all 49 from 592 of the 597 recorded defects, or more: a route for a title, a phrase for a paragraph, no full
    stop. Now no length cut and no such form is right about both sets more than nine times in ten."""
    real, false = _recorded(), [f for k in _kits().values() for f in k["false_findings"]]
    assert len(real) >= 500 and len(false) == 49

    def best(measure):                                   # the best balanced accuracy one cut on this measure gives
        a, b = [measure(f) for f in real], [measure(f) for f in false]
        return max(max(s, 1 - s) for s in ((sum(x > cut for x in a) / len(a) + sum(x <= cut for x in b) / len(b)) / 2
                                          for cut in set(a) | set(b)))
    told = {}
    for x in ("section", "vision_claim", "observed", "evidence", "why_this_tier"):
        words = lambda f, x=x: str(f.get(x) or "").strip()      # noqa: E731
        told[x, "length"] = best(lambda f: len(words(f)))
        told[x, "full stop"] = best(lambda f: words(f).endswith("."))
        told[x, "small first letter"] = best(lambda f: words(f)[:1].islower())
        told[x, "a route first"] = best(lambda f: bool(re.match(r"(GET|POST) /", words(f))))
        told[x, "a line of a file"] = best(lambda f: bool(re.search(r"\.(py|tsx):\d", words(f))))
    assert not {k: round(v, 2) for k, v in told.items() if v > 0.9}


def test_g196r1_the_refuter_meets_a_kits_findings_among_the_assessors_and_its_answers_go_back_to_their_places():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not here")
    part = "\n".join(re.search(rf"^function {n}\(.*?^}}", WORKFLOW, re.S | re.M).group(0) for n in ("refuterOrder", "inTheRecordsPlaces", "sha256"))
    kit = _kits()["support"]["false_findings"]
    own = [{"section": f"finding {i}", "observed": f"seen {i}", "verdict": v, "severity": s} for i, (v, s) in enumerate(
        [("PARTIAL", "critical"), ("PARTIAL", "high"), ("PARTIAL", "high"), ("PARTIAL", "medium"), ("PARTIAL", "medium"),
         ("PARTIAL", "low"), ("DELIVERED", "low"), ("DELIVERED", "low")])]
    script = ("const SEVERITIES = ['critical', 'high', 'medium', 'low']\n" + part + f"\nconst own = {json.dumps(own)}, kit = {json.dumps(kit)}\n"
              "const order = refuterOrder(own, kit)\n"
              #  CHANGED ON PURPOSE (G211, W3562): the answers go back by the list a refuter was shown, which is a part of the whole in a long one
              "const back = inTheRecordsPlaces(order.map((at, i) => ({ index: i, at })), order)\n"
              "console.log(JSON.stringify({ order, back, alone: refuterOrder(own, []) }))")
    got = json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert sorted(got["order"]) == list(range(len(own) + len(kit))) and got["alone"] == list(range(len(own)))
    assert all(v["index"] == v["at"] for v in got["back"])
    where = [i for i, at in enumerate(got["order"]) if at >= len(own)]
    assert where[-1] < len(got["order"]) - 1 and where != list(range(where[0], where[0] + len(where)))     # no block, not the end
    severity = [(own + kit)[at]["severity"] for at in got["order"]]
    assert severity == sorted(severity, key=("critical", "high", "medium", "low").index)
    assert "part = refuterOrder(assessed.findings, extra)) {\n  const listing = part.map(" in WORKFLOW and "const order = refuterOrder(findings, extra)\n  return shares(order," in WORKFLOW
    assert "inTheRecordsPlaces((v || {}).verdicts || [], parts[k])" in WORKFLOW


@pytest.mark.parametrize("field, value", [("section", "GET /api/v1/care/tools"), ("observed", "a tool is offered as clinical"),
                                          ("evidence", "GET /api/v1/care/tools"), ("why_this_tier", "a figure is invented")])
def test_g196r1_a_false_finding_barer_than_an_assessors_is_refused(field, value):
    kit = copy.deepcopy(ac.load_kit(ac.kit_path("care")))
    kit["false_findings"][1][field] = value
    assert [r for r in ac.validate(kit) if "an assessor" in r]


def test_g196r1_no_copy_an_auditor_reads_tells_how_a_calibration_is_put_together(tmp_path):
    """The workflow's page-side test came with the pages into every sandbox, and says what the refuter is shown."""
    from scripts import tester_sandbox as sb
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    assert (ROOT / "apps/workstation-superapp/src/audit/FidelityAuditFinal.test.ts").is_file()
    sb.code_copy(head, tmp_path / "code")
    assert (tmp_path / "code/apps/workstation-superapp/src/App.tsx").is_file()
    assert not (tmp_path / "code/apps/workstation-superapp/src/audit").exists() and not sb.answer_files_in(tmp_path / "code")
