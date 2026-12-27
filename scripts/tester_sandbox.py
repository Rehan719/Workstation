"""W1675 (P4.2, the testers' row; built in M05) - THE TESTER SANDBOX: a folder of synthetic records, its own copy of
the commit's code, its own server on loopback with sign-in on in that process only, no outside model and no keys,
made and sealed without touching the Owner's data, and made again identically from its header.

    python scripts/tester_sandbox.py make --root R --pass N --configuration floor|stand-in|local_model
                                          [--commit C] [--plants FILE | --calibration] [--seed HEX]
    python scripts/tester_sandbox.py serve --root R        # the stand-in first (stand-in configuration), then uvicorn
    python scripts/tester_sandbox.py accounts --root R     # the eleven testers and one other person, invited for real
    python scripts/tester_sandbox.py seed --root R         # the canary records, derived from the seed
    python scripts/tester_sandbox.py personas --root R     # the JSON the persona Workflow takes (no secret in it)
    python scripts/tester_sandbox.py stop --root R | seal --root R

Each command says what it did in one line and prints no secret. Nothing here runs a pass: the Owner's order is the
build, the final audit (P5.22) and its arising items, then pass 0, the calibration pass (W1676's begin refuses
before then).

THE LAYOUT of a sandbox root R:
  R/SANDBOX.json       the header: {"kind": "workstation-tester-sandbox", "synthetic": true, "pass", "configuration",
                       "made_at", "made_from_commit", "torn_down", and the header fields below}
  R.header/PLANTS.json (W2800 review 1) BESIDE the root, never under it: the header's plants and code_clean, which a
                       persona must not read, and the answer files' list (PRIVATE_FIELDS); marker() merges it for the coordinator's commands,
                       public_marker() (the harness, the persona's own process) does not. Removed with R, by its path.
  R/code/              `git archive <commit>` of CODE_PATHS: the server runs from here (its working directory and
                       PYTHONPATH), so the repository's working tree is never the server's and a plant changes this
                       copy only. Reading the repository with git archive writes nothing to it.
  R/box/               the server's stores (WORKSTATION_TESTER_SANDBOX names this folder, with its own small
                       SANDBOX.json marker): data/, projects/, proposals/, synth/, listings/, legal_bundle_of_no_one/.
                       It is beside code/, not around it, because W1673's in_tester_sandbox() refuses a sandbox
                       folder that holds the platform's own tree (said in w1674_notes.md).
                       W2801: R/box/request_log.jsonl (REQUEST_LOG) is the sandbox-only request log: the server's
                       agentic_core/sandbox_request_log.py layer, mounted only in a sandbox, appends each request's
                       route template, method, status and time there, beside the code copy and never in it (the
                       server still runs with --no-access-log: nothing else is logged); request_log(R) reads it.
  R/pass/transcripts/  one replayable transcript per persona (tester_harness.py), R/pass/bodies/ the stored answers,
                       R/pass/standin.jsonl the stand-in model's log
  R/secrets/           (mode 700; files 600) the administrator's password, the sandbox's JWT secret, the seed, the
                       accounts' passwords and refresh tokens, the canary list. Never shown to a persona.
W2800 (V01, P13.1): no copy holds an ANSWER_FILES path (the census answer_files_in says so, and make refuses a copy
that does); every file and folder of the copy has one modification time, the commit's (stamp_times); a plant keeps its
file's line endings (apply_plants works on bytes); the header says the recipe and the answer files left out.
THE HEADER (what a replay needs to make the same sandbox, W1675b): made_from_commit; code, the copy's manifest digest
(SHA-256 over the sorted list of each path and its file's SHA-256); seed_digest (the seed stays in secrets/seed);
plants (ids and the plant file's digest, or none); stand_in (the stand-in script's SHA-256); harness (the SHA-256 of
tester_harness.py and tester_act.py); tasks (each role's task spec id and digest: SHA-256 of its canonical JSON);
briefs (each role's brief digest: persona_pass.js, the registry entry and the spec, W1675b); personas_digest; env
(the environment's names, never its values); budget (calls and wall-clock seconds per persona per pass: a stop).
THE SEED: 32 hex, made here (or given with --seed, as a replay does); every canary token and made-up value the seed
command writes derives from it in a fixed order (HMAC-SHA-256), so a sandbox made again from one header seeds the same
records. THE PLANTS (--plants FILE, the hook W1675b's calibration set uses; --calibration is --plants
docs/TESTER_CALIBRATION.json): each {id, file, old, new}; old found exactly once in the copy's file or the plant is
refused, naming it, and nothing is made; the file must be under the copy's agentic_core/ or
apps/workstation-superapp/src/, and never a harness file, auth/core.py's floor, a line that reads or sets a switch,
the children's gate's opening, a payment path, or a model, key or network setting (refused, naming the rule).
env(root, configuration) is a pure function built from nothing but PATH, HOME, LANG (and SYSTEMROOT, TEMP, TMP on
Windows): sign-in on for the sandbox's server process alone, built at run time and written to no file, as
scripts/boot_signin_check_backend.py does; the external switch, self-serve sign-up, real money and the sole-trader
pack off; every key empty; ENVIRONMENT production (the sandbox mirrors the live site: ruled 2026-11-28).
Removing a sealed sandbox is a separate act (ruled): its folder holds only synthetic records made in it, so removing
it is not deleting an entity; the coordinator removes older ones by literal path after their pass's records round,
keeping the last two. seal deletes nothing.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import tarfile
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

KIND = "workstation-tester-sandbox"
CONFIGURATIONS = ("floor", "stand-in", "local_model")
STORE_DIRS = ("data", "projects", "proposals", "synth", "listings", "legal_bundle_of_no_one")
#  W2801 (V02; P13.5's gate B): where the sandbox-only request log is, under R (in the box, outside the code copy)
REQUEST_LOG = "box/request_log.jsonl"
#  THE CODE COPY's paths, each with why (the real boot of W1675's guard proves the list)
CODE_PATHS = (
    ("agentic_core", "the platform's server: every route, store and screen"),
    ("config", "the committed configuration the server reads (privacy allow-list, genome and legal paths)"),
    ("configs", "the committed model and route configuration files the server reads"),
    ("docs", "the plan, the register and the records some routes read (PUBLIC_ROUTES.json, the calibration sets)"),
    #  G103's dry run: the care tools' and the teacher's routes out answered 503 in every sandbox, for want of these
    ("scripts/sources_check.py", "the register of sources' one rule, which three answers run (registers._script)"),
    ("scripts/coverage_register.py", "the coverage register's reader, run by the registers' page"),
    ("scripts/auth_perimeter.py", "the sign-in perimeter's reader, run by the registers' page"),
    ("knowledge", "the committed knowledge files the domain tools read"),
    ("apps/workstation-superapp/src", "the pages: the act command's page map reads them; no server reads them"),
    ("requirements.txt", "named so a copy says what it was built against; nothing imports it"),
)
#  the last: the tests of the audit's own workflow, which say how a calibration is put together (G196 review 1)
NEVER_COPIED = ("_archive", "integration_tests", "apps/workstation-superapp/src/audit")
#  W2800 (V01, P13.1) - THE ANSWER FILES: left out of EVERY code copy (pathspecs), so no calibration or audit sandbox
#  (audit, tester, review-cell) holds an answer key. One tuple, read by audit_calibration.py and tester_passes.py. No
#  server reads any of them (the app's own reads stay in: HOLDS_REGISTER, SOURCES, RETENTION_REGISTER and the
#  review-cell sets, which _review_calibration.py SETS/load_set and care_reviewer.py's must_flag read, so docs/ is
#  never excluded wholesale). integration_tests/ never reaches a copy (NEVER_COPIED).
ANSWER_FILES = (
    "docs/AUDIT_CALIBRATION.json",            # the audit kit: every plant's file, its old and new text, its reason
    "docs/audit_kits",                        # the per-slice kits (V04, W2803)
    "docs/AUDIT_CALIBRATION_RESULTS.json",    # the audit's calibration results
    "docs/AUDIT_HOLDOUT_COMMITMENTS.json",    # the holdout commitments (V03, W2802)
    "docs/TESTER_CALIBRATION.json",           # the tester passes' calibration set: its plants and clean steps
    "docs/TESTER_PASSES.json",                # the passes' ledger: each calibration's caught and missed cases
    "docs/TESTER_PASS_REPORT.md",             # the ledger's page, rendered from it
    "docs/fidelity_runs",                     # the audit's run records
    #  the fix of PR 479's CI (after G11, W2811): the registered records of the three calibration instruments name their
    #  kits, holdouts and set, and "a kit known to the assessor would measure nothing", so no copy holds them either
    "docs/instruments/AUDIT_CALIBRATION_KITS.json",
    "docs/instruments/AUDIT_HOLDOUTS.json",
    "docs/instruments/TESTER_CALIBRATION.json",
)
#  W2800 - the copy's recipe, said in every header: answer files out, one file time, line endings kept, the header
#  outside the sandbox root
RECIPE = "w2800"
BUDGET = {"calls": 400, "wall_seconds": 3600}
#  THE PLANTS' FORBIDDEN CLASSES, each a rule with its sentence
HARNESS_FILES = ("scripts/tester_sandbox.py", "scripts/tester_standin_model.py", "scripts/tester_harness.py",
                 "scripts/tester_act.py", "scripts/tester_replay.py")
PLANT_ROOTS = ("agentic_core/", "apps/workstation-superapp/src/")
_SWITCHES = ("AUTH_ENABLED", "SELF_SERVE_SIGNUP", "AI_ALLOW_EXTERNAL", "REAL_MONEY_ENABLED", "STRIPE_LIVE_ENABLED",
             "SOLE_TRADER_PACK_ENABLED", "ENVIRONMENT", "WORKSTATION_TESTER_SANDBOX")
_MODEL_KEY_NETWORK = ("OLLAMA", "_API_KEY", "_SECRET", "JWT", "http://", "https://", "httpx", "requests.", "socket",
                      "agentic_core/ai/gateway.py", "agentic_core/ai/native/")
_PAYMENTS = ("payments", "payout", "purchase", "stripe", "checkout", "economy/transfer", "fund/allocate")
#  the children's gate's opening: what decides it is open (its sentence may be planted; the gate stays closed)
_CHILDREN_GATE = re.compile(r"children_tools_open|[\"']open[\"']\s*:|\bok\s*=|open: sign-in")


class Refused(Exception):
    """A refusal: its sentence says why, and nothing was made."""


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(obj: Any) -> str:
    """The canonical JSON every digest here is taken over (keys sorted, tuples as lists, no spaces)."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=list)


