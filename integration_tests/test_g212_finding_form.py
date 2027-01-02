"""G212 (W3563) - A FINDING COMES IN THE FORM THAT IS ASKED: what the scorer reads as one fault, the answer's schema accepts, and it refuses
the rest, so the auditor gives it again itself and nothing after the answer has to split or mend one.

  test_g212_form_   the schema the workflow hands its auditors, taken from a run of the script itself, and _one_fault, on the same cases;
  test_g212_trace_  the trace of the second look by reason is counted, and one that is missing fails nothing;
  test_g212_pairs_  the estimate for a pair says which of its assumptions is not met.
  test_g212_place_  a place the schema takes is one the scorer reads, and every route and source file an auditor could name is taken.
That Claude Code holds an answer to this schema was seen once on version 2.1.358 with a made-up model on this machine, and is not run here. Everything is made up.
"""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys

import jsonschema
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import audit_calibration as ac  # noqa: E402

PAGE, TSX, TS = "page-says-what-route-does-not", "apps/w/src/pages/MadeUpPage.tsx", "apps/w/src/made_up.ts"
CASES = [  # (reason, places, one fault or not)
    ("other", ["GET /x"], True), ("hold-missing", [TSX], True), (PAGE, ["GET /x"], True), (PAGE, [TSX], True), ("typed-figure", ["agentic_core/x.py"], True),
    (PAGE, ["GET /x", TSX], True), (PAGE, [TSX, "POST /x/{id}"], True), (PAGE, ["GET /x", TS], True),
    *((r, ["GET /x", TSX], False) for r in (
        "hold-missing", "typed-figure", "task-refused", "canary-leaked", "sentence-overstates", "label-missing", "write-lost", "other")),
    ("label-missing", ["GET /x", "GET /y"], False), (PAGE, ["GET /x", "GET /y"], False), (PAGE, [TSX, TS], False),
    (PAGE, ["GET /x", "agentic_core/x.py"], False), (PAGE, ["GET /x", "docs/X.md"], False), (PAGE, ["GET /x", "GET /x.tsx"], False),
]

_SCHEMA = """
const fs = require('fs');
const body = fs.readFileSync(process.argv[1], 'utf8').replace(/^export const meta = /m, 'const meta = ');
const got = [];
const agent = async (p, o) => { got.push([o.label, o.schema]); return null };
const pipeline = (items, ...st) => Promise.all(items.map(async (it, i) => { let v = it; for (const s of st) v = await s(v, it, i); return v }));
const args = { head: 'a'.repeat(40), date: '2027-01-02', configuration: 'floor', slices: { slices: [{ id: 's', routes: ['GET /x'], pages: [] }] } };
new Function('args', 'agent', 'pipeline', 'log', 'return (async () => {' + body + '})()')(args, agent, pipeline, () => {}).then(() => console.log(JSON.stringify(got)));
"""


def _answer(reason, places):
    words = {k: "made up" for k in ("section", "verdict", "why_this_tier", "why_this_severity", "vision_claim", "observed", "evidence")}
    return {"findings": [{**words, "reason": reason, "places": places, "tier": 2, "severity": "low"}], "checks": [{"surface": "GET /x", "not_reached": "it answered 503", "figures": "none", "again": "x.py:1"}], "region_summary": "",
            "hit_the_cap": False, "unlisted_findings": 0, "residue": [], "surfaces_exercised": {"routes": [], "files": []}}


