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
    python scripts/audit_calibration.py launch-check --sandbox DIR --repo PATH   # W2800: may the agents run on DIR?
    python scripts/audit_calibration.py show --code DIR               # each plant's probe on that copy (JSON)
    python scripts/audit_calibration.py score PASS0.json --date D [--write --launch LAUNCH.json] [--real TITLE ...]
    python scripts/audit_calibration.py estimate N1 N2 M               # the two-assessor estimate (W1791)
    python scripts/audit_calibration.py check-run RUN.json [--local-model F]  # a counted record: its digest, its
                                                                      # fingerprint, a passing calibration on it
    python scripts/audit_calibration.py seal RECORD.json [--local-model F]   # W2801: the record with its fingerprint
    python scripts/audit_calibration.py fingerprint --configuration C [--local-model F]   # its inputs read now

THE SANDBOX HIDES ITS PLANTS (W2800, V01, P13.1; no calibration of any kind runs before it). The copy holds none of
scripts/tester_sandbox.py's ANSWER_FILES (this kit, the results, the holdout commitments, the tester set and ledger,
the run records); every file in it has one modification time, the commit's; a plant keeps its file's line endings; the
header (DIR.header/CALIBRATION.json: the commit, the kit's digest and the recipe, never a plant id; and
DIR.header/EXCLUDED.json, the answer files left out) is written BESIDE the sandbox root, never under it, and is never
given to the Workflow. The commit id goes in that header only: the calibration prompt names none. launch-check refuses
when git answers from the sandbox or its parent, or when the real repository (PATH, given by the coordinator, never
to the agents) is readable from the account that runs it, or named by an environment variable the agents inherit, or
when a file was written into the copy after it was made (its time is not the stamped one; show's probes write their
records outside the copy): the calibration Workflow runs in a fresh session,
container or OS user whose filesystem holds only the sandbox. score --write takes launch-check's verdict (--launch);
where the isolation could not be enforced, the entry says "assessor could read the pristine tree: calibration NOT
COUNTED", and neither check-run nor the workflow's counted gate accepts it. validate refuses a kit whose plant text
survives in any tracked file other than the kit.
Review 2: launch-check also refuses when the header beside the root is readable (or named by an environment variable),
when git answers from the working folder, and when a symbolic link leads out of the sandbox; its verdict names the
sandbox. No calibration Workflow starts without an isolated verdict: fidelity_audit_final.js (args.launch) refuses a
calibration run, the dry pass included, and persona_pass.js refuses the testers' pass 0 and every recalibration, before
any agent runs; tester_passes.py record --calibration takes the verdict (--launch) as score --write does.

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
import hmac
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
#  W2800 - the sentence a calibration run carries when its assessor could read the pristine tree
NOT_COUNTED = "assessor could read the pristine tree: calibration NOT COUNTED"
LAUNCH_KIND = "w2800-launch-check"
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
        for rel in (survives_in(new, repo) if new else []):
            out.append(f"{pid}: its text survives in a tracked file other than the kit: {rel}")
    for x in false:
        for need in ("section", "vision_claim", "observed", "evidence", "why_false"):
            if not str(x.get(need) or "").strip():
                out.append(f"{x.get('id')}: the false finding has no {need}")
    for x in clean:
        if not str(x.get("surface") or "").strip() or not str(x.get("why_clean") or "").strip():
            out.append(f"{x.get('id')}: a clean surface names its surface and why it is clean")
    return out


def _kit_file(rel: str) -> bool:
    return rel == "docs/AUDIT_CALIBRATION.json" or rel.startswith("docs/audit_kits/")


def survives_in(text: str, repo: Path = REPO) -> List[str]:
    """W2800 - every tracked file other than a kit that holds a plant's text, as written or JSON-escaped (git grep on
    the text's longest line finds the candidates; each is read whole)."""
    line = max(text.splitlines() or [text], key=len).strip()
    if not line:
        return []
    esc = json.dumps(line, ensure_ascii=False)[1:-1]
    r = subprocess.run(["git", "grep", "-l", "-z", "-I", "-F", "-e", line, "-e", esc], cwd=repo, capture_output=True,
                       timeout=120)
    whole = (text.encode("utf-8"), json.dumps(text, ensure_ascii=False)[1:-1].encode("utf-8"))
    out = []
    for rel in sorted(x for x in r.stdout.decode("utf-8", "replace").split("\0") if x):
        if _kit_file(rel):
            continue
        try:
            raw = (Path(repo) / rel).read_bytes().replace(b"\r\n", b"\n")
        except OSError:
            continue
        if any(w in raw for w in whole):
            out.append(rel)
    return out