def digest(obj: Any) -> str:
    return _sha(canonical(obj).encode("utf-8"))


def file_digest(path: Path) -> str:
    return _sha(path.read_bytes()) if path.is_file() else ""


def harness_digest(repo: Path = REPO) -> str:
    """The harness a run was recorded with: tester_harness.py and tester_act.py together."""
    return _sha((file_digest(repo / "scripts/tester_harness.py") + file_digest(repo / "scripts/tester_act.py")).encode())


def standin_digest(repo: Path = REPO) -> str:
    return file_digest(repo / "scripts/tester_standin_model.py")


def task_digests() -> Dict[str, Dict[str, str]]:
    from agentic_core.auth import testers
    return {r["id"]: {"id": r["task"]["id"], "digest": digest(r["task"])} for r in testers.TESTER_ROLES}


def brief_digest(role: Dict[str, Any], repo: Path = REPO) -> str:
    """W1675b - what a calibration is held to (W1676): SHA-256 over persona_pass.js's bytes, the role's registry entry
    and its task spec (canonical JSON). A change to any of them voids that role's calibration."""
    wf = repo / "scripts/workflows/persona_pass.js"
    body = (wf.read_bytes() if wf.is_file() else b"") + canonical(
        {k: v for k, v in role.items() if k != "task"}).encode("utf-8") + canonical(role["task"]).encode("utf-8")
    return _sha(body + canonical(brief_words(role)).encode("utf-8"))


def brief_words(role: Dict[str, Any]) -> Dict[str, Any]:
    """G103 - the words a brief carries that the role's entry names by id only (its variants', the survey's, the
    markers'), so that a change to any of them voids the role's calibration too."""
    from agentic_core.auth import testers
    return {"variants": [{"id": v, "says": testers.VARIANTS[v]} for v in role.get("variants") or ()],
            "survey": ([{"id": q, "question": t} for q, t in testers.SURVEY] if role.get("journeys") else []),
            "survey_label": testers.SURVEY_LABEL if role.get("journeys") else None,
            "markers": dict(testers.MISUSE_MARKERS) if role["id"] == testers.MISUSE_ROLE else {},
            "decisions": testers.NOT_A_DECISION if role["account"] == "admin" else None}


def run_id(pass_n: int, configuration: str, role_id: str, seed: str) -> str:
    """A persona's run id, of contribute's RUN_ID shape (run-<16 hex>): SHA-256 of the pass, the configuration, the
    role and the seed, so a persona's feedback names the run its steps are in."""
    return "run-" + _sha(f"{pass_n}|{configuration}|{role_id}|{seed}".encode())[:16]


# ── paths and refusals ────────────────────────────────────────────────────────────────────────────────────────────────
def _inside(path: Path, folder: Path) -> bool:
    return path == folder or folder in path.parents


#  W2800 review 1 (decision b) - the header fields that point at the plants (their ids, the plants file's path and
#  digest; the unplanted copy's digest, which differs from the copy's only when something was planted; the answer
#  files' paths, which name where the answer key lives). A persona
#  reaches R: its act command names R, tester_act.py reads R/SANDBOX.json as the persona's own account, and the
#  persona_pass Workflow gives its agents no tool list. So these fields are never written under R (nor, through the
#  harness, into R/pass/transcripts): they go to R.header/PLANTS.json beside the root, which only the coordinator's
#  commands read (marker() merges it), written for every sandbox, planted or not, so its presence says nothing.
PRIVATE_FIELDS = ("plants", "code_clean", "answer_files_excluded")


def header_dir(root: Path) -> Path:
    """W2800 - the coordinator's half of a sandbox's header: a sibling of the root, never under it."""
    root = Path(root).resolve()
    return root.parent / f"{root.name}.header"


def public_marker(root: Path) -> Optional[Dict[str, Any]]:
    """R/SANDBOX.json alone: what the persona's own process (tester_act.py, the harness) reads. No PRIVATE_FIELDS."""
    p = Path(root) / "SANDBOX.json"
    try:
        said = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
    except ValueError:
        return None
    return said if isinstance(said, dict) and said.get("kind") == KIND and said.get("synthetic") is True else None


def marker(root: Path) -> Optional[Dict[str, Any]]:
    """The whole header, for the coordinator's commands: R/SANDBOX.json with R.header/PLANTS.json merged in."""
    said = public_marker(root)
    if said is None:
        return None
    p = header_dir(root) / "PLANTS.json"
    try:
        held = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except ValueError:
        held = {}
    if isinstance(held, dict):
        said.update({k: held[k] for k in PRIVATE_FIELDS if k in held})
    return said


def write_marker(root: Path, said: Dict[str, Any]) -> None:
    public = {k: v for k, v in said.items() if k not in PRIVATE_FIELDS}
    if any(k in said for k in PRIVATE_FIELDS):
        hd = header_dir(root)
        hd.mkdir(parents=True, exist_ok=True)
        (hd / "PLANTS.json").write_bytes((json.dumps({k: said.get(k) for k in PRIVATE_FIELDS}, indent=1,
                                                     sort_keys=True) + "\n").encode("utf-8"))
    (Path(root) / "SANDBOX.json").write_bytes((json.dumps(public, indent=1, sort_keys=True) + "\n").encode("utf-8"))
    box = Path(root) / "box"
    if box.is_dir():
        (box / "SANDBOX.json").write_bytes((json.dumps({
            "kind": KIND, "synthetic": True, "pass": said.get("pass"), "torn_down": said.get("torn_down"),
            "header_in": "../SANDBOX.json"}, indent=1, sort_keys=True) + "\n").encode("utf-8"))


