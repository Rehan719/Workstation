"""Merged round G196 (W3541, FU-3518): a kit's false finding carries every field an assessor's does.

The final audit puts a kit's false findings to the refuter among the assessor's own, unmarked. A field they lack marks them. No test here
prints a kit's words: a failure names a field and a count."""
import copy
import json
import re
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
    assert set(ac.FINDING_FIELDS) == required | printed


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