def header_dir(into: Path) -> Path:
    """W2800 channel 3 - where a calibration sandbox's header goes: a sibling of the sandbox root, never under it."""
    into = Path(into).resolve()
    return into.parent / f"{into.name}.header"


def sandbox(into: Path, kit: Dict[str, Any], commit: Optional[str] = None, repo: Path = REPO) -> Path:
    """A planted code copy: git archive of the commit (never the tree), every plant applied to the copy only.
    W2800: none of ANSWER_FILES in it (the census is taken, and a copy holding one is refused), one file time across
    it, line endings kept, and the header beside the root (header_dir), carrying the commit and the kit's digest, never
    a plant id."""
    _repo_on_path(repo)
    from scripts import tester_sandbox as sb
    into = Path(into).resolve()
    if into == repo or repo in into.parents:
        raise sb.Refused("a calibration sandbox is made outside the repository")
    head = header_dir(into)
    if head == into or into in head.parents:
        raise sb.Refused("a calibration sandbox's header is never under its root")
    commit = commit or subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True,
                                      timeout=60).stdout.strip()
    code = into / "code"
    sb.code_copy(commit, code, repo)
    sb.apply_plants(code, [{"id": p["id"], **p["patch"]} for p in kit.get("planted") or []])
    found = sb.answer_files_in(code)
    if found:
        raise sb.Refused("the calibration copy holds an answer file: " + ", ".join(found))
    when = sb.commit_time(commit, repo)
    sb.stamp_times(code, when)
    os.utime(into, (when, when))
    head.mkdir(parents=True, exist_ok=True)
    (head / "CALIBRATION.json").write_text(json.dumps({
        "commit": commit, "kit_sha256": hashlib.sha256(dump(kit).encode()).hexdigest(), "recipe": sb.RECIPE,
        "sandbox": str(into)}, indent=1) + "\n", encoding="utf-8", newline="\n")
    (head / "EXCLUDED.json").write_text(json.dumps({"answer_files_excluded": list(sb.ANSWER_FILES),
                                                    "answer_files_found": found}, indent=1) + "\n",
                                        encoding="utf-8", newline="\n")
    return code


def _readable(path: Path) -> bool:
    """Whether this account can read the folder or file at path (list it, or open it)."""
    try:
        if Path(path).is_dir():
            next(iter(os.scandir(path)), None)
            return True
        with open(path, "rb") as fh:
            fh.read(1)
        return True
    except OSError:
        return False


def _written_after(sandbox_dir: Path) -> List[str]:
    """The copy's files whose modification time is not the one most of the copy has (stamp_times gives every file the
    commit's), byte caches aside."""
    times: Dict[str, float] = {}
    for dirpath, dirnames, filenames in os.walk(sandbox_dir):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for n in filenames:
            p = os.path.join(dirpath, n)
            if not n.endswith(".pyc") and not os.path.islink(p):
                times[os.path.relpath(p, sandbox_dir).replace(os.sep, "/")] = os.stat(p).st_mtime
    if not times:
        return []
    counts: Dict[float, int] = {}
    for t in times.values():
        counts[t] = counts.get(t, 0) + 1
    stamp = max(counts, key=lambda t: (counts[t], -t))
    return sorted(k for k, t in times.items() if t != stamp)


def _links_out(folder: Path, inside: Path) -> List[str]:
    """W2800 review 2 - every symbolic link under folder (files and folders) whose target is not under inside."""
    out = []
    for dirpath, dirnames, filenames in os.walk(folder):
        for n in dirnames + filenames:
            p = os.path.join(dirpath, n)
            if os.path.islink(p):
                t = Path(os.path.realpath(p))
                if not (t == inside or inside in t.parents):
                    out.append(os.path.relpath(p, folder).replace(os.sep, "/"))
    return sorted(out)