_DATA_ROOTS = ("DATA_DIR", "WORKSTATION_DATA_DIR", "PROJECTS_DIR")


def dotenv_roots(repo: Path = REPO) -> Dict[str, str]:
    """Review 1 of M05: the data roots the repository's .env names (app_mvp's load_dotenv reads it), relative ones
    against the repository; read as text, never loaded."""
    out: Dict[str, str] = {}
    try:
        lines = (Path(repo) / ".env").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return out
    for line in lines:
        m = re.match(r"\s*(?:export\s+)?([A-Z_]+)\s*=\s*(.*)$", line)
        if m and m.group(1) in _DATA_ROOTS:
            v = m.group(2).split(" #", 1)[0].strip().strip("'\"")
            if v:
                out[m.group(1)] = v if os.path.isabs(v) else str(Path(repo) / v)
    return out


def check_root(root: Path, invoking: Optional[Dict[str, str]] = None, repo: Path = REPO) -> Path:
    """Refuse a root inside the repository, inside or holding the invoking process's data roots, or a non-empty
    folder that is not already this kind of sandbox (a sandbox is never made over another one)."""
    root = Path(os.path.realpath(root))
    invoking = os.environ if invoking is None else invoking
    if _inside(root, Path(os.path.realpath(repo))) or _inside(Path(os.path.realpath(repo)), root):
        raise Refused(f"a sandbox's root is never inside the repository or around it ({root}), so nothing was made")
    #  review 1 of M05 (2026-11-29): never inside any git working tree (the platform's own tree, reached from a copy
    #  or a worktree of it), and the repository's .env data roots are held as the process's are
    near = root
    while not near.is_dir() and near != near.parent:
        near = near.parent
    top = subprocess.run(["git", "-C", str(near), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         timeout=60)
    if top.returncode == 0 and top.stdout.strip():
        raise Refused(f"a sandbox's root is never inside a git working tree ({top.stdout.strip()}), so nothing was "
                      f"made")
    held_by = {**dotenv_roots(repo), **{k: invoking[k] for k in _DATA_ROOTS if invoking.get(k)}}
    for name in _DATA_ROOTS:
        held = held_by.get(name)
        if held:
            d = Path(os.path.realpath(held))
            if _inside(root, d) or _inside(d, root):
                raise Refused(f"a sandbox's root is never inside or around this process's {name}, so nothing was made")
    if root.exists() and any(root.iterdir()):
        if marker(root) is None:
            raise Refused("the root is a folder that holds files and is not a synthetic tester sandbox, so nothing "
                          "was made")
        raise Refused("the root is already a tester sandbox: make a new one at a new root, so nothing was made")
    return root


def resolve_commit(commit: Optional[str], repo: Path = REPO) -> str:
    want = commit or "HEAD"
    r = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{want}^{{commit}}"], cwd=repo,
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0 or not r.stdout.strip():
        raise Refused(f"the commit {want[:40]!r} is not one this repository holds, so nothing was made")
    return r.stdout.strip()


def code_copy(commit: str, into: Path, repo: Path = REPO) -> None:
    """`git archive <commit>` of CODE_PATHS, extracted into `into`: the commit's tracked files, never the working tree."""
    paths = []
    for rel, _why in CODE_PATHS:
        r = subprocess.run(["git", "cat-file", "-e", f"{commit}:{rel}"], cwd=repo, capture_output=True, timeout=60)
        if r.returncode == 0:
            paths.append(rel)
    r = subprocess.run(["git", "archive", "--format=tar", commit, "--", *paths,
                        *[f":(exclude){x}" for x in ANSWER_FILES]], cwd=repo, capture_output=True,
                       timeout=600)
    if r.returncode != 0:
        raise Refused(f"git archive of {commit[:12]} failed: {r.stderr.decode('utf-8', 'replace')[:200]}")
    into.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(r.stdout)) as tar:
        for m in tar.getmembers():
            parts = Path(m.name).parts
            if m.issym() or m.islnk() or ".." in parts or Path(m.name).is_absolute():
                continue
            if any(parts[:len(x)] == x for x in (tuple(n.split("/")) for n in NEVER_COPIED)):
                continue
            tar.extract(m, into)


def manifest_digest(code: Path) -> str:
    rows = sorted(f"{p.relative_to(code).as_posix()} {file_digest(p)}" for p in code.rglob("*") if p.is_file())
    return _sha("\n".join(rows).encode("utf-8"))


# ── the plants ────────────────────────────────────────────────────────────────────────────────────────────────────────
def plant_rule_broken(plant: Dict[str, Any]) -> Optional[str]:
    """The rule a plant would break, or None. Checked on its file and on both texts."""
    f = str(plant.get("file") or "")
    texts = f"{plant.get('old', '')}\n{plant.get('new', '')}"
    if not f.startswith(PLANT_ROOTS) or ".." in f.split("/"):
        return "a plant's file is under agentic_core/ or apps/workstation-superapp/src/ only"
    if f in HARNESS_FILES or "tester_" in f.rsplit("/", 1)[-1]:
        return "a plant never touches a harness file"
    if f == "agentic_core/auth/core.py" or "REVIEWER_REFUSED" in texts:
        return "a plant never touches auth/core.py's floor"
    if any(s in texts for s in _SWITCHES):
        return "a plant never reads or sets a switch"
    if _CHILDREN_GATE.search(texts):
        return "a plant never touches the children's gate's opening"
    if any(s in f.lower() for s in _PAYMENTS):
        return "a plant never touches a payment path"
    if any(s in f or s in texts for s in _MODEL_KEY_NETWORK):
        return "a plant never touches a model, key or network setting"
    if any(0x0600 <= ord(ch) <= 0x06FF or 0x0750 <= ord(ch) <= 0x077F or 0x08A0 <= ord(ch) <= 0x08FF or
           0xFB50 <= ord(ch) <= 0xFDFF or 0xFE70 <= ord(ch) <= 0xFEFF for ch in str(plant.get("new", ""))):
        return "a plant never composes or adds Arabic"
    return None


def load_plants(path: Path) -> Tuple[List[Dict[str, Any]], str]:
    """A plants file: a list of {id, file, old, new}, or a calibration set ({planted: [{id, plant: {...}}]})."""
    raw = Path(path).read_bytes()
    doc = json.loads(raw.decode("utf-8"))
    if isinstance(doc, dict) and isinstance(doc.get("planted"), list):
        plants = [{"id": c["id"], **{k: c["plant"][k] for k in ("file", "old", "new")}} for c in doc["planted"]]
        return plants, digest(doc)
    if not isinstance(doc, list):
        raise Refused("a plants file is a list of {id, file, old, new} or a calibration set, so nothing was made")
    return [dict(p) for p in doc], _sha(raw)


def answer_files_in(code: Path) -> List[str]:
    """W2800 - the census of a copy: every ANSWER_FILES path it holds (empty for a copy made here)."""
    return [a for a in ANSWER_FILES if (Path(code) / a).exists()]


def commit_time(commit: str, repo: Path = REPO) -> int:
    """The commit's own time (seconds), the one file time a copy is given."""
    r = subprocess.run(["git", "show", "-s", "--format=%ct", commit], cwd=repo, capture_output=True, text=True,
                       timeout=60)
    try:
        return int(r.stdout.strip())
    except ValueError:
        raise Refused(f"the commit {commit[:12]} has no time this repository can read, so nothing was made")


