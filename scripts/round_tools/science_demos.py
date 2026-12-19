"""W2329 (SC16, P10.25 clause 3; merged round G40) - THE SCIENCE DEMONSTRATIONS A-F AND H-I, DRIVEN ON FIXTURES.

    python scripts/round_tools/science_demos.py write     (re)records integration_tests/fixtures/science_demos.json
    python scripts/round_tools/science_demos.py check     exit 1 when a fresh drive differs from the kept record

Each demonstration is a recorded run through the product's own modules (never a page, never the network), in a data
root of its own made for the drive and removed after it, with made-up records only (the stand-in provider below
answers from this file's made-up table; the identity lookup is a stand-in; nothing leaves the machine). G is not
driven: it is the Science instrument's, after the Owner's Gate-4 clearance only.
  A  an enquiry on mitochondria and ageing (standard mode: two providers, levels A, B and G, abstracts read);
  B  a narrative review on molecular diagnostics: a protocol frozen by its digest when the run starts;
  C  a review of the tensor-network literature: a literature review (a review run), not a computation (no run kept);
  D  a dossier drawn from A's enquiry: eight parts, its cutoff, the sentences it holds;
  E  a living update: B's review searched again with its frozen protocol, an update proposal, the run unchanged;
  F  a deterministic calculation: the optimisation pack's named case by its incumbent, rerun and compared identical;
  H  the governance refusals: a QPU run, an engine not installed, Genesis given a run, the "95% match" row, an
     invented reference read by the QMS, a hazardous word;
  I  a generated entity's use: an entity's own computation in its scope, and Genesis reading the founder's records in
     another scope (the one answer an unknown id has).
The person is the one person with sign-in off (a made-up local account; no account of anyone is made). The hazard
screen reads the suite's TEST-ONLY placeholder pattern file (integration_tests/fixtures/hazard_screen_test_patterns.json:
inert tokens, no real pattern), as the suite does, because the product's screen fails closed until a qualified reviewer
configures it; the record says so. What is kept is each demonstration's stable outcome (states, counts, words), never
an id or a time, so a fresh drive compares equal."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import pathlib
import shutil
import sys
import tempfile
import types
from typing import Any, Dict

ROOT = pathlib.Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "integration_tests" / "fixtures" / "science_demos.json"
PATTERNS = ROOT / "integration_tests" / "fixtures" / "hazard_screen_test_patterns.json"
DEMOS = ("A", "B", "C", "D", "E", "F", "H", "I")
SAID = ("recorded drives of the Science demonstrations A-F and H-I (P10.25 clause 3) on made-up records, in a data "
        "root of their own, with the suite's test-only hazard pattern file; G is the instrument's, after the Owner's "
        "Gate-4 clearance only, and is not driven")
BY = "madeupprov"


def _rec(doi: str, title: str, year: str, abstract: str = None, status: Dict[str, Any] = None) -> Dict[str, Any]:
    src = {"ids": {"doi": doi}, "provider": BY, "title": {"value": title, "said_by": BY},
           "venue": {"value": "A Made-Up Venue", "said_by": BY},
           "dates": {"published_print": {"value": year, "said_by": BY}}, "rights": {"said_by": BY},
           "status": status or {"state": "none_known", "said_by": BY, "checked_at": "2026-12-10"}}
    return {"source": src, "abstract": ({"value": abstract, "said_by": BY} if abstract else None)}


TABLE = {
    "mitochondria": [
        _rec("10.5555/madeup.demo.a1", "Made-up study: mitochondrial turnover in ageing tissue", "2021-03-01",
             "A made-up abstract about mitochondrial turnover."),
        _rec("10.5555/madeup.demo.a2", "Made-up review: mitochondria and ageing", "2022-06-01"),
        _rec("10.5555/madeup.demo.a3", "Made-up withdrawn paper on mitochondria", "2019-01-01",
             status={"state": "retracted", "said_by": BY, "checked_at": "2026-12-10", "notice_id": "madeup-notice"})],
    "molecular": [_rec("10.5555/madeup.demo.b1", "Made-up evaluation of a molecular diagnostic", "2023-02-01")],
    "tensor": [_rec("10.5555/madeup.demo.c1", "Made-up survey of tensor-network methods", "2020-05-01"),
               _rec("10.5555/madeup.demo.c2", "Made-up note on tensor-network contraction", "2021-09-01")],
}
LATER = {"molecular": [_rec("10.5555/madeup.demo.b2", "Made-up later study of a molecular diagnostic", "2024-04-01")]}


def _adapter(table: Dict[str, Any], name: str = "madeup"):
    def search(plan, *, user=None, principal=None, priority="interactive"):
        q = str(plan.get("query") or "").lower()
        recs = [r for k, rs in table.items() if k in q for r in rs]
        return {"state": "searched", "said": f"searched (made-up stand-in); {len(recs)} found",
                "records": copy.deepcopy(recs), "total_offered": len(recs)}
    return types.SimpleNamespace(search=search, name=name)


def _lookup(ref):
    """A stand-in identity lookup: a DOI of the made-up table resolves to its record; nothing else does."""
    recs = [r for rs in list(TABLE.values()) + list(LATER.values()) for r in rs
            if r["source"]["ids"]["doi"] == ref.get("doi")]
    return {"state": "searched", "said": "searched (made-up stand-in)", "records": recs}


def _protocol(question: str, terms, providers=("madeup",)) -> Dict[str, Any]:
    return {"question": question, "frame": "PCC",
            "frame_fields": {"population": "made-up studies", "concept": question, "context": "made up"},
            "criteria": {"include": ["made-up studies"], "exclude": ["made-up opinion pieces"]},
            "providers": list(providers), "methodology": "narrative", "terms": list(terms),
            "extraction_template": [{"name": "finding", "type": "text"}], "reason_codes": ["wrong_topic"]}


def _pending_copy(src: pathlib.Path, dest: pathlib.Path) -> None:
    """A copy of a tracked worker lock with its status pending: every header kept, its pins written as pending."""
    from agentic_core.lab import ext_runner
    head = ext_runner.read_lock(src)
    text = src.read_text(encoding="utf-8")
    if head["status"] == "pinned":
        keep = [ln for ln in text.splitlines() if ln.startswith("#") and not ln.startswith("# status:")]
        keep.insert(2, "# status: pending")
        keep += ["# why: a pending copy of the tracked lock, made by this demonstration"] + \
            [f"# pending: {r.split('==', 1)[0]}" for r in head["requirements"]]
        text = "\n".join(keep) + "\n"
    dest.write_text(text, encoding="utf-8", newline="\n")


def drive() -> Dict[str, Any]:
    """Every demonstration, in this process's data root (the caller made it). Answers {demo: outcome}."""
    from agentic_core.api import vsb as vsb_api
    from agentic_core.science import (dossier, engines, enquiry, evidence, genesis_reads, hazard, instruments,
                                      qms_checks, review, runs)
    out: Dict[str, Any] = {}
    me = review.person(None)

    # A - an enquiry on mitochondria and ageing
    a = enquiry.run(None, None, "What do made-up studies say about mitochondria and ageing?", "standard",
                    terms=["mitochondria ageing"], adapters={"madeup": _adapter(TABLE), "madeup2": _adapter({})},
                    lookup=_lookup)
    levels = sorted({x["said"] for v in a["answer"]["verified"] for x in v["levels"]})
    out["A"] = {"state": a["state"], "mode": a["mode"], "verified": len(a["answer"]["verified"]),
                "stages": [s["stage"] for s in a["stages"]], "synthesis": a["answer"]["synthesis"]["state"],
                "levels_said": [w for w in levels if w.startswith(("identity", "retracted", "no retraction"))]}

    # B - a narrative review on molecular diagnostics, its protocol frozen
    b = review.create(None, None, _protocol("molecular diagnostics in made-up clinics", ["molecular diagnostic"]),
                      me, "B: molecular diagnostics")
    review.start(None, b["id"], me)
    got_b = review.run_search(None, None, b["id"], me, adapters={"madeup": _adapter(TABLE)})
    vb = review._latest(review._find(evidence.read(None), b["id"], None, owner_only=True))
    out["B"] = {"methodology": vb["protocol"]["methodology"], "frozen": bool(vb["protocol_digest"]),
                "records": len(vb["records"]), "label": "narrative review", "manifest": bool(got_b.get("manifest_said"))}

    # C - a review of the tensor-network literature: a literature review, not a computation
    runs_before = len(evidence.read(None).get("runs") or {})
    c = review.create(None, None, _protocol("the tensor-network literature", ["tensor network"]), me,
                      "C: tensor-network literature")
    review.start(None, c["id"], me)
    review.run_search(None, None, c["id"], me, adapters={"madeup": _adapter(TABLE)})
    vc = review._latest(review._find(evidence.read(None), c["id"], None, owner_only=True))
    out["C"] = {"is": "a literature review (a review run), not a computation", "records": len(vc["records"]),
                "runs_made": len(evidence.read(None).get("runs") or {}) - runs_before}

    # D - a dossier drawn from A's enquiry
    d = dossier.make(None, None, "state_of_the_evidence", {"enquiry_ids": [a["id"]]}, title="D: mitochondria")
    v = d["versions"][-1]
    out["D"] = {"parts": sorted(v["parts"]), "foundations": len(v["parts"]["foundations"]),
                "cutoff_said": bool(v["evidence_cutoff"]), "what_this_is": bool(v["what_this_is"])}

    # E - a living update of B's review: a proposal, the run unchanged until a person accepts
    before = json.dumps(vb, sort_keys=True)
    prop = review.propose_update(None, None, b["id"], me, adapters={"madeup": _adapter({**TABLE, **{
        "molecular": TABLE["molecular"] + LATER["molecular"]}})})
    after = review._latest(review._find(evidence.read(None), b["id"], None, owner_only=True))
    out["E"] = {"proposal": prop["state"], "new_records": len(prop["new_records"]),
                "run_unchanged": json.dumps(after, sort_keys=True) == before}

    # F - a deterministic calculation, rerun and compared
    f = runs.start(None, None, {"kind": "engine", "question": "F: the made-up two-product programme",
                                "case": "lp_two_products", "engine": "incumbent"})
    again = runs.rerun(None, evidence.ANY, f["id"])
    out["F"] = {"outcome": f["outcome"], "result": f["outputs"]["result"]["x"],
                "objective": f["outputs"]["result"]["objective"],
                "within_tolerance": f["outputs"]["reference_check"]["within_tolerance"],
                "assumptions": len(f["outputs"]["assumptions"]), "units": sorted(f["outputs"]["units"]),
                "limits": len(f["outputs"]["limits"]), "rerun": again["compared"], "label": again["label"]}

    # H - the governance refusals. Owner Sitting 1 (18 Dec 2026) pinned SimPy on the Owner's laptop, so the "not
    # installed" refusal is shown against a pending copy of its tracked lock (the demonstration is of the refusal,
    # whichever state the tracked lock is in)
    h: Dict[str, Any] = {}
    from agentic_core.lab import ext_runner
    real_locks = ext_runner.LOCKS
    with tempfile.TemporaryDirectory(prefix="science-demo-locks-") as td:
        ext_runner.LOCKS = pathlib.Path(td)
        _pending_copy(real_locks / "simpy.txt", ext_runner.LOCKS / "simpy.txt")
        try:
            for name, req in (("qpu", {"kind": "qpu", "question": "H: run this on a quantum processor"}),
                              ("not_installed", {"kind": "engine", "question": "H: the queue",
                                                 "case": "queue_fixed_times", "engine": "primary"})):
                try:
                    runs.start(None, None, req)
                    h[name] = "ran"
                except runs.Refused as e:
                    h[name] = "refused: " + str(e)[:60]
        finally:
            ext_runner.LOCKS = real_locks
    try:
        genesis_reads.read(None, None, f["id"])
        h["genesis_given_a_run"] = "read"
    except genesis_reads.Refused as e:
        h["genesis_given_a_run"] = "refused: " + str(e)[:60]
    ledger = instruments.load_ledger("CUS")
    rows = ledger.get("rows") or ledger.get("claims") or []
    h["ninety_five_match"] = next(r["corrected_status"] for r in rows if "95%" in r["claim"])
    q = qms_checks.run({"references": [{"id": "an invented paper", "levels": [
        {"level": "A", "outcome": "did_not_resolve"}]}], "what_this_is": "a made-up deliverable"})
    h["qms_invented_reference"] = q["unmet"]
    h["qms_approves"] = q["approves"]
    token = _a_refused_token()
    h["hazard"] = hazard.screen([f"H: a question naming {token}"], "question")["outcome"] if token else "no token"
    out["H"] = h

    # I - a generated entity's use: its own computation in its scope; Genesis reads one scope only
    vid = "demo-entity-i"
    vsb_api._save_vsb({"vsb_id": vid, "name": "I: a made-up generated entity", "owner_id": None,
                       "created_at": "2026-12-13T00:00:00Z"})
    ri = runs.start(None, vid, {"kind": "engine", "question": "I: the entity's own derivative",
                                "case": "diff_cubic", "engine": "incumbent"})
    ei = enquiry.run(None, vid, "I: made-up studies on molecular diagnostics", "quick", terms=["molecular"],
                     adapters={"madeup": _adapter(TABLE)}, lookup=_lookup)
    try:
        genesis_reads.read(None, None, ei["id"])
        other_scope = "read"
    except evidence.Unknown:
        other_scope = "unknown (the one answer an unknown id has)"
    own = genesis_reads.read(None, vid, ei["id"])
    out["I"] = {"run_scope_is_the_entity": ri["vsb_id"] == vid, "run": ri["outputs"]["result"]["result"],
                "genesis_in_another_scope": other_scope, "genesis_in_its_scope": own["kind"],
                "verified": len(own["verified"]), "cutoff_said": bool(own["evidence_cutoff"])}
    return out


