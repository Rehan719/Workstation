"""THE ADMINISTRATOR CENSUS (W3104, merged round G08 BM-03; P16.4 clause 2; critique B2).

Walks every module under agentic_core/ by its syntax tree (never by text) and finds every ADMINISTRATOR TEST:
  role_test     a comparison with the constant "admin" (== != in, in any spelling: user.get("role") == "admin",
                acct["role"] != "admin", role in ("admin", ...), name == "admin");
  admin_reach   a call of auth/owner_ids.admin_reach, the one helper;
  everyone      (review 2 of G08, FU-2644) a call asking "may this caller read a record naming no one" - user_can_access,
                may_record, may_reach, may or a module's own spelling of them (_may_read) with None for the record -
                which answers an administrator True and so opens "every row" of a listing;
  admin_route   (review 2 of G08) an administrator-only route or router: Depends(require_admin) in any spelling.
Each site is keyed by (file, enclosing function, kind, n: its order among that function's sites of that kind), so a
line moving does not change it. docs/ADMIN_CENSUS.json classes every site:
  platform_op    it runs the platform (sign-in, accounts, the census and probes, backups, Change Control's own
                 administration, an operators' notice): metadata only, never a customer entity's record;
  entity_record  it reads or writes a record that can belong to an entity: ONLY a call of admin_reach may be this class
                 (a role test classed entity_record fails: it must call the helper instead);
  own_record     a person's own record that belongs to no entity (an account's notices, keys, science notes, care
                 holds, a support claim): the administrator's answer is unchanged;
  helper         the role test inside admin_reach itself (auth/owner_ids.py), and nowhere else;
  listing_filtered  (review 2 of G08, FU-2644) an "everyone" call or an administrator-only route that lists, counts,
                 sums or exports rows that can name a customer business: its function (or the function the register
                 row names in filtered_in: in the same file, or "file::function" for a router mounted elsewhere) passes them through owner_ids.listed / listed_rows (or
                 admin_reach), so an administrator holds a customer business's row only under a current grant.
                 --check fails a listing_filtered site whose function calls none of them, and an unclassified site,
                 so a new unfiltered listing fails the census.

    python scripts/admin_census.py            the census as JSON (what the tree holds now, with the register's classes)
    python scripts/admin_census.py --check    exit 1 on any unclassified site, any register row no site matches
                                              (drift), an entity_record role test, an admin_reach call not classed
                                              entity_record, or a helper outside admin_reach
    python scripts/admin_census.py --write    rewrite the register's lines and keep every class; a new site is
                                              written unclassified (null) for a person to class
"""
from __future__ import annotations

import ast
import json
import pathlib
import sys
from typing import Any, Dict, List, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "agentic_core"
REGISTER = ROOT / "docs" / "ADMIN_CENSUS.json"
CLASSES = ("platform_op", "entity_record", "own_record", "helper", "listing_filtered")
HELPER = ("agentic_core/auth/owner_ids.py", "admin_reach")
#  review 2 of G08 (FU-2644) - the "everyone" spellings (second argument None) and the row filters a listing calls
EVERYONE_CALLS = ("user_can_access", "may_record", "may_reach", "may", "_may_read")
ADMIN_DEPS = ("require_admin", "_require_admin")
FILTERS = ("listed", "listed_rows", "admin_reach")


def _is_admin_const(n: ast.AST) -> bool:
    if isinstance(n, ast.Constant) and n.value == "admin":
        return True
    if isinstance(n, (ast.Tuple, ast.List, ast.Set)):
        return any(isinstance(e, ast.Constant) and e.value == "admin" for e in n.elts)
    return False


class _Walk(ast.NodeVisitor):
    def __init__(self, rel: str):
        self.rel = rel
        self.stack: List[str] = []
        self.sites: List[Dict[str, Any]] = []
        self.counts: Dict[Tuple[str, str], int] = {}

    def _fn(self) -> str:
        return ".".join(self.stack) or "<module>"

    def _add(self, kind: str, node: ast.AST) -> None:
        key = (self._fn(), kind)
        self.counts[key] = self.counts.get(key, 0) + 1
        self.sites.append({"file": self.rel, "function": key[0], "kind": kind, "n": self.counts[key],
                           "line": getattr(node, "lineno", 0)})

    def _scope(self, node):
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()

    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = _scope

    def visit_Compare(self, node: ast.Compare) -> None:
        if any(_is_admin_const(x) for x in [node.left] + list(node.comparators)):
            self._add("role_test", node)
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        f = node.func
        name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None
        if name == "admin_reach":
            self._add("admin_reach", node)
        if (name in EVERYONE_CALLS and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant)
                and node.args[1].value is None):
            self._add("everyone", node)
        if name in ("Depends", "_Depends") and node.args:
            a = node.args[0]
            dep = a.attr if isinstance(a, ast.Attribute) else a.id if isinstance(a, ast.Name) else None
            if dep in ADMIN_DEPS:
                self._add("admin_route", node)
        self.generic_visit(node)


def _filter_calls(tree: ast.AST) -> Dict[str, bool]:
    """{function's dotted name: whether its body calls one of FILTERS} for every function in a module."""
    out: Dict[str, bool] = {}

    def walk(n: ast.AST, stack: List[str]) -> None:
        for c in ast.iter_child_nodes(n):
            if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = ".".join(stack + [c.name])
                out[name] = out.get(name, False) or any(
                    isinstance(x, ast.Call) and (getattr(x.func, "attr", None) or getattr(x.func, "id", None))
                    in FILTERS for x in ast.walk(c))
                walk(c, stack + [c.name])
            else:
                walk(c, stack)
    walk(tree, [])
    return out


