"""WHAT ATS WATCHES (W2102, P8.3; merged round A02): the services are the capability census's rows, with operating
columns, and each one's blast radius computed on read. No second registry: scripts/capability_census.py writes the
rows (docs/CAPABILITY_CENSUS.json) from the sources it already reads, and this module holds the helpers it calls and
the reading the administrator's route serves.

  the table      docs/SERVICE_CRITICALITY.json, a declaration table, not a registry of services: a row names a
                 service (or every service of a kind) with its criticality (critical / important / optional), the
                 reason, and who declared it ("the Owner", or "proposed, not yet declared" until the Owner's word,
                 ATS question 3). A service no row names reads "not declared": nothing is inherited or defaulted.
  the graph      read statically from this tree's source (ast, nothing imported, nothing run): each module's imports
                 of agentic_core modules, the stores each names (agentic_core/retention.py's walk, the same one the
                 retention register is held to), the providers the gateway reaches (its circuit checks), the
                 heartbeat's named steps, and the API paths each page's own file names.
  blast radius   the services that depend on a service, transitively, through the graph: computed on read, with
                 every node visited once, so an import cycle is reported, never looped.
  versions       the pins of requirements*.txt and package.json, read as written (name, pin, file:line); "unpinned"
                 is said; nothing is fetched, nothing upgraded, and no vulnerability is claimed (no scanner exists).

Nothing here is a score. Paths are the tree's (POSIX, relative to the repository) or a store's name under the data
root; no path on the machine is served.
"""
from __future__ import annotations

import ast
import json
import pathlib
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[2]
TABLE = "docs/SERVICE_CRITICALITY.json"
CENSUS = "docs/CAPABILITY_CENSUS.json"
CRITICALITIES = ("critical", "important", "optional")
DECLARED_BY = ("the Owner", "proposed, not yet declared")
NOT_DECLARED = "not declared"
NO_CONTRACT = "none yet"
NO_ACTION = "none: escalate"
IN_REGISTER = "in the register"
NOT_IN_REGISTER = "not in the register"
SERVICE_KINDS = ("volume", "store", "route_group", "check", "heartbeat", "step", "gateway", "provider", "page")
VOLUME = "volume:data"
HEARTBEAT = "heartbeat"
GATEWAY = "gateway"
GATEWAY_FILE = "agentic_core/ai/gateway.py"
HEARTBEAT_FILE = "agentic_core/organism/heartbeat.py"
#  the checks that are services of their own, each the module that is it
CHECKS = {"check:holds": ("agentic_core/holds.py", "the holds check (holds.is_open), read by every held route"),
          "check:immune": ("agentic_core/organism/immune.py",
                           "the immune system's threat level, kept in this process's memory")}
JOBS = ("none: the job queue (W2006, merged round N04) is not in this tree, so no job kind is a service row yet; the "
        "observation runs once a beat from the heartbeat until it lands")
#  the probes W2103 builds (agentic_core/ops/probes.py), named here as each service's health contract
CONTRACTS = {"volume": "data_volume", "heartbeat": "heartbeat", "gateway": "circuits", "provider": "circuits"}
CHAIN_STORES = ("ueg_native_ai.log", "meta/gaas_v5_ueg.json")
CONTRACT_STORES = {"work_budget.json": "work_budget", "operations_outcomes.json": "route_failures"}
CONTRACT_CHECKS = {"check:immune": "immune"}


class Refused(Exception):
    """The table, or the census, cannot be read whole: nothing is answered from part of it."""


#  G83 (FU-3031, P8.3 "no score") - NOTHING HERE IS A SCORE, held by a check rather than a docstring: a service row, its
#  operations block or the services block that carries a key naming a score, a rank, a rating or a weight, or a number
#  with a fraction (a weighted figure; every figure here is a count), is refused where it is read (services(), so GET
#  /api/v1/ops/services answers 503 naming it) and where the census is checked (scripts/capability_census.py --check)
SCORE_WORDS = ("score", "scores", "scored", "scoring", "rank", "ranks", "ranked", "ranking", "rating", "ratings",
               "rated", "weight", "weights", "weighted", "weighting", "percentile", "grade", "grading")
_SCORE_KEY = re.compile(r"(?:^|[_\-\s])(?:" + "|".join(SCORE_WORDS) + r")(?:$|[_\-\s])", re.IGNORECASE)