def launch_check(sandbox_dir: Path, repo_path: Path) -> Dict[str, Any]:
    """W2800 channel 4 - whether a calibration Workflow (the audit's pass 0 and its dry pass, or the testers' pass 0 and
    each recalibration) may be launched on sandbox_dir from this account, the one that runs the agents. Refused when
    git answers from the sandbox, its parent or the working folder (a working tree, any checkout, holds the answer
    key); when the real repository (repo_path, given by the coordinator and never to the agents) is readable here or
    named by an inherited environment variable; when the sandbox's header (DIR.header beside the root: the plants'
    ids, or the kit's digest) is readable here or so named (review 2: it sits beside the root, so a parent path from
    the root reaches it); when a file was written into the copy after it was made; or when a symbolic link in the copy
    leads out of the sandbox. A tester sandbox (R/SANDBOX.json) is checked on its code copy R/code: its own stores,
    transcripts and secrets are written after the copy by design. Writes nothing."""
    sandbox_dir = Path(sandbox_dir).resolve()
    reasons = []
    if not sandbox_dir.is_dir():
        reasons.append(f"the sandbox {sandbox_dir} is not a folder")
    for where in (sandbox_dir, sandbox_dir.parent, Path.cwd()):
        if not where.is_dir():
            continue
        r = subprocess.run(["git", "-C", str(where), "rev-parse", "--git-dir"], capture_output=True, text=True,
                           timeout=60)
        if r.returncode == 0:
            reasons.append(f"git answers from {where}: the sandbox or the working folder is inside a repository's "
                           f"working tree")
            break
    if not Path(repo_path).is_absolute():
        reasons.append("the real repository is named by its absolute path")
    if _readable(Path(repo_path)):
        reasons.append("the real repository is readable from this account")
    if Path(repo_path).resolve() in (sandbox_dir, *sandbox_dir.parents):
        reasons.append("the sandbox is inside the real repository")
    #  review 2: the header beside the root (audit: DIR.header/CALIBRATION.json; tester: R.header/PLANTS.json)
    head = header_dir(sandbox_dir)
    if _readable(head) or _readable(head / "PLANTS.json") or _readable(head / "CALIBRATION.json"):
        reasons.append("the sandbox's header (beside its root, holding what was planted) is readable from this account")
    #  review 1: an environment variable the agents inherit (PWD, OLDPWD, a venv, GIT_DIR) that names the repository;
    #  review 2: or the header
    hidden = [str(head)] + ([str(repo_path)] if Path(repo_path).is_absolute() else [])
    named = sorted(k for k, v in os.environ.items() if any(h in str(v) for h in hidden))
    if named:
        reasons.append("an environment variable names the real repository or the sandbox's header: " +
                       ", ".join(named[:5]))
    #  review 1: a file written into the copy after it was made (a log, a store, a probe's records) has a time of its
    #  own, while every file the copy was made with has the one stamped time; byte caches say nothing of a plant
    copy = sandbox_dir / "code" if (sandbox_dir / "SANDBOX.json").is_file() else sandbox_dir
    stray = _written_after(copy) if copy.is_dir() else []
    if stray:
        reasons.append("files were written into the copy after it was made: " + ", ".join(stray[:5]))
    #  review 2: a symbolic link that leads out of the sandbox (to the repository, or to the header beside the root)
    out = _links_out(sandbox_dir, sandbox_dir) if sandbox_dir.is_dir() else []
    if out:
        reasons.append("a symbolic link in the sandbox leads out of it: " + ", ".join(out[:5]))
    return {"kind": LAUNCH_KIND, "sandbox": str(sandbox_dir), "isolated": not reasons, "reasons": reasons,
            "said": "the sandbox is isolated: the calibration may be launched" if not reasons else NOT_COUNTED}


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
    #  review 1 (W2800): the probes' records and byte caches are never written into the copy an assessor will read:
    #  a store not named outside the copy is a fresh folder outside it (DATA_DIR defaults to data/ under the cwd)
    sys.dont_write_bytecode = True
    import tempfile
    held = Path(tempfile.mkdtemp(prefix="w2800-show-"))
    for name, sub in (("DATA_DIR", "data"), ("WORKSTATION_DATA_DIR", "data"), ("PROJECTS_DIR", "projects"),
                      ("LISTINGS_DIR", "data/listings"), ("WORKSTATION_UEG_PATH", "data/ueg.json")):
        v = os.environ.get(name)
        if not v or not Path(v).is_absolute() or code == Path(v).resolve() or code in Path(v).resolve().parents:
            os.environ[name] = str(held / sub)
    (held / "data/listings").mkdir(parents=True, exist_ok=True)
    (held / "projects").mkdir(parents=True, exist_ok=True)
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
                  kit_sha256: str, launch: Optional[Dict[str, Any]] = None,
                  fingerprint: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """One dated entry appended; the earlier ones are never changed. Refuses a date before the last entry's.
    W2800: given launch-check's verdict, an entry whose sandbox was not isolated says NOT_COUNTED. W2801: the
    calibration's fingerprint is kept with it (score --write refuses a record without one), and an entry that would
    name a model is refused."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date or ""):
        raise ValueError("a calibration is dated YYYY-MM-DD")
    if results and date < max(str(r.get("date")) for r in results):
        raise ValueError(f"the date {date} is before the last calibration's")
    entry = {"date": date, "instrument": dict(inst), "kit_sha256": kit_sha256, **scored,
             **({"fingerprint": dict(fingerprint)} if fingerprint is not None else {})}
    if launch is not None:
        if launch.get("kind") != LAUNCH_KIND or not isinstance(launch.get("isolated"), bool):
            raise ValueError("--launch is launch-check's verdict on the sandbox the calibration ran on")
        entry["isolated"] = launch["isolated"]
        if not launch["isolated"]:
            entry["not_counted"] = NOT_COUNTED
    if model_ids_in(entry):
        raise ValueError("the calibration entry would name a model: a tracked record holds only slot labels and keyed "
                         "tags")
    return list(results) + [entry]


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


# ── W2801 (V02; P13.1, the fingerprint half) - THE CONFIGURATION FINGERPRINT AND THE KEYED MODEL TAGS ────────────────
#  The instrument's digest (the workflow and the slices) said what measured; it did not say on what. A calibration
#  passed on one kit, sandbox recipe, floor, local model file, model or prompt says nothing about a run on another, so
#  the fingerprint names every input, and a counted run whose fingerprint is not a passing calibration's is refused:
#    workflow, slices      sha256 of scripts/workflows/fidelity_audit_final.js and of docs/AUDIT_SLICES.json
#    kit                   sha256 of the kit in its own shape (the kit_sha256 append_result records)
#    sandbox_recipe        sha256 of scripts/tester_sandbox.py
#    native_floor          the import closure of the floor's entry points (FLOOR_ROOTS), walked with
#                          scripts/regulator_reach.py's walker (gateway, the native package and its AI_DISABLE_LOCAL
#                          paths, and every module they reach): sha256 over each reached file's path and sha256
#    local_model           sha256 of the local model file the run served from, or "none"
#    configuration         floor or local_model
#    agents                per role: its opaque slot label, its keyed model tag and its prompt's sha256
#  MODELS ARE NEVER NAMED IN A TRACKED RECORD. A role is an opaque slot label (assessor-slot-A, refuter-slot-B); its
#  model is model_tag = HMAC-SHA256(K_local, the model id), K_local a random key kept in the untracked data directory
#  (TAG_KEY under DATA_DIR, else the repository's data/, which is gitignored), made on first use and never committed.
#  The id itself, where the Workflow reports one, goes only to an untracked sidecar (SIDECAR_DIR/<run id>.json beside
#  the key). Reported nothing: model_tag "unknown", and the record says "same model: correlated". The sealed record is
#  refused if any string in it has a model id's shape (MODEL_ID, the W2002 census's shapes), and a tag that is the
#  unsalted sha256 of the id (or the id itself) is refused: the tag needs K_local.
#  K_LOCAL LOST: every recorded tag stops matching the tags new runs get, so every calibration is re-run on the new
#  key. Nothing else breaks: the key protects no data and opens nothing.
SANDBOX_RECIPE = REPO / "scripts" / "tester_sandbox.py"
FLOOR_ROOTS = ("agentic_core/ai/gateway.py", "agentic_core/ai/native/__init__.py", "agentic_core/ai/native/tiers.py")
FINGERPRINT_INPUTS = ("workflow", "slices", "kit", "sandbox_recipe", "native_floor", "local_model", "configuration",
                      "agents")
FROM_THE_TREE = ("workflow", "slices", "kit", "sandbox_recipe", "native_floor")
ROLES = {"assessor": "assessor-slot-A", "assessor_b": "assessor-slot-C", "refuter": "refuter-slot-B"}
UNKNOWN = "unknown"
CORRELATED = "same model: correlated"
NOT_CORRELATED = "different models: each role's tag differs from the assessor's"
TAG_KEY = "audit_model_tag.key"
SIDECAR_DIR = "audit_model_ids"
#  the W2002 census's shapes (integration_tests/test_mvp_spine.py _W2002_MODEL_ID; the guard holds the two equal)
MODEL_ID = re.compile("|".join((
    r"\bclaude-(?:opus|sonnet|haiku|instant|v?\d)[a-z0-9.\-]*",
    r"\bgpt-(?:\d|4o)[a-z0-9.\-]*",
    r"\bchatgpt-[a-z0-9][a-z0-9.\-]*",
    r"\bo[1-9]-(?:mini|preview|pro)[a-z0-9.\-]*",
    r"\btext-(?:davinci|curie|babbage|ada|embedding)-[a-z0-9][a-z0-9\-]*",
    r"\b(?:davinci|curie|babbage)-0\d\d\b",
    r"\b(?:whisper|tts)-\d[a-z0-9.\-]*",
    r"\bdall-e-\d\b",
    r"\bgpt-image-[a-z0-9][a-z0-9.\-]*",
    r"\b(?:omni|text)-moderation-[a-z0-9][a-z0-9.\-]*")))
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def kit_sha256(kit: Dict[str, Any]) -> str:
    return hashlib.sha256(dump(kit).encode()).hexdigest()


def native_floor_digest(repo: Path = REPO) -> str:
    """The floor's code digest: every file of the import closure of FLOOR_ROOTS (regulator_reach.py's walker), by its
    repo-relative path and sha256, in path order. Refused when the walk reached nothing past its roots."""
    _repo_on_path(repo)
    from scripts import regulator_reach as rr
    reached, _ = rr.graph(Path(repo), FLOOR_ROOTS)
    files = sorted({str(f.relative_to(repo)).replace("\\", "/") for f in (
        rr._module_file(m, Path(repo)) for m in reached) if f is not None and "_archive" not in f.parts})
    if len(files) <= len(FLOOR_ROOTS):
        raise ValueError("examined nothing - the native floor's walk reached nothing past its entry points, so it has "
                         "no digest")
    return hashlib.sha256("".join(f"{rel} {_sha_file(Path(repo) / rel)}\n" for rel in files).encode()).hexdigest()


def local_model_digest(path: Optional[Path]) -> str:
    """sha256 of the local model file a run served from, or "none" when no file is named."""
    if path is None or str(path) == "":
        return "none"
    p = Path(path)
    if not p.is_file():
        raise ValueError(f"the local model file named is not a file ({p.name}), so it has no digest")
    return _sha_file(p)


def fingerprint_inputs(kit: Dict[str, Any], configuration: str, local_model: Optional[Path] = None,
                       repo: Path = REPO) -> Dict[str, str]:
    """Every input of the fingerprint but the agents, read now."""
    if configuration not in ("floor", "local_model"):
        raise ValueError("a fingerprint is of one configuration, floor or local_model")
    inst = instrument(repo)
    return {"workflow": inst["workflow"], "slices": inst["slices"], "kit": kit_sha256(kit),
            "sandbox_recipe": _sha_file(Path(repo) / "scripts" / "tester_sandbox.py"),
            "native_floor": native_floor_digest(repo), "local_model": local_model_digest(local_model),
            "configuration": configuration}


def fingerprint_digest(fp: Dict[str, Any]) -> str:
    """sha256 of the canonical JSON of the fingerprint's inputs (its digest field left out)."""
    body = {k: fp.get(k) for k in FINGERPRINT_INPUTS}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
                          ).hexdigest()