_FILTERED: Dict[str, Dict[str, bool]] = {}


def sites(root: pathlib.Path = PACKAGE) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for p in sorted(root.rglob("*.py")):
        rel = p.relative_to(root.parent).as_posix()
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError) as e:
            out.append({"file": rel, "function": "<unparsed>", "kind": "unparsed", "n": 1, "line": 0,
                        "error": type(e).__name__})
            continue
        w = _Walk(rel)
        w.visit(tree)
        _FILTERED[rel] = _filter_calls(tree)
        out.extend(w.sites)
    return out


def _key(s: Dict[str, Any]) -> Tuple[str, str, str, int]:
    return (s["file"], s["function"], s["kind"], int(s["n"]))


def read_register(path: pathlib.Path = REGISTER) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"sites": []}


def problems(found: List[Dict[str, Any]], register: Dict[str, Any]) -> List[str]:
    """Every way the tree and the register disagree, as sentences (empty when they agree)."""
    out: List[str] = []
    rows = {_key(r): r for r in register.get("sites", [])}
    have = {_key(s): s for s in found}
    for k, s in sorted(have.items()):
        if s["kind"] == "unparsed":
            out.append(f"{s['file']}: not parsed ({s.get('error')}), so its administrator tests are not counted")
            continue
        r = rows.get(k)
        cls = r.get("class") if r else None
        where = f"{s['file']}:{s['line']} {s['function']} ({s['kind']} #{s['n']})"
        if cls not in CLASSES:
            out.append(f"unclassified: {where}")
            continue
        if s["kind"] == "role_test" and cls == "entity_record":
            out.append(f"an entity_record site tests the role directly (it calls owner_ids.admin_reach): {where}")
        if s["kind"] == "admin_reach" and cls != "entity_record":
            out.append(f"a call of admin_reach is classed {cls}, not entity_record: {where}")
        if cls == "helper" and (s["file"], s["function"]) != HELPER:
            out.append(f"a helper role test outside owner_ids.admin_reach: {where}")
        if s["kind"] in ("everyone", "admin_route") and cls in ("entity_record", "helper"):
            out.append(f"an {s['kind']} site is classed {cls} (listing_filtered, platform_op or own_record): {where}")
        if cls == "listing_filtered":
            if s["kind"] not in ("everyone", "admin_route"):
                out.append(f"listing_filtered is the class of an everyone call or an administrator-only route: {where}")
            fn = str((r or {}).get("filtered_in") or s["function"])
            where_fn = fn.split("::", 1) if "::" in fn else [s["file"], fn]   # a router mounted in another module
            if not _FILTERED.get(where_fn[0], {}).get(where_fn[1]):
                out.append(f"a listing classed listing_filtered does not pass its rows through owner_ids.listed, "
                           f"listed_rows or admin_reach in {fn}: {where}")
        if r and not str(r.get("why") or "").strip():
            out.append(f"classed without a reason: {where}")
    for k in sorted(set(rows) - set(have)):
        out.append(f"drift: the register names a site the tree no longer holds: {k[0]} {k[1]} ({k[2]} #{k[3]})")
    return out


def census(found: List[Dict[str, Any]], register: Dict[str, Any]) -> Dict[str, Any]:
    rows = {_key(r): r for r in register.get("sites", [])}
    merged = []
    for s in found:
        r = rows.get(_key(s)) or {}
        merged.append({**s, "class": r.get("class"), "why": r.get("why"),
                       **({"filtered_in": r["filtered_in"]} if r.get("filtered_in") else {})})
    counts: Dict[str, int] = {}
    for m in merged:
        counts[str(m["class"])] = counts.get(str(m["class"]), 0) + 1
    return {"about": register.get("about") or __doc__.split("\n\n")[0],
            "classes": {"platform_op": "runs the platform; metadata only",
                        "entity_record": "a record that can belong to an entity: only a call of admin_reach",
                        "own_record": "a person's own record that belongs to no entity",
                        "helper": "the role test inside owner_ids.admin_reach",
                        "listing_filtered": "a listing, count, aggregate or export of every row: its rows pass "
                                            "owner_ids.listed / listed_rows (a customer business's only under a "
                                            "current grant)"},
            "counts": dict(sorted(counts.items())), "unclassified": counts.get("None", 0),
            "sites": merged}


def main(argv: List[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    found = sites()
    if not found:
        #  W749's census (the fix of PR 479's CI): a walk that found no administrator test read nothing, never a clean tree
        print("REFUSING: the walk under agentic_core/ found no administrator test, so the census examined nothing "
              "(not a pass, and nothing written)")
        return 2
    reg = read_register()
    if "--check" in args:
        bad = problems(found, reg)
        for b in bad:
            print(b)
        print(f"{len(found)} administrator tests; {len(bad)} problem(s)")
        return 1 if bad else 0
    out = census(found, reg)
    if "--write" in args:
        REGISTER.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {REGISTER.relative_to(ROOT)}: {len(found)} sites, {out['unclassified']} unclassified")
        return 0
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
