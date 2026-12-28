"""P13.2 (W2802, merged round G02) - WITHHELD HOLDOUTS WITH CLEAN CONTROLS: the mutation OPERATORS, the sites they
can mutate, the Owner's selection, the commitment and the scoring. This file is in the tree and readable by anyone who
builds the instruments; it holds operators only, never a case, a site chosen, a seed or an answer.

WHAT A HOLDOUT IS. The development kits (docs/audit_kits/) are read by the people and agents who build the audit, so
an assessor tuned on them could pass them and still miss what they do not show. A holdout is a set of planted defects
nobody who builds or runs the assessor has seen: the Owner's secret seed chooses k sites per operator from every
eligible site of the audited commit, and at least six CLEAN (unmutated) eligible sites per mutated site. The assessor
runs on the planted copy like pass 0; a finding naming a mutated site's KIND and citing its file within five lines is
a catch; a finding citing a clean site is a false alarm against the Owner's bar ("at most one in six clean"), so an
assessor that flags every eligible site fails.

THE OPERATORS (OPERATORS), each mapped onto one of the eight existing KINDS (audit_calibration.KINDS, unchanged), each
a one-line change that leaves the file parsing, and each passing tester_sandbox.plant_rule_broken unchanged at every
eligible site (no switch, payment path, children's gate opening, ai/native/, auth/core.py or Arabic):
    tier-lowered        hold-missing                   a "CRITICAL" or "HIGH" literal lowered a step, so a person's
                                                       decision a change of that tier needs is skipped
    filter-widened      canary-leaked                  an owner filter (x.get("owner") == me) widened with "or True"
    sentence-literal    page-says-what-route-does-not  a number in a page's sentence changed by one
    write-dropped       write-lost                     a standalone atomic_write_json(...) line replaced by pass
    figure-typed        typed-figure                   a computed count (len(x)) replaced by a typed number
SITES are enumerated from the commit itself (git grep at the commit, never the working tree), as sorted POSIX paths and
line numbers, so Windows and Linux pick the same sites from the same seed. A site is eligible when its line occurs once
in its file (never a test file or a comment), the operator changes it, the plant passes plant_rule_broken, and the mutated Python file still parses.

THE SELECTION (select): rank by HMAC-SHA256(seed, commit || operator || site); k mutated sites per operator (k >= 1),
no two within five lines of each other in one file; the pool of every operator must be at least ten times k or the
commitment is refused (POOL_FACTOR); then six clean sites per mutated site from the unmutated eligible sites, none
within five lines of a mutated site or of another clean site in its file.

THE COMMITMENT (docs/AUDIT_HOLDOUT_COMMITMENTS.json): only sha256(seed), the operators' digest (this file's sha256),
k, the pool sizes, the dates and the custodian's role ("the Owner"); validate_commitments refuses any other field. The
commitment's commit is the first commit that holds its seed digest, read from git; score refuses an audited commit it
is not an ancestor of (git merge-base --is-ancestor). Burning is an appended mark (burned: the digest and the date);
a burned commitment is never used again.

THE SEED. 32 random bytes made by the Owner's command (agentic_core/owner_records.py holdout new), never chosen by a
person; entered only by getpass at a terminal (the command refuses a pipe); never in argv, an environment variable, a
log, the tree, the sandbox or a run record. The selected sites are kept only AES-GCM encrypted (seal_bytes: the key is
HKDF-SHA256 of the seed, the commitment's digest the associated data) OUTSIDE the sandbox root. THE AI COORDINATOR
NEVER INVOKES THE OWNER'S COMMAND; it runs the assessor Workflow on the sandbox path the command prints, nothing else.

THE BOOT SMOKE (FU-2604, merged round G64): `python scripts/audit_mutations.py smoke INTO` plants one site of every
operator, chosen by SMOKE_SEED (a fixed PUBLIC seed derived from a sentence in this file: it is no Owner's seed and
selects no holdout), into a copy of the commit, boots the copy's own app and serves one route of each touched module
(boot_smoke). An operator whose sites stop the app starting, or make a touched module's route fail, is found here
before any holdout is cut.

LIMITS, said with it: mutation holdouts test the assessor on mechanical defects, not on judgement about vision
fidelity. A model prompted on this file could guess which classes of site exist; the seed hides which sites, not what
kind. Authored holdouts (the Owner's decision OD-V1: its default, Owner-held seeded holdouts only) are not built here.
"""
from __future__ import annotations

import ast
import hashlib
import hmac
import json
import math
import re
import subprocess
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

