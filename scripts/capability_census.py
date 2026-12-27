"""W2000 (P7.1; merged round N01, 2026-12-04) - THE CAPABILITY CENSUS: one view of what the platform can do, generated
from the registries that already hold each fact, never a registry of its own.

    python scripts/capability_census.py                 # writes docs/CAPABILITY_CENSUS.json
    python scripts/capability_census.py --out PATH      # writes PATH instead (a guard writes a temp file)
    python scripts/capability_census.py --check [--against PATH]
        # generates it again in memory and compares it with the tracked file (or PATH) byte for byte; a difference is
        # refused, naming the first capability that differs (a hand edit, or a value its sources no longer hold)

WHAT IS READ (module constants and tracked files only; nothing under data/ is ever a source):
  routes     the application's route table (agentic_core/route_inventory.py's census: every HTTP route under /api/
             and /health, each with the module its handler is written in) and route_inventory.id_census's classes
  resources  agentic_core/api/resource_fabric.py's _REGISTRY with agentic_core/api/instrument_cell.py's reading of
             it (the handler branch, the handler's kind, a retired door), never its availability call, which imports
             what each resource needs and asks the model tiers
  engines    agentic_core/cognitive/registry.py's EngineType and ENGINE_TIERS, agentic_core/cognitive/__init__.py's
             _IMPLEMENTED
  layers     agentic_core/vbs/quality.py's LAYER_STATE
  pages      apps/workstation-superapp/src/App.tsx's route table (scripts/audit_surface_census.py's own reading) and
             docs/PAGE_GUARD_CENSUS.json's tests
  holds      docs/HOLDS_REGISTER.json
  realms and domains   agentic_core/taxonomy.py's REALMS and DOMAINS, agentic_core/ai/data_class.py's KEPT_IN_DOMAINS,
             LEAVES_ON_CONFIRMATION, BARRED and NEEDS_NO_CLASS, the domain modules' bound domain, and
             docs/COVERAGE_REGISTER.json's rows
  executes   quality.py's layer states; scripts/read_census.py's walk and docs/READ_CENSUS.json's previews are named
             as what calls a route, but they record no run per route (review 1), so a route reads "not run here"

THE APPLICATION IS IMPORTED ONLY UNDER A FRESH ROOT: importing it builds stores, so before the import every isolation
variable (read_census.py's list) is pointed at a new empty temporary folder, which is deleted afterwards, the local
model is off (AI_DISABLE_LOCAL=1) and every outbound connection is refused. No switch is set: the census reads the
route table, and the Owner's switches change no route.

THE COLUMNS keep the sources' own words, and say so where no source holds a value: exists (true only with the file or
row, never from a name), reached, executes, verified, effective ("not measured": no source holds a measure with its
denominator), native and nature (each with its basis). No score, rank, maturity level or share of the whole is
written. A source the script cannot read is listed under "unread", never left out in silence; a census that read no
capability at all refuses ("examined nothing") and writes nothing."""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import inspect
import json
import os
import pathlib
import re
import shutil
import socket
import sys
import tempfile
from typing import Any, Dict, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = "docs/CAPABILITY_CENSUS.json"
ISOLATION = ("DATA_DIR", "WORKSTATION_DATA_DIR", "WORKSTATION_UEG_PATH", "PROJECTS_DIR", "SYNTHESIS_OUTPUT_DIR",
             "PROPOSALS_DIR", "LISTINGS_DIR")
KINDS = ("route", "resource", "engine", "layer", "page", "hold", "realm", "domain",
         #  W2901 (MCP-A01, P14.1): each row of docs/MCP_SERVERS.json, each tool of a row, and each projection the
         #  read-only server serves (none until MCP-A03 builds them)
         "mcp_server_row", "mcp_tool", "mcp_projection",
         #  G04 (V11 W2807, OS-01a W3002; I3): every locked package, and each lead the Owner's search recorded
         "library", "lead",
         #  merged round G13 (W3301, AP-02; I3): each row of the compatibility register, docs/PROTOCOL_REGISTER.json
         "protocol",
         #  merged round G39 (OS-07a W3016; P15.18; I3): each separate AGPL or GPL service, its licence class and the
         #  licence boundary, read from agentic_core/adapters/service.py SERVICES
         "outside_service",
         #  merged round G27 (OS-03b W3010, OS-03c W3011, AP-23 W3322; P15.14; I3): each coding-agent adapter of the kit,
         #  read from agentic_core/adapters/agents/kit.py AGENTS: a lead, not promoted, its switch off
         "agent_adapter",
         #  G107 (P18.1; FU-3121): each seat of the one catalogue (agentic_core/api/swarm.py catalogue): its tier, its
         #  reporting line and what runs for it, measured by the catalogue (executes_now), never a claim of its own
         "role")
#  W2102 (P8.3; merged round A02) - the services ATS watches are rows of this census too, each with an operations block
SERVICE_KINDS = ("volume", "store", "route_group", "check", "heartbeat", "step", "gateway", "provider")
NOT_REACHED = "not reached"
RAN = "ran on a recorded path"
NOT_RUN = "not run here"
NONE = "none"
NOT_MEASURED = "not measured"
NATIVE = ("fully native", "optional external", "needs external", "blocked")
NATURE = ("real", "modelled", "narrative", "simulated")
NOT_CLASSIFIED = "not classified"
#  the vocabulary ruling of 2026-10-09 (evening): none of these is ever a capability's name or word here
BANNED = ("Growing Tip", "Latent Cell", "OGE", "HAIRMS", "mitochondria", "metamorphosis")
NOTHING = "examined nothing"
APP = "apps/workstation-superapp/src/App.tsx"
_GW = {"query_meta", "query", "stream_meta", "stream",
       #  W2909 (review of W2901, which regenerated the census): every model call now goes through the gate's two
       #  doors, gateway.governed and gateway.run_admitted, so they are model calls too
       "governed", "run_admitted"}
_ORC = {"complete", "orchestrate_tree", "swarm", "ensemble"}

COLUMNS = {
    "exists": "true only with the file or row it was read from (sources), never from a name",
    "reached": ("the route or page that reaches it, as a source names it; \"not reached\" when no source read here "
                "names one (it may still be reached by a path no source records)"),
    "executes": ("\"ran on a recorded path\" only where a source records a run: a layer quality.py records as engaged "
                 "on a quality record's path; else \"not run here\". The read census's walk (test_w1737) calls every "
                 "mounted GET but a stream, and each declared preview, once on a fresh root, whatever it answers; it "
                 "keeps no record per route and its own report lists the GETs that did not answer 2xx, so a route it "
                 "calls reads \"not run here\" with that said in executes_basis. The fabric's availability reading is "
                 "not a run: it says itself that whether an engine succeeds is known only by running it"),
    "verified": ("the guards a source names as holding it: docs/COVERAGE_REGISTER.json's driven_by and guarded_by, "
                 "docs/PAGE_GUARD_CENSUS.json's tests of the page's own file (a page written inline in App.tsx has "
                 "none: a test naming App.tsx holds its route table, not that page), route_inventory's isolation "
                 "classes (DRIVEN: test_w1719_; ENTITY: test_w1075_: a second person's isolation, not the whole "
                 "answer); else \"none\""),
    "effective": "\"not measured\": no source read here holds a measure with its denominator",
    "native": ("fully native / optional external / needs external / blocked, about model calls only, read from the "
               "data-class rule (agentic_core/ai/data_class.py) and what each resource declares it needs; \"not "
               "classified\" where no source says (a route whose own module reaches no model call: calls into other "
               "modules are not followed). No source read here holds a capability that needs an outside service or "
               "is blocked today, so those two words are not used yet"),
    "operations": ("W2102 (P8.3), on each service row (the data volume, a store, a route group, a check, the heartbeat "
                   "and its named steps, the gateway and its providers, a page): its kind; its criticality, joined "
                   "from docs/SERVICE_CRITICALITY.json (\"not declared\" where no row names it; never defaulted, never "
                   "inherited); health_contract, the probe of agentic_core/ops/probes.py that reads it, or \"none "
                   "yet\"; recovery_actions (\"none: escalate\" until A06); depends_on, read statically (the "
                   "module's imports by ast, the stores it names through agentic_core/retention.py's walk, the "
                   "providers the gateway's circuits name, the API paths a page's own file names); guards (the "
                   "census's guard column for its routes or page, else \"none\"); a store says whether the retention "
                   "register holds it. Its blast radius is computed on read (GET /api/v1/ops/services)"),
    "role": ("G107 (P18.1), on each role row (a seat of agentic_core/api/swarm.py's one catalogue): its tier, its "
             "reporting_line, its default_state and role_executes, what runs for it as the catalogue measures it from "
             "the code that engages it by its key: runs, runs as the Board body, advises on request, or charter only"),
    "lab": ("W2500 (P12.1), on each resource row: the registry's own five fields, copied - hardware {cpu, gpu: none | "
            "optional | required, memory_floor_mb with its basis}, determinism (deterministic | seeded | "
            "nondeterministic), licence_ref (a PERMITTED_USE row id or \"not checked\"), data_class and verification "
            "(the Instrument Cell criterion kinds a run of it is assessed on)"),
    "nature": ("real / modelled / narrative / simulated, copied from the fabric's own reading of a resource (its "
               "handler's kind, whether it runs its engine) and quality.py's layer state; a route carries the nature "
               "of the resource whose endpoint it is; \"not classified\" elsewhere. No source read here calls "
               "anything simulated today, so that word is not used yet"),
}
WALK_SAID = ("called once by the read census's walk (test_w1737) on a fresh root, whatever it answered; the walk keeps "
             "no record per route, so no run is recorded here")
RELEASE_CRITICAL = ("not held: no source read here marks a capability release-critical. The census's guard drives three "
                    "with the external switch on and every key empty (a domain tool, the founder's journey and the "
                    "Quran platform's status read) and each answers from the floor")


class Refused(SystemExit):
    pass


# ── the fresh root, and no outbound connection ────────────────────────────────────────────────────────────────────
def _isolate() -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp(prefix="capability-census-"))
    for k in ISOLATION:                                    # each its own place under the fresh root, as read_census.py
        os.environ[k] = str(root if k == "DATA_DIR" else root / k.lower())
    os.environ["AI_DISABLE_LOCAL"] = "1"

    def _refuse(*_a, **_k):
        raise OSError("capability_census: no outbound connection while the census reads the route table")
    _orig = socket.socket.connect

    def _connect(self, address, *a, **k):
        if self.family == getattr(socket, "AF_UNIX", None):
            return _orig(self, address, *a, **k)
        #  Windows has no socketpair of its own: socket.socketpair joins two loopback sockets of this process (asyncio's
        #  self-pipe at every event loop). That connect, from that function, to loopback, is let through (review 1;
        #  the same rule as test_w1753's guard); any other is refused
        caller = sys._getframe(1).f_code
        if (caller.co_name in ("_fallback_socketpair", "socketpair") and caller.co_filename == socket.__file__
                and isinstance(address, tuple) and str(address[0]) in ("127.0.0.1", "::1")):
            return _orig(self, address, *a, **k)
        return _refuse()
    socket.socket.connect = _connect                       # this process only
    socket.socket.connect_ex = lambda self, address: _refuse()
    socket.create_connection = _refuse
    return root