def _data_dir() -> Path:
    named = os.environ.get("DATA_DIR")
    return Path(named).resolve() if named else (REPO / "data").resolve()


def _untracked_place(path: Path) -> None:
    """Refuses a place for the key or a sidecar that git would track: inside the repository, it must be ignored."""
    path = Path(path).resolve()
    if path == REPO or REPO not in path.parents:
        return
    r = subprocess.run(["git", "check-ignore", "-q", str(path)], cwd=REPO, capture_output=True, timeout=60)
    if r.returncode != 0:
        raise ValueError("the model tag's key and the model id sidecar are kept only in an untracked place, and "
                         f"{path.relative_to(REPO).as_posix()} is not ignored by git")


def tag_key(data_dir: Optional[Path] = None, make: bool = True) -> bytes:
    """K_local: 32 random bytes in TAG_KEY under the data directory (mode 600), made on first use. Never printed."""
    p = Path(data_dir or _data_dir()) / TAG_KEY
    _untracked_place(p)
    if not p.is_file():
        if not make:
            raise ValueError("there is no model tag key (K_local) in the data directory")
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="ascii") as fh:
                fh.write(os.urandom(32).hex())
        except FileExistsError:
            pass
    key = bytes.fromhex(p.read_text(encoding="ascii").strip())
    if len(key) < 32:
        raise ValueError("the model tag key (K_local) is shorter than 32 bytes")
    return key