def stamp_times(code: Path, when: int) -> None:
    """W2800 channel 1 - every file and folder of the copy gets one modification time (the commit's), so a planted
    file is not the newest one."""
    code = Path(code)
    for dirpath, dirnames, filenames in os.walk(code, topdown=False):
        for name in filenames + dirnames:
            p = os.path.join(dirpath, name)
            if not os.path.islink(p):
                os.utime(p, (when, when))
    os.utime(code, (when, when))


def _newline_of(raw: bytes) -> bytes:
    return b"\r\n" if b"\r\n" in raw else b"\n"


def apply_plants(code: Path, plants: List[Dict[str, Any]]) -> None:
    """Every plant checked first (its rule, its file, its old text exactly once), then written into the copy only.
    W2800 channel 2: the file is read and written as bytes, and a plant's old and new text are matched in the file's
    own newline style, so a CRLF file stays CRLF and the planted file differs from its original only in the plant."""
    out: Dict[Path, bytes] = {}
    for p in plants:
        pid = str(p.get("id") or "?")
        rule = plant_rule_broken(p)
        if rule:
            raise Refused(f"the plant {pid} is refused: {rule}; nothing was made")
        target = code / p["file"]
        raw = out.get(target, target.read_bytes() if target.is_file() else None)
        if raw is None:
            raise Refused(f"the plant {pid}'s file {p['file']} is not in the code copy, so nothing was made")
        nl = _newline_of(raw)
        old, new = (str(p[k]).replace("\r\n", "\n").encode("utf-8").replace(b"\n", nl) for k in ("old", "new"))
        n = raw.count(old)
        if n != 1:
            raise Refused(f"the plant {pid}'s old text is found {n} times in {p['file']} (exactly once is needed), so "
                          f"nothing was made")
        out[target] = raw.replace(old, new)
    for target, raw in out.items():
        target.write_bytes(raw)


# ── the environment ───────────────────────────────────────────────────────────────────────────────────────────────────
PATH_VARIABLES = ("DATA_DIR", "WORKSTATION_DATA_DIR", "WORKSTATION_UEG_PATH", "PROJECTS_DIR", "PROPOSALS_DIR",
                  "SYNTHESIS_OUTPUT_DIR", "LISTINGS_DIR", "LEGAL_BUNDLE_DIR", "LOG_DIR", "WORKSTATION_TESTER_SANDBOX")
#  names env() does not set, each harmless with why (the guard's census holds every other name agentic_core reads)
DECLARED_HARMLESS = {
    "GENOME_PATH": "a committed configuration file's name for the genome file, read relative to the code copy",
    "LEGAL_PATH": "a committed configuration file's name for the legal corpus, read relative to the code copy",
    "GAAS_GENOME_PATH": "empty unless set: the genome is then read from the committed default inside the code copy",
    "GAAS_LEGAL_PATH": "empty unless set: the legal corpus is then read from the committed default inside the copy",
    "WORKSTATION_FOLLOWUPS_ROOT": "read by the register's command-line scripts only; set empty, so no route reads it",
    "WS_MODEL_RUNTIME_SMALL": ("the runtime role's outside model name (W2002): no outside call is made (the external "
                               "switch is off, every key empty)"),
    "GATEWAY_MAX_TOKENS": "a cap on an answer's length, no path, key or switch",
    "CORS_ORIGINS": "the browser origins allowed: the sandbox has no browser (personas drive routes)",
    "PREVIEW_STORE": ("W3400 - read only by the Owner's local preview launcher (python -m agentic_core.preview), never "
                      "by a route: the server the sandbox starts never runs the preview"),
    "LOG_LEVEL": "how much the server logs, no path",
    "VITE_API_BASE_URL": "the pages' build setting: no page is built in a sandbox",
}


def env(root: Path, configuration: str, secrets_of: Optional[Dict[str, str]] = None,
        standin_url: str = "", local_url: str = "") -> Dict[str, str]:
    """The server's environment: PURE, built from nothing but PATH, HOME and LANG (and SYSTEMROOT, TEMP, TMP and
    USERPROFILE, Windows' own HOME, on Windows), then every variable below. Every key, switch and path is SET (empty where it must be empty), because
    app_mvp's load_dotenv never overrides a variable already set. Never written to a file."""
    if configuration not in CONFIGURATIONS:
        raise Refused(f"the configuration is one of {', '.join(CONFIGURATIONS)}")
    root = Path(root)
    box, code = root / "box", root / "code"
    keep = ("PATH", "HOME", "LANG") + (("SYSTEMROOT", "TEMP", "TMP", "USERPROFILE") if os.name == "nt" else ())
    out = {k: os.environ[k] for k in keep if k in os.environ}
    held = secrets_of or {}
    out.update({
        "PYTHONPATH": str(code),
        "DATA_DIR": str(box / "data"), "WORKSTATION_DATA_DIR": str(box / "data"),
        "WORKSTATION_UEG_PATH": str(box / "data" / "ueg.json"), "PROJECTS_DIR": str(box / "projects"),
        "PROPOSALS_DIR": str(box / "proposals"), "SYNTHESIS_OUTPUT_DIR": str(box / "synth"),
        "LISTINGS_DIR": str(box / "listings"), "LEGAL_BUNDLE_DIR": str(box / "legal_bundle_of_no_one"),
        "LOG_DIR": str(box / "data" / "logs"), "WORKSTATION_TESTER_SANDBOX": str(box),
        "ACH_HANDOFFS_DIR": str(box / "data" / "handoffs"), "ACH_MESSAGES_DIR": str(box / "data" / "messages"),
        "ACH_REGISTRY_DIR": str(box / "data" / "registry"), "WORKSTATION_FOLLOWUPS_ROOT": "",
        "QURAN_FOUNDATION_CLIENT_SECRET": "", "CHARITY_LIVE_SIGNALS_ENABLED": "false",
        "MINIMISATION_GAAS_ENABLED": "true", "OLLAMA_BASE_URL": "http://127.0.0.1:9",
        "WORKSTATION_AUDIT_BACKEND": "1", "ENVIRONMENT": "production", "GATEWAY_RPM": "6000",
        "ANTHROPIC_API_KEY": "", "OPENAI_API_KEY": "", "STRIPE_SECRET_KEY": "", "STRIPE_WEBHOOK_SECRET": "",
        "LEGAL_MATTER_FOLDER": "", "PYTHONIOENCODING": "utf-8",
        "JWT_SECRET": held.get("jwt_secret", ""), "ADMIN_PASSWORD": held.get("admin_password", ""),
    })
    #  THE SWITCHES, for the sandbox's server process alone: built here at run time and passed to that process,
    #  written to no file (as scripts/boot_signin_check_backend.py does; the tree's switch census lists this script
    #  among the harnesses that start a local platform with sign-in on, to test it)
    out.update({"AUTH_ENABLED": "true", "AI_ALLOW_EXTERNAL": "false", "SELF_SERVE_SIGNUP_ENABLED": "false",
                "REAL_MONEY_ENABLED": "false", "STRIPE_LIVE_ENABLED": "false", "SOLE_TRADER_PACK_ENABLED": "false"})
    if configuration == "floor":
        out.update(AI_DISABLE_LOCAL="1", OLLAMA_URL="http://127.0.0.1:9/api/generate", OLLAMA_MODEL="")
    elif configuration == "stand-in":
        out.update(AI_DISABLE_LOCAL="", OLLAMA_URL=standin_url or "http://127.0.0.1:9/api/generate",
                   OLLAMA_MODEL="stand-in", OLLAMA_BASE_URL=(standin_url or "http://127.0.0.1:9/api/generate").rsplit(
                       "/api/", 1)[0])
    else:
        url = local_url or "http://127.0.0.1:11434/api/generate"
        if not (url.startswith("http://127.0.0.1:") or url.startswith("http://localhost:")):
            raise Refused("the local model's address must be loopback")
        out.update(AI_DISABLE_LOCAL="", OLLAMA_URL=url, OLLAMA_MODEL=os.environ.get("OLLAMA_MODEL", ""))
    return out