def score_fields(obj: Any, at: str = "") -> List[str]:
    """Where OBJ carries a score: each key naming one, and each number with a fraction, by its path."""
    out: List[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            here = f"{at}.{k}" if at else str(k)
            if isinstance(k, str) and _SCORE_KEY.search(k):
                out.append(here)
            out += score_fields(v, here)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out += score_fields(v, f"{at}[{i}]")
    elif isinstance(obj, float):
        out.append(f"{at} (a figure with a fraction)")
    return out


def census_score_fields(census: Dict[str, Any]) -> List[str]:
    """The score fields of a census's service rows (each whole, its operations block within it) and its services
    block."""
    out: List[str] = []
    for e in census.get("capabilities") or []:
        if isinstance(e, dict) and "operations" in e:
            out += score_fields(e, str(e.get("id")))
    out += score_fields(census.get("services"), "services")
    return out


def no_score(fields: List[str]) -> str:
    return ("a service row, its operations block or the services block carries a score, a rank, a rating or a weighted "
            "figure (" + "; ".join(fields[:5]) + (f"; and {len(fields) - 5} more" if len(fields) > 5 else "") +
            "): nothing here is a score (P8.3), so nothing is answered from it")


# ── the table ─────────────────────────────────────────────────────────────────────────────────────────────────────
def read_table(path: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """The criticality table, read whole and strictly: a row with a criticality not in CRITICALITIES, a declared-by
    not in DECLARED_BY, no reason, or naming neither (or both) a service and a kind refuses the whole table."""
    p = path or ROOT / TABLE
    try:
        doc = json.loads(p.read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise Refused(f"{TABLE} could not be read whole ({type(exc).__name__})") from None
    rows = doc.get("rows") if isinstance(doc, dict) else None
    if not isinstance(rows, list) or not rows:
        raise Refused(f"{TABLE} holds no rows")
    seen = set()
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            raise Refused(f"{TABLE} row {i} is not a record")
        names = [k for k in ("service_id", "kind") if r.get(k)]
        if len(names) != 1:
            raise Refused(f"{TABLE} row {i} names neither a service nor a kind, or both")
        if r.get("kind") and r["kind"] not in SERVICE_KINDS:
            raise Refused(f"{TABLE} row {i} names a kind no service has ({r['kind']!r})")
        if r.get("criticality") not in CRITICALITIES:
            raise Refused(f"{TABLE} row {i} holds a criticality that is not one of {', '.join(CRITICALITIES)}")
        if r.get("declared") not in DECLARED_BY:
            raise Refused(f"{TABLE} row {i}: declared is neither \"the Owner\" nor \"proposed, not yet declared\"")
        if not isinstance(r.get("reason"), str) or len(r["reason"]) < 20:
            raise Refused(f"{TABLE} row {i} gives no reason")
        key = (names[0], r[names[0]])
        if key in seen:
            raise Refused(f"{TABLE} names {r[names[0]]!r} twice")
        seen.add(key)
    return doc


def criticality_of(service_id: str, kind: str, table: Dict[str, Any]) -> Tuple[str, str]:
    """(criticality, basis) from the table's own row for the service, else its row for every service of the kind,
    else ("not declared", why). Nothing is defaulted and nothing is inherited from what the service depends on."""
    rows = table.get("rows") or []
    for r in rows:
        if r.get("service_id") == service_id:
            return r["criticality"], f"{TABLE}: its own row ({r['declared']})"
    for r in rows:
        if r.get("kind") == kind:
            return r["criticality"], f"{TABLE}: the row for every {kind} ({r['declared']})"
    return NOT_DECLARED, f"{TABLE} has no row for it, and none for every {kind}"


# ── the stores (the retention register's, and the walk's that it does not hold) ──────────────────────────────────
def store_rows(walk: Dict[str, Any], register: Dict[str, Any]) -> List[Dict[str, Any]]:
    """A row for every store the retention register holds, and for every store agentic_core/retention.py's walk finds
    that the register does not (a data_path literal, or a name built at runtime, named by its file and function),
    which reads "not in the register". Never skipped."""
    out, registered = [], set()
    for s in register.get("stores") or []:
        name = s["store"]
        registered.add(name)
        writers = [w for w in s.get("writer") or [] if isinstance(w, str)]
        out.append({"id": f"store:{name}", "name": name, "register": IN_REGISTER, "writers": writers,
                    "owner": writers[0].rsplit(":", 1)[0] if writers else "docs/RETENTION_REGISTER.json",
                    "sources": [f"docs/RETENTION_REGISTER.json#{name}"],
                    "what": f"a store under the data root ({s.get('kind')})"})
    for key in sorted(set(walk) - registered):
        sites = list(walk[key]["sites"])
        out.append({"id": f"store:{key}", "name": key, "register": NOT_IN_REGISTER, "writers": sites,
                    "owner": sites[0].rsplit(":", 1)[0],
                    "sources": [f"{s.rsplit(':', 1)[0]}#{s.rsplit(':', 1)[1]}" for s in sites],
                    "what": f"a store under the data root ({walk[key]['kind']}), found by the retention walk"})
    return out


# ── the module graph (ast; nothing imported) ──────────────────────────────────────────────────────────────────────
def _modules(root: pathlib.Path) -> Dict[str, pathlib.Path]:
    out = {}
    for f in sorted((root / "agentic_core").rglob("*.py")):
        if "__pycache__" in f.parts:
            continue
        parts = list(f.relative_to(root).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        out[".".join(parts)] = f
    return out


def module_graph(root: pathlib.Path = ROOT) -> Dict[str, List[str]]:
    """{module file: [agentic_core module files it imports, at any level of the file]} (POSIX, relative)."""
    mods = _modules(root)

    def resolve(name: str) -> Optional[str]:
        while name and name not in mods:
            name = name.rpartition(".")[0]
        return name or None
    graph: Dict[str, List[str]] = {}
    for m, f in mods.items():
        rel = f.relative_to(root).as_posix()
        try:
            tree = ast.parse(f.read_bytes().decode("utf-8"))
        except (SyntaxError, UnicodeDecodeError, ValueError):
            graph[rel] = []
            continue
        pkg = m.split(".") if f.name == "__init__.py" else m.split(".")[:-1]
        found = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    r = resolve(a.name) if a.name.startswith("agentic_core") else None
                    if r:
                        found.add(r)
            elif isinstance(n, ast.ImportFrom):
                base = n.module or ""
                if n.level:
                    base = ".".join(pkg[:len(pkg) - (n.level - 1)] + ([base] if base else []))
                if not base.startswith("agentic_core"):
                    continue
                for a in n.names:
                    r = resolve(f"{base}.{a.name}")
                    if r:
                        found.add(r)
        found.discard(m)
        graph[rel] = sorted(mods[x].relative_to(root).as_posix() for x in found)
    return graph


def heartbeat_steps(root: pathlib.Path = ROOT) -> Tuple[List[str], int]:
    """(the heartbeat's steps named by a literal in its own _step_failed / _step_error calls, the count of steps
    whose name is built at runtime and so is not listed)."""
    tree = ast.parse((root / HEARTBEAT_FILE).read_bytes().decode("utf-8"))
    named, built = set(), 0
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("_step_failed",
                                                                                           "_step_error") and n.args:
            a = n.args[0]
            if isinstance(a, ast.Constant) and isinstance(a.value, str):
                named.add(a.value)
            else:
                built += 1
    return sorted(named), built


def providers(root: pathlib.Path = ROOT) -> Dict[str, str]:
    """{provider: its circuit's key}, read statically: the outside providers agentic_core/ai/model_roles.py names
    (PROVIDERS), each with the circuit key the gateway gives it (`"<circuit>" if <provider var> == "<provider>" else
    "<circuit>"`, or an `if` that asks self_healer.is_open("<circuit>") and _may_send899("<provider>")), and every
    provider the gateway asks only by its own circuit (self_healer.is_open("<name>")), named by it."""
    tree = ast.parse((root / GATEWAY_FILE).read_bytes().decode("utf-8"))
    outside: Tuple[str, ...] = ()
    roles = root / "agentic_core/ai/model_roles.py"
    if roles.is_file():
        for n in ast.parse(roles.read_bytes().decode("utf-8")).body:
            if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "PROVIDERS" for t in n.targets) \
                    and isinstance(n.value, ast.Tuple):
                outside = tuple(e.value for e in n.value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str))
    out: Dict[str, str] = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.IfExp) and isinstance(n.test, ast.Compare) and len(n.test.comparators) == 1 and \
                isinstance(n.test.ops[0], ast.Eq) and isinstance(n.test.comparators[0], ast.Constant) and \
                isinstance(n.body, ast.Constant) and isinstance(n.orelse, ast.Constant) and \
                n.test.comparators[0].value in outside and isinstance(n.body.value, str):
            first = n.test.comparators[0].value
            out.setdefault(first, n.body.value)
            rest = [p for p in outside if p != first]
            if len(rest) == 1 and isinstance(n.orelse.value, str):
                out.setdefault(rest[0], n.orelse.value)
        if not isinstance(n, ast.If):
            continue
        circuit = provider = None
        for c in ast.walk(n.test):
            if isinstance(c, ast.Call) and c.args and isinstance(c.args[0], ast.Constant) and \
                    isinstance(c.args[0].value, str):
                fn = ast.unparse(c.func)
                if fn.endswith("self_healer.is_open"):
                    circuit = c.args[0].value
                elif fn.endswith("_may_send899"):
                    provider = c.args[0].value
        if circuit:
            out.setdefault(provider or circuit, circuit)
    for p in outside:
        out.setdefault(p, p)
    return dict(sorted(out.items()))


_API = re.compile(r"/api/v\d+/[A-Za-z0-9_\-/{}$.:]*")


def page_paths(src: str) -> List[str]:
    """The API paths a page's own file names (string and template literals), a template's ${...} read as one
    segment; the components it imports are not followed."""
    out = set()
    for m in _API.finditer(re.sub(r"\$\{[^}]*\}", "X", src)):
        out.add(m.group(0).rstrip("/.$"))
    return sorted(out)


def _route_re(path: str):
    return re.compile("^" + re.sub(r"\\\{[^}]*\\\}", "[^/]+", re.escape(path)) + "$")


def groups_for_paths(paths: Iterable[str], route_groups: Dict[str, List[str]]) -> List[str]:
    """The route groups (module files) whose routes a page's named paths reach: a path that is a route (its
    parameters as any one segment), else the routes under it."""
    compiled = [(g, _route_re(p), p) for g, ps in route_groups.items() for p in ps]
    out = set()
    for lit in paths:
        hit = {g for g, rx, _p in compiled if rx.match(lit)}
        if not hit and len(lit) > len("/api/v1/x"):
            hit = {g for g, _rx, p in compiled if p.startswith(lit.rstrip("/") + "/")}
        out |= hit
    return sorted(out)


# ── versions (read as written; nothing fetched) ───────────────────────────────────────────────────────────────────
_REQ_NAME = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._\-]*)(\[[^\]]*\])?\s*(.*)$")