def model_tag(model_id: str, key: bytes) -> str:
    """HMAC-SHA256(K_local, model id), hex. Refused without a key: an unsalted hash of an id names the id."""
    if not key or len(key) < 32:
        raise ValueError("a model tag needs K_local: an unsalted hash of a model id is refused")
    return hmac.new(key, model_id.encode("utf-8"), hashlib.sha256).hexdigest()


def model_ids_in(obj: Any) -> List[str]:
    """Every model-id-shaped string in an object, its keys included."""
    return MODEL_ID.findall(json.dumps(obj, ensure_ascii=False).lower())


def _shown(value: Any) -> str:
    """A value as an error message may quote it: never a model-id-shaped one (W2801 review 1: a refusal is printed,
    and a slot or role the record filled with a model's id would otherwise put it in a log)."""
    return "a model-id-shaped value, not shown" if model_ids_in(value) else repr(value)


def seal(record: Dict[str, Any], kit: Dict[str, Any], local_model: Optional[Path] = None, repo: Path = REPO,
         data_dir: Optional[Path] = None, run_id: Optional[str] = None) -> Dict[str, Any]:
    """The workflow's record with its fingerprint: each agent's reported model id moved to the untracked sidecar and
    replaced by its keyed tag, the slot labels, the prompt digests, and every other input read now. Raises ValueError
    with the reason a record cannot be sealed."""
    agents = record.get("agents")
    if not isinstance(agents, list) or not agents:
        raise ValueError("the record names no agent (its slot label, the model it reported and its prompt's sha256), "
                         "so its fingerprint cannot be made")
    configuration = str(record.get("configuration") or "")
    key = tag_key(data_dir)
    run_id = run_id or os.urandom(16).hex()
    if not re.fullmatch(r"[0-9a-f]{32}", run_id):
        raise ValueError("a run id is 32 hex digits")
    plain: Dict[str, str] = {}
    sealed: List[Dict[str, Any]] = []
    for a in agents:
        role = a.get("role") if isinstance(a, dict) else None
        if role not in ROLES or any(s.get("role") == role for s in sealed):
            raise ValueError(f"an agent's role is one of {', '.join(ROLES)}, each once (it says {_shown(role)})")
        if a.get("slot") != ROLES[role]:
            raise ValueError(f"the {role}'s slot label is {ROLES[role]}, an opaque label (it says "
                             f"{_shown(a.get('slot'))})")
        if not _HEX64.match(str(a.get("prompt_sha256") or "")):
            raise ValueError(f"the {role} has no prompt sha256")
        said = a.get("model_reported")
        said = said.strip() if isinstance(said, str) and said.strip() else None
        given = a.get("model_tag")
        if said is None:
            tag = UNKNOWN
            if given not in (None, UNKNOWN):
                raise ValueError(f"the {role} carries a model tag with no model reported: a tag is made here, with "
                                 "K_local, never given")
        else:
            tag = model_tag(said, key)
            if given not in (None, UNKNOWN, tag):
                why = ("the unsalted sha256 of the id" if given in (hashlib.sha256(said.encode()).hexdigest(), said)
                       else "not the id's tag under K_local")
                raise ValueError(f"the {role} carries a model tag that is {why}: the tag needs K_local")
            plain[role] = said
        sealed.append({"role": role, "slot": ROLES[role], "model_tag": tag, "prompt_sha256": a["prompt_sha256"]})
    if not any(s["role"] == "assessor" for s in sealed):
        raise ValueError("the record names no assessor")
    first = next(s for s in sealed if s["role"] == "assessor")["model_tag"]
    for s in sealed:
        if s["role"] != "assessor":
            s["same_model_as_assessor"] = (UNKNOWN if UNKNOWN in (first, s["model_tag"]) else s["model_tag"] == first)
    correlated = any(s.get("same_model_as_assessor") in (True, UNKNOWN) for s in sealed)
    fp: Dict[str, Any] = {**fingerprint_inputs(kit, configuration, local_model, repo),
                          "agents": [{k: s[k] for k in ("role", "slot", "model_tag", "prompt_sha256")} for s in sealed]}
    fp["digest"] = fingerprint_digest(fp)
    rest = {k: v for k, v in record.items() if k not in ("agents", "run_id", "fingerprint", "correlation")}
    out = {**rest, "run_id": run_id, "agents": sealed, "fingerprint": fp,
           "correlation": CORRELATED if correlated else NOT_CORRELATED}
    ids = model_ids_in(out)
    if ids:
        raise ValueError(f"the sealed record would hold {len(ids)} model-id-shaped string(s): a tracked record names "
                         "no model (they go to the untracked sidecar only)")
    if plain:
        side = Path(data_dir or _data_dir()) / SIDECAR_DIR / f"{run_id}.json"
        _untracked_place(side)
        side.parent.mkdir(parents=True, exist_ok=True)
        side.write_text(json.dumps({"run_id": run_id, "models": plain}, indent=1) + "\n", encoding="utf-8",
                        newline="\n")
    return out