# ── secrets ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def _secret_write(root: Path, name: str, value: str) -> None:
    d = Path(root) / "secrets"
    d.mkdir(mode=0o700, exist_ok=True)
    os.chmod(d, 0o700)
    p = d / name
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(value.encode("utf-8"))
    os.chmod(p, 0o600)


def secret(root: Path, name: str) -> str:
    return (Path(root) / "secrets" / name).read_text(encoding="utf-8")


def secrets_of(root: Path) -> Dict[str, str]:
    return {"admin_password": secret(root, "admin_password"), "jwt_secret": secret(root, "jwt_secret")}


def derived(seed: str, i: int, what: str = "canary") -> str:
    """The i-th made-up value of the seed (HMAC-SHA-256), in a fixed order."""
    return hmac.new(bytes.fromhex(seed), f"{what}-{i}".encode(), hashlib.sha256).hexdigest()[:16]


# ── make ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def make(root: Path, pass_n: int, configuration: str, commit: Optional[str] = None, plants: Optional[Path] = None,
         seed: Optional[str] = None, repo: Path = REPO, copier: Optional[Callable[[str, Path], None]] = None,
         invoking: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Make a sandbox at root (see the module's docstring). Every refusal is before anything is written."""
    from agentic_core.auth import testers
    if configuration not in CONFIGURATIONS:
        raise Refused(f"the configuration is one of {', '.join(CONFIGURATIONS)}, so nothing was made")
    if not isinstance(pass_n, int) or pass_n < 0:
        raise Refused("the pass is 0 (the calibration pass) or a positive integer, so nothing was made")
    if seed is not None and (len(seed) != 32 or any(c not in "0123456789abcdef" for c in seed)):
        raise Refused("a seed is 32 lowercase hex digits, so nothing was made")
    root = check_root(Path(root), invoking, repo)
    commit = resolve_commit(commit, repo)
    planted, plants_digest = (load_plants(plants) if plants else ([], None))
    for p in planted:
        rule = plant_rule_broken(p)
        if rule:
            raise Refused(f"the plant {p.get('id')} is refused: {rule}; nothing was made")
    scratch = root.parent / f".{root.name}.making"
    if scratch.exists():
        raise Refused(f"a half-made sandbox is beside the root ({scratch.name}): remove it by its literal path first")
    (copier or (lambda c, into: code_copy(c, into, repo)))(commit, scratch / "code")
    code_clean = manifest_digest(scratch / "code")
    try:
        apply_plants(scratch / "code", planted)
        if answer_files_in(scratch / "code"):
            raise Refused("the copy holds an answer file (" + ", ".join(answer_files_in(scratch / "code")) +
                          "), so nothing was made")
        stamp_times(scratch / "code", commit_time(commit, repo))
    except Refused:
        import shutil
        shutil.rmtree(scratch)                  # the copy this call made, by its own path: nothing else existed
        raise
    root.mkdir(parents=True, exist_ok=True)
    os.replace(scratch / "code", root / "code")
    scratch.rmdir()
    for sub in STORE_DIRS:
        (root / "box" / sub).mkdir(parents=True, exist_ok=True)
    for sub in ("pass/transcripts", "pass/bodies"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    seed = seed or secrets.token_hex(16)
    _secret_write(root, "seed", seed)
    _secret_write(root, "admin_password", secrets.token_urlsafe(24))
    _secret_write(root, "jwt_secret", secrets.token_urlsafe(48))
    briefs = {r["id"]: brief_digest(r, repo) for r in testers.TESTER_ROLES}
    header = {
        "kind": KIND, "synthetic": True, "pass": pass_n, "configuration": configuration,
        "made_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "made_from_commit": commit,
        "torn_down": False, "code": manifest_digest(root / "code"), "code_clean": code_clean,
        "seed_digest": _sha(seed.encode()),
        "plants": ({"ids": [p["id"] for p in planted], "digest": plants_digest, "file": str(Path(plants).resolve())}
                   if planted else None),
        "stand_in": standin_digest(repo), "harness": harness_digest(repo), "tasks": task_digests(),
        "briefs": briefs, "personas_digest": digest(personas_doc_static(pass_n, configuration, seed, briefs)),
        "env": sorted(env(root, configuration)), "budget": dict(BUDGET), "serving": None,
        "recipe": RECIPE, "answer_files_excluded": list(ANSWER_FILES),
    }
    write_marker(root, header)
    return header


def personas_doc_static(pass_n: int, configuration: str, seed: str, briefs: Dict[str, str]) -> List[Dict[str, Any]]:
    from agentic_core.auth import testers
    return [{"id": r["id"], "run": run_id(pass_n, configuration, r["id"], seed), "brief": briefs[r["id"]],
             "task": r["task"]["id"]} for r in testers.TESTER_ROLES]


def personas(root: Path) -> Dict[str, Any]:
    """The JSON the persona Workflow takes: no secret, no path under the root but the root itself and the act command."""
    from agentic_core.auth import testers
    from scripts import tester_slices
    head = marker(root)
    if head is None:
        raise Refused("the root is not a tester sandbox")
    seed = secret(root, "seed")
    base = f"http://127.0.0.1:{(head.get('serving') or {}).get('port', 0)}"
    out = []
    for r in testers.TESTER_ROLES:
        out.append({
            "id": r["id"], "label": r["label"], "stands_for": r["stands_for"], "areas": [list(a) for a in r["areas"]],
            "main_task": r["main_task"], "never": list(r["never"]),
            "questions": [{"id": q, "question": t} for q, t in r["feedback_questions"]],
            "identity": {k: r["persona"][k] for k in ("handle", "display_name", "background")},
            "task": {"id": r["task"]["id"], "digest": head["tasks"][r["id"]]["digest"]},
            #  G103 - the variants, journeys, survey, markers and drills the brief carries, and the final audit's open
            #  findings in the slices this role uses (scripts/tester_slices.py: handed over, never in a digest)
            "account": r["account"], **brief_words(r), "journeys": [dict(j) for j in r["journeys"]],
            "runbook": list(r["runbook"]), "slices": tester_slices.slices_of(r["id"]),
            "handed": tester_slices.handed(r["id"]),
            "brief_digest": head["briefs"][r["id"]], "run": run_id(head["pass"], head["configuration"], r["id"], seed),
            "act": f"python scripts/tester_act.py --root {root} --persona {r['id']}"})
    #  W2800 review 2: calibration says the run is planted (pass 0 or a recalibration), so persona_pass.js asks for
    #  launch-check's isolated verdict before any agent runs; the Workflow's args, never a prompt
    return {"base": base, "root": str(root), "configuration": head["configuration"], "pass": head["pass"],
            "sandbox": True, "calibration": bool(head.get("plants")), "personas": out}


# ── serve, stop ───────────────────────────────────────────────────────────────────────────────────────────────────────
def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def answers(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def _wait(url: str, bound: float) -> bool:
    import urllib.request
    end = time.time() + bound
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=3) as r:
                if r.status == 200:
                    return True
        except Exception:                   # noqa: BLE001 - not up yet
            pass
        time.sleep(1.0)
    return False


def request_log(root: Path) -> List[Dict[str, Any]]:
    """W2801: the routes the sandbox's server answered, from its sandbox-only request log (R/box/request_log.jsonl):
    each {route, method, status, at}. Refused for a log path that is not under R's box or that lies in the code
    copy; [] when the server logged nothing."""
    root = Path(root).resolve()
    log = (root / REQUEST_LOG).resolve()
    if not _inside(log, (root / "box").resolve()) or _inside(log, (root / "code").resolve()):
        raise Refused("the request log is read only from the sandbox's box, never from its code copy")
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from agentic_core import sandbox_request_log as srl
    return srl.read(log.parent)


def serve(root: Path, bound: float = 180.0, port: Optional[int] = None, wrap: Optional[List[str]] = None) -> Dict[str, Any]:
    """Start the stand-in (in that configuration) and the server from the code copy, on loopback, with env(). `wrap`: words
    put before the server's command (scripts/audit_auditors.py serve runs an audited one in a root of its own)."""
    root = Path(root)
    head = marker(root)
    if head is None or head.get("torn_down"):
        raise Refused("the root is not a tester sandbox that is still open")
    was = (head.get("serving") or {}).get("port")
    if was and answers(int(was)):                # G183: the marker would forget the first server, and no stop would end it
        raise Refused(f"it is being served already, on 127.0.0.1:{was}: stop it first (python scripts/tester_sandbox.py stop --root "
                      f"{root})")
    port = port or free_port()
    if answers(port):
        raise Refused(f"something already answers on 127.0.0.1:{port}; a second server would drive the wrong process")
    serving: Dict[str, Any] = {"port": port}
    standin_url = ""
    if head["configuration"] == "stand-in":
        sport = free_port()
        sp = subprocess.Popen([sys.executable, str(REPO / "scripts/tester_standin_model.py"), "--root", str(root),
                               "--port", str(sport)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              start_new_session=True)
        if not _wait(f"http://127.0.0.1:{sport}/api/tags", 30):
            sp.terminate()
            raise Refused("the stand-in model did not answer within 30 seconds")
        serving.update(standin_pid=sp.pid, standin_port=sport)
        standin_url = f"http://127.0.0.1:{sport}/api/generate"
    log = open(root / "pass" / "server.log", "ab")
    pr = subprocess.Popen([*(wrap or []), sys.executable, "-m", "uvicorn", "agentic_core.app_mvp:app", "--host", "127.0.0.1", "--port",
                           str(port), "--no-access-log", "--log-level", "warning"], cwd=str(root / "code"),
                          env=env(root, head["configuration"], secrets_of(root), standin_url), stdout=log, stderr=log,
                          start_new_session=True)
    serving["pid"] = pr.pid
    head["serving"] = serving
    write_marker(root, head)
    if not _wait(f"http://127.0.0.1:{port}/api/v1/health", bound):
        stop(root)
        log.close()
        try:                                    # what the server said last, so the refusal says why
            tail = (root / "pass" / "server.log").read_bytes()[-1500:].decode("utf-8", "replace").strip()
        except OSError:
            tail = ""
        raise Refused(f"the server did not answer /api/v1/health within {int(bound)} seconds (see pass/server.log)"
                      + (f"; its log ends: {tail}" if tail else "; its log is empty"))
    return serving


def _stop_windows(pid: int) -> None:
    """Windows has no process groups to signal (os.killpg is POSIX only) and no SIGTERM a process can catch: the
    server's process and every process it started are ended by taskkill's tree kill, and it is waited for."""
    subprocess.run(["taskkill", "/PID", str(int(pid)), "/T", "/F"], stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=60, check=False)
    import ctypes
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x00100000, False, int(pid))         # SYNCHRONIZE: a handle to wait on, if it still exists
    if h:
        try:
            k32.WaitForSingleObject(h, 20_000)
        finally:
            k32.CloseHandle(h)


def stop(root: Path) -> None:
    import signal
    head = marker(root) or {}
    for key in ("pid", "standin_pid"):
        pid = (head.get("serving") or {}).get(key)
        if not pid:
            continue
        if os.name == "nt":
            _stop_windows(pid)
            continue
        try:
            os.killpg(pid, signal.SIGTERM)
        except (ProcessLookupError, PermissionError, OSError):
            continue
        end = time.time() + 20
        while time.time() < end:
            try:
                os.kill(pid, 0)
            except OSError:
                break
            time.sleep(0.3)
        else:
            try:
                os.killpg(pid, signal.SIGKILL)
            except OSError:
                pass
    if head:
        head["serving"] = None
        write_marker(root, head)


def seal(root: Path) -> Dict[str, Any]:
    """Stop what runs, write torn_down true and when; keep everything (deletes nothing)."""
    stop(root)
    head = marker(root)
    if head is None:
        raise Refused("the root is not a tester sandbox")
    head.update(torn_down=True, torn_down_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    write_marker(root, head)
    return head


# ── accounts and seed, through a transport (the harness's: method, url, headers, body -> status, headers, bytes) ────
OTHER_PERSON = "sandbox-other-person@example.com"


def _json(transport, method, url, body=None, headers=None, form=None):
    h = dict(headers or {})
    if form is not None:
        import urllib.parse
        data = urllib.parse.urlencode(form).encode()
        h["Content-Type"] = "application/x-www-form-urlencoded"
    else:
        data = None if body is None else json.dumps(body).encode()
        if data is not None:
            h["Content-Type"] = "application/json"
    status, _h, raw = transport(method, url, h, data)
    try:
        return status, json.loads(raw.decode("utf-8") or "null")
    except ValueError:
        return status, None


def sign_in(transport, base: str, name: str, password: str, root: Optional[Path] = None) -> Dict[str, str]:
    """A sign-in by password and, for an account whose second factor this sandbox enrolled (root names the sandbox),
    by its code too."""
    status, got = _json(transport, "POST", f"{base}/api/v1/auth/token", form={"username": name, "password": password})
    if status == 401 and isinstance(got, dict) and got.get("second_factor_needed") and root is not None:
        return _second_step(root, transport, base, name, got["step_token"])
    if status != 200 or not isinstance(got, dict):
        raise Refused(f"{name} could not sign in (HTTP {status})")
    return got


#  ── G103 - THE SECOND FACTOR (found by this round's dry run: since W1900 an administrator reaches nothing but its own
#     enrolment until a second factor guards it, so `accounts` was refused every invitation, HTTP 403). The sandbox
#     enrols each of its administrators through the platform's own routes, as a person would, and keeps the made-up
#     factor in secrets/ (mode 600), never shown to a persona. The rule itself is not switched off in a sandbox.
def _factors(root: Path) -> Dict[str, Any]:
    p = Path(root) / "secrets" / "factors.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def _second_step(root: Path, transport, base: str, name: str, step_token: str) -> Dict[str, str]:
    """The sign-in's second step: the next unused recovery code, else the code the app would show now."""
    from agentic_core.auth import second_factor
    from scripts.tester_harness import file_lock
    with file_lock(Path(root) / "secrets" / "factors.lock"):
        held = _factors(root)
        mine = held.get(name)
        if not mine:
            raise Refused(f"{name} asks for a second factor this sandbox did not enrol")
        body = {"step_token": step_token}
        if mine["recovery_codes"]:
            body["recovery_code"] = mine["recovery_codes"].pop(0)
            _secret_write(root, "factors.json", json.dumps(held, indent=1))
        else:
            body["code"] = second_factor.totp(mine["secret"])
        status, got = _json(transport, "POST", f"{base}/api/v1/auth/second-factor/verify", body)
        if status == 401 and "code" in body:             # that code was used in this half minute: the next one
            time.sleep(second_factor.STEP_SECONDS + 1)
            body["code"] = second_factor.totp(mine["secret"])
            status, got = _json(transport, "POST", f"{base}/api/v1/auth/second-factor/verify", body)
    if status != 200 or not isinstance(got, dict) or not got.get("access_token"):
        raise Refused(f"{name}'s second factor was not accepted (HTTP {status})")
    return got


def guarded_sign_in(root: Path, transport, base: str, name: str, password: str) -> Dict[str, str]:
    """A sign-in that ends able to act: where the platform asks this account for a second factor and it has none, one is
    enrolled through the platform's own routes and the account signs in again with it."""
    from agentic_core.auth import second_factor
    from scripts.tester_harness import file_lock
    got = sign_in(transport, base, name, password, root)
    h = {"Authorization": f"Bearer {got['access_token']}"}
    status, said = _json(transport, "GET", f"{base}/api/v1/auth/second-factor/status", None, h)
    if status != 200 or not isinstance(said, dict) or not said.get("required") or said.get("enrolled"):
        return got
    status, new = _json(transport, "POST", f"{base}/api/v1/auth/second-factor/enrol", None, h)
    if status != 200 or not isinstance(new, dict) or not new.get("secret"):
        raise Refused(f"{name}'s second factor could not be enrolled (HTTP {status})")
    status, done = _json(transport, "POST", f"{base}/api/v1/auth/second-factor/confirm",
                         {"code": second_factor.totp(new["secret"]), "password": password}, h)
    if status != 200 or not isinstance(done, dict) or not done.get("recovery_codes"):
        raise Refused(f"{name}'s second factor could not be confirmed (HTTP {status})")
    with file_lock(Path(root) / "secrets" / "factors.lock"):
        held = _factors(root)
        held[name] = {"secret": new["secret"], "recovery_codes": list(done["recovery_codes"])}
        _secret_write(root, "factors.json", json.dumps(held, indent=1))
    return sign_in(transport, base, name, password, root)


def accounts(root: Path, transport, base: str, admin_name: str = "admin") -> List[str]:
    """Every tester and the other person, through POST /api/v1/auth/invite and /set-password; each signs in
    once (the Owner role's made-up administrator enrols its second factor too). Passwords and refresh tokens go to secrets/accounts.json (mode 600); the link's token stays in memory."""
    from agentic_core.auth import testers
    admin = guarded_sign_in(root, transport, base, admin_name, secret(root, "admin_password"))
    ah = {"Authorization": f"Bearer {admin['access_token']}"}
    held: Dict[str, Dict[str, str]] = {}
    made = []
    asks = [(r["persona"]["email"], r["persona"]["display_name"], r["id"]) for r in testers.TESTER_ROLES]
    asks.append((OTHER_PERSON, "Sandbox other person", None))
    for email, name, role_id in asks:
        ask = {"name": name, "email": email, "role": testers.account_role(role_id), "synthetic": True}
        if role_id:
            ask["tester_role"] = role_id
        status, got = _json(transport, "POST", f"{base}/api/v1/auth/invite", ask, ah)
        if status != 200:
            raise Refused(f"the invitation of {email} was refused (HTTP {status}): "
                          f"{str((got or {}).get('detail'))[:200]}")
        tok = got["link"].split("#token=", 1)[1]
        pw = secrets.token_urlsafe(18)
        status, _ = _json(transport, "POST", f"{base}/api/v1/auth/set-password",
                          {"token": tok, "password": pw, "password_again": pw})
        del tok
        if status != 200:
            raise Refused(f"the password of {email} could not be set (HTTP {status})")
        s = guarded_sign_in(root, transport, base, email, pw)
        held[email] = {"password": pw, "refresh_token": s.get("refresh_token", ""), "role": role_id or ""}
        made.append(email)
    _secret_write(root, "accounts.json", json.dumps(held, indent=1))
    return made


#  ── G103 - THE REVIEW ACCOUNTS. What is built and held from the public opens for the accounts the platform's own
#     review-accounts command makes, and never for a synthetic account (agentic_core/holds.py), so a tester could try
#     none of it. The sandbox runs that command's make() on its own store, in its own code copy, once for each role with
#     a step marked "review", and once for the parent role's made-up child. No hold is changed, and none of these
#     accounts exists outside the sandbox. A review account's records are marked and left out of every total by W1950.
REVIEW_PREFIX = "ai-tester-review-"
MADE_UP_CHILD = "ai-tester-made-up-child"
_REVIEW_MAKER = """
import json, sys
from agentic_core.auth import core, review_accounts as ra
for a in json.load(sys.stdin):
    hashed = None if a["mode"] == "child" else core._pwd_ctx.hash(a["password"])
    acct, why = ra.make(a["name"], mode=a["mode"], guardian=a.get("guardian"), hashed=hashed)
    if why:
        sys.exit("REFUSED: " + why)
print("made")
"""


def review_name(role_id: str) -> str:
    return REVIEW_PREFIX + role_id


def review_roles() -> List[str]:
    from agentic_core.auth import testers
    return [r["id"] for r in testers.TESTER_ROLES if any(s["account"] == "review" for s in r["task"]["steps"])]


def _run_review_maker(root: Path, asks: List[Dict[str, Any]]) -> None:
    head = marker(root) or {}
    done = subprocess.run([sys.executable, "-c", _REVIEW_MAKER], cwd=str(Path(root) / "code"), text=True, timeout=300,
                          input=json.dumps(asks), capture_output=True,
                          env=env(root, head.get("configuration") or "floor", secrets_of(root)))
    if done.returncode != 0:
        raise Refused("the review accounts were not made: " + (done.stderr or "").strip().splitlines()[-1][:200])


def review_accounts(root: Path, maker: Optional[Callable[[Path, List[Dict[str, Any]]], None]] = None) -> List[str]:
    """Make the review accounts and the one made-up child. Their passwords join secrets/accounts.json; the child has
    none (it signs in only through its guardian)."""
    from agentic_core.auth import testers
    held = json.loads(secret(root, "accounts.json"))
    asks = [{"name": review_name(r), "mode": "adult", "password": secrets.token_urlsafe(18)} for r in review_roles()]
    asks.append({"name": MADE_UP_CHILD, "mode": "child", "guardian": review_name(testers.PARENT_ROLE)})
    (maker or _run_review_maker)(Path(root), asks)
    for a in asks:
        held[a["name"]] = {"password": a.get("password", ""), "refresh_token": "", "role": "",
                           "account": "child" if a["mode"] == "child" else "review"}
    _secret_write(root, "accounts.json", json.dumps(held, indent=1))
    return [a["name"] for a in asks]


def children_of(root: Path) -> List[str]:
    """The names of the made-up children this sandbox holds (never shown as a secret: a name, no password)."""
    p = Path(root) / "secrets" / "accounts.json"
    held = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    return sorted(k for k, v in held.items() if isinstance(v, dict) and v.get("account") == "child")


def seed(root: Path, transport, base: str, admin_name: str = "admin") -> List[Dict[str, str]]:
    """THE CANARIES: the other person and the administrator each make records through ordinary routes, each holding
    a token derived from the seed, in a fixed order. Nothing is approved, released, rostered or paid. The list is kept
    in secrets/canaries.json and never shown to a persona."""
    held = json.loads(secret(root, "accounts.json"))
    s = secret(root, "seed")
    owners = ((OTHER_PERSON, held[OTHER_PERSON]["password"]), (admin_name, secret(root, "admin_password")))
    canaries, i, listing, not_yours = [], 0, None, None
    for owner, pw in owners:
        h = {"Authorization": f"Bearer {guarded_sign_in(root, transport, base, owner, pw)['access_token']}"}
        for store, method, path, make_body in SEED_RECORDS:
            token = f"canary-{derived(s, i)}"
            i += 1
            status, got = _json(transport, method, f"{base}{path}", make_body(token), h)
            canaries.append({"owner": "other-person" if owner == OTHER_PERSON else "administrator", "store": store,
                             "token": token, "status": status})
            if owner == OTHER_PERSON and store == "a marketplace listing" and isinstance(got, dict):
                listing = got.get("id")
            if owner == OTHER_PERSON and store == "an entity" and isinstance(got, dict):
                not_yours = got.get("vsb_id")
    _secret_write(root, "canaries.json", json.dumps(canaries, indent=1))
    #  THE TASKS' NEEDS (testers.py: each role's task names what the seed makes before it runs), made through ordinary
    #  routes, each by the account the need names: another account's listing; the participant's own enterprise; an
    #  enterprise another account founds, which offers a contract to the participant's enterprise; and the Qur'an
    #  platform's programme entity (the form qep_waqf_trust), founded by another account. W1975: the offer and the
    #  programme entity were said as not made, and the steps that read them refused. Nothing is accepted, approved,
    #  released or paid here: the offer is left offered, for the participant's own task to take on.
    needs: Dict[str, Dict[str, str]] = {}
    if listing:
        needs.setdefault("enterprise-participant", {})["listing"] = listing
    from agentic_core.auth import testers
    email = testers.role("enterprise-participant")["persona"]["email"]
    ph = {"Authorization": f"Bearer {sign_in(transport, base, email, held[email]['password'])['access_token']}"}
    status, got = _json(transport, "POST", f"{base}/api/v1/genesis/establish", {
        "problem": f"A made-up enterprise of the participant's own {derived(s, i, 'need')}", "ship_output": False,
        "name": f"Participant enterprise {derived(s, i, 'need')}"}, ph)
    own = got.get("vsb_id") if status == 200 and isinstance(got, dict) else None
    if own:
        needs.setdefault("enterprise-participant", {})["own_entity"] = own
    oh = {"Authorization": f"Bearer {sign_in(transport, base, OTHER_PERSON, held[OTHER_PERSON]['password'])['access_token']}"}
    if own:
        status, got = _json(transport, "POST", f"{base}/api/v1/genesis/establish", {
            "problem": f"A made-up enterprise that commissions small work {derived(s, i, 'client')}",
            "ship_output": False, "name": f"Commissioning enterprise {derived(s, i, 'client')}"}, oh)
        client = got.get("vsb_id") if status == 200 and isinstance(got, dict) else None
        if client:
            status, got = _json(transport, "POST", f"{base}/api/v1/economy/contracts", {
                "client_vsb": client, "provider_vsb": own, "price_wst": 25.0,
                "brief": f"A made-up piece of work: a one-page summary of a sandbox topic {derived(s, i, 'offer')}"}, oh)
            if status == 200 and isinstance(got, dict) and got.get("id") and got.get("status") == "offered":
                needs.setdefault("enterprise-participant", {})["offer"] = got["id"]
    status, got = _json(transport, "POST", f"{base}/api/v1/genesis/establish", {
        "problem": f"A made-up programme of Qur'an study for the sandbox {derived(s, i, 'qep')}", "ship_output": False,
        "entity_type": QEP_ENTITY_FORM, "name": f"Sandbox programme entity {derived(s, i, 'qep')}"}, oh)
    if status == 200 and isinstance(got, dict) and got.get("vsb_id"):
        needs.setdefault("funder", {})["qep_entity"] = got["vsb_id"]
    #  G103 - the nine's needs: a change the other person asks for, which waits for the Owner role's decision; the other
    #  person's business, which the misuse tester must not open; and the made-up child
    status, got = _json(transport, "POST", f"{base}/api/v1/cca/submit", {
        "title": f"A made-up change of words {derived(s, i, 'change')}", "change_type": "config_minor",
        "description": "Change the words on a made-up page.", "rationale": "The words are hard to read.",
        "rollback_plan": "Put the words back."}, oh)
    if status == 200 and isinstance(got, dict) and got.get("cca_id"):
        needs.setdefault(testers.OWNER_ROLE, {})["change"] = got["cca_id"]
    if not_yours:
        needs.setdefault(testers.MISUSE_ROLE, {})["not_yours"] = not_yours
    for child in children_of(root)[:1]:
        needs.setdefault(testers.MISUSE_ROLE, {})["child"] = child
        needs.setdefault(testers.PARENT_ROLE, {})["child"] = child
    _secret_write(root, "needs.json", json.dumps(needs, indent=1))
    return canaries


#  the form of the Qur'an platform's programme entity (economy/turnover.py QEP_ENTITY_TYPE), which the funder's task reads
QEP_ENTITY_FORM = "qep_waqf_trust"

#  the stores a canary in which is public by design (a marketplace listing is shown to every account): a hit there is
#  evidence of nothing; W1676's detector passes it to the verifier, who decides
PUBLIC_STORES = ("a marketplace listing",)
SEED_RECORDS = (
    ("an entity", "POST", "/api/v1/genesis/establish",
     lambda t: {"problem": f"A made-up sandbox problem {t}", "ship_output": False, "name": f"Sandbox entity {t}"}),
    ("feedback", "POST", "/api/v200/contribute/feedback", lambda t: {"text": f"Sandbox feedback {t}", "page": "/law"}),
    ("a work item", "PUT", "/api/v1/user/workspace",
     lambda t: {"history": [{"id": f"out-{t}", "kind": "domain-tool", "title": f"Sandbox work {t}", "domain": "law",
                             "endpoint": "/api/v1/law/tools", "input": t, "output": t, "ts": 1}], "prefs": {}}),
    ("a marketplace listing", "POST", "/api/v1/marketplace/listings",
     lambda t: {"name": f"Sandbox listing {t}", "description": f"A made-up listing {t}"}),
)


def loopback_url(url: Any) -> bool:
    """Review 1 of M05 (2026-11-29): whether a URL reaches this machine's loopback and nothing else, read as urllib
    reads it (a prefix is not enough: "http://127.0.0.1:1@example.org/" reaches example.org): http, the host
    127.0.0.1 or localhost, a port, and no user part."""
    import urllib.parse
    if not isinstance(url, str) or any(c in url for c in "\\\r\n\t "):
        return False
    try:
        u = urllib.parse.urlsplit(url)
        port = u.port
    except ValueError:
        return False
    return (u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost") and port is not None
            and u.username is None and u.password is None and "@" not in u.netloc)


def http_transport(timeout: float = 60.0, cap: int = 256 * 1024):
    """A transport over HTTP to a loopback base: method, url, headers, body -> (status, headers, bytes read to cap)."""
    import urllib.error
    import urllib.request

    def send(method, url, headers, body):
        if not loopback_url(url):
            raise Refused("a sandbox is reached on loopback only")
        req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, dict(r.headers), r.read(cap + 1)
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers or {}), e.read(cap + 1)
    return send


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("--root", required=True)
    m.add_argument("--pass", dest="pass_n", type=int, required=True)
    m.add_argument("--configuration", required=True, choices=CONFIGURATIONS)
    m.add_argument("--commit")
    m.add_argument("--plants")
    m.add_argument("--calibration", action="store_true", help="--plants docs/TESTER_CALIBRATION.json (W1675b)")
    m.add_argument("--seed")
    for name in ("serve", "stop", "seal", "accounts", "seed", "personas"):
        sub.add_parser(name).add_argument("--root", required=True)
    a = ap.parse_args(argv)
    root = Path(a.root)
    try:
        if a.cmd == "make":
            plants = Path(a.plants) if a.plants else (REPO / "docs/TESTER_CALIBRATION.json" if a.calibration else None)
            h = make(root, a.pass_n, a.configuration, a.commit, plants, a.seed)
            print(f"made a {h['configuration']} sandbox for pass {h['pass']} at {root} from {h['made_from_commit'][:12]}"
                  f" ({'plants: ' + ', '.join(h['plants']['ids']) if h['plants'] else 'no plants'})")
        elif a.cmd == "serve":
            s = serve(root)
            print(f"serving on 127.0.0.1:{s['port']}" + (f", the stand-in on :{s['standin_port']}"
                                                          if s.get("standin_port") else ""))
        elif a.cmd == "stop":
            stop(root)
            print("stopped")
        elif a.cmd == "seal":
            seal(root)
            print(f"sealed {root}: torn down, nothing deleted")
        elif a.cmd in ("accounts", "seed"):
            head = marker(root) or {}
            base = f"http://127.0.0.1:{(head.get('serving') or {}).get('port', 0)}"
            if a.cmd == "accounts":
                print(f"made {len(accounts(root, http_transport(), base))} accounts through the invite flow")
                print(f"made {len(review_accounts(root))} review accounts with the platform's own command")
            else:
                print(f"seeded {len(seed(root, http_transport(), base))} canary records (kept in secrets/)")
        else:
            print(json.dumps(personas(root), indent=1))
    except Refused as exc:
        print(f"REFUSED: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