def versions(root: pathlib.Path = ROOT) -> List[Dict[str, Any]]:
    """Every requirement line of requirements*.txt at the root and every dependency of the root's and the app's
    package.json: {name, pin, pinned: exact | range | unpinned, at: file:line}."""
    out: List[Dict[str, Any]] = []
    for f in sorted(root.glob("requirements*.txt")):
        rel = f.relative_to(root).as_posix()
        for i, line in enumerate(f.read_bytes().decode("utf-8").splitlines(), 1):
            text = line.split(" #", 1)[0].split(";", 1)[0].strip()
            if not text or text.startswith(("#", "-")):
                continue
            m = _REQ_NAME.match(text)
            if not m:
                continue
            spec = m.group(3).replace(" ", "")
            if spec.startswith("==") and "*" not in spec and "," not in spec:
                pin, how = spec[2:], "exact"
            elif spec:
                pin, how = spec, "range"
            else:
                pin, how = "unpinned", "unpinned"
            out.append({"name": m.group(1), "pin": pin, "pinned": how, "at": f"{rel}:{i}"})
    for rel in ("package.json", "apps/workstation-superapp/package.json"):
        f = root / rel
        if not f.is_file():
            continue
        text = f.read_bytes().decode("utf-8")
        doc = json.loads(text)
        lines = text.splitlines()
        for block in ("dependencies", "devDependencies"):
            start = next((i for i, ln in enumerate(lines) if f'"{block}"' in ln), None)
            for name, spec in sorted((doc.get(block) or {}).items()):
                at = next((i + 1 for i, ln in enumerate(lines) if start is not None and i > start
                           and f'"{name}":' in ln), None)
                spec = str(spec)
                how = ("exact" if re.fullmatch(r"\d+\.\d+\.\d+([\-+][\w.\-]+)?", spec) else
                       "unpinned" if spec in ("", "*", "latest") else "range")
                out.append({"name": name, "pin": spec if how != "unpinned" else "unpinned", "pinned": how,
                            "at": f"{rel}:{at}" if at else rel})
    return out


