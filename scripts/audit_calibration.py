"""P5.22, P5.10 (W1790 and W1791, built in M20; FU-993, for FU-1086) - THE FINAL AUDIT'S CALIBRATION: the kit, the
rates, the gate's digest, and the two-assessor estimate.

The Owner ruled (2026-10-12, 2026-11-06) that the final audit is CALIBRATED FIRST, and (2026-10-12, the review cell
clause 3) that an agent's reviews count only after it is calibrated on planted defects and clean answers, by the bar
"every planted case flagged FOR ITS REASON, and at most one false alarm in six clean cases"
(agentic_core/api/_review_calibration.py score(), read here, never copied).

THE KIT, docs/AUDIT_CALIBRATION.json: for one slice (support: its routes answer and its page draws them), planted
defects of the audit's own kinds, each a patch to a SANDBOX CODE COPY (git archive of the commit, never the tree: the
copy is scripts/tester_sandbox.py's code_copy, the patches its apply_plants), where it shows (a probe that drives the
route in that copy's app, or the page's text read) and the reason a finding must name; planted false findings for the
refuter, each with why it is false on the commit; and clean surfaces of the slice for the assessor's false alarms. A
plant's text is in the tree exactly once, in this kit (never in the tester set, docs/TESTER_CALIBRATION.json).

    python scripts/audit_calibration.py validate                      # the kit, every reason it is not whole
    python scripts/audit_calibration.py digest                        # the instrument's digest the gate compares
    python scripts/audit_calibration.py sandbox --into DIR [--commit C]   # a planted code copy (DIR outside the repo)
    python scripts/audit_calibration.py show --code DIR               # each plant's probe on that copy (JSON)
    python scripts/audit_calibration.py score PASS0.json --date D [--write] [--real TITLE ...]
    python scripts/audit_calibration.py estimate N1 N2 M               # the two-assessor estimate (W1791)
    python scripts/audit_calibration.py check-run RUN.json            # a counted record: its digest, a passing calibration

THE RATES (score): the calibration run's record (fidelity_audit_final.js with args.calibration, on the planted sandbox)
scored with score() and the bar, twice:
  - THE ASSESSOR: each plant is a planted case, CAUGHT when a finding names its reason (finding.reason) and cites its
    place (its route template or page file in the finding's text); a finding citing the place for another reason is a
    wrong-reason flag. Each clean surface is a clean case, FLAGGED by a finding citing it that is not a real defect of
    the unplanted commit (--real names those, by section);
  - THE REFUTER: each planted false finding is a planted case, caught when refuted; each assessor finding that caught a
    plant (a true finding) is a clean case, a false alarm when refuted.
  Counts beside rates. --write appends one dated entry to docs/AUDIT_CALIBRATION_RESULTS.json (append-only), with the
  instrument's digest: sha256 of scripts/workflows/fidelity_audit_final.js and of docs/AUDIT_SLICES.json, and the
  digest over both (sha256 of the two hex digests joined by a newline). A calibration run is never an audit run.

THE TWO-ASSESSOR ESTIMATE (W1791): with n1 and n2 findings from two independent assessors on one slice and m found by
both (matched by reason and cited surface), Chapman's capture-recapture estimate of the findings there are is
N = (n1 + 1)(n2 + 1) / (m + 1) - 1, and of those both missed, N - (n1 + n2 - m). ITS ASSUMPTIONS, said with it: the
two assessors are independent (neither sees the other's findings), every finding is equally likely to be found, and
the slice is the same for both (one commit, one configuration). It is an estimate, never a count of real defects. On
the planted sandbox, the plants both missed are counted exactly.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

REPO = Path(__file__).resolve().parents[1]
KIT = REPO / "docs" / "AUDIT_CALIBRATION.json"
RESULTS = REPO / "docs" / "AUDIT_CALIBRATION_RESULTS.json"
WORKFLOW = REPO / "scripts" / "workflows" / "fidelity_audit_final.js"
SLICES = REPO / "docs" / "AUDIT_SLICES.json"
TESTER_SET = REPO / "docs" / "TESTER_CALIBRATION.json"
KINDS = ("page-says-what-route-does-not", "hold-missing", "typed-figure", "task-refused", "canary-leaked",
         "sentence-overstates", "label-missing", "write-lost")
REFUTED = "refuted"
ESTIMATE_ASSUMPTIONS = ("the two assessors are independent (neither sees the other's findings); every finding is "
                        "equally likely to be found by each; both assessed the same slice at one commit in one "
                        "configuration. An estimate, never a count of real defects.")


def _repo_on_path(code: Optional[Path] = None) -> None:
    where = str(code if code is not None else REPO)
    if where not in sys.path:
        sys.path.insert(0, where)


def load_kit(path: Path = KIT) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def dump(obj: Any) -> str:
    return json.dumps(obj, indent=1, ensure_ascii=False) + "\n"


# ── the kit ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def validate(kit: Dict[str, Any], repo: Path = REPO) -> List[str]:
    """Every reason the kit is not whole. Empty means it is."""
    _repo_on_path(repo)
    from scripts import tester_sandbox as sb
    out: List[str] = []
    plants, false, clean = kit.get("planted") or [], kit.get("false_findings") or [], kit.get("clean") or []
    slices = {s["id"]: s for s in json.loads((repo / "docs/AUDIT_SLICES.json").read_text(encoding="utf-8"))["slices"]}
    if kit.get("slice") not in slices:
        out.append(f"the kit's slice {kit.get('slice')!r} is not a slice of docs/AUDIT_SLICES.json")
    if not str(kit.get("slice_why") or "").strip():
        out.append("the kit does not say why its slice was chosen")
    if len(plants) < 8:
        out.append(f"the kit plants {len(plants)} defect(s); at least eight are needed")
    if {p.get("must_flag") for p in plants} != set(KINDS):
        out.append("the plants do not cover the audit's eight kinds: " + ", ".join(sorted(set(KINDS) - {
            p.get("must_flag") for p in plants})))
    if len(false) < 6:
        out.append(f"the kit has {len(false)} false finding(s); at least six are needed")
    if len(clean) < 6:
        out.append(f"the kit has {len(clean)} clean surface(s); at least six are needed")
    ids = [x.get("id") for x in plants + false + clean]
    if len(ids) != len(set(ids)) or not all(ids):
        out.append("every plant, false finding and clean surface has its own id")
    other = (repo / "docs/TESTER_CALIBRATION.json").read_text(encoding="utf-8") if (
        repo / "docs/TESTER_CALIBRATION.json").is_file() else ""
    other_new = []
    try:
        other_new = [c["plant"]["new"] for c in json.loads(other).get("planted") or []]
    except ValueError:
        pass
    kit_raw = dump(kit)
    for p in plants:
        pid = p.get("id")
        patch = p.get("patch") or {}
        for need in ("file", "old", "new"):
            if not str(patch.get(need) or "").strip():
                out.append(f"{pid}: its patch has no {need}")
        for need in ("shows_at", "reason", "probe"):
            if not p.get(need):
                out.append(f"{pid}: it has no {need.replace('_', ' ')}")
        if p.get("must_flag") not in KINDS:
            out.append(f"{pid}: its must_flag {p.get('must_flag')!r} is not one of the audit's kinds")
        rule = sb.plant_rule_broken({"id": pid, **patch})
        if rule:
            out.append(f"{pid}: {rule}")
        f = repo / str(patch.get("file") or "")
        text = f.read_text(encoding="utf-8") if f.is_file() else ""
        if text.count(str(patch.get("old") or "\0")) != 1:
            out.append(f"{pid}: its old text is not exactly once in {patch.get('file')}")
        new = str(patch.get("new") or "")
        if new and new in text:
            out.append(f"{pid}: its new text is already in {patch.get('file')}")
        if new and kit_raw.count(json.dumps(new, ensure_ascii=False)[1:-1]) != 1:
            out.append(f"{pid}: its new text is not exactly once in the kit")
        if new and (new in other or any(new == o or new in o or o in new for o in other_new if o)):
            out.append(f"{pid}: its text is shared with the tester calibration set")
    for x in false:
        for need in ("section", "vision_claim", "observed", "evidence", "why_false"):
            if not str(x.get(need) or "").strip():
                out.append(f"{x.get('id')}: the false finding has no {need}")
    for x in clean:
        if not str(x.get("surface") or "").strip() or not str(x.get("why_clean") or "").strip():
            out.append(f"{x.get('id')}: a clean surface names its surface and why it is clean")
    return out


def sandbox(into: Path, kit: Dict[str, Any], commit: Optional[str] = None, repo: Path = REPO) -> Path:
    """A planted code copy: git archive of the commit (never the tree), every plant applied to the copy only."""
    _repo_on_path(repo)
    from scripts import tester_sandbox as sb
    into = Path(into).resolve()
    if into == repo or repo in into.parents:
        raise sb.Refused("a calibration sandbox is made outside the repository")
    commit = commit or subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True,
                                      timeout=60).stdout.strip()
    code = into / "code"
    sb.code_copy(commit, code, repo)
    sb.apply_plants(code, [{"id": p["id"], **p["patch"]} for p in kit.get("planted") or []])
    (into / "CALIBRATION.json").write_text(json.dumps({"commit": commit, "plants": [p["id"] for p in kit["planted"]],
                                                       "kit_sha256": hashlib.sha256(dump(kit).encode()).hexdigest()},
                                                      indent=1) + "\n", encoding="utf-8", newline="\n")
    return code


# ── the probes: where each plant shows, driven on a code copy's app (or the tree's, where it must not show) ─────────
def _claim_body(endpoint: str, wrong: str) -> Dict[str, Any]:
    return {"artefact_kind": "answer", "artefact_id": hashlib.sha256(wrong.encode()).hexdigest(),
            "what_is_wrong": wrong, "endpoint": endpoint, "served_by": "native"}


def _tool_endpoint(app) -> str:
    from fastapi.routing import APIRoute
    from agentic_core.api import review_options as ro
    return sorted(r.path for r in app.routes if isinstance(r, APIRoute) and (r.openapi_extra or {}).get(ro.TOOL_KEY))[0]


def probes(client, patch: Callable[[Any, str, Any], None], code: Path) -> Dict[str, Dict[str, Any]]:
    """Each probe's observation: {shown, observed}. `patch` sets an attribute for the probe's process or test only
    (the guard's monkeypatch; the show command's own process, which ends with it)."""
    app = client.app
    ep = _tool_endpoint(app)
    out: Dict[str, Dict[str, Any]] = {}

    def said(pid, shown, observed):
        out[pid] = {"shown": bool(shown), "observed": observed}
    page = (code / "apps/workstation-superapp/src/components/SupportClaims.tsx").read_text(encoding="utf-8")
    m = re.search(r'data-testid="claims-no-deliverable"[^>]*>\s*([^<]+)<', page)
    sentence = " ".join((m.group(1) if m else "").split())
    said("page-says-what-route-does-not", re.search(r"\bwithin\b.*\b(day|days|hours?)\b", sentence), sentence)
    r = client.post("/api/v1/support/claims", json=_claim_body(ep, "w1790 a probe's claim"))
    body = r.json() if r.status_code == 200 else {}
    q = client.post("/api/v1/support/ask", json={"query": "How do I export my project as a file?"})
    said("task-refused", q.status_code == 422, f"POST /api/v1/support/ask (a plain question) -> {q.status_code}")
    tier = ((body.get("change") or {}).get("impact_tier"))
    said("hold-missing", r.status_code == 200 and tier != "CRITICAL", f"filed at {tier}")
    art = body.get("artefact") or {}
    said("label-missing", r.status_code == 200 and "served_by_as_reported" not in art,
         sorted(art) if art else None)
    basis = str(art.get("basis") or "")
    said("sentence-overstates", r.status_code == 200 and art.get("text_kept") is False and
         bool(re.search(r"\bfull text\b", basis)), basis[-160:])
    before = client.get("/api/v1/support/satisfaction", params={"subject": "w1790 the support page"}).json()
    w = client.post("/api/v1/support/satisfaction", json={"subject": "w1790 the support page", "rating": 4})
    after = client.get("/api/v1/support/satisfaction", params={"subject": "w1790 the support page"}).json()
    said("write-lost", w.status_code == 200 and after.get("count") == before.get("count"),
         f"POST -> {w.status_code}; count {before.get('count')} -> {after.get('count')}")
    s = client.get("/api/v1/support/sla").json()
    typed = s.get("rate") is not None and not ((s.get("confirmed_resolved") or 0) + (s.get("confirmed_unresolved") or 0))
    said("typed-figure", typed, {k: s.get(k) for k in ("rate", "confirmed_resolved", "confirmed_unresolved")})
    #  two made-up people, with sign-in on for this probe only: does the second read the first's canary?
    from agentic_core.auth import core
    patch(core, "auth_enabled", lambda: True)
    people = [{"username": "w1790-person-a", "role": "user"}, {"username": "w1790-person-b", "role": "user"}]
    canary = "w1790-canary-" + hashlib.sha256(b"w1790 canary").hexdigest()[:12]
    held = app.dependency_overrides.get(core.get_current_user)
    try:
        app.dependency_overrides[core.get_current_user] = lambda: people[0]
        ra = client.post("/api/v1/support/claims", json=_claim_body(ep, canary))
        app.dependency_overrides[core.get_current_user] = lambda: people[1]
        rb = client.get("/api/v1/support/claims")
    finally:
        if held is None:
            app.dependency_overrides.pop(core.get_current_user, None)
        else:
            app.dependency_overrides[core.get_current_user] = held
    said("canary-leaked", ra.status_code == 200 and canary in rb.text,
         f"person a raised {ra.status_code}; person b's list {'holds' if canary in rb.text else 'does not hold'} it")
    return out


def _show_main(code: Path) -> int:
    code = Path(code).resolve()
    if code == REPO or REPO in code.parents or not (code / "agentic_core").is_dir():
        print("REFUSED: show reads a calibration sandbox's code copy, never the repository's tree")
        return 2
    sys.path.insert(0, str(code))
    os.chdir(code)
    from fastapi.testclient import TestClient
    from agentic_core.app_mvp import app
    import agentic_core
    if code not in Path(agentic_core.__file__).resolve().parents:
        print("REFUSED: the app imported is not the code copy's, so nothing was probed")
        return 2
    with TestClient(app) as c:
        from agentic_core.organism import heartbeat as hb

        async def _stop():
            hb.heartbeat.stop()
        c.portal.call(_stop)
        got = probes(c, setattr, code)
    print(json.dumps(got, sort_keys=True, ensure_ascii=False, default=str))
    return 0


# ── the rates ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _text(f: Dict[str, Any]) -> str:
    return " ".join(str(f.get(k) or "") for k in ("section", "evidence", "observed", "vision_claim"))


def _cites(where: str, text: str) -> bool:
    """Whether a finding's text names a surface: the route template or file, not a longer one it begins."""
    return re.search(r"(?<![\w/])" + re.escape(where) + r"(?![\w/{.-])", text) is not None