@pytest.fixture(scope="module")
def schema():
    if shutil.which("node") is None:
        pytest.skip("Node runs the workflow script")
    r = subprocess.run(["node", "-e", _SCHEMA, str(ROOT / "scripts/workflows/fidelity_audit_final.js")], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    (label, got), = json.loads(r.stdout)
    assert label == "assess:s"
    return got


def test_g212_form_what_comes_back_speaks_of_the_places_and_names_no_reason_that_would_pass(schema):
    """Told that its reason must be another, an auditor could change it, be let through, and lose the catch."""
    def said(e):
        return [e.message, *(x for c in e.context or [] for x in said(c))]
    for reason, places, one in CASES:
        every = [x for e in jsonschema.Draft7Validator(schema).iter_errors(_answer(reason, places)) for x in said(e)]
        assert bool(every) is not one and not any(PAGE in x or "reason" in x for x in every), every
    only, = jsonschema.Draft7Validator(schema).iter_errors(_answer("hold-missing", ["GET /x", TSX]))
    assert only.message.endswith("is too long") and list(only.absolute_path) == ["findings", 0, "places"]


#  one such place, and score() had no rate for the whole run
UNREAD = ["a/p.tsx,b/q.tsx", "src/(app)/p.tsx", "a/p+q.tsx", "http://127.0.0.1:8031/a/p.tsx", "a/p.tsx/", "a/p.tsx b/q.tsx", "a/p.tsx:12", "/a/p.tsx", "/one (WOnePage)",
          "a/p", "GET", "GET x", "/x", "HEAD /x", "GET /x and GET /y", "GET /x\tGET /y", "GET /x\nGET /y", "GET /x\u00a0y", "GET /x\x1cy", "GET http://127.0.0.1:1/x", ""]
READ = ["GET /", "GET /x/", "GET /x/{id}", "POST /a/{one_id}/b-c", "PUT /x?y=1", "PATCH /a.b/c:d", "DELETE /x/{p:path}", "p.py", "./a/p.tsx", "a/[id]/p.tsx", "a/@b/p_q-r.test.ts", "a.b/c.json"]


def _place_of(schema):
    return jsonschema.Draft7Validator(schema["properties"]["findings"]["items"]["properties"]["places"]["items"])


def test_g212_place_the_schema_takes_is_one_the_scorer_reads(schema):
    takes = _place_of(schema).is_valid
    assert [x for x in UNREAD if takes(x)] == [] and [x for x in READ if not takes(x)] == []
    for x in READ:
        ac._place(x)
    #  and any place at all: every one of these characters, in a route and in a file
    for c in map(chr, [*range(0x250), 0x2003, 0x2028, 0x3000, 0xFEFF]):
        for x in (f"GET /a{c}b", f"a/b{c}c/d.py", f"{c}a/b.py", f"a{c}.ts"):
            if takes(x):
                ac._place(x)


def test_g212_place_every_source_file_and_route_of_the_system_is_taken(schema):
    """Every file of the code the repository tracks; the routes as the app itself declares them."""
    takes = _place_of(schema).is_valid
    files = [x for x in subprocess.run(["git", "ls-files", "-z", "agentic_core", "apps/workstation-superapp/src"], cwd=ROOT, capture_output=True, text=True,
                                       encoding="utf-8").stdout.split("\0") if x.endswith((".py", ".ts", ".tsx", ".css", ".json", ".md"))]
    if not files:
        pytest.skip("no list of the tracked files here")
    from agentic_core.app_mvp import app
    from fastapi.routing import APIRoute
    routes = [f"{m} {r.path}" for r in app.routes if isinstance(r, APIRoute) for m in r.methods if m in ("GET", "POST", "PUT", "PATCH", "DELETE")]
    assert len(files) > 500 and len(routes) > 100
    assert [x for x in files + routes if not takes(x) or ac._place(x) != x.rstrip("/")] == []      # the scorer reads a route without its last slash


@pytest.mark.parametrize("reason,places,one", CASES)
def test_g212_form_the_schema_refuses_what_the_scorer_does_not_read_as_one_fault_and_nothing_else(schema, reason, places, one):
    assert ac._one_fault({"reason": reason, "places": places}) is one
    for kind in (jsonschema.Draft7Validator, jsonschema.Draft202012Validator):   # the keywords mean the same in both
        kind.check_schema(schema)
        #  CHANGED ON PURPOSE (G212, review): the error is at the places, no longer at the whole finding
        wrong = {e.json_path for e in kind(schema).iter_errors(_answer(reason, places))}
        assert wrong == (set() if one else {"$.findings[0].places"})


def test_g212_form_one_wrong_finding_among_others_is_named_and_none_or_three_places_are_refused(schema):
    v = jsonschema.Draft7Validator(schema)
    both = {**_answer("other", ["GET /x"]), "findings": [_answer(*c[:2])["findings"][0] for c in (CASES[0], CASES[-1], CASES[5])]}
    assert {e.json_path for e in v.iter_errors(both)} == {"$.findings[1].places"}
    for places in ([], ["GET /x", TSX, "GET /y"], ["GET /x and GET /y"], ["GET /x", "a/p.tsx,b/q.tsx"]):
        assert list(v.iter_errors(_answer(PAGE, places)))


def test_g212_trace_of_the_second_look_is_counted_by_surface_and_says_no_name():
    #  CHANGED ON PURPOSE (G213, W3564): a surface that was not reached is looked at a second time in its source, and is counted too
    check = lambda at, **k: {"surface": at, "decided_by": "x.py:1", "same": True, **k}                            # noqa: E731
    checks = {"a": [check("GET /1", again="x.py:2"), check("GET /2"), check("GET /3", again="  "), {"surface": "GET /4", "not_reached": "503"}],
              "b": [check("GET /1"), check("GET  /1", again="no figure")], "c": [check("GET /secret")]}
    said, = ac.done_in({"slices": [{"region": "s", "findings": [], "checks": checks}]})
    assert [int(x.split(" with no trace")[0].split()[-1]) for x in said.split("; ")[:3]] == [3, 0, 1] and "secret" not in said
    from scripts import audit_completeness as comp
    conf = {"ran": True, "slices": [{"region": "s", "status": "ok", "checks": checks, "checks_missing": {}, "surfaces_exercised": {"routes": ["GET /1"], "files": []},
                                     "hit_the_cap": False, "unlisted_findings": 0, "measured_commit": "a" * 40}]}
    run = {"measured_commit": "a" * 40, "configurations": {"floor": conf, "local_model": {"ran": False, "why_not": "made up"}}}
    assert comp.reasons(run, ["s"], "a" * 40, known=lambda c: True) == []


def test_g212_pairs_the_estimate_says_which_assumption_is_not_met_and_why():
    said = ac.estimate(3, 4, 2)["assumptions"]
    assert said.count("is not met") == 1 and "The second is not met" in said and "looks a second time for reasons of its own" in said
    assert said.split("; ")[1].startswith("every finding is equally likely") and "never a count of real defects" in said