# ── blast radius (on read) ────────────────────────────────────────────────────────────────────────────────────────
def edges(census: Dict[str, Any]) -> Dict[str, List[str]]:
    """Each node's direct dependencies: a service row's operations.depends_on, and each module's imports and stores
    from the census's services block (a list, so no file name is ever a key; a module that is a service's own file is
    that service)."""
    svc = census.get("services") or {}
    mods = [v for v in svc.get("modules") or [] if isinstance(v, dict) and v.get("file")]
    is_ = {v["file"]: v.get("is") for v in mods}

    def node(m: str) -> str:
        return is_.get(m) or f"module:{m}"
    out: Dict[str, List[str]] = {}
    for v in mods:
        m = v["file"]
        deps = [node(x) for x in v.get("imports") or []] + list(v.get("stores") or [])
        out.setdefault(node(m), [])
        out[node(m)] = sorted(set(out[node(m)]) | {d for d in deps if d != node(m)})
    for e in census.get("capabilities") or []:
        ops = e.get("operations")
        if isinstance(ops, dict):
            out[e["id"]] = sorted(set(out.get(e["id"], [])) | set(ops.get("depends_on") or []))
    return out


def blast_radius(target: str, graph: Dict[str, List[str]], services: Iterable[str]) -> Dict[str, Any]:
    """The services that depend on `target`, transitively (each node visited once), and the cycle through it, if
    any: the nodes that it reaches and that reach it (an import cycle is reported, never followed twice)."""
    services = set(services)
    rev: Dict[str, List[str]] = {}
    for a, deps in graph.items():
        for b in deps:
            rev.setdefault(b, []).append(a)

    def walk(start: str, nxt: Dict[str, List[str]]) -> set:
        seen, stack = set(), [start]
        while stack:
            x = stack.pop()
            for y in nxt.get(x, ()):
                if y not in seen:
                    seen.add(y)
                    stack.append(y)
        return seen
    up = walk(target, rev)
    down = walk(target, graph)
    cycle = sorted((up & down) - {target}) if target in up else []
    hit = sorted(x for x in up if x in services and x != target)
    return {"count": len(hit), "services": hit,
            "cycle": {"through_it": bool(cycle), "nodes": len(cycle), "first": cycle[:10]}}


