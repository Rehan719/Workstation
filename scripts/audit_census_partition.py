"""P5.22 (W970) - THE CENSUS, PARTITIONED INTO SLICES.

The final audit is uncapped and census-partitioned (the Owner's ruling of 2026-10-12; P5.22, chartered W754 on the
Owner's ruling of 2026-11-06). Each slice is assessed and refuted on its own, so the slices together must be the
census: no surface left out, and none counted twice unless that is said. This is the first instrument the final audit
needs. Its ACCEPT properties held here are (1) every census surface is in exactly one slice, or the overlap is stated,
(2) the union of the slices equals the census, and the empty half of (4): an empty slice blocks completeness.

    python scripts/audit_surface_census.py > census.json       # in the fresh-store environment (see that script)
    python scripts/audit_census_partition.py census.json       # the slices, or every way they fail the census
    python scripts/audit_census_partition.py census.json --surfaces > slices.json
        # W977: each slice with the surfaces it holds, as scripts/workflows/fidelity_audit_final.js takes them
        # (args.slices); refused, with nothing written, when the slices are not the census

The slices are declared in docs/AUDIT_SLICES.json. Each names the router modules whose routes it holds (the module a
route's handler is written in, which the census now records) and the page folders whose pages it holds (the folder of
the file App.tsx imports the page from). A page App.tsx writes inline, with no file of its own, belongs to the slice
that names "inline". A stated overlap names the module or folder two slices share and why.

Each failure is refused with its own sentence:
  - a surface in no slice;
  - a surface in two slices with no stated overlap;
  - a slice that holds no surface;
  - a slice that names a module or folder the census does not hold.
A census with no surface is refused, and so is one that does not say which module serves each route.

Merged round G72 (FU-2948): a PLACE BESIDE A SLICE ("beside" in docs/AUDIT_SLICES.json) holds modules that serve no
route (agentic_core/mcp/*, the MCP server over stdio): it joins a declared slice and is handed to the audit with it;
beside_problems refuses a place joining no slice, naming a module that is not in the tree, that serves a route, or that
another place names, and a place leaving out a module of the package it is for. Merged round G44, second
half: the places of Phases 16 and 17 (the migration and interop packages, each shared by several places: BESIDE_SHARED)
and of Phase 6's children's gate and religious release."""
from __future__ import annotations

import json
import pathlib
import sys
from typing import Any, Dict, List, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
SLICES = ROOT / "docs" / "AUDIT_SLICES.json"
INLINE = "inline"


def keys_of(census: Dict[str, Any]) -> Tuple[Dict[str, str], Dict[str, str]]:
    """(each route with the module that serves it, each page path with its folder or "inline")."""
    modules = census.get("route_modules") or {}
    routes = {r: modules.get(r) for r in census.get("routes") or []}
    files = census.get("page_files") or {}
    pages = {}
    for p in census.get("pages") or []:
        f = files.get(p.get("component"))
        pages[p.get("path")] = f.rsplit("/", 1)[0] if f else INLINE
    return routes, pages


