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
         "mcp_server_row", "mcp_tool", "mcp_projection")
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


def _build() -> Dict[str, Any]:
    sys.path.insert(0, str(ROOT))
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
                           nature_basis=f"a {row['lifecycle']} row: no client is built yet (MCP-A04), and admission "
                                        "is the PERMITTED_USE row's alone"))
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

    services = _services(caps, route_rows, unread)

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
    a = ap.parse_args(argv)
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


if __name__ == "__main__":
    raise SystemExit(main())