def read_census(path: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    p = path or ROOT / CENSUS
    try:
        doc = json.loads(p.read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise Refused(f"{CENSUS} could not be read whole ({type(exc).__name__}); generate it with "
                      "scripts/capability_census.py") from None
    if not isinstance(doc, dict) or not isinstance(doc.get("capabilities"), list) or "services" not in doc:
        raise Refused(f"{CENSUS} holds no services block: it was generated before W2102")
    return doc


def services(census: Optional[Dict[str, Any]] = None, only: Optional[str] = None) -> Dict[str, Any]:
    """The census's service rows with their operations blocks and each one's blast radius (or the one row `only`
    names). Reads the generated file; writes nothing."""
    census = census if census is not None else read_census()
    scored = census_score_fields(census)          # G83 (FU-3031) - refused, never answered
    if scored:
        raise Refused(no_score(scored))
    rows = [e for e in census["capabilities"] if isinstance(e.get("operations"), dict)]
    ids = [e["id"] for e in rows]
    graph = edges(census)
    out = []
    for e in rows:
        if only and e["id"] != only:
            continue
        out.append({"id": e["id"], "kind": e["kind"], "what": e.get("what"), "owner": e.get("owner"),
                    "operations": e["operations"], "blast_radius": blast_radius(e["id"], graph, ids)})
    svc = census["services"]
    return {"services": out, "count": len(out), "table": svc.get("table"), "words": svc.get("words"),
            "jobs": svc.get("jobs"), "versions": svc.get("versions"),
            "basis": ("the capability census's service rows (docs/CAPABILITY_CENSUS.json, generated by "
                      "scripts/capability_census.py from this tree's source and registers); each blast radius is "
                      "computed now from the dependencies the census read statically, every node visited once; a "
                      "criticality is the table's (docs/SERVICE_CRITICALITY.json) or \"not declared\"; nothing here "
                      "is a score, and no store's place on the machine is named (stores by their name under the "
                      "data root)")}