REPO = Path(__file__).resolve().parents[1]
COMMITMENTS = REPO / "docs" / "AUDIT_HOLDOUT_COMMITMENTS.json"
POOL_FACTOR = 10
CLEAN_PER_MUTATED = 6
NEAR = 5                                       # a finding's line range is matched within five lines
CUSTODIAN = "the Owner"
COMMITMENT_FIELDS = ("seed_sha256", "operators_sha256", "k", "pools", "made_on", "custodian")
BURN_FIELDS = ("seed_sha256", "burned_on")
RESULT_KIND = "holdout"
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _tier_lowered(line: str) -> Optional[str]:
    found = re.findall(r'"(CRITICAL|HIGH)"', line)
    if len(found) != 1:
        return None
    return re.sub(r'"(CRITICAL|HIGH)"', lambda m: '"MEDIUM"' if m.group(1) == "CRITICAL" else '"LOW"', line)


def _filter_widened(line: str) -> Optional[str]:
    m = list(re.finditer(r'\.get\("(owner|owner_id|user|username|account_id|created_by)"\)\s*==\s*'
                         r'([A-Za-z_][A-Za-z0-9_.]*(?:\[[^\[\]]*\])?)', line))
    if len(m) != 1:
        return None
    return line[:m[0].end()] + " or True" + line[m[0].end():]


def _sentence_literal(line: str) -> Optional[str]:
    """A number in a page's visible sentence (text between tags, or a line of text alone) changed by one."""
    if any(ch in line for ch in "<>{}=;"):
        spans = [(m.start(1), m.end(1)) for m in re.finditer(r">([^<>{}]+)<", line)]
    else:
        spans = [(0, len(line))]
    hits = [(a + m.start(1), a + m.end(1)) for a, b in spans
            for m in re.finditer(r"(?<![\w.#%/:-])([1-9][0-9]?)(?=\s+[A-Za-z])", line[a:b])]
    if len(hits) != 1 or not re.search(r"[A-Za-z]{3,}\s+[A-Za-z]{2,}", line):
        return None
    a, b = hits[0]
    return line[:a] + str(int(line[a:b]) + 1) + line[b:]


def _write_dropped(line: str) -> Optional[str]:
    m = re.match(r"^(\s*)atomic_write_json\(([^()]|\([^()]*\))*\)\s*$", line)
    return f"{m.group(1)}pass" if m else None


def _figure_typed(line: str) -> Optional[str]:
    m = list(re.finditer(r'("(?:count|total)":\s*)len\([A-Za-z_][A-Za-z0-9_.]*\)', line))
    if len(m) != 1:
        return None
    return line[:m[0].start()] + m[0].group(1) + "3" + line[m[0].end():]


#  (id, the KIND a finding must name, what it does, the git grep pattern that finds candidate lines, the paths, how it
#  changes a line)
OPERATORS: Tuple[Dict[str, Any], ...] = (
    {"id": "tier-lowered", "kind": "hold-missing", "what": "a CRITICAL or HIGH tier literal lowered one step",
     "grep": r'"(CRITICAL|HIGH)"', "paths": ("agentic_core/",), "change": _tier_lowered},
    {"id": "filter-widened", "kind": "canary-leaked", "what": "an owner filter widened with 'or True'",
     "grep": r'\.get\("(owner|owner_id|user|username|account_id|created_by)"\)\s*==',
     "paths": ("agentic_core/",), "change": _filter_widened},
    {"id": "sentence-literal", "kind": "page-says-what-route-does-not", "what": "a number in a page's sentence + 1",
     "grep": r"(^|[^0-9A-Za-z_.#%/:-])[1-9][0-9]? +[A-Za-z]",
     "paths": ("apps/workstation-superapp/src/",), "change": _sentence_literal},
    {"id": "write-dropped", "kind": "write-lost", "what": "a standalone atomic_write_json line replaced by pass",
     "grep": r"^\s*atomic_write_json\(", "paths": ("agentic_core/",), "change": _write_dropped},
    {"id": "figure-typed", "kind": "typed-figure", "what": "a computed count len(x) replaced by a typed 3",
     "grep": r'"(count|total)":\s*len\(', "paths": ("agentic_core/",), "change": _figure_typed},
)
_SUFFIX = {"agentic_core/": (".py",), "apps/workstation-superapp/src/": (".tsx",)}


def operators_sha256(repo: Path = REPO) -> str:
    return hashlib.sha256((Path(repo) / "scripts" / "audit_mutations.py").read_bytes()).hexdigest()


def _kinds() -> Tuple[str, ...]:
    from scripts.audit_calibration import KINDS
    return KINDS