def partition(census: Dict[str, Any], declared: Dict[str, Any]) -> Dict[str, Any]:
    """The slices, each with its routes and pages, and every way the declaration fails the census."""
    routes, pages = keys_of(census)
    problems: List[str] = []
    slices = declared.get("slices") or []
    overlap = {(o.get("key"), tuple(sorted(o.get("slices") or []))) for o in declared.get("overlap") or []}
    held: Dict[str, Dict[str, List[str]]] = {s["id"]: {"routes": [], "pages": []} for s in slices}
    route_mods, page_folders = set(routes.values()), set(pages.values())
    for s in slices:
        for m in s.get("modules") or []:
            if m not in route_mods:
                problems.append(f"slice {s['id']} names {m}, which the census does not hold")
        for f in s.get("pages") or []:
            if f not in page_folders:
                problems.append(f"slice {s['id']} names {f}, which the census does not hold")

    def place(surface: str, key: str, kind: str) -> None:
        named = lambda s: (s.get("modules") if kind == "routes" else s.get("pages")) or []   # noqa: E731
        inside = [s["id"] for s in slices if key in named(s)]
        if not inside:
            problems.append(f"a surface is in no slice: {surface} ({key})")
            return
        if len(inside) > 1 and (key, tuple(sorted(inside))) not in overlap:
            problems.append(f"{surface} is in {len(inside)} slices ({', '.join(inside)}) and no overlap is stated")
        for sid in inside:
            held[sid][kind].append(surface)

    for r, mod in sorted(routes.items()):
        place(r, mod, "routes")
    for p, folder in sorted(pages.items()):
        place(p, folder, "pages")
    for sid, h in held.items():
        if not h["routes"] and not h["pages"]:
            problems.append(f"slice {sid} holds no surface")
    problems += beside_problems(declared, route_mods)
    return {"slices": held, "routes": len(routes), "pages": len(pages), "problems": problems}


#  merged round G72 (FU-2948, P14.9) - A PLACE BESIDE A SLICE for modules that serve no route (agentic_core/mcp/*: the
#  MCP server speaks stdio, so the census holds none of its modules and a slice may not name them). Each place joins a
#  declared slice and is assessed with it (surfaces() hands its modules with that slice); each module it names is a
#  module of the tree, named once, and not a route module of the census (that would be a slice's); and every module of
#  a package a place names (agentic_core/mcp) is named.
BESIDE_PACKAGES = {"mcp-stdio": "agentic_core/mcp"}
#  merged round G44, second half (P16.25, P17.36) - A PACKAGE HANDED OVER BY MORE THAN ONE PLACE: every module of it, its
#  folders' too, is named by one of these places or is a slice's own (it serves a route), so no module of Phases 16 and 17
#  is left out of the audit when one is added
BESIDE_SHARED = {"agentic_core/migration": ("migration", "migration-books"),
                 "agentic_core/interop": ("protocol-authority", "protocol-exchange", "protocol-commerce",
                                          "protocol-surfaces")}


def modules_of(package: str, root: pathlib.Path = ROOT) -> set:
    """Every Python module under a package's folder, by its dotted name."""
    out = set()
    for f in (root / package).rglob("*.py"):
        name = ".".join(f.relative_to(root).with_suffix("").parts)
        out.add(name[:-len(".__init__")] if name.endswith(".__init__") else name)
    return out


def beside_problems(declared: Dict[str, Any], route_mods: set, root: pathlib.Path = ROOT) -> List[str]:
    out: List[str] = []
    ids = {s.get("id") for s in declared.get("slices") or []}
    seen: Dict[str, str] = {}
    for b in declared.get("beside") or []:
        bid = b.get("id")
        if b.get("joins") not in ids:
            out.append(f"the place {bid} joins {b.get('joins')!r}, which is not a declared slice")
        if not str(b.get("holds") or "").strip() or not str(b.get("why") or "").strip():
            out.append(f"the place {bid} does not say what it holds and why it is beside a slice")
        for m in b.get("modules") or []:
            rel = pathlib.Path(*str(m).split("."))
            if not ((root / rel).with_suffix(".py").is_file() or (root / rel / "__init__.py").is_file()):
                out.append(f"the place {bid} names {m}, which is not a module of the tree")
            if m in route_mods:
                out.append(f"the place {bid} names {m}, which serves a route of the census (a slice's)")
            if m in seen:
                out.append(f"{m} is named by two places ({seen[m]}, {bid})")
            seen[m] = bid
        pkg = BESIDE_PACKAGES.get(bid)
        if pkg:
            want = {pkg.replace("/", ".")} | {f"{pkg.replace('/', '.')}.{f.stem}" for f in (root / pkg).glob("*.py")
                                               if f.stem != "__init__"}
            for m in sorted(want - set(b.get("modules") or [])):
                out.append(f"the place {bid} does not name {m}, a module of {pkg}")
    #  a shared package: read only when this declaration holds one of its places (a partition of another census holds none)
    by_slice = {m for s in declared.get("slices") or [] for m in s.get("modules") or []}
    held = {b.get("id") for b in declared.get("beside") or []}
    for pkg, places in BESIDE_SHARED.items():
        if held & set(places):
            for m in sorted(modules_of(pkg, root) - set(seen) - by_slice - set(route_mods)):
                out.append(f"no place names {m}, a module of {pkg} (one of {', '.join(places)}, or the slice it serves)")
    return out


