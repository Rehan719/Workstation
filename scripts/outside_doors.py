"""FU-9752 - EVERY DOOR THAT CAN REACH AN AI MODEL, FOUND FROM THE CODE (the Owner's ruling of 27 December 2026: "Yes, tick
each request").

    python scripts/outside_doors.py list      each route whose code can reach a model call, and how it gets there
    python scripts/outside_doors.py check     agentic_core/ai/outside_doors.json against the code and the pages
    python scripts/outside_doors.py before    what must be closed before the Owner turns the outside AI on: exit 1 while any is open

A door is a route of the platform's app from which a call to a model can be reached by reading the source: the gateway's
and the orchestrator's calls, and any function that builds an outside provider's client. The table says of each whether it
takes the person's own tick ("tick", with the pages that show the box) or takes none ("stays", with why). The rule itself
does not wait for this check: agentic_core/ai/persons_mark.py lets no tick count at a door the table does not name, so a new
door sends nothing a person typed until somebody has decided about it here.

What it cannot see: a call made through a name built at run time (a table of functions, getattr). Such a door is missing
from the table, and takes no tick."""
from __future__ import annotations

import ast
import collections
import inspect
import json
import pathlib
import re
import sys
from typing import Any, Dict, List, Optional, Set, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
TABLE = ROOT / "agentic_core/ai/outside_doors.json"
#  G181 - the register's rows that must be closed first: the screen's figures put to the Owner, and each page that shows an
#  AI answer saying why a request stayed. Read before the switch is turned on (docs/DEPLOYMENT.md); it sets nothing, and the
#  running platform does not read it
BEFORE_THE_SWITCH = ("FU-9751", "FU-9755")
SRC = ROOT / "apps/workstation-superapp/src"
Fn = Tuple[str, str]
G, O = "agentic_core.ai.gateway", "agentic_core.ai.native.orchestrator"
CALLS = {(G, "ModelGateway." + n) for n in ("query", "query_meta", "stream", "stream_meta")} | {
    (G, "governed"), (G, "run_admitted")} | {
    (O, "NativeOrchestrator." + n) for n in ("complete", "ensemble", "swarm", "orchestrate_tree")}
CLIENTS = ("AsyncOpenAI", "OpenAI", "AsyncAnthropic", "Anthropic")