def _load_script(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _rel(path: Any) -> Optional[str]:
    try:
        return pathlib.Path(path).resolve().relative_to(ROOT.resolve()).as_posix()
    except (ValueError, TypeError, OSError):
        return None


def _mod_file(module: str) -> Optional[str]:
    base = ROOT / pathlib.Path(*module.split("."))
    for cand in (base.with_suffix(".py"), base / "__init__.py"):
        if cand.is_file():
            return cand.relative_to(ROOT).as_posix()
    return None


# ── what a module's own code calls (an AST read; calls into other modules are not followed) ──────────────────────
def _calls_model(node: ast.AST, ai_names: set) -> bool:
    for c in ast.walk(node):
        if not isinstance(c, ast.Call):
            continue
        f = c.func
        if isinstance(f, ast.Name) and f.id in ai_names:
            return True
        if isinstance(f, ast.Attribute):
            recv = ast.unparse(f.value).lower()
            if f.attr in _GW and "gateway" in recv:
                return True
            if f.attr in _ORC and ("orchestrat" in recv or "native" in recv):
                return True
            if f.attr == "ai_text":
                return True
    return False


_FACTS: Dict[str, Dict[str, Any]] = {}


def module_facts(rel: str) -> Dict[str, Any]:
    """{reaches: {function: bool}, domain: str | None}: which top-level functions of the module reach a model call
    within the module (directly, or through a function of the same module they call by name), and the domain the
    module binds its domain tool to (functools.partial(ai_text, domain=...)), if any."""
    if rel in _FACTS:
        return _FACTS[rel]
    out: Dict[str, Any] = {"reaches": {}, "domain": None, "read": False}
    try:
        tree = ast.parse((ROOT / rel).read_bytes().decode("utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        _FACTS[rel] = out
        return out
    out["read"] = True
    ai_names = {"ai_text"} | {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
                              for a in n.names if a.name == "ai_text"}
    #  W2909's gate doors, imported by name from the gateway (from agentic_core.ai.gateway import run_admitted)
    ai_names |= {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
                 and (n.module or "").endswith("gateway") for a in n.names if a.name in ("governed", "run_admitted")}
    for n in tree.body:
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and ast.unparse(n.value.func).endswith("partial"):
            args = n.value.args
            if args and isinstance(args[0], ast.Name) and args[0].id in ai_names:
                for kw in n.value.keywords:
                    if kw.arg == "domain" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                        out["domain"] = kw.value.value
    funcs: Dict[str, ast.AST] = {}
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs[n.name] = n
        elif isinstance(n, ast.ClassDef):
            for m in n.body:
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    funcs[f"{n.name}.{m.name}"] = m
    direct = {q: _calls_model(f, ai_names) for q, f in funcs.items()}
    edges = {q: {c.func.id for c in ast.walk(f) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
                 and c.func.id in funcs} for q, f in funcs.items()}
    reach = dict(direct)
    changed = True
    while changed:
        changed = False
        for q in funcs:
            if not reach[q] and any(reach.get(t) for t in edges[q]):
                reach[q] = changed = True
    out["reaches"] = reach
    _FACTS[rel] = out
    return out


# ── the census ────────────────────────────────────────────────────────────────────────────────────────────────────
def _entry(cid: str, kind: str, owner: str, sources: List[str], **cols) -> Dict[str, Any]:
    e = {"id": cid, "kind": kind, "owner": owner}
    if cols.get("what"):
        e["what"] = cols["what"]
    e["sources"] = sources
    if cols.get("operations"):
        e["operations"] = cols["operations"]
    for k, default in (("exists", True), ("reached", NOT_REACHED), ("executes", NOT_RUN), ("executes_basis", ""),
                       ("verified", NONE),
                       ("effective", NOT_MEASURED), ("native", NOT_CLASSIFIED), ("native_basis", ""),
                       ("nature", NOT_CLASSIFIED), ("nature_basis", "")):
        e[k] = cols.get(k, default)
    if not e["executes_basis"]:
        del e["executes_basis"]
    if not e["native_basis"]:
        del e["native_basis"]
    if not e["nature_basis"]:
        del e["nature_basis"]
    return e


def build() -> Dict[str, Any]:
    tmp = _isolate()
    try:
        return _build()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _held_register() -> Dict[str, Any]:
    """The tracked register as it stands (its `leads` block is the Owner's search's, carried here, never written)."""
    try:
        return json.loads((ROOT / OUT).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _build() -> Dict[str, Any]:
    sys.path.insert(0, str(ROOT))
    from agentic_core import capability_lifecycle as cl
    unread: List[str] = []
    from fastapi.routing import APIRoute
    from agentic_core import route_inventory as ri
    paths, rcensus = ri.mounted_paths()
    if paths is None:
        raise Refused(f"capability_census: REFUSED - {NOTHING}: the route census could not be read "
                      f"({rcensus.get('error')})")
    from agentic_core.app_mvp import app
    from agentic_core.ai import data_class as dc
    from agentic_core.api import resource_fabric as fab
    from agentic_core.api import instrument_cell as ic
    from agentic_core import cognitive as cog
    from agentic_core.cognitive import registry as creg
    from agentic_core.vbs import quality as q
    from agentic_core import taxonomy as tx
    rc = _load_script("_w2000_read_census", "scripts/read_census.py")
    asc = _load_script("_w2000_surface_census", "scripts/audit_surface_census.py")
    read_doc = json.loads((ROOT / "docs/READ_CENSUS.json").read_text(encoding="utf-8"))
    pg = json.loads((ROOT / "docs/PAGE_GUARD_CENSUS.json").read_text(encoding="utf-8"))
    holds = json.loads((ROOT / "docs/HOLDS_REGISTER.json").read_text(encoding="utf-8"))
    cov = json.loads((ROOT / "docs/COVERAGE_REGISTER.json").read_text(encoding="utf-8"))
    caps: List[Dict[str, Any]] = []

    # domain modules: which module binds which domain to its domain tool (the data-class declaration)
    domain_module: Dict[str, Tuple[str, str]] = {}
    route_rows = []
    served: Dict[str, set] = {}
    for r in app.routes:
        if not isinstance(r, APIRoute):
            continue
        served.setdefault(r.path, set()).update(r.methods or set())
        if not (r.path.startswith("/api/") or r.path == "/health"):
            continue
        fn = inspect.unwrap(r.endpoint)
        try:
            rel = _rel(inspect.getsourcefile(fn))
        except TypeError:
            rel = None
        if rel is None:
            unread.append(f"route {sorted(r.methods or ())} {r.path}: its handler's file is not in the tree")
            continue
        facts = module_facts(rel)
        if not facts["read"]:
            unread.append(f"{rel}: the module could not be parsed")
        if facts["domain"] and facts["domain"] not in domain_module:
            domain_module[facts["domain"]] = (fn.__module__, rel)
        for m in sorted(r.methods or ()):
            if m not in ("HEAD", "OPTIONS"):
                route_rows.append((m, r.path, fn, rel, facts))

    # ── resources (built first: a route that is a resource's endpoint carries its nature) ──
    handlers = ic._handler_ids()
    res_by_door: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for row in fab._REGISTRY:
        rid = row["id"]
        needs = row.get("needs")
        mods = [n["module"] for n in (needs or []) if n.get("kind") == "module"]
        owner = mods[0] if mods else "agentic_core.api.resource_fabric"
        src = [f"agentic_core/api/resource_fabric.py#_REGISTRY {rid}",
               f"agentic_core/api/instrument_cell.py#availability's reading of {rid} (handler branch, handler kind)"]
        door, methods = row.get("endpoint"), set(row.get("methods") or [])
        retired = ic.endpoint_retirement(door)["retired"] if door else None
        has_handler = handlers is not None and (rid in handlers or rid in ic._RUNNER_OWNED)
        if door and served.get(door) and methods & served[door] and not retired:
            reached = f"{sorted(methods & served[door])[0]} {door}"
        elif has_handler:
            reached = "POST /api/v1/resources/compositions/{cid}/run" + (
                f" (its own door {door} is retired and answers 410)" if retired else
                " (the fabric's composition run; its declared endpoint is not served with its method)")
        else:
            reached = NOT_REACHED
        if handlers is None:
            unread.append(f"resource {rid}: the fabric's handler source could not be read")
            nature, nb = NOT_CLASSIFIED, "the fabric's handler source could not be read"
        elif has_handler:
            k = fab._resource_kind(rid)
            nature = {"facility_run": "real", "status_read": "real", "query": "real", "blueprint": "modelled",
                      "narrative": "narrative"}[k]
            nb = f"the fabric's handler kind {k}, whose output the fabric describes as: {fab._KIND_PHRASE[k]}"
        else:
            nature = "narrative"
            nb = ("the fabric has no handler branch for it: composing it adds a prompt stage to the swarm and does not "
                  "run its engine (instrument_cell.availability, prompt_stage_only)")
        kinds = {n.get("kind") for n in (needs or [])}
        form = getattr(fab, "_FORM_BY_ID", {}).get(rid)
        form_domain = form.get("domain") if form else None
        if form_domain and str(form_domain).lower() in dc.LEAVES_ON_CONFIRMATION and kinds & {"completion", "model"}:
            native = "optional external"
            native_b = (f"a {form_domain} form: LEAVES_ON_CONFIRMATION lets it leave only on the person's own "
                        "confirmation that the learners are adults; children's education stays on the platform")
            src.append(f"agentic_core/ai/data_class.py#LEAVES_ON_CONFIRMATION {str(form_domain).lower()}")
        elif form_domain and dc.kept_in(str(form_domain).lower()):
            native = "fully native"
            native_b = (f"a {form_domain} form: KEPT_IN_DOMAINS keeps its material on the platform "
                        f"({dc.kept_in(str(form_domain).lower())})")
            src.append(f"agentic_core/ai/data_class.py#KEPT_IN_DOMAINS {str(form_domain).lower()}")
        elif kinds & {"completion", "model"}:
            native = "optional external"
            native_b = ("it declares a completion or a model need: the floor answers it natively, and an outside model "
                        "serves it only with the Owner's switch on and its class allowed")
        else:
            native, native_b = NOT_CLASSIFIED, ("it declares no completion or model need, and what its engine calls "
                                                "once started is not declared (the fabric's own scope)")
        e = _entry(f"resource:{rid}", "resource", owner, src, what=row.get("name"), reached=reached,
                   native=native, native_basis=native_b, nature=nature, nature_basis=nb)
        #  W2500 (O01, P12.1 clause 3) - the registry's five lab fields, as its own words
        e["lab"] = {f: row.get(f) for f in fab.LAB_FIELDS}
        caps.append(e)
        if door:
            for m in methods:
                res_by_door[(m, door)] = e

    # ── routes ──
    ids = {(r["method"], r["path"]): r for r in ri.id_census(app)}
    walk_src = "scripts/read_census.py#the walk calls every mounted GET (streams skipped by path)"
    previews = {(p.get("method"), p.get("path")) for p in read_doc.get("previews") or []}
    for m, path, fn, rel, facts in route_rows:
        cid = f"route:{m} {path}"
        src = [f"{rel}#{m} {path}", "agentic_core/route_inventory.py#mounted_paths"]
        reached = f"{m} {path}" if path in paths else NOT_REACHED
        executes, eb = NOT_RUN, ""
        if m == "GET" and not any(s in path for s in rc.STREAMS):
            eb = WALK_SAID
            src.append(walk_src)
        elif (m, path) in previews:
            eb = WALK_SAID
            src.append(f"docs/READ_CENSUS.json#previews {m} {path}")
        row = ids.get((m, path))
        verified = NONE
        if row and row.get("class") == ri.DRIVEN:
            verified = ["test_w1719_"]
            src.append(f"agentic_core/route_inventory.py#id_census {row.get('kind')}: DRIVEN")
        elif row and row.get("class") == ri.ENTITY:
            verified = ["test_w1075_"]
            src.append(f"agentic_core/route_inventory.py#id_census {row.get('kind')}: ENTITY")
        qual = fn.__qualname__
        listed = dc.NEEDS_NO_CLASS.get((rel, qual))
        reach = facts["reaches"].get(qual, False)
        dom = facts["domain"]
        if listed:
            native, nb = "fully native", "NEEDS_NO_CLASS: " + listed.split(";")[0]
            src.append(f"agentic_core/ai/data_class.py#NEEDS_NO_CLASS ({rel}, {qual})")
        elif not reach:
            native, nb = NOT_CLASSIFIED, ("no model call within its own module's reach (calls into other modules are "
                                          "not followed)")
        elif dom and dom.lower() in dc.LEAVES_ON_CONFIRMATION:
            native, nb = "optional external", (f"its module binds domain {dom}: LEAVES_ON_CONFIRMATION lets it leave "
                                               "only on the person's own confirmation that the learners are adults; "
                                               "children's education stays on the platform")
            src.append(f"agentic_core/ai/data_class.py#LEAVES_ON_CONFIRMATION {dom.lower()}")
        elif dom and dc.kept_in(dom.lower()):
            native, nb = "fully native", f"its module binds domain {dom}; KEPT_IN_DOMAINS: {dc.kept_in(dom.lower())}"
            src.append(f"agentic_core/ai/data_class.py#KEPT_IN_DOMAINS {dom.lower()}")
        else:
            native, nb = "optional external", ("it reaches a model call: the floor answers it natively, and an outside "
                                               "model serves it only with the Owner's switch on and its class allowed")
        res = res_by_door.get((m, path))
        if res and res["nature"] != NOT_CLASSIFIED:
            nature, nab = res["nature"], f"the endpoint of {res['id']}: {res.get('nature_basis', '')}"
            src.append(f"agentic_core/api/resource_fabric.py#_REGISTRY {res['id'][len('resource:'):]}")
        else:
            nature, nab = NOT_CLASSIFIED, ""
        caps.append(_entry(cid, "route", fn.__module__, src, reached=reached, executes=executes, executes_basis=eb,
                           verified=verified,
                           native=native, native_basis=nb, nature=nature, nature_basis=nab))

    # ── engines ──
    for et in creg.EngineType:
        tier = creg.ENGINE_TIERS.get(et)
        impl = cog._IMPLEMENTED.get(et)
        src = [f"agentic_core/cognitive/registry.py#EngineType.{et.name} ({getattr(tier, 'value', 'no tier')})"]
        if impl:
            f = _mod_file(impl[0])
            src.append(f"agentic_core/cognitive/__init__.py#_IMPLEMENTED {et.value}: {impl[0]}.{impl[1]}")
            exists = bool(f)
            if f:
                src.append(f"{f}#{impl[1]}")
            owner = impl[0]
        else:
            src.append(f"agentic_core/cognitive/__init__.py#_IMPLEMENTED (not there: declared and absent)")
            exists, owner = False, "agentic_core.cognitive.registry"
        caps.append(_entry(f"engine:{et.value}", "engine", owner, src, exists=exists))

    # ── layers (named by the file that is the layer; the anatomical label stays the source's row) ──
    for label, st in q.LAYER_STATE.items():
        m = re.search(r"agentic_core/[\w/]+\.py", st.get("basis", ""))
        f = m.group(0) if m else None
        src = [f"agentic_core/vbs/quality.py#LAYER_STATE[{label!r}]"]
        if not f:
            unread.append(f"quality.py LAYER_STATE[{label!r}]: its basis names no file")
            continue
        state = st.get("state")
        nature = {"engaged_with_value": "real", "engaged_no_value": "real", "implemented_not_on_this_path": "real",
                  "measurement_under_this_name": "real"}.get(state, NOT_CLASSIFIED)
        prefix = re.search(r"(/api/[\w/-]+)", st.get("basis", ""))
        reached = NOT_REACHED
        if prefix and any(p.startswith(prefix.group(1)) for p in paths):
            reached = f"the routes under {prefix.group(1)}"
        elif any(rr[3] == f for rr in route_rows):          # the layer's file is itself a mounted route module
            reached = f"the routes whose handlers are written in {f}"
            src.append("agentic_core/route_inventory.py#mounted_paths")
        caps.append(_entry(f"layer:{f}", "layer", f[:-3].replace("/", "."), src, exists=(ROOT / f).is_file(),
                           reached=reached,
                           executes=RAN if state in ("engaged_with_value", "engaged_no_value") else NOT_RUN,
                           nature=nature, nature_basis=f"quality.py's layer state {state}"))

    # ── pages ──
    app_src = (ROOT / APP).read_text(encoding="utf-8")
    pages, _redirects, unparsed, _declared = asc.parse_pages(app_src)
    for u in unparsed:
        unread.append(f"{APP}: a <Route> whose path or element could not be parsed ({u})")
    files = asc.page_files(app_src)
    tests_of: Dict[str, List[str]] = {}
    for name, t in (pg.get("tests") or {}).items():
        for page in t.get("pages") or []:
            tests_of.setdefault(page, []).append(name)
    src_dir = ROOT / "apps/workstation-superapp/src"
    for p in pages:
        imp = files.get(p["component"])
        f = None
        if imp:
            for cand in (imp + ".tsx", imp + ".ts", imp + "/index.tsx"):
                if (src_dir / cand).resolve().is_file():
                    f = (src_dir / cand).resolve().relative_to(ROOT.resolve()).as_posix()
                    break
            if f is None:
                unread.append(f"page {p['path']}: {p['component']} is imported from {imp}, which is not a file")
        f = f or APP
        src = [f"{APP}#<Route path=\"{p['path']}\" element={{<{p['component']} />}}>"]
        if f != APP:
            src.append(f"{f}#{p['component']}")
        tests = sorted(tests_of.get(f, [])) if f != APP else []    # inline in App.tsx: its tests hold the table
        if tests:
            src.append(f"docs/PAGE_GUARD_CENSUS.json#tests naming {f}")
        caps.append(_entry(f"page:{p['path']}", "page", f, src, what=p["component"], exists=(ROOT / f).is_file(),
                           reached=f"page route {p['path']}", verified=tests or NONE))

    # ── holds ──
    for h in holds.get("holds") or []:
        site = h.get("site") or {}
        built = bool(h.get("built"))
        src = [f"docs/HOLDS_REGISTER.json#{h['id']}"]
        if site.get("file"):
            src.append(f"{site['file']}#{site.get('check', '')}".rstrip("#"))
        caps.append(_entry(f"hold:{h['id']}", "hold", site.get("file") or "docs/HOLDS_REGISTER.json", src,
                           what=h.get("what"), exists=built and bool(site.get("file")),
                           reached=(site.get("asked_by") if built and site.get("asked_by") else NOT_REACHED)))

    # ── realms and domains ──
    for r in tx.REALMS:
        caps.append(_entry(f"realm:{r}", "realm", "agentic_core.taxonomy", [f"agentic_core/taxonomy.py#REALMS {r}"],
                           what=tx.REALM_LABELS.get(r)))

    def _domain_native(d: str) -> Tuple[str, str, List[str]]:
        k = dc.kept_in(d)
        if d in dc.LEAVES_ON_CONFIRMATION:
            return ("optional external", "LEAVES_ON_CONFIRMATION: it leaves only on the person's own confirmation, for "
                    "one request, that the learners are adults and no child's details were entered; children's "
                    "education stays on the platform",
                    [f"agentic_core/ai/data_class.py#LEAVES_ON_CONFIRMATION {d}"])
        if k:
            return "fully native", f"KEPT_IN_DOMAINS: {k}", [f"agentic_core/ai/data_class.py#KEPT_IN_DOMAINS {d}"]
        return ("optional external", "not in KEPT_IN_DOMAINS: its material may leave declared person_entered, once the "
                "religious-content screen has read it, only with the Owner's switch on",
                ["agentic_core/ai/data_class.py#KEPT_IN_DOMAINS (not there)"])

    for d in tx.DOMAINS:
        native, nb, nsrc = _domain_native(d)
        src = [f"agentic_core/taxonomy.py#DOMAINS {d}"] + nsrc
        owner, reached = "agentic_core.taxonomy", NOT_REACHED
        if d in domain_module:
            mod, rel = domain_module[d]
            owner = mod
            src.append(f"{rel}#functools.partial(ai_text, domain=\"{d}\")")
            reached = f"the routes of {mod}"
        caps.append(_entry(f"domain:{d}", "domain", owner, src, what=tx.DOMAIN_LABELS.get(d), reached=reached,
                           native=native, native_basis=nb))
    # the two classes the rule keeps whatever the domain's other material does
    if dc.KEPT_IN_DOMAINS.get("education") == "children_education":
        caps.append(_entry("domain:education:children", "domain", "agentic_core.ai.data_class",
                           ["agentic_core/ai/data_class.py#KEPT_IN_DOMAINS education: children_education",
                            "agentic_core/ai/data_class.py#BARRED children_education"],
                           what="children's education", native="fully native",
                           native_basis="BARRED: " + dc.BARRED.get("children_education", "")))
    if "legal_matter" in dc.BARRED:
        caps.append(_entry("domain:law:legal-matter", "domain", "agentic_core.ai.data_class",
                           ["agentic_core/ai/data_class.py#BARRED legal_matter"], what="the live legal matter's folder",
                           native="fully native", native_basis="BARRED: " + dc.BARRED["legal_matter"]))
    for row in cov.get("rows") or []:
        d = str(row.get("domain", "")).lower()
        native, nb, nsrc = _domain_native(d)
        owner = domain_module.get(d, ("agentic_core.taxonomy",))[0]
        guards = [g for k in ("driven_by", "guarded_by") for g in (
            row.get(k) if isinstance(row.get(k), list) else [row.get(k)]) if g]
        src = [f"docs/COVERAGE_REGISTER.json#{row['id']} ({row.get('state')})"] + nsrc
        caps.append(_entry(f"domain:{d}:{row['id']}", "domain", owner, src, what=row.get("subject"),
                           exists=row.get("state") not in ("nothing_built", "excluded"),
                           verified=guards or NONE, native=native, native_basis=nb))

    # ── W2901 (MCP-A01): the MCP servers register's rows and their tools (no admission is read here: the row in
    #    docs/PERMITTED_USE.json admits, and every row is held). Projections are MCP-A03's (W2903), below. ──
    from agentic_core.mcp import servers as mcp_servers
    reg = mcp_servers.read()
    if not reg["ok"]:
        unread.append(f"docs/MCP_SERVERS.json: {reg['why']}")
    for sid, row in sorted((reg.get("rows") or {}).items()):
        built = (ROOT / (row["module"].replace(".", "/") + ".py")).is_file()    # the server's module, not the row
        caps.append(_entry(f"mcp_server_row:{sid}", "mcp_server_row", "agentic_core.mcp.servers",
                           [f"docs/MCP_SERVERS.json#{sid}"], what=f"{row['trust_class']} server {row['module']}",
                           exists=built, nature=NOT_CLASSIFIED,
                           nature_basis=f"a {row['lifecycle']} row: the outbound client (MCP-A04, merged round G10) "
                                        "calls a row only through agentic_core/mcp/perimeter.py, whose admission is "
                                        "the PERMITTED_USE row's alone (held, admission false)"))
        for t in row["tools"]:
            caps.append(_entry(f"mcp_tool:{sid}.{t['name']}", "mcp_tool", "agentic_core.mcp.servers",
                               [f"docs/MCP_SERVERS.json#{sid} tools {t['name']}"], what=t["name"], exists=built))
    #  W2903 (MCP-A03, P14.3): each projection the read-only server serves; it starts only on the Owner's dated row.
    #  verified is "none": no source this census reads (the coverage register, the page guard census, the route
    #  inventory) names a guard of a projection, and a test-name prefix is not a guard (test_w2000 L1)
    from agentic_core.mcp import projections as mcp_projections
    for pid, scope in mcp_projections.PROJECTIONS:
        caps.append(_entry(f"mcp_projection:{pid}", "mcp_projection", "agentic_core.mcp.projections",
                           [f"agentic_core/mcp/projections.py#PROJECTIONS {pid}"], what=f"{pid} ({scope})",
                           nature=NOT_CLASSIFIED,
                           nature_basis=("served only by python -m agentic_core.mcp serve --grant, which refuses to "
                                         "start without the Owner's dated decision (admission false)")))

    #  merged round G13 (W3301, AP-02; I3) - THE COMPATIBILITY REGISTER'S ROWS ARE ROWS OF THIS ONE REGISTER: one
    #  capability of kind protocol per namespace, read from docs/PROTOCOL_REGISTER.json by agentic_core/interop/
    #  versions.py (a register not read whole is named under unread, never guessed). exists is "built" or "built, off";
    #  a pinned namespace no round has built yet does not exist here
    from agentic_core.interop import versions as interop_versions
    try:
        proto_reg = interop_versions.read_register(ROOT)
        proto_rows = {r["namespace"]: r for r in proto_reg["rows"]}
    except interop_versions.Refused as r:
        proto_reg, proto_rows = {}, {}
        unread.append(f"{interop_versions.REGISTER_REL}: {r}")
    for ns, row in sorted(proto_rows.items()):
        pend = sum(1 for f in row["schema_files"] if f["sha256"] is None) + len(interop_versions.declared_left(row))
        caps.append(_entry(f"protocol:{ns}", "protocol", "agentic_core.interop.versions",
                           [f"{interop_versions.REGISTER_REL}#{ns}"],
                           what=f"{row['name']}" + (f", pinned {row['pinned_version']}" if row["pinned_version"] else ""),
                           exists=row["status"] in ("built", "built_off"), nature=NOT_CLASSIFIED,
                           nature_basis=(f"the register's status {row['status']}: "
                                         f"{(proto_reg.get('statuses') or {}).get(row['status'], row['status'])}; "
                                         f"{len(row['schema_files'])} schema file(s), {pend} pending the Owner's "
                                         "sitting (1)")))

    #  merged round G39 (OS-07a W3016, OS-07c W3018, OS-07d W3019; P15.18; I3) - EACH SEPARATE SERVICE IS A ROW OF THIS
    #  ONE REGISTER, kind outside_service: its licence as its own project states it and V11's class for those words, the
    #  licence boundary (a separate process at a loopback address; nothing of it in this tree, the image or a lock), its
    #  switch (off) and the endpoints its adapter may call. exists is the adapter's module; the service itself is never
    #  here, and its live use is the Owner's
    from agentic_core.adapters import service as outside
    for name, svc in sorted(outside.SERVICES.items()):
        mod = f"agentic_core/adapters/{name}.py"
        e = _entry(f"outside_service:{name}", "outside_service", f"agentic_core.adapters.{name}",
                   ["agentic_core/adapters/service.py#SERVICES " + name, mod],
                   what=f"{svc.product}: a separate service reached by its adapter", exists=(ROOT / mod).is_file(),
                   nature=NOT_CLASSIFIED,
                   nature_basis=(f"built, off: {svc.switch} is off and the adapter runs on recorded fixtures only; "
                                 "the live run is the Owner's (Sitting 1)"))
        lic = cl.classify_licence(svc.licence)
        e.update({"licence_declared": svc.licence, "licence_class": lic["class"],
                  "licence_boundary": outside.LICENCE_BOUNDARY, "switch": svc.switch, "switch_default": "off",
                  "endpoints": [f"{m} {p}" for m, p in svc.allowed]})
        caps.append(e)

    #  merged round G60 (BM-23..BM-27, W3124-W3128; P16.34-P16.38; I3) - THE HEAVY TOOLS, five rows of the same kind:
    #  three separate services on the kit (HEAVY_SERVICES) and two libraries in their own pinned worker environments
    #  (WORKERS), each with its licence class and its switch (off). exists is the migration module that uses it
    for name, svc in sorted(outside.HEAVY_SERVICES.items()):
        mod = {"cdc": "cdc", "tika": "extract_text", "pm4py": "process_mining"}[name]
        mod = f"agentic_core/migration/{mod}.py"
        e = _entry(f"outside_service:{name}", "outside_service", mod.replace("/", ".")[:-3],
                   ["agentic_core/adapters/service.py#HEAVY_SERVICES " + name, mod],
                   what=f"{svc.product}: a separate service ({svc.item}), reached on a loopback address only",
                   exists=(ROOT / mod).is_file(), nature=NOT_CLASSIFIED,
                   nature_basis=(f"built, off: {svc.switch} is off and the module runs on recorded fixtures only; its "
                                 f"runtime ({svc.runtime.split(' (')[0]}) and the live run are the Owner's (a Sitting)"))
        lic = cl.classify_licence(svc.licence)
        e.update({"licence_declared": svc.licence, "licence_class": lic["class"],
                  "licence_boundary": outside.LICENCE_BOUNDARY, "switch": svc.switch, "switch_default": "off",
                  "endpoints": [f"{m} {p}" for m, p in svc.allowed + svc.sends], "item": svc.item})
        caps.append(e)
    for name, wk in sorted(outside.WORKERS.items()):
        e = _entry(f"outside_service:{name}", "outside_service", wk.module.replace("/", ".")[:-3],
                   ["agentic_core/adapters/service.py#WORKERS " + name, wk.module, wk.lock],
                   what=f"{wk.product}: a library in its own pinned worker environment ({wk.item}), never imported",
                   exists=(ROOT / wk.module).is_file(), nature=NOT_CLASSIFIED,
                   nature_basis=(f"built, off: {wk.switch} is off, its lock is pending and its lead "
                                 f"({wk.lead_id}) is not promoted; pinning its environment is the Owner's (a Sitting)"))
        lic = cl.classify_licence(wk.licence)
        e.update({"licence_declared": wk.licence, "licence_class": lic["class"],
                  "licence_boundary": "its own pinned worker environment behind ext_runner's subprocess boundary "
                                      "(network none); never in the product's process, image or lock",
                  "switch": wk.switch, "switch_default": "off", "lock": wk.lock, "lead_id": wk.lead_id,
                  "state": "lead: not promoted", "item": wk.item})
        caps.append(e)

    #  merged round G27 (OS-03b W3010, OS-03c W3011, AP-23 W3322; P15.14; I3) - EACH CODING-AGENT ADAPTER IS A ROW OF
    #  THIS ONE REGISTER, kind agent_adapter: its transport, its licence as its project states it (from memory, read at
    #  sitting (1)) and V11's class for those words, its switch (off), its pin's status and, for a hosted client, its
    #  permitted-use row (admission false). A lead, never promoted here: promotion is a person's after OS-02a
    from agentic_core.adapters.agents import kit as agent_kit
    _pins = agent_kit.read_pins()
    for name, ag in sorted(agent_kit.AGENTS.items()):
        e = _entry(f"agent_adapter:{name}", "agent_adapter", "agentic_core.adapters.agents.kit",
                   ["agentic_core/adapters/agents/kit.py#AGENTS " + name, "locks/worker/agents.json#" + name],
                   what=f"{ag.product}: run only inside OS-03a's box against the stub local endpoint",
                   exists=(ROOT / "agentic_core/adapters/agents/kit.py").is_file(), nature=NOT_CLASSIFIED,
                   nature_basis=(f"built, off: {ag.switch} is off; a lead, not promoted; its program's pin is "
                                 f"{(_pins.get(name) or {}).get('status', 'absent')} (the Owner's sitting (1))"))
        lic = cl.classify_licence(ag.licence)
        e.update({"transport": ag.transport, "hosted": ag.hosted, "licence_declared": ag.licence,
                  "licence_class": lic["class"], "switch": ag.switch, "switch_default": "off",
                  "use_row": ag.use_row, "state": "lead: not promoted"})
        caps.append(e)

    #  G107 (P18.1; FU-3121) - EVERY SEAT OF THE ONE CATALOGUE IS A ROW, kind role: the registry that holds it, its
    #  tier and reporting line, and what runs for it as the catalogue measures it (a seat nothing engages reads
    #  "charter only"); the census records no run of its own, so executes stays "not run here"
    from agentic_core.api import swarm as _swarm107
    _src107 = {"board": "agentic_core/api/board.py#_BOARD ", "bto": "agentic_core/catalog/bto.py#BTO_UNITS ",
               "bto_unit": "agentic_core/catalog/bto.py#BTO_UNITS "}
    for st in _swarm107.catalogue():
        ex = st["executes"]
        e = _entry(f"role:{st['seat_id']}", "role", "agentic_core.api.swarm",
                   ["agentic_core/api/swarm.py#catalogue " + st["seat_id"]]
                   + ([_src107[st["tier"]] + st["seat_id"]] if st["tier"] in _src107 else []),
                   what=st["title"], reached=(ex["path"].split(":", 1)[1] if ex.get("path") else NOT_REACHED))
        e.update({"tier": st["tier"], "reporting_line": st["reporting_line"], "role_executes": ex["how"],
                  "default_state": st["default_state"]})
        caps.append(e)

    services = _services(caps, route_rows, unread)
    #  G04 (I3) - the ONE capability register: library rows (the SBOM), lead rows (carried, validated), incumbents
    lib, supply = library_rows(ROOT)
    caps.extend(lib)
    leads, lead_block = lead_rows(ROOT, _held_register(), {e["id"] for e in caps})
    caps.extend(leads)

    if not caps or not route_rows:
        raise Refused(f"capability_census: REFUSED - {NOTHING}: no route or no capability was read, so there is no "
                      "census to write. That is not a pass.")
    order = {k: i for i, k in enumerate(KINDS + SERVICE_KINDS)}
    caps.sort(key=lambda e: (order[e["kind"]], e["id"]))
    seen = set()
    for e in caps:
        if e["id"] in seen:
            raise Refused(f"capability_census: REFUSED - two capabilities read as one id: {e['id']}")
        seen.add(e["id"])
    return {
        "about": ("W2000 (P7.1): what the platform can do, joined from the registries that hold each fact. Generated by "
                  "scripts/capability_census.py and never typed by hand; --check generates it again and names the "
                  "first capability that differs. Each value is read from the sources its entry names; a column no "
                  "source holds says so in its own words. Nothing here is a score, a rank, a maturity level or a "
                  "share of the whole, and nothing here certifies anything."),
        "columns": COLUMNS,
        "release_critical": RELEASE_CRITICAL,
        "unread": sorted(set(unread)),
        "capabilities": caps,
        "services": services,
        #  G04 (V11, OS-01a; I3)
        "licence_classes": {"table": cl.LICENCE_CLASSES, "strictness": list(cl.STRICTNESS),
                            "basis": ("V11's table (agentic_core/capability_lifecycle.py, one owner): only permissive "
                                      "passes a screen; every other class and unknown is held for the Owner's use "
                                      "decision; code and weights are classed apart and the stricter governs")},
        "library_columns": LIBRARY_COLUMNS,
        "supply_chain": supply,
        "functions": incumbents(caps),
        "leads": lead_block,
    }


# ── W2102 (P8.3): the service rows and their operations blocks ─────────────────────────────────────────────────────
def _services(caps: List[Dict[str, Any]], route_rows: list, unread: List[str]) -> Dict[str, Any]:
    """Adds the service rows to `caps` (and an operations block to each page row) and returns the census's services
    block: the table's words, the module graph the blast radius is computed over, and the pinned versions."""
    from agentic_core.ops import inventory as inv
    from agentic_core import retention as ret
    try:
        table = inv.read_table(ROOT / inv.TABLE)
    except inv.Refused as r:
        raise Refused(f"capability_census: REFUSED - {r}") from None
    walk = ret.enumerate_stores()
    reg = ret.load_register()
    graph = inv.module_graph(ROOT)
    stores_of: Dict[str, set] = {}
    for key, v in walk.items():
        for site in v["sites"]:
            stores_of.setdefault(site.rsplit(":", 1)[0], set()).add(f"store:{key}")
    groups: Dict[str, List[str]] = {}
    route_guards: Dict[str, set] = {}
    by_id = {e["id"]: e for e in caps}
    for m, path, fn, rel, _facts in route_rows:
        groups.setdefault(rel, [])
        if path not in groups[rel]:
            groups[rel].append(path)
        v = by_id.get(f"route:{m} {path}", {}).get("verified")
        route_guards.setdefault(rel, set()).update(v if isinstance(v, list) else [])
    is_: Dict[str, str] = {rel: f"route_group:{rel}" for rel in groups}
    for cid, (f, _w) in inv.CHECKS.items():
        is_[f] = cid
    is_[inv.HEARTBEAT_FILE] = inv.HEARTBEAT
    is_[inv.GATEWAY_FILE] = inv.GATEWAY

    def deps(rel: str, extra: Optional[List[str]] = None) -> List[str]:
        out = {is_.get(m, f"module:{m}") for m in graph.get(rel, [])} | stores_of.get(rel, set()) | set(extra or [])
        out.discard(is_.get(rel))
        return sorted(out)

    def ops(sid: str, kind: str, depends_on: List[str], contract: str = inv.NO_CONTRACT, guards: Any = NONE,
            **more) -> Dict[str, Any]:
        crit, basis = inv.criticality_of(sid, kind, table)
        return {"kind": kind, "criticality": crit, "criticality_basis": basis, "health_contract": contract,
                "recovery_actions": inv.NO_ACTION, "depends_on": depends_on, "guards": guards, **more}

    def contract_of_store(name: str) -> str:
        if name in inv.CHAIN_STORES:
            return "chains"
        if name in inv.CONTRACT_STORES:
            return inv.CONTRACT_STORES[name]
        crit, _b = inv.criticality_of(f"store:{name}", "store", table)
        return "stores" if crit == "critical" else inv.NO_CONTRACT

    new: List[Dict[str, Any]] = []
    new.append(_entry(inv.VOLUME, "volume", "agentic_core.config", ["agentic_core/config.py#data_path"],
                      what="the data volume: the data root every store is written under (DATA_DIR)",
                      operations=ops(inv.VOLUME, "volume", [], "data_volume")))
    for s in inv.store_rows(walk, reg):
        new.append(_entry(s["id"], "store", s["owner"], s["sources"], what=s["what"],
                          operations=ops(s["id"], "store", [inv.VOLUME], contract_of_store(s["name"]),
                                         register=s["register"], writers=s["writers"])))
    for rel in sorted(groups):
        g = sorted(route_guards.get(rel) or [])
        new.append(_entry(f"route_group:{rel}", "route_group", rel[:-3].replace("/", "."),
                          [f"{rel}#the routes whose handlers are written here",
                           "agentic_core/route_inventory.py#mounted_paths"],
                          what=f"{len(groups[rel])} route path(s) whose handlers are written in {rel}",
                          reached=f"the routes whose handlers are written in {rel}",
                          operations=ops(f"route_group:{rel}", "route_group", deps(rel), guards=g or NONE)))
    for cid, (f, what) in inv.CHECKS.items():
        new.append(_entry(cid, "check", f[:-3].replace("/", "."), [f"{f}#{cid.split(':', 1)[1]}"], what=what,
                          operations=ops(cid, "check", deps(f), inv.CONTRACT_CHECKS.get(cid, inv.NO_CONTRACT))))
    steps, built = inv.heartbeat_steps(ROOT)
    new.append(_entry(inv.HEARTBEAT, "heartbeat", "agentic_core.organism.heartbeat",
                      [f"{inv.HEARTBEAT_FILE}#OrganismHeartbeat.beat"],
                      what=("the heartbeat: the beat that runs the platform's own steps on its rhythm "
                            f"({len(steps)} steps named in its source; {built} more are named at runtime)"),
                      operations=ops(inv.HEARTBEAT, "heartbeat", deps(inv.HEARTBEAT_FILE), "heartbeat")))
    for st in steps:
        new.append(_entry(f"step:{st}", "step", "agentic_core.organism.heartbeat",
                          [f"{inv.HEARTBEAT_FILE}#_step_failed(\"{st}\")"], what=f"the heartbeat's step {st}",
                          operations=ops(f"step:{st}", "step", [inv.HEARTBEAT])))
    provs = inv.providers(ROOT)
    new.append(_entry(inv.GATEWAY, "gateway", "agentic_core.ai.gateway", [f"{inv.GATEWAY_FILE}#AIGateway"],
                      what="the model gateway: every model call passes it, the native floor first",
                      operations=ops(inv.GATEWAY, "gateway",
                                     deps(inv.GATEWAY_FILE, [f"provider:{p}" for p in provs]), "circuits")))
    for p in provs:
        new.append(_entry(f"provider:{p}", "provider", "agentic_core.ai.gateway",
                          [f"{inv.GATEWAY_FILE}#its circuit check for {p}"],
                          what=f"a model provider the gateway reaches ({p}), behind its circuit",
                          operations=ops(f"provider:{p}", "provider", [], "circuits")))
    for e in caps:
        if e["kind"] != "page":
            continue
        f = e["owner"]
        named = inv.page_paths((ROOT / f).read_text(encoding="utf-8")) if f != APP else []
        e["operations"] = ops(e["id"], "page", [f"route_group:{g}" for g in inv.groups_for_paths(named, groups)],
                              guards=e["verified"],
                              depends_on_basis=("the API paths the page's own file names, matched to the routes "
                                                "that serve them; the components it imports are not followed"
                                                if f != APP else "written inline in App.tsx: no API path of its "
                                                "own is read"))
    caps.extend(new)
    modules = [{"file": rel, "is": is_.get(rel), "imports": imps, "stores": sorted(stores_of.get(rel, set()))}
               for rel, imps in sorted(graph.items())]
    return {
        "about": ("W2102 (P8.3): the services ATS watches are this census's rows that carry an operations block. "
                  "No registry of services is kept anywhere else: each row is read from the source named in its "
                  "sources, and its criticality is the table's. The graph below is what the blast radius of GET "
                  "/api/v1/ops/services is computed over: each module of agentic_core, the service it is (if any), "
                  "the modules it imports and the stores it names, read statically."),
        "table": inv.TABLE,
        "words": {"criticality": list(inv.CRITICALITIES) + [inv.NOT_DECLARED],
                  "declared": list(inv.DECLARED_BY), "health_contract_none": inv.NO_CONTRACT,
                  "recovery_actions_none": inv.NO_ACTION,
                  "register": [inv.IN_REGISTER, inv.NOT_IN_REGISTER]},
        "jobs": inv.JOBS,
        "versions": inv.versions(ROOT),
        "versions_basis": ("requirements*.txt at the root and the root's and the app's package.json, read as "
                           "written: nothing is fetched, nothing upgraded, and no vulnerability is claimed (no "
                           "scanner exists here)"),
        "modules": modules,
    }


# ══ G04 (V11 W2807, P13.22; OS-01a W3002, P15.5; integration I3) - THE ONE CAPABILITY REGISTER'S SUPPLY CHAIN ══════
#  This census is the ONE capability register: beside the capabilities it holds the library rows (every locked
#  package, the SBOM's components, each with its licence as declared, V11's class and commercial_use, its advisories
#  from the dependency record, what imports it, its function and lifecycle), the lead rows (the Owner's search writes
#  the `leads` block; this script carries it and validates it, and never writes a row of it), the licence class table
#  (agentic_core/capability_lifecycle.py, V11's, one owner), the functions and their incumbents, and the findings each
#  raise a FOLLOWUPS row by title. Read from the lock files, the manifests and the records only: nothing is fetched.
#    python scripts/capability_census.py --sbom PATH     # CycloneDX 1.5 JSON of the library rows (an export, untracked)
#    python scripts/capability_census.py --check-supply  # the supply-chain part only, against the tracked register
PY_LOCK = "poetry.lock"
NPM_LOCK = "package-lock.json"
PY_MANIFEST = "pyproject.toml"
NPM_MANIFESTS = ("package.json", "apps/workstation-superapp/package.json")
DEP_RECORD = "docs/DEPENDENCY_AUDIT.json"
PY_WALK = ("agentic_core",)
JS_WALK = ("apps/workstation-superapp/src", "packages", "scripts")
#  a declared distribution whose import name is not its own name (the distribution's top-level module)
IMPORT_NAMES = {"pyyaml": "yaml", "python-jose": "jose", "python-docx": "docx", "python-pptx": "pptx",
                "python-multipart": "multipart", "fpdf2": "fpdf", "camel-tools": "camel_tools", "python-dotenv": "dotenv"}
#  a declared distribution loaded rather than imported: its loader's site, checked to name it (never taken on trust)
LOADED_BY = {"uvicorn": ("Dockerfile", "uvicorn agentic_core.app_mvp:app"),
             "python-multipart": ("agentic_core/ingestion/api.py", "UploadFile"),
             "pypdf": ("agentic_core/horizon/archive.py", "\"pypdf\""),
             "torchsde": ("agentic_core/cognitive/__init__.py", "torchsde"),
             #  W3404 (FU-2502) - declared when chromadb, which had brought them in, was removed: uvicorn serves the live
             #  WebSocket only with websockets installed (app_mvp.streams_served looks for it by name, never imports it),
             #  and the MCP conformance oracle (scripts/mcp_conformance.py, test_w2902_) imports jsonschema
             "websockets": ("agentic_core/app_mvp.py", "for name in (\"websockets\", \"wsproto\")"),
             "jsonschema": ("scripts/mcp_conformance.py", "import jsonschema")}
UNUSED_TITLE = {"pypi": ("The declared dependency {name} is imported or loaded by nothing in agentic_core, so it is "
                         "installed and audited for no use (the census's library row, P15.5)"),
                "npm": ("The declared npm dependency {name} is imported by nothing in the app, packages or scripts, "
                        "so it is installed and audited for no use (the census's library row, P15.5)")}
FUNCTIONS = {      # the fixed vocabulary of 25 (P15.5): function -> (the census id of its incumbent, or None; basis)
    "small local model": ("provider:ollama", "the local runtime the gateway reaches; its model is the Owner's slot "
                          "(runtime_small), named on the machine only, never in a tracked file"),
    "executive model": (None, "none: an outside model serves only with the Owner's switch on, a key and a named model"),
    "local inference runtime": ("provider:ollama", "the local runtime the gateway reaches behind its circuit"),
    "deterministic floor": ("gateway", "the native floor the gateway answers from when no model serves"),
    "embedding": (None, "none: no embedding backend is used (chromadb, declared and imported by nothing, was "
                  "removed: FU-2502)"),
    "agent loop": ("resource:sandbox", "the native loop runs its candidates in the loop sandbox (worker only)"),
    "coding agent": (None, "none: the coding-agent adapters are OS-03b/c's, built off"),
    "agent contracts": (None, "none recorded in the census's sources"),
    "orchestration": ("resource:native_orchestrator", "the native orchestrator behind the gateway's gate"),
    "interoperability": (None, "none: the MCP client is MCP-A04's; the read-only server's rows are held"),
    "research retrieval": (None, "none recorded in the census's sources (the scholarly egress is held)"),
    "evidence store": ("store:computed:agentic_core/science/evidence.py:_path", "the science evidence store"),
    "memory": ("store:memory.json", "the memory store"),
    "document ingestion": ("route_group:agentic_core/ingestion/api.py", "the ingestion routes (their readers are "
                           "pypdf, python-docx, python-pptx and openpyxl)"),
    "statistics": ("library:pypi:scipy", "scipy.stats, with numpy"),
    "symbolic algebra": (None, "none: sympy is in the lock only as another package's requirement"),
    "discrete-event simulation": (None, "none: mesa is agent-based"),
    "agent-based simulation": ("library:pypi:mesa", "mesa"),
    "optimisation": ("library:pypi:scipy", "scipy.optimize (milp, linprog)"),
    "design and CAD": ("page:/design-dev", "the design and development page"),
    "AI assurance": (None, "none recorded in the census's sources"),
    "verification": (None, "none recorded in the census's sources"),
    "supply chain": ("library:pypi:cryptography", "the hashes and signatures the platform computes"),
    "observability": ("store:ops_observations.json", "the operations observations store"),
    "durable jobs": ("store:jobs", "the jobs store the heartbeat's jobs step reads"),
}
#  a library row names a function only where it is that function's incumbent (one per function: the guard)
LIB_FUNCTION = {"scipy": "statistics", "mesa": "agent-based simulation", "cryptography": "supply chain"}
NOT_A_FUNCTION = "not one of the 25 functions: a part the platform is built from"
LIBRARY_COLUMNS = {
    "ecosystem": "pypi (poetry.lock) or npm (package-lock.json), as locked",
    "versions": "every version the lock installs",
    "declared": ("true for a dependency the manifests declare (pyproject [tool.poetry.dependencies]; the root's and "
                 "the app's package.json dependencies); a transitive package is a row with declared false that "
                 "raises nothing"),
    "scope": "runtime or development, as the lock says (poetry's groups; npm's dev flag)",
    "purl": "the package URL of each version (the SBOM's identity)",
    "hashes": "the lock's own: npm's integrity, or the sha256 over poetry's file hashes in order",
    "licence_declared": ("the licence as the package declares it (npm: the lock's license field; pypi: the Owner's "
                         "pip record from PyPI, else \"unknown\": the lock carries none); never guessed"),
    "licence_class": "V11's class for those words (agentic_core/capability_lifecycle.py LICENCE_CLASSES)",
    "commercial_use": "permitted / not / unknown, from the class",
    "advisories": "the advisory ids the dependency record holds open on an installed version",
    "imported_by": ("files that import it, by an ast walk of agentic_core (Python) or the app, packages and scripts "
                    "(npm); a loaded package names its loader's site"),
    "function": "one of the 25 functions where it is that function's incumbent or a lead's; else said",
    "lifecycle": "derived by agentic_core/capability_lifecycle.py derive (adopted before P15's process for a declared "
                 "dependency: the lock change that added it was reviewed)",
}


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", str(name)).lower()


def _sha(text: str) -> str:
    import hashlib
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _py_imports(root: pathlib.Path) -> Dict[str, List[str]]:
    out: Dict[str, set] = {}
    for top in PY_WALK:
        for p in sorted((root / top).rglob("*.py")):
            if "__pycache__" in p.parts:
                continue
            try:
                tree = ast.parse(p.read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError, OSError):
                continue
            rel = p.relative_to(root).as_posix()
            for n in ast.walk(tree):
                if isinstance(n, ast.Import):
                    for a in n.names:
                        out.setdefault(a.name.split(".")[0], set()).add(rel)
                elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
                    out.setdefault(n.module.split(".")[0], set()).add(rel)
    return {k: sorted(v) for k, v in out.items()}


_JS_IMPORT = re.compile(r"""(?:\bfrom\s+|\bimport\s*\(\s*|\bimport\s+|\brequire\s*\(\s*)['"]([^'"./][^'"]*)['"]""")


def _js_imports(root: pathlib.Path) -> Dict[str, List[str]]:
    out: Dict[str, set] = {}
    for top in JS_WALK:
        base = root / top
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if p.suffix not in (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs") or "node_modules" in p.parts \
                    or not p.is_file():
                continue
            try:
                text = p.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            rel = p.relative_to(root).as_posix()
            for m in _JS_IMPORT.finditer(text):
                spec = m.group(1)
                name = "/".join(spec.split("/")[:2]) if spec.startswith("@") else spec.split("/")[0]
                out.setdefault(name, set()).add(rel)
    return {k: sorted(v) for k, v in out.items()}


def _dependency_record(root: pathlib.Path) -> Dict[str, Any]:
    try:
        return json.loads((root / DEP_RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


#  review 1 of G04: a package in the shipped product (scope runtime) whose class forbids or restricts shipping it inside
#  the product is a finding (a FOLLOWUPS row by title), and the shipped product's licences hold public release
#  (fail closed) while any runtime row is unknown or in one of these classes: the release list must carry
#  LICENCE_ITEM until the Owner signs it off
SHIP_FLAGGED = ("strong_copyleft", "network_copyleft", "non_commercial", "source_available")
LICENCE_TITLE = ("The package {name} is in the shipped product under a {cls} licence ({words}), which the product may "
                 "not carry inside it (the census's library row, P13.22)")
LICENCE_ITEM = "the licence of every package in the shipped product read and classed"
RELEASE_LIST = "docs/BEFORE_PUBLIC_RELEASE.json"


def licence_release_problems(rows: List[Dict[str, Any]], root: pathlib.Path = ROOT) -> List[str]:
    """Fail closed: while a runtime library row's class is unknown or flagged, the release list holds LICENCE_ITEM
    (kind supply_chain). Never removes or signs off the item: only the Owner does."""
    left = [r for r in rows if r.get("scope") == "runtime" and r.get("licence_class") in SHIP_FLAGGED + ("unknown",)]
    if not left:
        return []
    try:
        bpr = json.loads((root / RELEASE_LIST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [f"{RELEASE_LIST} could not be read, so the shipped product's licences hold nothing; that is not a pass"]
    if any(isinstance(i, dict) and i.get("what") == LICENCE_ITEM and i.get("kind") == "supply_chain"
           for i in bpr.get("items") or []):
        return []
    return [f"{len(left)} package(s) in the shipped product have a licence unknown or flagged "
            f"({', '.join(sorted({r['licence_class'] for r in left}))}) and {RELEASE_LIST} holds no item "
            f"{LICENCE_ITEM!r}"]


#  G105 (FU-2241, P11.7's MQ32) - THE OWNER'S LICENCE ADMISSIONS. V11's screen passes only "permissive"; every other
#  known class is HELD for the Owner's use decision (agentic_core/capability_lifecycle.py screen). A library row of a
#  held class (not "unknown": that is the release item's, above) is a problem unless docs/LICENCE_ADMISSIONS.json
#  holds the Owner's dated word for that package under those licence words, decided by a person
#  (capability_lifecycle.decided_by_a_person) and never by a machine; and an admission covers DEVELOPMENT only: the
#  admitted package is refused in any shipped dependency set (a runtime row of either lock, a manifest's dependencies,
#  optionalDependencies or peerDependencies, an import from a page or package source that is not a test file, a
#  script the image copies, or a built bundle that carries it). This script reads the admissions; it never writes one.
LICENCE_ADMISSIONS = "docs/LICENCE_ADMISSIONS.json"
ADMISSION_KEYS = ("ecosystem", "package", "licence", "licence_class", "scope", "use", "decided_by_kind",
                  "decided_by", "on", "said", "gap_ref", "recorded_by", "recorded_as")
#  W3485 (FU-3422, the Owner's word of 26 Dec 2026: "yes allow all four, on those terms") - an admission may cover the
#  shipped product only as SHIPPED_SCOPE: a Python package, weak copyleft, used as an unchanged copy, with its licence
#  text kept (the row names the licence text's version read, licence_text_read). It covers the licence it names and
#  nothing else: a later version declared under other words is a problem again (the licence comparison below).
ADMISSION_OPTIONAL_KEYS = ("licence_text_read",)
SHIPPED_SCOPE = "shipped_unmodified"
ADMISSION_SCOPES = ("development", SHIPPED_SCOPE)    # a development admission never covers the shipped product
SHIP_MANIFEST_KEYS = ("dependencies", "optionalDependencies", "peerDependencies")
_TEST_FILE = re.compile(r"(?:\.test\.[cm]?[jt]sx?$|/__tests__/)")


def licence_admissions(root: pathlib.Path = ROOT) -> Tuple[List[Dict[str, Any]], List[str]]:
    """(the admissions, the problems with the file's rows). A file that cannot be read holds no admission (fail
    closed: every held-class row is then a problem)."""
    from agentic_core import capability_lifecycle as cl
    try:
        rows = json.loads((root / LICENCE_ADMISSIONS).read_text(encoding="utf-8")).get("admissions")
    except (OSError, ValueError, AttributeError):
        return [], [f"{LICENCE_ADMISSIONS} could not be read: it holds no admission"]
    if not isinstance(rows, list):
        return [], [f"{LICENCE_ADMISSIONS}: admissions is not a list"]
    out, probs = [], []
    for a in rows:
        name = str((a or {}).get("package") if isinstance(a, dict) else "?")
        bad = [] if isinstance(a, dict) else ["not an object"]
        if isinstance(a, dict):
            bad += [f"{k} is missing" for k in ADMISSION_KEYS if not str(a.get(k) or "").strip()]
            bad += [f"the key {k!r} is not in the admission's schema" for k in a
                    if k not in ADMISSION_KEYS + ADMISSION_OPTIONAL_KEYS]
            if a.get("scope") == SHIPPED_SCOPE and (a.get("ecosystem") != "pypi"
                                                    or a.get("licence_class") != "weak_copyleft"
                                                    or not str(a.get("licence_text_read") or "").strip()
                                                    or "unchanged" not in str(a.get("use") or "")):
                bad.append(f"the scope {SHIPPED_SCOPE!r} covers only a Python package, weak copyleft, used unchanged, "
                           "with the licence text's version read (licence_text_read)")
            if not cl.decided_by_a_person(a):
                bad.append("it is not a person's decision (decided_by_kind \"person\", named, never a machine)")
            if a.get("ecosystem") not in ("npm", "pypi"):
                bad.append(f"the ecosystem {a.get('ecosystem')!r} is not npm or pypi")
            if a.get("scope") not in ADMISSION_SCOPES:
                bad.append(f"the scope {a.get('scope')!r} is refused: an admission covers development only, "
                           "never the shipped product")
            if cl.classify_licence(a.get("licence"))["class"] != a.get("licence_class"):
                bad.append(f"licence_class {a.get('licence_class')!r} is not V11's class for {a.get('licence')!r}")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(a.get("on") or "")):
                bad.append("on is not a date")
        if bad:
            probs.append(f"{LICENCE_ADMISSIONS} {name}: " + "; ".join(bad))
        else:
            out.append(a)
    return out, probs


def _image_copies(root: pathlib.Path) -> str:
    try:
        return "\n".join(ln for ln in (root / "Dockerfile").read_text(encoding="utf-8").splitlines()
                         if ln.strip().upper().startswith("COPY"))
    except OSError:
        return ""


def licence_admission_problems(rows: List[Dict[str, Any]], root: pathlib.Path = ROOT) -> List[str]:
    """Every library row of a held licence class with no admission of the Owner's for it, and every admitted package
    found in a shipped dependency set. [] when the licence check passes."""
    from agentic_core import capability_lifecycle as cl
    admitted, probs = licence_admissions(root)
    by = {(a["ecosystem"], _norm(a["package"]) if a["ecosystem"] == "pypi" else a["package"]): a for a in admitted}
    for r in rows:
        cls = r.get("licence_class")
        if cls in (None, "unknown") or cl.LICENCE_CLASSES.get(cls, {}).get("screen") == "pass":
            continue
        name = r["id"].split(":", 2)[2]
        a = by.get((r.get("ecosystem"), name))
        if a is None or a.get("licence") != r.get("licence_declared"):
            probs.append(f"{r['id']} is licensed {r.get('licence_declared')} ({cls}), held for the Owner's use "
                         f"decision, and {LICENCE_ADMISSIONS} holds no admission of the Owner's for it under those "
                         "words")
        elif r.get("scope") != "development" and a.get("scope") != SHIPPED_SCOPE:
            probs.append(f"{r['id']} is admitted for development only (the Owner's word of {a['on']}) and the lock "
                         f"has it in the shipped product (scope {r.get('scope')})")
    copies = _image_copies(root)
    for (eco, name), a in sorted(by.items()):
        if a.get("scope") == SHIPPED_SCOPE:
            continue                         # admitted for the shipped product, unchanged (W3485)
        if eco == "npm":
            manifests = ["package.json"] + sorted(p.relative_to(root).as_posix() + "/package.json"
                                                  for base in ("apps", "packages") if (root / base).is_dir()
                                                  for p in (root / base).iterdir()
                                                  if (p / "package.json").is_file())
            for m in manifests:
                try:
                    man = json.loads((root / m).read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    probs.append(f"{m} could not be read, so {name}'s place in it is not known: that is not a pass")
                    continue
                for k in SHIP_MANIFEST_KEYS:
                    if name in (man.get(k) or {}):
                        probs.append(f"{name} is admitted for development only and {m} lists it in {k}")
            for site in _js_imports(root).get(name, []):
                if _TEST_FILE.search(site):
                    continue
                if site.startswith("scripts/") and site not in copies:
                    continue                 # a development tool the image does not copy
                probs.append(f"{name} is admitted for development only and {site} imports it (not a test file and "
                             "not a development script)")
            dist = root / "apps/workstation-superapp/dist"
            if dist.is_dir():
                for p in sorted(dist.rglob("*")):
                    if p.is_file() and p.suffix in (".js", ".mjs", ".css", ".html") and \
                            f"/*! {name.split('-')[0]} v".encode() in p.read_bytes():
                        probs.append(f"{name} is admitted for development only and the built bundle carries it "
                                     f"({p.relative_to(root).as_posix()})")
        else:
            if _py_imports(root).get(name.replace("-", "_")):
                probs.append(f"{name} is admitted for development only and agentic_core imports it")
    return probs


#  G136b (FU-3106) - THE PACKAGES OUTSIDE THE PRODUCT: each package pinned for a separate worker environment
#  (locks/worker/*.txt, written by scripts/worker_lock.py) or for a CI heavy tool (.github/heavy/*.requirements.txt), and
#  each module a worker lock holds as pending (not pinned yet), as a licence row marked outside the product: installed in
#  an environment of its own, never in the product's lock or image. Its licence is the Owner's pip record's word for
#  that version (the dependency record's python licences, as for the product's rows), else "unknown"; read from these
#  files only, nothing fetched, never guessed. The CI compose files (.github/heavy/*.compose.yml) name container images,
#  not packages, and are not rows.
OUTSIDE_PINS = (("locks/worker", "*.txt", "a separate worker environment (scripts/worker_lock.py)"),
                (".github/heavy", "*.requirements.txt", "a CI heavy tool's own environment"))
_PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._\-]*)(?:\[[^\]]*\])?==([^\s;\\]+)")
_PENDING = re.compile(r"^#\s*pending:\s*([A-Za-z0-9][A-Za-z0-9._\-]*)\s*$")


def outside_product_licences(root: pathlib.Path = ROOT) -> List[Dict[str, Any]]:
    """A licence row for each package of the worker and CI heavy-tool pin files, marked outside the product."""
    from agentic_core import capability_lifecycle as cl
    dep = _dependency_record(root)
    py_rec = dep.get("python") if isinstance(dep.get("python"), dict) else {}
    known = py_rec.get("licences") if isinstance(py_rec.get("licences"), dict) else {}
    out: List[Dict[str, Any]] = []
    for folder, pattern, what in OUTSIDE_PINS:
        for p in sorted((root / folder).glob(pattern)):
            rel = p.relative_to(root).as_posix()
            try:
                lines = p.read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError):
                raise Refused(f"capability_census: REFUSED - {rel} could not be read") from None
            for ln in lines:
                pin, pend = _PIN.match(ln.strip()), _PENDING.match(ln.strip())
                if not pin and not pend:
                    continue
                name = _norm((pin or pend).group(1))
                version = pin.group(2) if pin else None
                lic = known.get(f"{name}@{version}") if version else None
                cls = cl.classify_licence(lic)
                out.append({"environment": rel, "environment_is": what, "package": name, "version": version,
                            "pinned": bool(pin), "licence_declared": lic if lic else "unknown",
                            "licence_class": cls["class"], "commercial_use": cls["commercial_use"],
                            "licence_basis": ("as PyPI declares it for this version, in the Owner's pip record" if lic
                                              else ("unknown: the pin file carries no licence and the Owner's pip "
                                                    "record has not read this version; never guessed" if pin else
                                                    "unknown: pending, not pinned yet (the Owner's act at a Sitting)")),
                            "outside_product": True})
    return out


def library_rows(root: pathlib.Path = ROOT) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Every locked package as a library row, and the supply-chain sections (sbom, licences, findings). Reads the
    two locks, the manifests, the dependency record and the source trees; refuses when a lock lists nothing."""
    import tomllib
    from agentic_core import capability_lifecycle as cl
    try:
        py_lock = tomllib.loads((root / PY_LOCK).read_text(encoding="utf-8"))
        npm_lock = json.loads((root / NPM_LOCK).read_text(encoding="utf-8"))
        manifest = tomllib.loads((root / PY_MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise Refused(f"capability_census: REFUSED - a lock or manifest could not be read ({exc.__class__.__name__}), "
                      f"so the supply chain {NOTHING}") from None
    py_pkgs = py_lock.get("package") or []
    npm_pkgs = {k: v for k, v in (npm_lock.get("packages") or {}).items() if k.startswith("node_modules/")
                and not v.get("link")}
    if not py_pkgs or not npm_pkgs:
        raise Refused(f"capability_census: REFUSED - {NOTHING}: a lock lists no package")
    declared_py = {_norm(k) for k in (manifest.get("tool", {}).get("poetry", {}).get("dependencies") or {})
                   if k.lower() != "python"}
    declared_npm: set = set()
    for m in NPM_MANIFESTS:
        try:
            declared_npm |= set((json.loads((root / m).read_text(encoding="utf-8")).get("dependencies") or {}))
        except (OSError, ValueError):
            raise Refused(f"capability_census: REFUSED - {m} could not be read") from None
    dep = _dependency_record(root)
    py_rec = dep.get("python") if isinstance(dep.get("python"), dict) else {}
    py_licences = py_rec.get("licences") if isinstance(py_rec.get("licences"), dict) else {}
    #  W3486: a package the lock moved past the Owner's record has its licence as read in a delivery round, said so
    here = {k: v["licence"] for k, v in ((dep.get("python_licences_read_here") or {}).get("licences") or {}).items()}
    #  G173 (FU-3105): why the record names no licence, and what the package's own metadata says; the class stays unknown
    unread = (dep.get("python_licences_unread") or {}).get("packages") or {}
    open_adv: Dict[Tuple[str, str], List[str]] = {}
    #  W3486: a Python advisory entry speaks for the version it names. Where the lock has moved past it, the dated local
    #  scan's word for the locked version stands (the scan reads the release image); the old version's is never carried
    locked_py = {_norm(p.get("name", "")): str(p.get("version")) for p in py_pkgs}
    scanned = {_norm(e["package"]): e for e in (dep.get("python_local_scan") or {}).get("packages") or []}
    py_entries = []
    for e in py_rec.get("entries") or []:
        n = _norm(e.get("package", "")) if isinstance(e, dict) else ""
        if n in locked_py and e.get("installed") not in (None, locked_py[n]):
            s = scanned.get(n) or {}
            ids = (s.get("advisories_after") or []) if s.get("after") == locked_py[n] else []
            e = {"package": n, "status": "open" if ids else "moved", "advisories": [{"id": i} for i in ids]}
        py_entries.append(e)
    for eco, entries in (("npm", dep.get("entries") or []), ("pypi", py_entries)):
        for e in entries:
            if isinstance(e, dict) and e.get("status") == "open":
                ids = sorted(str(a.get("id")) for a in e.get("advisories") or [] if isinstance(a, dict))
                open_adv[(eco, _norm(e.get("package", "")) if eco == "pypi" else e.get("package", ""))] = ids
    py_imp, js_imp = _py_imports(root), _js_imports(root)
    rows: List[Dict[str, Any]] = []
    findings: List[Dict[str, Any]] = []

    def row(eco: str, name: str, versions: List[str], declared: bool, scope: str, hashes: List[str],
            licence: Optional[str], licence_basis: str, imported_by: List[str]) -> Dict[str, Any]:
        cid = f"library:{eco}:{name}"
        cls = cl.classify_licence(licence)
        function = LIB_FUNCTION.get(name, NOT_A_FUNCTION) if declared else NOT_A_FUNCTION
        if declared:
            d = cl.derive({"id": cid, "kind": "library"}, present=True,
                          present_basis=f"locked in {PY_LOCK if eco == 'pypi' else NPM_LOCK}",
                          adopted=f"declared in {PY_MANIFEST if eco == 'pypi' else 'package.json'}")
            life, life_basis = d["state"], d["facts"]["promoted"]["basis"]
        else:
            life, life_basis = "not tracked", "a transitive package: present by another's requirement, no lifecycle"
        e = _entry(cid, "library", PY_LOCK if eco == "pypi" else NPM_LOCK,
                   [f"{PY_LOCK if eco == 'pypi' else NPM_LOCK}#{name}"],
                   what=f"{name} ({eco}), {', '.join(versions)}",
                   reached=(", ".join(imported_by[:3]) + (f" and {len(imported_by) - 3} more" if len(imported_by) > 3
                                                          else "")) if imported_by else NOT_REACHED)
        e.update({"ecosystem": eco, "versions": versions, "declared": declared, "scope": scope,
                  "purl": [f"pkg:{eco}/{name}@{v}" for v in versions], "hashes": hashes,
                  "licence_declared": licence if licence else "unknown", "licence_basis": licence_basis,
                  "licence_class": cls["class"], "commercial_use": cls["commercial_use"],
                  "advisories": open_adv.get((eco, name), []), "imported_by": imported_by,
                  "function": function, "lifecycle": life, "lifecycle_basis": life_basis})
        return e

    for p in sorted(py_pkgs, key=lambda x: _norm(x.get("name", ""))):
        name = _norm(p.get("name", ""))
        mod = IMPORT_NAMES.get(name, name.replace("-", "_"))
        imp = list(py_imp.get(mod, []))
        if name in LOADED_BY:
            site, said = LOADED_BY[name]
            try:
                if said in (root / site).read_text(encoding="utf-8"):
                    imp.append(f"{site} (loads it)")
            except OSError:
                pass
        groups = p.get("groups") or []
        lic = py_licences.get(f"{name}@{p.get('version')}")   # the version locked now: another's is never taken
        lic_here = None if lic else here.get(f"{name}@{p.get('version')}")
        rows.append(row("pypi", name, [str(p.get("version"))], name in declared_py,
                        "runtime" if "main" in groups else "development",
                        [_sha("".join(sorted(f.get("hash", "") for f in p.get("files") or [])))],
                        lic or lic_here, ("as PyPI declares it for this version, in the Owner's pip record"
                              if lic else "as the installed package's own metadata declares it for this version, read "
                                          "in a delivery round and not by the Owner (docs/DEPENDENCY_AUDIT.json "
                                          "python_licences_read_here)"
                              if lic_here else _unread_words(unread[f"{name}@{p.get('version')}"])
                              if f"{name}@{p.get('version')}" in unread else "unknown: poetry.lock carries no licence and the Owner's pip record (sitting "
                                          "(1)) has not read this version; never guessed"), sorted(set(imp))))
    by_name: Dict[str, List[Tuple[str, Dict[str, Any]]]] = {}
    for path, v in npm_pkgs.items():
        by_name.setdefault(path.rsplit("node_modules/", 1)[-1], []).append((path, v))
    for name in sorted(by_name):
        entries = sorted(by_name[name], key=lambda pv: pv[0])
        imp = list(js_imp.get(name, []))
        if name.startswith("@types/") and js_imp.get(name.split("/", 1)[1]):
            imp.append(f"(the types of {name.split('/', 1)[1]}, read by the TypeScript compiler)")
        versions = sorted({str(v.get("version")) for _p, v in entries})
        lic = sorted({str(v["license"]) for _p, v in entries if v.get("license")})
        rows.append(row("npm", name, versions, name in declared_npm,
                        "development" if all(v.get("dev") for _p, v in entries) else "runtime",
                        sorted({str(v.get("integrity")) for _p, v in entries if v.get("integrity")}),
                        " AND ".join(lic) if len(lic) > 1 else (lic[0] if lic else None),
                        "as the package declares it, in the lock's license field" if lic else
                        "unknown: the lock carries no license field for it; never guessed", imp))
    for r in rows:
        if r["declared"] and not r["imported_by"]:
            findings.append({"kind": "declared, imported by nothing", "id": r["id"],
                             "title": UNUSED_TITLE[r["ecosystem"]].format(name=r["id"].split(":", 2)[2])})
    for r in rows:
        if r["scope"] == "runtime" and r["licence_class"] in SHIP_FLAGGED:
            findings.append({"kind": "licence flagged in the shipped product", "id": r["id"],
                             "title": LICENCE_TITLE.format(name=r["id"].split(":", 2)[2], cls=r["licence_class"],
                                                           words=str(r["licence_declared"])[:80])})
    counts: Dict[str, Dict[str, int]] = {}
    for r in rows:
        counts.setdefault(r["ecosystem"], {}).setdefault(r["licence_class"], 0)
        counts[r["ecosystem"]][r["licence_class"]] += 1
    sections = {
        "sbom": {"format": "CycloneDX 1.5, exported from these rows by --sbom (an export, not tracked)",
                 "components": sum(len(r["versions"]) for r in rows),
                 "locks": {PY_LOCK: _sha((root / PY_LOCK).read_text(encoding="utf-8").replace("\r\n", "\n")),
                           NPM_LOCK: _sha((root / NPM_LOCK).read_text(encoding="utf-8").replace("\r\n", "\n"))},
                 "basis": "generated from the two lock files in-house: nothing is fetched and no scanner is added "
                          "(the Owner's decision OD-V6: none added)"},
        "licences": {"counts": {k: dict(sorted(v.items())) for k, v in sorted(counts.items())},
                     "fonts": _fonts(root), "datasets": _datasets(root),
                     "model_files": ("none named in a tracked file: a local model is the Owner's slot, its licence "
                                     "text read from the runtime at promotion (W1203) and kept by digest"),
                     "admissions": [{k: a[k] for k in ("ecosystem", "package", "licence", "licence_class", "scope",
                                                       "decided_by", "on", "said", "gap_ref")}
                                    for a in licence_admissions(root)[0]],
                     "outside_product": outside_product_licences(root),
                     "basis": "unknown is never guessed: a class is V11's table's for the words as declared; a held "
                              f"class is used only under the Owner's dated admission ({LICENCE_ADMISSIONS}), for "
                              "development only"},
        "findings": findings,
    }
    return rows, sections


def _unread_words(e: Dict[str, Any]) -> str:
    says = f"{e.get('says')} ({e.get('field')})" if e.get("says") else "nothing about a licence"
    return (f"unknown in the Owner's pip record: {e.get('why')}. Its own wheel's metadata, read in a delivery round and not "
            f"by the Owner, says {says}; not taken as the licence here (docs/DEPENDENCY_AUDIT.json python_licences_unread)")


def _fonts(root: pathlib.Path) -> Dict[str, Any]:
    import subprocess
    r = subprocess.run(["git", "ls-files", "-z"], cwd=str(root), capture_output=True, timeout=120)
    tracked = set(r.stdout.decode("utf-8", "replace").split("\0"))          # G191 review 1: a licence named and not kept is not listed
    files = [f for f in sorted(tracked)
             if f and not f.startswith("_archive/") and re.search(r"\.(woff2?|ttf|otf|eot)$", f, re.I)]
    if not files:
        return {"files": files, "basis": "no font file is tracked: the pages use the system font stack"}
    #  G191 (W3535) - each file by its digest, with the register row that carries that digest; without one, "unknown"
    try:
        reg = json.loads((root / "docs/SOURCES.json").read_text(encoding="utf-8")).get("rows") or []
    except (OSError, ValueError):
        raise Refused("capability_census: REFUSED - docs/SOURCES.json could not be read") from None
    rows = []
    for f in sorted(files):
        sha = hashlib.sha256((root / f).read_bytes()).hexdigest() if (root / f).is_file() else None
        s = next((r for r in reg if sha and ((r.get("font") or {}).get("carried") or {}).get(f) == sha), None)
        font = (s or {}).get("font") or {}
        rows.append({"file": f, "sha256": sha, "name": font.get("name", "unknown"), "version": font.get("version", "unknown"),
                     "licence_declared": s.get("licence", "unknown") if s else "unknown",
                     "licence_files": sorted(p for p, d in (font.get("licence_file") or {}).items() if p in tracked
                                              and (root / p).is_file() and hashlib.sha256((root / p).read_bytes()).hexdigest() == d),
                     "notice": s.get("notice") if s else None,
                     "source": f"docs/SOURCES.json#{s['id']}" if s else None})
    return {"files": files, "rows": rows, "basis": "each tracked font file by its digest, its licence as the row of "
                                                   "docs/SOURCES.json that carries the same digest records it"}


def _datasets(root: pathlib.Path) -> List[Dict[str, Any]]:
    from agentic_core import capability_lifecycle as cl
    try:
        rows = json.loads((root / "docs/SOURCES.json").read_text(encoding="utf-8")).get("rows") or []
    except (OSError, ValueError):
        raise Refused("capability_census: REFUSED - docs/SOURCES.json could not be read") from None
    out = []
    for s in rows:
        if s.get("kind") in ("data licence", "model licence", "translation of the meanings"):
            cls = cl.classify_licence(s.get("licence"))
            out.append({"source": f"docs/SOURCES.json#{s.get('id')}", "kind": s.get("kind"),
                        "licence_class": cls["class"], "commercial_use": cls["commercial_use"],
                        "permits_recorded": bool(s.get("permits")),
                        "basis": ("the row's terms are recorded in prose as read (its says and permits); no class "
                                  "is guessed from them, and the Owner's reading governs each use")})
    return out


def lead_rows(root: pathlib.Path, held: Dict[str, Any], cap_ids: set) -> Tuple[List[Dict[str, Any]], Dict]:
    """The lead rows from the register's `leads` block (written only by the Owner's search), validated."""
    from agentic_core import capability_lifecycle as cl
    block = held.get("leads") if isinstance(held.get("leads"), dict) else {"first_count": 0, "rows": []}
    try:
        reg = json.loads((root / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Refused("capability_census: REFUSED - docs/FOLLOWUPS.json could not be read") from None
    gaps = {r.get("id") for r in reg.get("items") or [] if isinstance(r, dict)} | cap_ids
    probs = cl.validate_leads(block, gap_ids=gaps)
    if probs:
        raise Refused("capability_census: REFUSED - the leads block: " + "; ".join(probs[:4]))
    rows = []
    for r in block["rows"]:
        d = cl.derive(r, present=False, present_basis="a lead is not in a lock or the runtime's list until adopted")
        e = _entry(f"lead:{r['lead_id']}", "lead", "docs/CAPABILITY_CENSUS.json#leads",
                   [f"docs/CAPABILITY_CENSUS.json#leads {r['lead_id']}", f"gap {r['gap_ref']}"],
                   what=f"a {r['kind']} lead for {r['function']}", exists=False)
        e.update({"function": r["function"], "lifecycle": d["state"], "lifecycle_basis": d["basis"],
                  "licence_class": cl.stricter(r.get("code_licence_class"), r.get("weight_licence_class"))
                  if r["kind"] == "model" else r.get("code_licence_class")})
        rows.append(e)
    return rows, block


def incumbents(caps: List[Dict[str, Any]]) -> Dict[str, Any]:
    """function -> {incumbent, alternatives, basis}; refused when a function has two incumbents or names one the
    census does not hold."""
    ids = {e["id"] for e in caps}
    out: Dict[str, Any] = {}
    for fn, (inc, basis) in FUNCTIONS.items():
        if inc is not None and inc not in ids:
            raise Refused(f"capability_census: REFUSED - the function {fn!r} names the incumbent {inc}, which the "
                          "census does not hold")
        found = sorted(e["id"] for e in caps if e.get("function") == fn and e.get("lifecycle") == "incumbent")
        both = sorted(set(found) | ({inc} if inc else set()))
        if len(both) > 1:
            raise Refused(f"capability_census: REFUSED - the function {fn!r} has two incumbents: {', '.join(both)}")
        out[fn] = {"incumbent": both[0] if both else None,
                   "alternatives": sorted(e["id"] for e in caps if e.get("kind") == "lead" and e.get("function") == fn),
                   "basis": basis}
    return out


def refresh_leads(held: Dict[str, Any], leads_block: Dict[str, Any], root: pathlib.Path = ROOT) -> Dict[str, Any]:
    """The register with a new `leads` block, its lead rows and its functions computed as the generator computes
    them, without importing the application: the Owner's search writes through this, so --check stays exact."""
    held = dict(held)
    held["leads"] = leads_block
    caps = [e for e in held.get("capabilities") or [] if e.get("kind") != "lead"]
    leads, block = lead_rows(root, held, {e["id"] for e in caps})
    order = {k: i for i, k in enumerate(KINDS + SERVICE_KINDS)}
    caps = sorted(caps + leads, key=lambda e: (order[e["kind"]], e["id"]))
    held["capabilities"] = caps
    held["functions"] = incumbents(caps)
    held["leads"] = block
    return held


def check_findings_raised(findings: List[Dict[str, Any]], root: pathlib.Path = ROOT) -> List[str]:
    """Each finding has a FOLLOWUPS row by its exact title (open or closed): the census raises, the register holds."""
    reg = json.loads((root / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))
    titles = {r.get("title") for r in reg.get("items") or [] if isinstance(r, dict)}
    return [f"the finding {f['id']} has no FOLLOWUPS row titled {f['title']!r}" for f in findings
            if f["title"] not in titles]


def cyclonedx(rows: List[Dict[str, Any]], fonts: Any = ()) -> Dict[str, Any]:
    comps = []
    for r in rows:
        if r.get("kind") != "library":
            continue
        for v, purl in zip(r["versions"], r["purl"]):
            c = {"type": "library", "name": r["id"].split(":", 2)[2], "version": v, "purl": purl,
                 "scope": "required" if r["scope"] == "runtime" else "optional"}
            if r["licence_declared"] != "unknown":
                c["licenses"] = [{"expression": r["licence_declared"]}]
            comps.append(c)
    for f in fonts:                                 # G191 - a font the product carries, as a file by its digest
        c = {"type": "file", "name": f["name"], "version": f["version"], "scope": "required",
             "hashes": [{"alg": "SHA-256", "content": f["sha256"]}]}
        if f["licence_declared"] != "unknown":
            c["licenses"] = [{"license": {"id": f["licence_declared"]}}]
        if f["notice"]:
            c["copyright"] = f["notice"]
        comps.append(c)
    return {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
            "metadata": {"component": {"type": "application", "name": "workstation"}}, "components": comps}


def dumps(census: Dict[str, Any]) -> str:
    return json.dumps(census, indent=1, ensure_ascii=False) + "\n"


def first_difference(a: Dict[str, Any], b: Dict[str, Any]) -> str:
    for k in sorted(set(a) | set(b)):
        if k != "capabilities" and a.get(k) != b.get(k):
            return f"the top-level key {k!r}"
    ca = {e.get("id"): e for e in a.get("capabilities") or [] if isinstance(e, dict)}
    cb = {e.get("id"): e for e in b.get("capabilities") or [] if isinstance(e, dict)}
    for e in a.get("capabilities") or []:
        cid = e.get("id") if isinstance(e, dict) else None
        if cid not in cb:
            return f"the capability {cid!r} (generated now, and not in the file)"
        if cb[cid] != e:
            col = next((k for k in sorted(set(e) | set(cb[cid])) if e.get(k) != cb[cid].get(k)), "?")
            return f"the capability {cid!r}, column {col!r} (the file says {cb[cid].get(col)!r}, its sources {e.get(col)!r})"
    for cid in cb:
        if cid not in ca:
            return f"the capability {cid!r} (in the file, and no source holds it now)"
    return "the file's layout (the same values, written in another shape)"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="the capability census (W2000, P7.1)")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--against", default=OUT)
    ap.add_argument("--sbom", default=None, help="write the CycloneDX 1.5 export of the library rows to this path")
    ap.add_argument("--check-supply", action="store_true",
                    help="compare only the supply-chain part (library rows, licences, findings) with the register")
    a = ap.parse_args(argv)
    if a.check_supply or a.sbom:
        return _supply_main(a)
    if a.check:
        #  G83 (FU-3031, P8.3 "no score") - a census copy whose service rows carry a score is refused before anything is
        #  generated: what it differs by is said by name, whatever its sources hold
        #  the module read by its file, nothing of the application imported (it uses the standard library only)
        _spec = importlib.util.spec_from_file_location("_g83_inventory", ROOT / "agentic_core" / "ops" / "inventory.py")
        _inv = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(_inv)
        target = pathlib.Path(a.against)
        target = target if target.is_absolute() else ROOT / target
        try:
            scored = _inv.census_score_fields(json.loads(target.read_bytes().decode("utf-8")))
        except (OSError, UnicodeDecodeError, ValueError, AttributeError):
            scored = []                                # said below, as the comparison reads it
        if scored:
            print("FAIL - " + _inv.no_score(scored))
            return 1
    try:
        census = build()
    except Refused as r:
        print(str(r.code), file=sys.stderr)
        return 2
    text = dumps(census)
    low = text.lower()
    for word in BANNED:
        if (re.search(r"\b" + word + r"\b", text) if word.isupper() else word.lower() in low):
            print(f"capability_census: REFUSED - the census would carry {word!r}, a name the vocabulary ruling of "
                  "2026-10-09 keeps out", file=sys.stderr)
            return 2
    for e in census["capabilities"]:
        for s in e["sources"]:
            if s.split("#", 1)[0].startswith("data/"):
                print(f"capability_census: REFUSED - {e['id']} names a source under data/ ({s})", file=sys.stderr)
                return 2
    if a.check:
        target = pathlib.Path(a.against)
        target = target if target.is_absolute() else ROOT / target
        try:
            held = target.read_bytes().decode("utf-8").replace("\r\n", "\n")   # a checkout that writes CRLF
        except (OSError, UnicodeDecodeError) as exc:
            print(f"capability_census: REFUSED - {a.against} could not be read ({type(exc).__name__}); that is not "
                  "a pass", file=sys.stderr)
            return 2
        libs = [e for e in census["capabilities"] if e.get("kind") == "library"]
        raised = (check_findings_raised(census["supply_chain"]["findings"]) + licence_release_problems(libs)
                  + licence_admission_problems(libs))
        if raised:
            print("FAIL - " + "; ".join(raised))
            return 1
        if held == text:
            print(f"ok - {a.against} is what its sources hold now: {len(census['capabilities'])} capabilities"
                  + (f"; {len(census['unread'])} source(s) not read: " + "; ".join(census["unread"])
                     if census["unread"] else ""))
            return 0
        try:
            where = first_difference(census, json.loads(held))
        except ValueError:
            where = "the file (it is not JSON)"
        print(f"FAIL - {a.against} is not what its sources hold now: it differs first at {where}. Generate it "
              "again with scripts/capability_census.py; never edit it by hand.")
        return 1
    out = pathlib.Path(a.out)
    out = out if out.is_absolute() else ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(text.encode("utf-8"))
    print(f"capability_census: wrote {a.out}: {len(census['capabilities'])} capabilities"
          + (f"; {len(census['unread'])} source(s) not read" if census["unread"] else ""))
    return 0


def supply_difference(rows: List[Dict[str, Any]], sections: Dict[str, Any], held: Dict[str, Any]) -> Optional[str]:
    """The first place the supply-chain part generated now differs from the register held, or None."""
    for k in ("sbom", "licences", "findings"):
        if (held.get("supply_chain") or {}).get(k) != sections.get(k):
            return f"supply_chain.{k}"
    now = {r["id"]: r for r in rows}
    was = {e.get("id"): e for e in held.get("capabilities") or [] if isinstance(e, dict) and e.get("kind") == "library"}
    for cid in sorted(set(now) | set(was)):
        if cid not in was:
            return f"the library row {cid!r} (in the lock, and not in the register)"
        if cid not in now:
            return f"the library row {cid!r} (in the register, and in no lock now)"
        if now[cid] != was[cid]:
            col = next((k for k in sorted(set(now[cid]) | set(was[cid])) if now[cid].get(k) != was[cid].get(k)), "?")
            return f"the library row {cid!r}, column {col!r}"
    return None


def _supply_main(a) -> int:
    sys.path.insert(0, str(ROOT))
    try:
        rows, sections = library_rows(ROOT)
    except Refused as r:
        print(str(r.code), file=sys.stderr)
        return 2
    if a.sbom:
        out = pathlib.Path(a.sbom)
        out = out if out.is_absolute() else ROOT / out
        out.write_bytes((json.dumps(cyclonedx(rows, sections["licences"]["fonts"].get("rows") or ()), indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
        print(f"capability_census: wrote the SBOM export ({sum(len(r['versions']) for r in rows)} components)")
        if not a.check_supply:
            return 0
    target = pathlib.Path(a.against)
    target = target if target.is_absolute() else ROOT / target
    try:
        held = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"capability_census: REFUSED - {a.against} could not be read ({type(exc).__name__})", file=sys.stderr)
        return 2
    where = supply_difference(rows, sections, held)
    raised = (check_findings_raised(sections["findings"]) + licence_release_problems(rows)
              + licence_admission_problems(rows))
    if where or raised:
        print(f"FAIL - the register's supply chain is not what the locks hold now: "
              + (f"it differs first at {where}. Generate it again with scripts/capability_census.py" if where else "")
              + ("; ".join([""] + raised) if raised else ""))
        return 1
    print(f"ok - the register's supply chain is the locks': {len(rows)} library rows, "
          f"{sections['sbom']['components']} components")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