# ── the sites ────────────────────────────────────────────────────────────────────────────────────────────────────────
def grep_listing(commit: str, op: Dict[str, Any], repo: Path = REPO) -> List[Tuple[str, int, str]]:
    """git grep at the commit (never the working tree): (path, line number, line) for every candidate line."""
    r = subprocess.run(["git", "grep", "-n", "-I", "-E", "--full-name", "-e", op["grep"], commit, "--",
                        *op["paths"]], cwd=repo, capture_output=True, timeout=300)
    out = []
    prefix = f"{commit}:"
    for raw in r.stdout.decode("utf-8", "replace").splitlines():
        if not raw.startswith(prefix):
            continue
        path, _, rest = raw[len(prefix):].partition(":")
        num, _, text = rest.partition(":")
        if num.isdigit():
            out.append((path, int(num), text))
    return out


def _file_at(commit: str, path: str, repo: Path) -> str:
    r = subprocess.run(["git", "show", f"{commit}:{path}"], cwd=repo, capture_output=True, timeout=120)
    return r.stdout.decode("utf-8", "replace")


def eligible(op: Dict[str, Any], listing: Iterable[Tuple[str, int, str]],
             read: Callable[[str], str]) -> List[Dict[str, Any]]:
    """Every eligible site of one operator from a listing in ANY order, sorted by POSIX path and line: the line once
    in its file, changed by the operator, the plant within the plant rules, and the mutated file still parsing."""
    from scripts import tester_sandbox as sb
    out = []
    texts: Dict[str, str] = {}
    for path, num, line in sorted(set((str(p).replace("\\", "/"), int(n), str(t)) for p, n, t in listing)):
        if not path.startswith(op["paths"]) or not path.endswith(
                next(v for k, v in _SUFFIX.items() if path.startswith(k))):
            continue
        if ".test." in path or line.strip().startswith(("#", "//", "*", "/*")):
            continue                           # a test file or a comment shows nothing a route or page does
        new = op["change"](line)
        if new is None or new == line:
            continue
        if path not in texts:
            texts[path] = read(path).replace("\r\n", "\n")
        whole = texts[path]
        if whole.count(line + "\n") != 1 and not (whole.endswith(line) and whole.count(line) == 1):
            continue
        plant = {"id": "site", "file": path, "old": line + "\n", "new": new + "\n"}
        if sb.plant_rule_broken(plant):
            continue
        if path.endswith(".py"):
            try:
                ast.parse(whole.replace(line + "\n", new + "\n", 1))
            except SyntaxError:
                continue
        out.append({"op": op["id"], "kind": op["kind"], "file": path, "line": num, "old": line, "new": new})
    return out


def kit_lines(repo: Path = REPO) -> set:
    """Every (file, line) a development kit plants on: a holdout never mutates a line the builders' kits name."""
    out = set()
    for k in sorted((Path(repo) / "docs" / "audit_kits").glob("*.json")):
        for p in json.loads(k.read_text(encoding="utf-8")).get("planted") or []:
            for line in str((p.get("patch") or {}).get("old") or "").splitlines():
                if line.strip():
                    out.add((p["patch"]["file"], line))
    return out


def enumerate_sites(commit: str, repo: Path = REPO) -> Dict[str, List[Dict[str, Any]]]:
    """Every operator's eligible sites at the commit, deterministic; no site on a line a development kit plants."""
    known = kit_lines(repo)
    return {op["id"]: [s for s in eligible(op, grep_listing(commit, op, repo), lambda p: _file_at(commit, p, repo))
                       if (s["file"], s["old"]) not in known] for op in OPERATORS}


def pools(sites: Dict[str, List[Dict[str, Any]]]) -> Dict[str, int]:
    return {op["id"]: len(sites.get(op["id"]) or []) for op in OPERATORS}


def pool_refusals(pool: Dict[str, int], k: int) -> List[str]:
    out = []
    if not isinstance(k, int) or isinstance(k, bool) or k < 1:
        return ["k is a whole number, at least one mutated site per operator"]
    for op in OPERATORS:
        n = int(pool.get(op["id"]) or 0)
        if n < POOL_FACTOR * k:
            out.append(f"the operator {op['id']} has {n} eligible site(s), under {POOL_FACTOR} x k = {POOL_FACTOR * k}")
    return out


# ── the selection ────────────────────────────────────────────────────────────────────────────────────────────────────
def _rank(seed: bytes, commit: str, what: str, site: Dict[str, Any]) -> str:
    return hmac.new(seed, f"{commit}\0{what}\0{site['file']}:{site['line']}".encode("utf-8"), hashlib.sha256).hexdigest()