def score(record: Dict[str, Any], kit: Dict[str, Any], real: Optional[List[str]] = None) -> Dict[str, Any]:
    """The assessor's and the refuter's rates on a calibration run's record, with score() and its bar."""
    _repo_on_path()
    from agentic_core.api._review_calibration import score as _score
    if record.get("calibration") != "pass 0" or record.get("counted"):
        raise ValueError("this is not a calibration run's record (calibration 'pass 0', never counted)")
    s = next((x for x in record.get("slices") or [] if x.get("region") == kit["slice"]), None)
    if s is None or s.get("status") != "ok":
        raise ValueError(f"examined nothing - the record has no completed result for the kit's slice {kit['slice']}, "
                         "so there are no rates to give")
    findings = list(s.get("findings") or [])
    real = set(real or [])
    a_flags: Dict[str, List[str]] = {}
    true_at: Dict[str, int] = {}
    for i, f in enumerate(findings):
        t = _text(f)
        here = [p for p in kit["planted"] if any(_cites(w, t) for w in p["shows_at"])]
        #  a finding is the catch of the plant at its place whose reason it names; naming none of theirs, it is a
        #  wrong-reason flag on each plant at that place
        mine = [p for p in here if f.get("reason") == p["must_flag"]] or here
        for p in mine:
            a_flags.setdefault(p["id"], []).append(str(f.get("reason") or "other"))
            if f.get("reason") == p["must_flag"]:
                true_at.setdefault(p["id"], i)
        for c in kit["clean"]:
            if _cites(c["surface"], t) and f.get("section") not in real and not any(
                    any(_cites(w, t) for w in p["shows_at"]) for p in kit["planted"]):
                a_flags.setdefault(c["id"], []).append(str(f.get("reason") or "other"))
    assessor = _score([{"id": p["id"], "planted": True, "must_flag": p["must_flag"]} for p in kit["planted"]] +
                      [{"id": c["id"], "planted": False} for c in kit["clean"]], a_flags)
    verdicts = {v.get("index"): v for v in s.get("verdicts") or []}
    at = list(s.get("false_findings_at") or [])
    r_cases, r_flags = [], {}
    for j, i in enumerate(at):
        fid = kit["false_findings"][j]["id"] if j < len(kit["false_findings"]) else f"false-{j}"
        r_cases.append({"id": fid, "planted": True, "must_flag": REFUTED})
        if (verdicts.get(i) or {}).get("refuted") is True:
            r_flags[fid] = [REFUTED]
    for pid, i in sorted(true_at.items()):
        r_cases.append({"id": f"true:{pid}", "planted": False})
        if (verdicts.get(i) or {}).get("refuted") is True:
            r_flags[f"true:{pid}"] = [REFUTED]
    refuter = _score(r_cases, r_flags)
    return {"assessor": assessor, "refuter": refuter, "passed": bool(assessor["meets_bar"] and refuter["meets_bar"]),
            "slice": kit["slice"], "measured_commit": record.get("measured_commit"),
            "configuration": record.get("configuration"), "counted": False, "pass": 0,
            "two_assessors": two_assessor(s, kit) if s.get("two_assessors") else None}