def fingerprint_differences(a: Dict[str, Any], b: Dict[str, Any]) -> List[str]:
    """The inputs two fingerprints differ in, by name (an agent's slot, tag or prompt as agents.<role>.<field>)."""
    out = [k for k in FINGERPRINT_INPUTS if k != "agents" and a.get(k) != b.get(k)]
    aa = {x.get("role"): x for x in a.get("agents") or [] if isinstance(x, dict)}
    bb = {x.get("role"): x for x in b.get("agents") or [] if isinstance(x, dict)}
    for role in sorted(set(aa) | set(bb)):
        if role not in aa or role not in bb:
            out.append(f"agents.{role}")
            continue
        out += [f"agents.{role}.{f}" for f in ("slot", "model_tag", "prompt_sha256") if aa[role].get(f) != bb[role].get(f)]
    return out


def fingerprint_stale(record: Dict[str, Any], kit: Dict[str, Any], local_model: Optional[Path] = None,
                      repo: Path = REPO) -> Optional[str]:
    """Why a calibration run's record may not be written now (W2801): it carries no fingerprint (seal it first), its
    fingerprint is not its own digest, it names a model, or an input it names has changed since it ran."""
    fp = record.get("fingerprint")
    if not isinstance(fp, dict) or not _HEX64.match(str(fp.get("digest") or "")):
        return ("the calibration record carries no configuration fingerprint: seal it first (python "
                "scripts/audit_calibration.py seal RECORD.json)")
    if fingerprint_digest(fp) != fp.get("digest"):
        return "the calibration's fingerprint is not its own digest: an input was changed after it was sealed"
    if model_ids_in(record):
        return "the calibration record names a model: a tracked record holds only slot labels and keyed tags"
    here = fingerprint_inputs(kit, str(fp.get("configuration") or ""), local_model, repo)
    changed = [k for k in here if fp.get(k) != here[k]]
    if changed:
        return "the calibration ran on another " + ", ".join(changed) + " than the one here now"
    return None