class Code:
    """The functions of agentic_core, and which of them each one names."""

    def __init__(self, root: pathlib.Path = ROOT) -> None:
        self.mods: Dict[str, Tuple[ast.Module, bool]] = {}
        for p in sorted((root / "agentic_core").rglob("*.py")):
            m = ".".join(p.relative_to(root).with_suffix("").parts)
            pkg = m.endswith(".__init__")
            self.mods[m[:-9] if pkg else m] = (ast.parse(p.read_bytes().decode("utf-8")), pkg)
        self.fns: Dict[Fn, Any] = {}
        self.classes: Dict[Fn, ast.ClassDef] = {}
        self.tops: Dict[str, Tuple[dict, dict, ast.Module]] = {}
        for m, (tree, pkg) in self.mods.items():
            top: Dict[str, tuple] = {}
            names: Dict[str, tuple] = {}
            for n in tree.body:
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    self.fns[(m, n.name)] = n
                    top[n.name] = ("fn", m, n.name)
                elif isinstance(n, ast.ClassDef):
                    top[n.name] = ("cls", m, n.name)
                    self.classes[(m, n.name)] = n
                    for f in n.body:
                        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            self.fns[(m, f"{n.name}.{f.name}")] = f
                else:
                    names.update(self._imports(n, m, pkg))
            self.tops[m] = (top, names, tree)

    def _imports(self, node: ast.AST, m: str, pkg: bool) -> Dict[str, tuple]:
        out: Dict[str, tuple] = {}
        for n in ast.walk(node):
            if isinstance(n, ast.Import):
                for a in n.names:
                    out[a.asname or a.name.split(".")[0]] = ("mod", a.name if a.asname else a.name.split(".")[0])
            elif isinstance(n, ast.ImportFrom):
                base = n.module or ""
                if n.level:
                    parts = m.split(".") if pkg else m.split(".")[:-1]
                    parts = parts[:len(parts) - (n.level - 1)]
                    base = ".".join(parts + ([n.module] if n.module else []))
                for a in n.names:
                    full = f"{base}.{a.name}"
                    out[a.asname or a.name] = ("mod", full) if full in self.mods else ("obj", base, a.name)
        return out

    def _named(self, m: str, name: str, seen: tuple = ()) -> Optional[tuple]:
        """What the module-level `name` of m is: a function, a class, an instance of one, or a module."""
        if (m, name) in seen or m not in self.tops:
            return None
        seen = seen + ((m, name),)
        top, names, tree = self.tops[m]
        if name in top:
            return top[name]
        if name in names:
            v = names[name]
            return v if v[0] == "mod" else self._named(v[1], v[2], seen)
        for n in tree.body:
            if not isinstance(n, (ast.Assign, ast.AnnAssign)) or n.value is None:
                continue
            for tg in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                if not (isinstance(tg, ast.Name) and tg.id == name):
                    continue
                v = n.value
                if isinstance(v, ast.Call):
                    r = self._is(m, v.func, {}, None, seen)
                    if r and r[0] == "cls":
                        return ("inst", r[1], r[2])
                    for a in v.args:                        # a wrapped function: limited(fn), partial(fn, ...)
                        r = self._is(m, a, {}, None, seen)
                        if r and r[0] == "fn":
                            return r
                r = self._is(m, v, {}, None, seen)
                if r:
                    return r
        return None

    def _is(self, m: str, e: ast.AST, local: dict, cls: Optional[str], seen: tuple = ()) -> Optional[tuple]:
        if isinstance(e, ast.Name):
            if e.id in local:
                v = local[e.id]
                return v if v[0] != "obj" else self._named(v[1], v[2])
            if e.id == "self" and cls:
                return ("inst", m, cls)
            return self._named(m, e.id, seen)
        if isinstance(e, ast.Attribute):
            b = self._is(m, e.value, local, cls, seen)
            if not b:
                return None
            if b[0] == "mod":
                full = f"{b[1]}.{e.attr}"
                return self._named(b[1], e.attr) or (("mod", full) if full in self.mods else None)
            if b[0] in ("inst", "cls"):
                if (b[1], f"{b[2]}.{e.attr}") in self.fns:
                    return ("fn", b[1], f"{b[2]}.{e.attr}")
                c = self.classes.get((b[1], b[2]))
                for base in (c.bases if c else []):
                    r = self._is(b[1], base, {}, None)
                    if r and r[0] == "cls" and (r[1], f"{r[2]}.{e.attr}") in self.fns:
                        return ("fn", r[1], f"{r[2]}.{e.attr}")
            return None
        if isinstance(e, ast.Call):
            r = self._is(m, e.func, local, cls, seen)
            if r and r[0] == "cls":
                return ("inst", r[1], r[2])
            if e.args and isinstance(e.args[0], ast.Constant) and isinstance(e.args[0].value, str):
                said = ast.unparse(e.func)
                if said == "__import__":
                    whole = bool(e.keywords) or len(e.args) > 1
                    return ("mod", e.args[0].value if whole else e.args[0].value.split(".")[0])
                if said.endswith("import_module"):
                    return ("mod", e.args[0].value)
        return None

    def reaching(self) -> Dict[Fn, Optional[Fn]]:
        """Each function from which a model call can be reached -> the next function on the way (None: it is the call)."""
        by: Dict[Fn, Set[Fn]] = collections.defaultdict(set)
        ends = set(CALLS)
        for (m, q), node in self.fns.items():
            local = self._imports(node, m, self.mods[m][1])
            cls = q.split(".")[0] if "." in q else None
            for n in ast.walk(node):
                if isinstance(n, ast.Call) and (getattr(n.func, "id", None) or getattr(n.func, "attr", None)) in CLIENTS:
                    ends.add((m, q))
                if isinstance(n, (ast.Name, ast.Attribute)) and isinstance(n.ctx, ast.Load):
                    r = self._is(m, n, local, cls)
                    if r and r[0] == "cls":
                        r = ("fn", r[1], f"{r[2]}.__init__")
                    if r and r[0] == "fn" and (r[1], r[2]) in self.fns and (r[1], r[2]) != (m, q):
                        by[(r[1], r[2])].add((m, q))
        out: Dict[Fn, Optional[Fn]] = {e: None for e in ends}
        line = collections.deque(sorted(ends))
        while line:
            x = line.popleft()
            for a in sorted(by[x]):
                if a not in out:
                    out[a] = x
                    line.append(a)
        return out