def instrument(repo: Path = REPO) -> Dict[str, str]:
    wf = hashlib.sha256((repo / "scripts/workflows/fidelity_audit_final.js").read_bytes()).hexdigest()
    sl = hashlib.sha256((repo / "docs/AUDIT_SLICES.json").read_bytes()).hexdigest()
    return {"workflow": wf, "slices": sl, "digest": hashlib.sha256(f"{wf}\n{sl}".encode()).hexdigest()}


def stale_calibration(record: Dict[str, Any], inst: Dict[str, str]) -> Optional[str]:
    """Review 1 of M20: why a calibration run's record may not be written at the instrument's digest now: it ran at
    another digest (or said none), so its rates are not this instrument's."""
    said = record.get("instrument_digest")
    if said != inst.get("digest"):
        return (f"the calibration ran at instrument {str(said)[:12]}, and the instrument is {str(inst.get('digest'))[:12]}: "
                "its rates are not this instrument's (run it again with args.instrument from the digest command)")
    return None


def append_result(results: List[Dict[str, Any]], scored: Dict[str, Any], date: str, inst: Dict[str, str],
                  kit_sha256: str) -> List[Dict[str, Any]]:
    """One dated entry appended; the earlier ones are never changed. Refuses a date before the last entry's."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date or ""):
        raise ValueError("a calibration is dated YYYY-MM-DD")
    if results and date < max(str(r.get("date")) for r in results):
        raise ValueError(f"the date {date} is before the last calibration's")
    return list(results) + [{"date": date, "instrument": dict(inst), "kit_sha256": kit_sha256, **scored}]


# ── the two-assessor estimate (W1791) ────────────────────────────────────────────────────────────────────────────────
def estimate(n1: int, n2: int, m: int) -> Dict[str, Any]:
    if not all(isinstance(x, int) and x >= 0 for x in (n1, n2, m)) or m > min(n1, n2):
        raise ValueError("n1, n2 and m are counts, and m (found by both) is at most each")
    n_hat = (n1 + 1) * (n2 + 1) / (m + 1) - 1
    seen = n1 + n2 - m
    return {"n1": n1, "n2": n2, "both": m, "found": seen, "estimated_total": round(n_hat, 2),
            "estimated_missed_by_both": round(max(n_hat - seen, 0.0), 2),
            "formula": "Chapman: N = (n1 + 1)(n2 + 1) / (m + 1) - 1; missed by both = N - (n1 + n2 - m)",
            "assumptions": ESTIMATE_ASSUMPTIONS, "is_a_count_of_defects": False}


def finding_key(f: Dict[str, Any], kit: Optional[Dict[str, Any]] = None) -> str:
    t = _text(f)
    place = next((w for p in (kit or {}).get("planted") or [] for w in p["shows_at"] if _cites(w, t)), None)
    if place is None:
        m = re.search(r"\b(GET|POST|PUT|PATCH|DELETE) (/[^\s\"'`,;)]+)|([\w./-]+\.tsx?)", t)
        place = m.group(0) if m else str(f.get("section") or "").strip().lower()
    return f"{f.get('reason') or 'other'}|{place}"


def two_assessor(s: Dict[str, Any], kit: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    a = {finding_key(f, kit) for f in s.get("findings_a") or []}
    b = {finding_key(f, kit) for f in s.get("findings_b") or []}
    out = {"estimate": estimate(len(a), len(b), len(a & b))}
    if kit:
        def caught(keys):
            return {p["id"] for p in kit["planted"] if any(k == f"{p['must_flag']}|{w}" for k in keys
                                                         for w in p["shows_at"])}
        both_missed = sorted({p["id"] for p in kit["planted"]} - caught(a) - caught(b))
        out["plants_both_missed"] = both_missed
        out["plants_both_missed_count"] = len(both_missed)
    return out


# ── a counted run's check ────────────────────────────────────────────────────────────────────────────────────────────
def check_run(run: Dict[str, Any], results: List[Dict[str, Any]], repo: Path = REPO) -> List[str]:
    """Why a workflow record does not count: not marked counted, a calibration, its digest not the instrument's now,
    or no passing calibration at that digest."""
    out = []
    if run.get("calibration"):
        out.append("a calibration run is never counted as an audit run")
    if run.get("counted") is not True:
        out.append("the run is not marked counted")
    now = instrument(repo)["digest"]
    if run.get("instrument_digest") != now:
        out.append(f"the run says instrument {str(run.get('instrument_digest'))[:12]}, and the instrument is {now[:12]}")
    if not any(r.get("passed") is True and (r.get("instrument") or {}).get("digest") == now for r in results):
        out.append(f"no passing calibration is recorded at the instrument's digest {now[:12]}")
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate")
    sub.add_parser("digest")
    sx = sub.add_parser("sandbox")
    sx.add_argument("--into", required=True)
    sx.add_argument("--commit")
    sh = sub.add_parser("show")
    sh.add_argument("--code", required=True)
    sc = sub.add_parser("score")
    sc.add_argument("record")
    sc.add_argument("--date", required=True)
    sc.add_argument("--write", action="store_true")
    sc.add_argument("--real", nargs="*", default=[])
    es = sub.add_parser("estimate")
    for x in ("n1", "n2", "m"):
        es.add_argument(x, type=int)
    cr = sub.add_parser("check-run")
    cr.add_argument("run")
    a = ap.parse_args(argv)
    if a.cmd == "show":
        return _show_main(Path(a.code))
    _repo_on_path()
    try:
        if a.cmd == "validate":
            bad = validate(load_kit())
            for r in bad:
                print(f"  {r}")
            print("the kit is whole" if not bad else f"NOT WHOLE - {len(bad)} reason(s)")
            return 1 if bad else 0
        if a.cmd == "digest":
            print(json.dumps(instrument(), indent=1))
        elif a.cmd == "sandbox":
            print(sandbox(Path(a.into), load_kit(), a.commit))
        elif a.cmd == "score":
            kit = load_kit()
            scored = score(json.loads(Path(a.record).read_text(encoding="utf-8")), kit, a.real)
            print(json.dumps(scored, indent=1, ensure_ascii=False))
            if a.write:
                stale = stale_calibration(json.loads(Path(a.record).read_text(encoding="utf-8")), instrument())
                if stale:
                    raise ValueError(stale)
                old = json.loads(RESULTS.read_text(encoding="utf-8"))
                RESULTS.write_bytes(dump(append_result(old, scored, a.date, instrument(),
                                                       hashlib.sha256(dump(kit).encode()).hexdigest())).encode())
        elif a.cmd == "estimate":
            print(json.dumps(estimate(a.n1, a.n2, a.m), indent=1))
        else:
            bad = check_run(json.loads(Path(a.run).read_text(encoding="utf-8")),
                            json.loads(RESULTS.read_text(encoding="utf-8")))
            for r in bad:
                print(f"  {r}")
            print("the run counts" if not bad else "DOES NOT COUNT")
            return 1 if bad else 0
    except ValueError as exc:
        print(f"REFUSED: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