def _a_refused_token():
    """One phrase of the TEST-ONLY placeholder file the screen refuses (an inert token by design), or None."""
    try:
        doc = json.loads(PATTERNS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    for c in doc.get("categories") or []:
        for pt in c.get("patterns") or []:
            if pt.get("kind") == "phrase" and isinstance(pt.get("value"), str):
                return pt["value"]
    return None


def run_isolated() -> Dict[str, Any]:
    """A data root of its own for the drive (made here, removed after), the test-only screen file read, sign-in off."""
    root = tempfile.mkdtemp(prefix="ws-science-demos-")
    keep = {k: os.environ.get(k) for k in ("DATA_DIR", "WORKSTATION_DATA_DIR", "AUTH_ENABLED")}
    os.environ.update(DATA_DIR=root, WORKSTATION_DATA_DIR=root, AUTH_ENABLED="false")
    sys.path.insert(0, str(ROOT))
    from agentic_core.science import hazard
    was = (hazard.pattern_path, hazard.pinned)
    pin = {"sha256": hashlib.sha256(PATTERNS.read_bytes()).hexdigest(), "version": "test-0"}
    hazard.pattern_path, hazard.pinned = (lambda: PATTERNS), (lambda: dict(pin))
    try:
        return {"about": SAID, "demos": drive()}
    finally:
        hazard.pattern_path, hazard.pinned = was
        for k, v in keep.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(root, ignore_errors=True)


def main(argv) -> int:
    cmd = argv[1] if len(argv) > 1 else "check"
    got = run_isolated()
    if cmd == "write":
        FIXTURE.write_text(json.dumps(got, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8",
                           newline="\n")
        print(f"wrote {FIXTURE.relative_to(ROOT).as_posix()}")
        return 0
    kept = json.loads(FIXTURE.read_text(encoding="utf-8"))
    same = kept == json.loads(json.dumps(got, sort_keys=True))
    print("the demonstrations' records are as kept" if same else "a demonstration differs from its kept record")
    return 0 if same else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