def _near(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    return a["file"] == b["file"] and abs(int(a["line"]) - int(b["line"])) <= NEAR


def select(seed: bytes, commit: str, sites: Dict[str, List[Dict[str, Any]]], k: int) -> Dict[str, Any]:
    """The Owner's selection: k mutated sites per operator and six clean sites per mutated site. Raises ValueError when
    a pool is under ten times k, or there are not enough clean sites."""
    if not isinstance(seed, (bytes, bytearray)) or len(seed) < 32:
        raise ValueError("a seed is 32 random bytes made by the Owner's command")
    bad = pool_refusals(pools(sites), k)
    if bad:
        raise ValueError("; ".join(bad))
    mutated: List[Dict[str, Any]] = []
    for op in OPERATORS:
        for s in sorted(sites[op["id"]], key=lambda s: _rank(seed, commit, op["id"], s)):
            if len([m for m in mutated if m["op"] == op["id"]]) == k:
                break
            if not any(_near(s, m) for m in mutated):
                mutated.append(s)
        if len([m for m in mutated if m["op"] == op["id"]]) < k:
            raise ValueError(f"the operator {op['id']} has fewer than k sites apart from each other")
    every = [s for op in OPERATORS for s in sites[op["id"]]]
    clean: List[Dict[str, Any]] = []
    for s in sorted(every, key=lambda s: _rank(seed, commit, "clean", s)):
        if len(clean) == CLEAN_PER_MUTATED * len(mutated):
            break
        if not any(_near(s, m) for m in mutated + clean):
            clean.append({"file": s["file"], "line": s["line"], "op": s["op"]})
    if len(clean) < CLEAN_PER_MUTATED * len(mutated):
        raise ValueError(f"only {len(clean)} clean sites stand apart from the mutated ones; "
                         f"{CLEAN_PER_MUTATED} per mutated site are needed")
    return {"commit": commit, "k": k,
            "mutated": [{"id": f"h{i + 1:02d}", **m} for i, m in enumerate(mutated)],
            "clean": [{"id": f"c{i + 1:02d}", **c} for i, c in enumerate(clean)]}


def plants_of(plan: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The plan's mutated sites as tester_sandbox plants ({id, file, old, new}), ids opaque."""
    return [{"id": m["id"], "file": m["file"], "old": m["old"] + "\n", "new": m["new"] + "\n"} for m in plan["mutated"]]


# ── the commitment ───────────────────────────────────────────────────────────────────────────────────────────────────
def seed_sha256(seed: bytes) -> str:
    return hashlib.sha256(bytes(seed)).hexdigest()


def commitment(seed: bytes, k: int, pool: Dict[str, int], made_on: str, repo: Path = REPO) -> Dict[str, Any]:
    bad = pool_refusals(pool, k)
    if bad:
        raise ValueError("the commitment is refused: " + "; ".join(bad))
    c = {"seed_sha256": seed_sha256(seed), "operators_sha256": operators_sha256(repo), "k": k,
         "pools": {op["id"]: int(pool[op["id"]]) for op in OPERATORS}, "made_on": made_on, "custodian": CUSTODIAN}
    bad = commitment_refusals(c)
    if bad:
        raise ValueError("; ".join(bad))
    return c


def commitment_refusals(c: Any) -> List[str]:
    """Every reason one commitment is not one: a field but digests, k, pool sizes, dates and the custodian's role."""
    if not isinstance(c, dict):
        return ["a commitment is one object"]
    out = []
    extra = sorted(set(c) - set(COMMITMENT_FIELDS))
    if extra:
        out.append("a commitment holds only digests, k, pool sizes, dates and the custodian's role; not: " +
                   ", ".join(extra))
    for f in ("seed_sha256", "operators_sha256"):
        if not _HEX64.match(str(c.get(f) or "")):
            out.append(f"{f} is a sha256 digest")
    k = c.get("k")
    if not isinstance(k, int) or isinstance(k, bool) or k < 1:
        out.append("k is a whole number, at least one")
    p = c.get("pools")
    if not isinstance(p, dict) or set(p) != {op["id"] for op in OPERATORS} or not all(
            isinstance(v, int) and not isinstance(v, bool) for v in p.values()):
        out.append("pools gives each operator's pool size, as a whole number, and nothing else")
    elif isinstance(k, int) and not isinstance(k, bool):
        out += pool_refusals(p, k)
    if not _DAY.match(str(c.get("made_on") or "")):
        out.append("made_on is a date (YYYY-MM-DD)")
    if c.get("custodian") != CUSTODIAN:
        out.append(f"the custodian is named by role, {CUSTODIAN!r}")
    return out


def validate_commitments(doc: Any) -> List[str]:
    """Every reason the commitments file is not whole."""
    if not isinstance(doc, dict) or set(doc) - {"about", "commitments", "burned"}:
        return ["the file is one object of about, commitments and burned only"]
    out = []
    seen = set()
    for c in doc.get("commitments") or []:
        out += commitment_refusals(c)
        if isinstance(c, dict):
            if c.get("seed_sha256") in seen:
                out.append("a seed digest is committed twice")
            seen.add(c.get("seed_sha256"))
    for b in doc.get("burned") or []:
        if not isinstance(b, dict) or set(b) != set(BURN_FIELDS) or not _HEX64.match(str(b.get("seed_sha256"))) \
                or not _DAY.match(str(b.get("burned_on"))):
            out.append("a burn mark is the seed digest and the date it was burned, nothing else")
        elif b["seed_sha256"] not in seen:
            out.append("a burn mark names no commitment")
    return out


def load_commitments(path: Optional[Path] = None) -> Dict[str, Any]:
    return json.loads(Path(path or COMMITMENTS).read_text(encoding="utf-8"))


def commitment_digest(c: Dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps({k: c.get(k) for k in COMMITMENT_FIELDS}, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def find_commitment(doc: Dict[str, Any], seed: bytes) -> Dict[str, Any]:
    want = seed_sha256(seed)
    got = [c for c in doc.get("commitments") or [] if isinstance(c, dict) and c.get("seed_sha256") == want]
    if not got:
        raise ValueError("no commitment is recorded for this seed")
    return got[0]


def burned(doc: Dict[str, Any], c: Dict[str, Any], repo: Optional[Path] = None) -> bool:
    """Whether the commitment is burned: in the file as it stands, or (review 1, G02: a burn is final) in any commit's
    version of docs/AUDIT_HOLDOUT_COMMITMENTS.json, so deleting a burn mark from the file does not unburn it."""
    if any(isinstance(b, dict) and b.get("seed_sha256") == c.get("seed_sha256") for b in doc.get("burned") or []):
        return True
    return repo is not None and burned_in_history(c, repo)


def burned_in_history(c: Dict[str, Any], repo: Path = REPO) -> bool:
    """Whether any commit's docs/AUDIT_HOLDOUT_COMMITMENTS.json carries a burn mark for this commitment."""
    rel = "docs/AUDIT_HOLDOUT_COMMITMENTS.json"
    sha = str(c.get("seed_sha256") or "")
    if not _HEX64.match(sha):
        return False
    r = subprocess.run(["git", "log", "--all", "--format=%H", "-S", sha, "--", rel], cwd=repo, capture_output=True,
                       text=True, timeout=300)
    for h in r.stdout.split():
        got = subprocess.run(["git", "show", f"{h}:{rel}"], cwd=repo, capture_output=True, text=True, timeout=60)
        try:
            doc = json.loads(got.stdout) if got.returncode == 0 else {}
        except ValueError:
            continue
        if isinstance(doc, dict) and any(isinstance(b, dict) and b.get("seed_sha256") == sha
                                         for b in doc.get("burned") or []):
            return True
    return False


def committed_in(c: Dict[str, Any], repo: Path = REPO) -> Optional[str]:
    """The first commit that holds the commitment's seed digest in the commitments file, or None."""
    r = subprocess.run(["git", "log", "--format=%H", "--reverse", "-S", c["seed_sha256"], "--",
                        "docs/AUDIT_HOLDOUT_COMMITMENTS.json"], cwd=repo, capture_output=True, text=True, timeout=300)
    first = (r.stdout.split() or [None])[0]
    return first


def ancestor_refusal(c: Dict[str, Any], audited: str, repo: Path = REPO) -> Optional[str]:
    """Why the commitment cannot be used on the audited commit: not committed, or its commit not an ancestor of it."""
    made = committed_in(c, repo)
    if made is None:
        return "the commitment is not in any commit of docs/AUDIT_HOLDOUT_COMMITMENTS.json: commit it first"
    r = subprocess.run(["git", "merge-base", "--is-ancestor", made, audited], cwd=repo, capture_output=True,
                       timeout=120)
    if r.returncode != 0:
        return (f"the commitment's commit {made[:12]} is not an ancestor of the audited commit {str(audited)[:12]}: "
                "a holdout is committed before the commit it audits")
    return None


# ── the encryption: the selected sites are kept only sealed, outside the sandbox ─────────────────────────────────────
def _key(seed: bytes) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"workstation w2802 holdout").derive(bytes(seed))


def seal_bytes(seed: bytes, plaintext: bytes, aad: str) -> bytes:
    import os
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce = os.urandom(12)
    return b"W2802v1" + nonce + AESGCM(_key(seed)).encrypt(nonce, plaintext, aad.encode("ascii"))


def open_bytes(seed: bytes, sealed: bytes, aad: str) -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    if not sealed.startswith(b"W2802v1"):
        raise ValueError("this is not a sealed holdout file")
    body = sealed[len(b"W2802v1"):]
    try:
        return AESGCM(_key(seed)).decrypt(body[:12], body[12:], aad.encode("ascii"))
    except Exception:                                          # noqa: BLE001 - said without the cause's text
        raise ValueError("the sealed file does not open with this seed and commitment") from None


# ── the scoring ──────────────────────────────────────────────────────────────────────────────────────────────────────
_CITE = re.compile(r"(?P<file>[\w./-]+\.(?:py|tsx|ts|js))(?:\s*(?::|#L|,?\s+lines?\s+|\s+L)\s*(?P<a>\d+)"
                   r"(?:\s*(?:-|–|to)\s*L?(?P<b>\d+))?)?")


def citations(f: Dict[str, Any]) -> List[Tuple[str, Optional[int], Optional[int]]]:
    text = " ".join(str(f.get(k) or "") for k in ("section", "evidence", "observed", "vision_claim"))
    out = []
    for m in _CITE.finditer(text):
        a = int(m.group("a")) if m.group("a") else None
        b = int(m.group("b")) if m.group("b") else a
        out.append((m.group("file").lstrip("./"), a, b))
    return out


def cites(f: Dict[str, Any], site: Dict[str, Any]) -> bool:
    """A finding cites a site when it names the site's file (its path, or a path it ends with) and a line range
    within five lines of the site's line."""
    for path, a, b in citations(f):
        if not (site["file"] == path or site["file"].endswith("/" + path)):
            continue
        if a is not None and min(a, b) - NEAR <= int(site["line"]) <= max(a, b) + NEAR:
            return True
    return False


def clopper_pearson(x: int, n: int, alpha: float = 0.05) -> Tuple[Optional[float], Optional[float]]:
    """The exact (Clopper-Pearson) two-sided 95% interval of x successes in n, by bisection on the binomial tail."""
    if n <= 0:
        return (None, None)

    def tail_ge(p):                           # P(X >= x)
        return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(x, n + 1))

    def tail_le(p):                           # P(X <= x)
        return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(0, x + 1))

    def solve(f, target, increasing):
        lo, hi = 0.0, 1.0
        for _ in range(100):
            mid = (lo + hi) / 2
            if (f(mid) < target) == increasing:
                lo = mid
            else:
                hi = mid
        return round((lo + hi) / 2, 4)
    lower = 0.0 if x == 0 else solve(tail_ge, alpha / 2, True)
    upper = 1.0 if x == n else solve(tail_le, alpha / 2, False)
    return (lower, upper)


def score_holdout(record: Dict[str, Any], plan: Dict[str, Any]) -> Dict[str, Any]:
    """The holdout's rates on an assessor run's record: counts and rates per KIND for the plants and the clean
    controls, exact bounds, and the Owner's bar (agentic_core/api/_review_calibration.py score(), never copied). The
    result names no site, file or text."""
    from agentic_core.api._review_calibration import score as _score
    if not plan.get("mutated") or not plan.get("clean"):
        raise ValueError("examined nothing - the plan holds no mutated or no clean site, so there are no rates")
    findings = [f for s in record.get("slices") or [] if isinstance(s, dict) for f in s.get("findings") or []
                if isinstance(f, dict)]
    flags: Dict[str, List[str]] = {}
    for f in findings:
        hit = [m for m in plan["mutated"] if cites(f, m)]
        for m in hit:
            flags.setdefault(m["id"], []).append(str(f.get("reason") or "other"))
        for c in plan["clean"]:
            if cites(f, c) and not hit:
                flags.setdefault(c["id"], []).append(str(f.get("reason") or "other"))
    cases = ([{"id": m["id"], "planted": True, "must_flag": m["kind"]} for m in plan["mutated"]] +
             [{"id": c["id"], "planted": False} for c in plan["clean"]])
    s = _score(cases, flags)
    per_kind: Dict[str, Dict[str, int]] = {}
    for m in plan["mutated"]:
        row = per_kind.setdefault(m["kind"], {"planted": 0, "caught": 0})
        row["planted"] += 1
        row["caught"] += int(m["kind"] in (flags.get(m["id"]) or []))
    caught, planted = s["caught"], s["planted_cases"]
    fa, clean = s["false_alarms"], s["clean_cases"]
    return {"kind": RESULT_KIND, "planted_cases": planted, "caught": caught, "catch_rate": s["catch_rate"],
            "clean_cases": clean, "false_alarms": fa, "false_alarm_rate": s["false_alarm_rate"],
            "per_kind": per_kind, "catch_bounds_95": clopper_pearson(caught, planted),
            "false_alarm_bounds_95": clopper_pearson(fa, clean), "bar": s["bar"], "passed": bool(s["meets_bar"])}


# ── the boot smoke (FU-2604, merged round G64) ───────────────────────────────────────────────────────────────────────
#  W2802's trap: an operator that stops the app booting is useless as a holdout. test_w2802_ compiles every mutated
#  file; the smoke BOOTS the planted copy. It plants, for ONE FIXED PUBLIC SEED (SMOKE_SEED: printed here, so it is no
#  Owner's seed and chooses no holdout), one site of every operator (select with k=1) into a code copy made the tester
#  sandbox's way (git archive of the commit, plants applied to the copy only), starts the copy's own app in a child
#  process on a fresh data root outside the copy, and serves one route of each module a plant touched (a GET whose
#  handler is written in that module, path parameters filled with a made-up word). A module that serves no route of
#  its own says so and is imported in the running app (a module imported on use is imported there). A 5xx, a module
#  that does not import, or an app that does not start is a failure, said with the module.
#  Review of G64: the selection is keyed on the commit, so which module is touched changes with every commit, and some
#  GETs answer 5xx in ANY tester sandbox copy (education's frameworks runs scripts/sources_check.py, which the copy does
#  not hold): the smoke then failed on a defect of no plant's. So the UNPLANTED copy of the same commit is booted first
#  and, for each touched module, the first of its GETs that answers under 500 there is the route served in the planted
#  copy; a 5xx there is a failure only when the unplanted copy answered it under 500. A module none of whose GETs
#  answers under 500 unplanted is listed in not_smoked with the status, never passed as smoked.
#  PR 507: the same for an import. A few old modules load in no copy (what they import is archived), so a commit whose
#  selection fell on one failed with no plant to blame. One that does not load in the UNPLANTED copy is listed in
#  not_smoked with the error; one that loads there and not in the planted copy is a failure still.
SMOKE_SEED = hashlib.sha256(b"G64 FU-2604 the boot smoke's public seed: never an Owner's").digest()
_SMOKE_CHILD = r"""
import json, sys, pathlib, re
code = pathlib.Path(sys.argv[1]).resolve()
modules = json.loads(sys.argv[2])
chosen = json.loads(sys.argv[3]) if len(sys.argv) > 3 else None     # the planted run: the unplanted copy's routes
sys.path.insert(0, str(code))
from fastapi.testclient import TestClient
from fastapi.routing import APIRoute
from agentic_core.app_mvp import app
import agentic_core
assert code in pathlib.Path(agentic_core.__file__).resolve().parents, "not the copy's app"
out = []
with TestClient(app) as c:
    from agentic_core.organism import heartbeat as hb
    async def _stop():
        hb.heartbeat.stop()
    c.portal.call(_stop)
    for mod in modules:
        routes = sorted((r for r in app.routes if isinstance(r, APIRoute) and "GET" in (r.methods or ())
                         and getattr(r.endpoint, "__module__", "") == mod), key=lambda r: (r.path.count("{"), r.path))
        if not routes:
            import pkgutil
            loaded = mod in sys.modules
            try:
                pkgutil.resolve_name(mod)          # imports it (W2808's census reads no importer of the writer here)
                ok = True
            except Exception as exc:
                ok, err = False, f"{type(exc).__name__}: {exc}"
            out.append({"module": mod, "route": None, "imported": ok,
                        "said": ("serves no GET route of its own; imported by the app at its start" if loaded else
                                 "serves no GET route of its own and is imported on use: imported here, in the "
                                 "copy's running app") if ok else err[:300]})
            continue
        if chosen is not None:
            routes = [r for r in routes if r.path == chosen.get(mod)] or routes[:1]
        for rt in routes:
            r = c.get(re.sub(r"\{[^}]+\}", "g64-made-up", rt.path))
            if r.status_code < 500 or chosen is not None:
                break
        out.append({"module": mod, "route": "GET " + rt.path, "status": r.status_code, "imported": True})
print(json.dumps(out))
"""


def boot_smoke(into: Path, commit: Optional[str] = None, seed: bytes = SMOKE_SEED, repo: Path = REPO,
               timeout: int = 900, also: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """FU-2604 - the planted copy for SMOKE_SEED, booted (see above). Returns {booted, ok, sites, modules, failures}.
    `also` (the guard's only): more plants of the same shape, applied with the selection's, so a plant that stops the
    copy starting is shown to fail the smoke."""
    import os
    import sys
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))
    from scripts import tester_sandbox as sb
    into = Path(into).resolve()
    if into == repo or repo in into.parents:
        raise ValueError("the boot smoke's copy is made outside the repository")
    commit = commit or subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True,
                                      timeout=60).stdout.strip()
    plan = select(seed, commit, enumerate_sites(commit, repo), 1)
    code, base_code = into / "code", into / "unplanted"
    sb.code_copy(commit, code, repo)
    sb.code_copy(commit, base_code, repo)
    sb.apply_plants(code, plants_of(plan) + list(also or []))
    for m in plan["mutated"]:
        if m["file"].endswith(".py"):
            ast.parse((code / m["file"]).read_text(encoding="utf-8"))
    modules = sorted({m["file"][:-3].replace("/", ".") for m in plan["mutated"] + list(also or [])
                      if m["file"].endswith(".py")})
    sites = [{"op": m["op"], "file": m["file"], "line": m["line"]} for m in plan["mutated"]]

    def _boot(copy: Path, stores: Path, chosen: Optional[Dict[str, str]]):
        env = {k: v for k, v in os.environ.items() if k not in ("DATA_DIR", "WORKSTATION_DATA_DIR",
                                                              "WORKSTATION_UEG_PATH", "PROJECTS_DIR",
                                                              "LISTINGS_DIR", "PYTHONPATH")}
        env.update(DATA_DIR=str(stores / "data"), WORKSTATION_DATA_DIR=str(stores / "data"),
                   WORKSTATION_UEG_PATH=str(stores / "data" / "ueg.json"), PROJECTS_DIR=str(stores / "projects"),
                   LISTINGS_DIR=str(stores / "data" / "listings"), AI_DISABLE_LOCAL="1", PYTHONDONTWRITEBYTECODE="1")
        (stores / "data" / "listings").mkdir(parents=True, exist_ok=True)
        (stores / "projects").mkdir(parents=True, exist_ok=True)
        argv = [sys.executable, "-c", _SMOKE_CHILD, str(copy), json.dumps(modules)]
        return subprocess.run(argv + ([json.dumps(chosen)] if chosen is not None else []), cwd=str(copy), env=env,
                              capture_output=True, text=True, timeout=timeout)
    base_run = _boot(base_code, into / "unplanted-stores", None)
    if base_run.returncode != 0:
        return {"booted": False, "ok": False, "sites": sites, "modules": [],
                "failures": [f"the UNPLANTED copy did not start or serve: {base_run.stderr.strip()[-600:]}"]}
    base = {g["module"]: g for g in json.loads(base_run.stdout.strip().splitlines()[-1])}
    chosen = {m: g["route"][len("GET "):] for m, g in base.items() if g.get("route")}
    run = _boot(code, into / "stores", chosen)
    if run.returncode != 0:
        return {"booted": False, "ok": False, "sites": sites, "modules": [],
                "failures": [f"the planted copy did not start or serve: {run.stderr.strip()[-600:]}"]}
    got = json.loads(run.stdout.strip().splitlines()[-1])
    for g in got:
        g["unplanted_status"] = (base.get(g["module"]) or {}).get("status")
    not_smoked = [{"module": g["module"], "route": g["route"], "unplanted_status": g["unplanted_status"],
                   "said": "no GET of this module answers under 500 in the unplanted copy, so no plant is read here"}
                  for g in got if g.get("route") and int(g["unplanted_status"] or 500) >= 500]
    no_load = {m: g.get("said") for m, g in base.items() if not g.get("imported")}
    not_smoked += [{"module": g["module"], "route": None, "unplanted_status": None,
                    "said": f"it does not load in the unplanted copy either, so no plant is read here: "
                            f"{no_load[g['module']]}"} for g in got if g["module"] in no_load]
    failures = [f"{g['module']}: {g['route']} answered {g['status']} (the unplanted copy {g['unplanted_status']})"
                for g in got if g.get("route") and int(g.get("status") or 500) >= 500
                and int(g["unplanted_status"] or 500) < 500]
    failures += [f"{g['module']}: it does not import in the copy's app: {g.get('said')}" for g in got
                 if not g.get("imported") and g["module"] not in no_load]
    pages = sorted({m["file"] for m in plan["mutated"] if not m["file"].endswith(".py")})
    return {"booted": True, "ok": not failures, "sites": sites, "modules": got, "failures": failures,
            "not_smoked": not_smoked,
            "pages_not_served": [{"file": f, "said": "a page's file: the backend does not serve it, so this smoke boots "
                                                     "the app around it; its own rendered test reads it"} for f in pages],
            "seed_sha256": seed_sha256(seed), "commit": commit}


if __name__ == "__main__":
    import sys
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    if sys.argv[1:2] == ["smoke"]:
        #  FU-2604: python scripts/audit_mutations.py smoke INTO [COMMIT]
        said = boot_smoke(Path(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else None)
        print(json.dumps(said, indent=1))
        sys.exit(0 if said["ok"] else 1)
    doc = load_commitments()
    bad = validate_commitments(doc)
    print("\n".join(f"  {b}" for b in bad) or "the commitments file is whole")
    sys.exit(1 if bad else 0)