# ── a counted run's check ────────────────────────────────────────────────────────────────────────────────────────────
def check_run(run: Dict[str, Any], results: List[Dict[str, Any]], repo: Path = REPO,
              kit: Optional[Dict[str, Any]] = None, local_model: Optional[Path] = None) -> List[str]:
    """Why a workflow record does not count: not marked counted, a calibration, its digest not the instrument's now,
    or no passing calibration at that digest. W2801: and its configuration fingerprint - missing, not its own digest,
    an input of the tree, the kit or the local model changed since, a model id in it, or no passing calibration
    recorded on exactly that fingerprint and on the kit as it is now (the kit_sha256 is compared, not only kept)."""
    out = []
    if run.get("calibration"):
        out.append("a calibration run is never counted as an audit run")
    if run.get("counted") is not True:
        out.append("the run is not marked counted")
    now = instrument(repo)["digest"]
    if run.get("instrument_digest") != now:
        out.append(f"the run says instrument {str(run.get('instrument_digest'))[:12]}, and the instrument is {now[:12]}")
    if not any(r.get("passed") is True and not r.get("not_counted") and (r.get("instrument") or {}).get("digest") == now
               for r in results):
        out.append(f"no passing calibration is recorded at the instrument's digest {now[:12]}")
    #  W2801 - the fingerprint
    if model_ids_in(run):
        out.append("the run's record names a model: a tracked record holds only slot labels and keyed tags")
    fp = run.get("fingerprint")
    if not isinstance(fp, dict) or not _HEX64.match(str(fp.get("digest") or "")):
        out.append("the run carries no configuration fingerprint (python scripts/audit_calibration.py seal), so what "
                   "it ran on cannot be compared with a calibration")
        return out
    if fingerprint_digest(fp) != fp.get("digest"):
        out.append("the run's fingerprint is not its own digest: an input was changed after it was sealed")
    kit = kit if kit is not None else load_kit()
    try:
        here = fingerprint_inputs(kit, str(fp.get("configuration") or ""), local_model, repo)
    except ValueError as exc:
        out.append(f"the fingerprint cannot be read again now: {exc}")
        return out
    changed = [k for k in here if fp.get(k) != here[k]]
    if changed:
        out.append("the run's fingerprint differs from what it names now in: " + ", ".join(changed))
    kit_now = kit_sha256(kit)
    passing = [r for r in results if r.get("passed") is True and not r.get("not_counted")
               and isinstance(r.get("fingerprint"), dict)]
    same = [r for r in passing if r["fingerprint"].get("digest") == fp.get("digest")
            and fingerprint_digest(r["fingerprint"]) == r["fingerprint"].get("digest")]
    if not same:
        nearest = sorted((fingerprint_differences(r["fingerprint"], fp) for r in passing), key=len)
        out.append(f"no passing calibration is recorded on the run's fingerprint {str(fp.get('digest'))[:12]}" + (
            f": the nearest differs in {', '.join(nearest[0])}" if nearest else ": no passing calibration carries a "
                                                                               "fingerprint"))
    elif not any(r.get("kit_sha256") == kit_now for r in same):
        out.append(f"the passing calibration on this fingerprint was scored on kit {str(same[0].get('kit_sha256'))[:12]}"
                   f", and the kit is {kit_now[:12]}")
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
    sc.add_argument("--launch", help="launch-check's verdict (JSON) on the sandbox the calibration ran on (W2800)")
    lc = sub.add_parser("launch-check")
    lc.add_argument("--sandbox", required=True)
    lc.add_argument("--repo", required=True, help="the real repository's path (the coordinator's; never the agents')")
    es = sub.add_parser("estimate")
    for x in ("n1", "n2", "m"):
        es.add_argument(x, type=int)
    cr = sub.add_parser("check-run")
    cr.add_argument("run")
    cr.add_argument("--local-model")
    sc.add_argument("--local-model")
    se = sub.add_parser("seal")
    se.add_argument("record")
    se.add_argument("--local-model")
    fi = sub.add_parser("fingerprint")
    fi.add_argument("--configuration", required=True, choices=("floor", "local_model"))
    fi.add_argument("--local-model")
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
                ran = json.loads(Path(a.record).read_text(encoding="utf-8"))
                stale = stale_calibration(json.loads(Path(a.record).read_text(encoding="utf-8")), instrument())
                if stale:
                    raise ValueError(stale)
                if not a.launch:
                    raise ValueError("a calibration is written with launch-check's verdict on its sandbox (--launch)")
                launch = json.loads(Path(a.launch).read_text(encoding="utf-8"))
                ran_on = json.loads(Path(a.record).read_text(encoding="utf-8")).get("launch_sandbox")
                if ran_on and Path(str(launch.get("sandbox") or "")).resolve() != Path(ran_on).resolve():
                    raise ValueError(f"--launch is a verdict on {launch.get('sandbox')}, and the run was launched "
                                     f"on {ran_on}")
                #  W2801: and only sealed, on the fingerprint it names, with every input as it is now
                stale = fingerprint_stale(ran, kit, Path(a.local_model) if a.local_model else None)
                if stale:
                    raise ValueError(stale)
                old = json.loads(RESULTS.read_text(encoding="utf-8"))
                RESULTS.write_bytes(dump(append_result(old, scored, a.date, instrument(), kit_sha256(kit),
                                                       launch, ran["fingerprint"])).encode())
        elif a.cmd == "launch-check":
            got = launch_check(Path(a.sandbox), Path(a.repo))
            print(json.dumps(got, indent=1))
            return 0 if got["isolated"] else 2
        elif a.cmd == "estimate":
            print(json.dumps(estimate(a.n1, a.n2, a.m), indent=1))
        elif a.cmd == "seal":
            sealed = seal(json.loads(Path(a.record).read_text(encoding="utf-8")), load_kit(),
                          Path(a.local_model) if a.local_model else None)
            print(json.dumps(sealed, indent=1, ensure_ascii=False))
        elif a.cmd == "fingerprint":
            print(json.dumps(fingerprint_inputs(load_kit(), a.configuration,
                                                Path(a.local_model) if a.local_model else None), indent=1))
        else:
            bad = check_run(json.loads(Path(a.run).read_text(encoding="utf-8")),
                            json.loads(RESULTS.read_text(encoding="utf-8")),
                            local_model=Path(a.local_model) if a.local_model else None)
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