def _files_of(modules: List[str]) -> List[str]:
    """G202: each module as an assessor names a file; a package by the file that holds it."""
    paths = [m.replace(".", "/") for m in modules]
    return [f"{p}/__init__.py" if (ROOT / p / "__init__.py").is_file() and not (ROOT / f"{p}.py").is_file() else f"{p}.py" for p in paths]


def surfaces(census: Dict[str, Any], declared: Dict[str, Any], out: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """W977 - each declared slice with the routes and pages it holds, as the final audit's workflow takes them."""
    out = out or partition(census, declared)
    component = {p.get("path"): p.get("component") for p in census.get("pages") or []}
    rows = []
    for s in declared.get("slices") or []:
        held = out["slices"].get(s["id"]) or {"routes": [], "pages": []}
        rows.append({"id": s["id"], "holds": s.get("holds") or "", "routes": list(held["routes"]),
                     "pages": [f"{p} ({component.get(p) or 'no component named'})" for p in held["pages"]],
                     "files": _files_of(s.get("modules") or [])})
        #  merged round G72 (FU-2948) - the modules of each place beside this slice, assessed with it
        beside = [{"place": b.get("id"), "holds": b.get("holds") or "", "modules": list(b.get("modules") or []),
                   "files": _files_of(b.get("modules") or [])}
                  for b in declared.get("beside") or [] if b.get("joins") == s["id"]]
        if beside:
            rows[-1]["beside"] = beside
    return {"census_head": census.get("head"), "routes": out["routes"], "pages": out["pages"], "slices": rows,
            "basis": ("each slice of docs/AUDIT_SLICES.json with the census surfaces it holds; the partition "
                      "was checked against the census before these were written, and every surface is in "
                      "exactly one slice or a stated overlap")}


def audit_gate() -> List[str]:
    """W1975: every open item of Phases 6 to 12 that holds the final audit (agentic_core/plan_followups.py)."""
    root = str(pathlib.Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    from agentic_core import plan_followups as pf
    return pf.audit_gate_refusals()


def audit_carried() -> List[Dict[str, Any]]:
    """G177: the items the Owner's word carries into the audit open and switched off (plan_followups.audit_gate_carried)."""
    from agentic_core import plan_followups as pf          # audit_gate has put the root on the path
    return pf.audit_gate_carried()


def with_carried(got: Dict[str, Any], declared: Dict[str, Any], carried: List[Dict[str, Any]]) -> Dict[str, Any]:
    """G177: the opening's record names each carried item as open, and each slice holding a surface of one tells its
    assessor to test that it is off. No carried item is ever told to an assessor as passed."""
    from agentic_core import plan_followups as pf
    mods = {s["id"]: set(s.get("modules") or []) for s in declared.get("slices") or []}
    rows = [dict(row) for row in got["slices"]]
    for row in rows:
        for c in carried:
            if mods.get(row["id"], set()) & set(pf.AUDIT_GATE_CARRIED[c["item"]]["modules"]):
                row["holds"] += (f". OPEN, NOT PASSED: {c['item']} ({c['title'].rstrip('.').lower()}) comes into this audit "
                                 f"open, by the Owner's word, and is to be switched off to the public "
                                 f"(hold {' and '.join(c['holds'])}): test that it IS off for an account made by public "
                                 "sign-up and with nobody signed in on a production machine, and report any way in. "
                                 "By the Owner's word its review access stays, so an account of this install that a hold "
                                 "opens for is no finding")
    return {**got, "slices": rows, "carried_open": [c["said"] for c in carried]}


def main(argv: List[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print("usage: audit_census_partition.py CENSUS.json [--surfaces]")
        return 2
    said = sys.stderr if "--surfaces" in argv[1:] else sys.stdout     # G183: --surfaces is written to a file, where a refusal is not seen
    try:
        census = json.loads(pathlib.Path(argv[0]).read_text(encoding="utf-8"))
        declared = json.loads(SLICES.read_text(encoding="utf-8"))
    except Exception as e:                                  # noqa: BLE001 - said, never read as an empty census
        print(f"REFUSING: the census or the slices could not be read ({type(e).__name__}: {e}). That is not a pass.", file=said)
        return 2
    if not census.get("routes") and not census.get("pages"):
        print("REFUSING: examined nothing - the census holds no route and no page, so there is nothing to slice. "
              "That is not a pass.", file=said)
        return 2
    if census.get("routes") and not census.get("route_modules"):
        print("REFUSING: the census does not say which module serves each route (it was made before W970), so its "
              "routes cannot be sliced. Make it again with scripts/audit_surface_census.py.", file=said)
        return 2
    out = partition(census, declared)
    if "--surfaces" in argv[1:]:
        #  W1975 (F05, part B) - THE AUDIT OPENS HERE (its slices handed to the workflow), and not while an item of
        #  Phases 6 to 12 is open, excepted only on the Owner's dated word: P10.22, and P6.9, P6.16 and P6.17 while
        #  their holds stand (G177), which the opening names as open and not passed whatever the gate says
        gate, carried = audit_gate(), audit_carried()
        for c in carried:
            print(f"  {c['said']}", file=sys.stderr)
        if gate:
            for g in gate:
                print(f"  {g}", file=sys.stderr)
            print(f"REFUSING: the final audit's gate holds ({len(gate)} item(s) of Phases 6 to 12 open), so no slice "
                  "is handed to an audit. That is not a pass.", file=sys.stderr)
            return 1
        #  W977 - the audit is handed slices only when they are the census; nothing is written otherwise
        if out["problems"]:
            for p in out["problems"]:
                print(f"  {p}", file=sys.stderr)
            print(f"REFUSING: the slices are not the census ({len(out['problems'])} problem(s)), so no slice is "
                  "handed to an audit. That is not a pass.", file=sys.stderr)
            return 1
        #  G120 (P18.13 clause 2) - each slice with its requirements and their ACCEPT text, and never a claim that
        #  anything is done: a packet that would carry one is refused, and nothing is handed on
        from scripts import audit_packets as pk
        got = with_carried(surfaces(census, declared, out), declared, carried)
        try:
            got["slices"] = pk.prepare(got["slices"])
        except pk.Refused as why:
            print(f"  {why}", file=sys.stderr)
            print("REFUSING: a slice's packet carries a completion claim, so no slice is handed to an audit. That is "
                  "not a pass.", file=sys.stderr)
            return 1
        print(json.dumps(got, indent=1, ensure_ascii=False))
        return 0
    for sid, h in out["slices"].items():
        print(f"  {sid}: {len(h['routes'])} route(s), {len(h['pages'])} page(s)")
    if out["problems"]:
        for p in out["problems"]:
            print(f"  {p}")
        print(f"FAIL - {len(out['problems'])} problem(s): the slices are not the census")
        return 1
    print(f"ok - {out['routes']} route(s) and {out['pages']} page(s) of census {census.get('head', '?')} in "
          f"{len(out['slices'])} slice(s), each surface in exactly one or in a stated overlap, and no slice empty")
    return 0


if __name__ == "__main__":
    sys.exit(main())