def doors(app: Any, root: pathlib.Path = ROOT) -> Dict[str, List[str]]:
    """"METHOD /path/{template}" -> the way from that route to a model call, for every route of `app` that has one."""
    code = Code(root)
    reach = code.reaching()
    out: Dict[str, List[str]] = {}
    for r in app.routes:
        end = getattr(r, "endpoint", None)
        if end is None:
            continue
        end = inspect.unwrap(end)
        k: Optional[Fn] = (end.__module__, end.__qualname__)
        if k not in code.fns:                               # a route written inside a function: read as that function
            k = (k[0], k[1].split(".<locals>")[0])
        if k not in reach:
            continue
        way = []
        while k:
            way.append(k[1])
            k = reach[k]
        for method in sorted(getattr(r, "methods", None) or ["WS"]):
            if method != "HEAD":
                out[f"{method} {r.path}"] = way
    return out


def boxes(src: pathlib.Path = SRC) -> Dict[str, List[str]]:
    """The doors each page shows the box for: <SendOutside doors={[...]}>, a *_DOOR list, and the shared form tool, which
    shows it for the route it posts to."""
    out: Dict[str, List[str]] = {}
    for f in sorted(src.rglob("*.tsx")):
        if ".test." in f.name:
            continue
        t = f.read_text(encoding="utf-8")
        got: Set[str] = set()
        for m in re.finditer(r"(?:<SendOutside[^>]*doors=\{|_DOOR = )\[([^\]]*)\]", t):
            got |= set(re.findall(r"'(/api/[^']+)'", m.group(1)))
        if "<DomainTool" in t:
            got |= set(re.findall(r"endpoint(?:=|: )[\"']([^\"']+)[\"']", t))
        for d in got:
            out.setdefault(f"POST {d}", []).append(f.relative_to(src).as_posix())
    return out


def problems(found: Dict[str, List[str]], table: Dict[str, Dict[str, Any]], shown: Dict[str, List[str]]) -> List[str]:
    out = [f"{d}: it can reach a model ({' > '.join(found[d])[:160]}) and the table does not say whether it takes the "
           "person's tick" for d in sorted(set(found) - set(table))]
    out += [f"{d}: the table names it, and the code has no such door" for d in sorted(set(table) - set(found))]
    for d, r in sorted(table.items()):
        if set(r) == {"stays"}:
            if not str(r["stays"]).strip():
                out.append(f"{d}: it stays, and the table does not say why")
        elif set(r) != {"tick"} or not isinstance(r["tick"], list):
            out.append(f"{d}: say one of tick (its pages) or stays (why)")
        elif sorted(r["tick"]) != sorted(shown.get(d, [])):
            out.append(f"{d}: the table's pages are {r['tick']}, and the box is on {shown.get(d, [])}")
    return out


def still_open(items: List[Dict[str, Any]]) -> List[str]:
    """The rows of BEFORE_THE_SWITCH not done, each with its title. One the register does not hold counts as open."""
    rows = {r.get("id"): r for r in items}
    return [f"{i}: {(rows.get(i) or {}).get('title', 'not in the register')}" for i in BEFORE_THE_SWITCH
            if (rows.get(i) or {}).get("status") != "done"]


def main(argv: List[str]) -> int:
    if argv == ["before"]:
        left = still_open(json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"])
        print("\n".join(["Do not turn the outside AI on yet. Still open:", *left] if left else
                        ["The register's rows are closed. The other conditions are in docs/DEPLOYMENT.md, and the switch is the Owner's."]))
        return 1 if left else 0
    if argv not in (["list"], ["check"]):
        print(__doc__)
        return 2
    sys.path.insert(0, str(ROOT))
    from agentic_core.app_mvp import app
    found = doors(app)
    if argv == ["list"]:
        for d, way in sorted(found.items()):
            print(d, "<-", " > ".join(way))
        return 0
    said = problems(found, json.loads(TABLE.read_text(encoding="utf-8"))["doors"], boxes())
    print("\n".join(said) or f"{len(found)} doors, each decided")
    return 1 if said else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
