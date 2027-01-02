"""G211 (W3562) - A BIG SLICE IS EXAMINED IN PARTS: what is counted of it, and that its assessors stay three to every reader.

How a slice is cut and its parts joined is driven in FidelityAuditFinal.test.ts, and a launch from end to end, one slice of it in parts, in
test_g207_audit_parts.py. Here: what `seal` says in numbers, and what the edition says of the calls. Everything is made up.
"""
from __future__ import annotations

import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import audit_calibration as ac  # noqa: E402
from scripts import render_fidelity_ledger as ledger  # noqa: E402


def _at(place, verdict="PARTIAL"):
    return {"section": "made up", "verdict": verdict, "reason": "other", "places": [place]}


def _check(surface, **k):
    return {"surface": surface, **(k or {"decided_by": "x.py:1", "same": True})}


NOT_SAME = {"decided_by": "x.py:1", "same": False}


def _record():
    a = [_at("GET /api/v1/x/{one}"), _at("apps/workstation-superapp/src/pages/WOnePage.tsx"), _at("GET /api/v1/x/sound", "DELIVERED")]
    return {"slices": [{
        "region": "s", "assessors": 3, "findings": [*a, _at("GET /api/v1/x/b")], "findings_a": a, "findings_b": [_at("GET /api/v1/x/b")], "findings_c": [],
        "checks": {"a": [_check("GET /api/v1/x/{id}", **NOT_SAME), _check("/one (WOnePage)", **NOT_SAME), _check("GET /api/v1/x/sound", **NOT_SAME),
                         _check("GET /api/v1/x/b", **NOT_SAME), _check("GET  /api/v1/x/b", **NOT_SAME), _check("GET /api/v1/x/gone", not_reached="503")],
                   "b": [_check("GET /api/v1/x/b", **NOT_SAME)], "c": [_check("/two (WTwoPage)", **NOT_SAME), _check("GET /api/v1/x/b")]},
        "false_findings_at": [4, 5], "verdicts": [{"index": 0}, {"index": 2}, {"index": 5}],
        "checks_missing": {"a": [], "b": ["GET /api/v1/x/secret-name", "GET /api/v1/x/2"], "c": []}}],
        "auditors": {"launch_id": "3" * 32, "calls": [{"call": str(i), "label": x} for i, x in enumerate(
            [f"assess:s:{who}:{k}" for who in "abc" for k in (1, 2)] + ["refute:s:1", "refute:s:2"])]}}


def test_g211_counts_of_what_the_auditors_did_are_numbers_and_name_nothing():
    """A check that says `not the same` is held to its own assessor's findings that are faults: another's, or one that says DELIVERED, is
    none; a route's parameter goes by any name, a page by its component's file, and a surface checked twice is one."""
    assert ac.done_in(_record()) == [
        "8 auditor call(s): 6 of assessors, 2 of refuters",
        #  CHANGED ON PURPOSE (G212, W3563): and the surfaces checked with no trace of the second look by reason
        #  CHANGED ON PURPOSE (G213, W3564): and those with no word on their figures; both count one that was not reached
        "s: assessor a: 0 with no check, 1 not reached, 2 said not the same with no finding there, 5 with no trace of a second look, 5 with no word on their figures; "
        "assessor b: 2 with no check, 0 not reached, 0 said not the same with no finding there, 1 with no trace of a second look, 1 with no word on their figures; "
        "assessor c: 0 with no check, 0 not reached, 1 said not the same with no finding there, 2 with no trace of a second look, 2 with no word on their figures; refuter: 3 of 6 with no verdict"]
    #  a record of one assessor, and one made before checks were written, are read too
    one = {"slices": [{"region": "s", "findings": [_at("GET /x")], "checks": {"a": [_check("GET /x", **NOT_SAME)]}}, {"region": "old", "findings": []}]}
    assert ac.done_in(one) == ["s: assessor a: 0 with no check, 0 not reached, 0 said not the same with no finding there, 1 with no trace of a second look, 1 with no word on their figures; "
                                "refuter: 1 of 1 with no verdict"]


def test_g211_counts_are_said_beside_the_sealed_record_and_are_no_part_of_it(tmp_path, monkeypatch, capsys):
    raw = _record()
    f = tmp_path / "REC.json"
    f.write_text(json.dumps(raw), encoding="utf-8")
    monkeypatch.setattr(ac, "load_kit", lambda *a: {})
    monkeypatch.setattr(ac, "seal", lambda r, *a: {**r, "run_id": "f" * 32})
    assert ac.main(["seal", str(f)]) == 0
    out = capsys.readouterr()
    assert json.loads(out.out) == {**raw, "run_id": "f" * 32}
    assert out.err.splitlines() == ac.done_in(raw) and "secret" not in out.err


@pytest.mark.parametrize("c,said", [({"auditors": {"auditors": 170}}, "170"), ({"parts": [{"auditors": {"auditors": 8}}, {"auditors": {"auditors": 10}}]}, "18")])
def test_g211_counts_of_calls_stand_beside_the_agents_in_the_edition(c, said):
    assert ledger.calls_of(c) == f", in {said} call(s), a big slice being examined in parts"
    assert ledger.calls_of({}) == "" and ledger.calls_of({"auditors": None}) == ""
