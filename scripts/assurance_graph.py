"""W2811, W2812 (V09, merged round G11; P13.6, P13.13) - THE REQUIREMENT GRAPH, THE ASSURANCE CASES, THE COVERAGE MATRIX
AND THE ACCEPTANCE CENSUS.

    python scripts/assurance_graph.py           # writes docs/ASSURANCE_GRAPH.json and docs/ASSURANCE_COVERAGE.md
    python scripts/assurance_graph.py --check   # exit 1 on drift, an orphan, a case or an acceptance test out of rule

THE GRAPH IS GENERATED, NEVER HAND-WRITTEN (P13.6 ACCEPT 1): built from the existing sources only (SOURCES below: the
delivery plan's items and their blocks, the follow-up register, the holds register and the release lists, the slices
and the capability census (its routes and pages partitioned by audit_census_partition's own rule), the guard names found
in the tests, the retention register and the erasure hook table, permitted use, privacy facts, the threat model, the
instrument records, the assurance cases and the acceptance census; the regulatory applicability register once G43 makes
it). --check rebuilds it and fails when the tracked file differs (a hand edit, or a source that moved without a
regeneration: run this script in the census set).

THE FOUR ORPHAN KINDS (P13.6 ACCEPT 2), each refused by --check:
  * a mandatory clause with no guard: a DONE item of a build phase whose block names no round or test whose guard
    (test_w<id>_) exists;
  * a hold with no release condition: a holds register row whose opens_to_the_public_when is empty;
  * a census surface with no slice: a route or page of the capability census in no slice of AUDIT_SLICES.json;
  * a person-keyed store with no retention row: a store of the erasure hook table (erase_person.HOOKS, the stores keyed
    by an account) with no row of the retention register (a row named by the store, or, for a row keyed by its round,
    a row whose erasure method names that row of the hook table).

THE CASES (docs/ASSURANCE_CASES.json, hand-written; ACCEPT 3 and 4): each names its evidence (every reference resolved:
a guard prefix that exists, a plan item, a file in the tree), at least one defeater and its residual uncertainty. No
case's claim is wider than the release lists allow: a case claimed for the public names only holds the Owner has
released (released_on) and a current manifest names (the Owner's runtime records; none in the tree), and no claim says
certified, compliant, guaranteed, secure, safe or fully. A case's strength is the weakest class on its critical path,
computed here. G120 (P18.13 clause 5): every case CITES A RECORD (an entry of the evidence index, by its id) and carries
that entry's own class; a case citing none is refused, and one whose record no longer counts (invalidated, or its digest
moved) does not resolve and is graded "none" until it is cited again. claims_beyond_release lists each case that names a hold no current manifest names (acceptance test 23).

THE ACCEPTANCE CENSUS (docs/IVVA_ACCEPTANCE.json, P13.13): the twenty-five tests, each owned (existing guards that exist;
a merged round not landed, named with its briefs, whose guards do not exist yet; an item the merged plan moved after
launch, with its trigger; or the whole suite), each with its negative; its proposals register, each proposal's row an
existing row (owner-gated where the Owner has not ruled).

THE COVERAGE MATRIX (docs/ASSURANCE_COVERAGE.md, generated): configuration by slice by requirement - each slice's
requirements (the plan items whose blocks name one of its modules' files) with their guards (E2), and per configuration
whether a counted audit run record covers the slice (E3) or not.

Nothing here sets a switch, sends anything, or puts a calibration or holdout answer in the tree.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

GRAPH = "docs/ASSURANCE_GRAPH.json"
COVERAGE = "docs/ASSURANCE_COVERAGE.md"
CASES = "docs/ASSURANCE_CASES.json"
ACCEPTANCE = "docs/IVVA_ACCEPTANCE.json"
SOURCES = ("docs/FABLE_DELIVERY_PROMPT.md", "docs/FOLLOWUPS.json", "docs/HOLDS_REGISTER.json",
           "docs/BEFORE_PUBLIC_RELEASE.json", "docs/SCHOLAR_REVIEW_LIST.json", "docs/AUDIT_SLICES.json",
           "docs/CAPABILITY_CENSUS.json", "docs/RETENTION_REGISTER.json", "agentic_core/auth/erase_person.py",
           "docs/PERMITTED_USE.json", "docs/PRIVACY_FACTS.json", "docs/THREAT_MODEL.json", "docs/instruments/",
           CASES, ACCEPTANCE, "docs/assurance/EVIDENCE_INDEX.json", "docs/REGULATORY_APPLICABILITY.json", "integration_tests/")
CONFIGURATIONS = ("floor", "local_model")
CLASS_ORDER = ("E0", "E1", "E2", "E3", "E4", "E5", "E6", "E7")
OVERCLAIM = re.compile(r"(?i)\b(certif\w*|complian\w*|guarantee\w*|secure|safe|fully)\b")
PUBLIC = "public"
APP = "apps/workstation-superapp/src/"


def _json(root: Path, rel: str) -> Any:
    return json.loads((root / rel).read_text(encoding="utf-8"))


def guard_names(root: Path = ROOT) -> Set[str]:
    """Every test function's name in integration_tests/ (the guards by collection)."""
    out: Set[str] = set()
    for p in sorted((root / "integration_tests").glob("*.py")):
        out |= set(re.findall(r"^\s*(?:async\s+)?def (test_\w+)\s*\(", p.read_text(encoding="utf-8", errors="ignore"),
                              re.M))
    return out


def guard_exists(prefix: str, names: Set[str]) -> bool:
    return any(n.startswith(prefix) for n in names)


def _brief_guard(wid: str) -> str:
    return f"test_w{wid.lstrip('W').lower()}_"


# ── the sources read ───────────────────────────────────────────────────────────────────────────────────────────────
def plan(root: Path):
    from agentic_core import plan_followups as pf
    text = (root / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
    return pf.plan_items(text), pf._item_blocks(pf.delivery_plan_body(text) or "")


def census(root: Path) -> Dict[str, Any]:
    """The capability census's routes (with the module serving each) and pages (with their files), in the form
    audit_census_partition reads."""
    caps = _json(root, "docs/CAPABILITY_CENSUS.json").get("capabilities") or []
    out: Dict[str, Any] = {"routes": [], "route_modules": {}, "pages": [], "page_files": {}}
    for c in caps:
        if c.get("kind") == "route":
            r = c["id"][len("route:"):]
            out["routes"].append(r)
            out["route_modules"][r] = c.get("owner")
        elif c.get("kind") == "page":
            p = c["id"][len("page:"):]
            out["pages"].append({"path": p, "component": p})
            owner = str(c.get("owner") or "")
            if owner != APP + "App.tsx" and owner.startswith(APP):
                out["page_files"][p] = "./" + owner[len(APP):].rsplit(".", 1)[0]
    return out


def hook_keys() -> List[str]:
    from agentic_core.auth import erase_person as ep
    return sorted(ep.HOOKS)


# ── the four orphan kinds ──────────────────────────────────────────────────────────────────────────────────────────
def orphans(root: Path, items, blocks, names: Set[str], holds: List[Dict[str, Any]], part: Dict[str, Any],
            retention: Dict[str, Any], hooks: List[str]) -> Dict[str, List[str]]:
    no_guard = []
    for it in items:
        if not it["done"] or it.get("delivered_by") != "build":
            continue
        b = blocks.get(it["slot"], "")
        ids = set(re.findall(r"\bW(\d{3,}[a-z]?)\b", b)) | set(re.findall(r"test_w(\d+[a-z]?)_", b))
        if not any(guard_exists(f"test_w{i.lower()}_", names) for i in ids):
            no_guard.append(f"{it['slot']} (done by {it['done_by']}) names no round or test whose guard exists")
    no_release = [f"{h.get('id')}: no release condition" for h in holds
                  if not str(h.get("opens_to_the_public_when") or "").strip()]
    no_slice = [p for p in part.get("problems") or [] if p.startswith("a surface is in no slice")]
    listed = [s for s in (retention.get("stores") or []) + (retention.get("pending") or []) if isinstance(s, dict)]
    rows = [str(s.get("store")) for s in listed]
    #  a hook row keyed by its round, not by a store (G17's "org_g17": "the store or the round", erase_person.HOOKS),
    #  has its rows where the register's erasure method names that row of the hook table
    by_row = {k for k in hooks for s in listed
              if f"the hook table's row \"{k}\"" in str((s.get("erasure") or {}).get("method") or "")}
    no_row = [f"{k}: a store of the erasure hook table with no retention row" for k in hooks
              if not any(r == k or r.startswith(k + "/") for r in rows) and k not in by_row]
    return {"mandatory_clause_without_guard": no_guard, "hold_without_release_condition": no_release,
            "census_surface_without_slice": no_slice, "person_keyed_store_without_retention_row": no_row}


# ── the cases ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _ref_ok(e: Dict[str, Any], root: Path, names: Set[str], slots: Set[str],
            counted: Optional[Dict[str, str]] = None) -> bool:
    k, ref = e.get("kind"), str(e.get("ref") or "")
    if k == "guard":
        return ref.startswith("test_") and guard_exists(ref, names)
    if k == "item":
        return ref in slots
    if k in ("register", "code"):
        return (root / ref).exists()
    if k == "record":                                   # G119b (FU-3208) - an evidence index entry, counted now
        return ref in (counted if counted is not None else counted_records(root))
    return False


def counted_records(root: Path) -> Dict[str, str]:
    """G119b (P18.13 ACCEPT 5) - the ids (G120: each with its class) of the platform evidence index's entries counted
    now (live, digest unmoved): a case citing a record that is not counted (invalidated, its digest moved, or never there) does not resolve."""
    try:
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        from scripts import evidence_index as ei
        idx = root / "docs" / "assurance" / "EVIDENCE_INDEX.json"
        return {e["id"]: e["class"] for e in ei.current(ei.load(idx), root)}
    except Exception:                                   # noqa: BLE001 - an index not read whole counts nothing
        return {}


def graded(case: Dict[str, Any], counted: Dict[str, str]) -> str:
    """G120 - the case's strength on the records counted now: "none" while a record on its critical path does not count,
    and a record's class is the index's, never the case's word."""
    rows = []
    for e in case.get("evidence") or []:
        if e.get("kind") == "record":
            cls = counted.get(str(e.get("ref")))
            if cls is None:
                if e.get("critical", True) is not False:
                    return "none"
                continue
            e = {**e, "class": cls}
        rows.append(e)
    return strength({"evidence": rows})


def strength(case: Dict[str, Any]) -> str:
    """The weakest class on the case's critical path (every evidence row unless marked critical false)."""
    crit = [e.get("class") for e in case.get("evidence") or [] if e.get("critical", True) is not False]
    crit = [c for c in crit if c in CLASS_ORDER]
    return min(crit, key=CLASS_ORDER.index) if crit else "none"


def case_problems(doc: Dict[str, Any], root: Path, names: Set[str], slots: Set[str], holds: Dict[str, Any],
                  manifest_holds: Set[str]) -> List[str]:
    out = []
    seen = set()
    counted = counted_records(root)
    for c in doc.get("cases") or []:
        cid = c.get("id")
        if cid in seen or not isinstance(cid, str):
            out.append(f"{cid}: a case has its own id")
        seen.add(cid)
        for f in ("claim", "argument", "residual_uncertainty"):
            if not str(c.get(f) or "").strip():
                out.append(f"{cid}: {f} is missing")
        if not [d for d in c.get("defeaters") or [] if str(d).strip()]:
            out.append(f"{cid}: names no defeater")
        if not c.get("assumptions"):
            out.append(f"{cid}: names no assumption")
        if not c.get("evidence"):
            out.append(f"{cid}: names no evidence")
        for e in c.get("evidence") or []:
            if e.get("class") not in CLASS_ORDER or not _ref_ok(e, root, names, slots, counted):
                out.append(f"{cid}: its evidence {e.get('kind')} {e.get('ref')} does not resolve")
            elif e.get("kind") == "record" and counted[e["ref"]] != e["class"]:
                out.append(f"{cid}: it says its record {e['ref']} is {e['class']}, and the evidence index says "
                           f"{counted[e['ref']]}")
        if c.get("evidence") and not any(e.get("kind") == "record" for e in c["evidence"]):
            out.append(f"{cid}: cites no record of the evidence index")
        m = OVERCLAIM.search(str(c.get("claim") or ""))
        if m:
            out.append(f"{cid}: the claim says {m.group(0)!r}, wider than any evidence here can carry")
        scope = c.get("scope") or {}
        if scope.get("audience") not in (doc.get("audiences") or []):
            out.append(f"{cid}: its audience is one of {doc.get('audiences')}")
        unknown = [h for h in scope.get("holds") or [] if h not in holds]
        if unknown:
            out.append(f"{cid}: names holds the register does not hold: {', '.join(unknown)}")
        if scope.get("audience") == PUBLIC:
            wide = [h for h in scope.get("holds") or []
                    if h in holds and (not holds[h].get("released_on") or h not in manifest_holds)]
            if wide:
                out.append(f"{cid}: claimed for the public over holds not released by the Owner and named in a "
                           f"current manifest: {', '.join(wide)}")
    return out


def claims_beyond_release(doc: Dict[str, Any], manifest_holds: Set[str]) -> List[str]:
    """Acceptance test 23: each case naming a hold no current release manifest names (listed, never hidden)."""
    return [f"{c.get('id')}: {h} is named in no current release manifest"
            for c in doc.get("cases") or [] for h in (c.get("scope") or {}).get("holds") or []
            if h not in manifest_holds]


# ── the acceptance census ──────────────────────────────────────────────────────────────────────────────────────────
def acceptance_problems(doc: Dict[str, Any], names: Set[str], register: Dict[str, Any]) -> List[str]:
    out = []
    ns = [t.get("n") for t in doc.get("tests") or []]
    if sorted(ns) != list(range(1, 26)):
        out.append("the census holds each of the twenty-five tests exactly once")
    for t in doc.get("tests") or []:
        n, o = t.get("n"), t.get("owner") or {}
        if not str(t.get("negative") or "").strip():
            out.append(f"test {n}: names no negative")
        owned = False
        for g in o.get("guards") or []:
            owned = True
            if not guard_exists(g, names):
                out.append(f"test {n}: its guard {g} does not exist")
        if o.get("round") is not None:
            owned = True
            if not re.fullmatch(r"G\d{2}", str(o["round"])) or not o.get("briefs"):
                out.append(f"test {n}: a planned owner names its merged round (G##) and briefs")
            for b in o.get("briefs") or []:
                if guard_exists(_brief_guard(b), names):
                    out.append(f"test {n}: {b} has landed ({_brief_guard(b)} exists): name its guard instead")
        if o.get("after_launch") is not None:
            owned = True
            if not str(o.get("trigger") or "").strip():
                out.append(f"test {n}: an item moved after launch names its trigger")
        if str(o.get("suite") or "").strip():
            owned = True
        if not owned:
            out.append(f"test {n}: no owner")
    rows = {r.get("id"): r for r in register.get("items") or [] if isinstance(r, dict)}
    for p in doc.get("proposals") or []:
        if not str(p.get("state") or "").strip():
            out.append(f"proposal {p.get('proposal')}: no state")
        rid = p.get("row")
        if rid is not None:
            if rid not in rows:
                out.append(f"proposal {p.get('proposal')}: its row {rid} is not in the register")
            elif str(p.get("state", "")).startswith("post-release") and not rows[rid].get("owner_gated"):
                out.append(f"proposal {p.get('proposal')}: an unruled proposal's row is owner-gated")
    return out


# ── build ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def _fidelity_runs(root: Path) -> Dict[str, Set[str]]:
    """Per configuration, the slices a counted audit run record covers (docs/fidelity_runs/, counted: true). G120: the
    record is the joined one (scripts/audit_completeness.py record), and one not on environment B covers nothing."""
    from scripts import audit_environments as ae
    out: Dict[str, Set[str]] = {c: set() for c in CONFIGURATIONS}
    for p in sorted((root / "docs/fidelity_runs").glob("*.json")) if (root / "docs/fidelity_runs").is_dir() else []:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and d.get("counted") is True and d.get("configuration") in out:
            if ae.problems(d.get("environment"), d.get("measured_commit"), d["configuration"]) or ae.rooted_in_worktree(d):
                continue
            out[d["configuration"]] |= {str(s.get("region")) for s in d.get("slices") or [] if isinstance(s, dict)}
        elif isinstance(d, dict) and isinstance(d.get("configurations"), dict) and not ae.run_problems(d):
            for name, cfg in d["configurations"].items():
                if name in out and isinstance(cfg, dict) and cfg.get("ran") is True and cfg.get("counted") is True:
                    out[name] |= {str(s.get("region")) for s in cfg.get("slices") or [] if isinstance(s, dict)}
    return out


def build(root: Path = ROOT, manifest_holds: Optional[Set[str]] = None) -> Dict[str, Any]:
    from scripts import audit_census_partition as acp
    from agentic_core.science import instruments as I
    manifest_holds = set(manifest_holds or ())
    names = guard_names(root)
    items, blocks = plan(root)
    slots = {it["slot"] for it in items}
    holds_doc = _json(root, "docs/HOLDS_REGISTER.json")
    holds = {h["id"]: h for h in holds_doc.get("holds") or []}
    slices_doc = _json(root, "docs/AUDIT_SLICES.json")
    cen = census(root)
    part = acp.partition(cen, slices_doc)
    retention = _json(root, "docs/RETENTION_REGISTER.json")
    register = _json(root, "docs/FOLLOWUPS.json")
    cases = _json(root, CASES)
    acceptance = _json(root, ACCEPTANCE)
    open_by_slot: Dict[str, int] = {}
    for r in register.get("items") or []:
        if isinstance(r, dict) and r.get("status") == "open":
            open_by_slot[r.get("slot")] = open_by_slot.get(r.get("slot"), 0) + 1
    item_nodes = []
    for it in items:
        b = blocks.get(it["slot"], "")
        ids = sorted(set(re.findall(r"\bW(\d{3,}[a-z]?)\b", b)) | set(re.findall(r"test_w(\d+[a-z]?)_", b)),
                     key=lambda x: (len(x), x))
        item_nodes.append({"id": it["slot"], "phase": it["phase"], "done_by": it["done_by"],
                           "guards": [f"test_w{i.lower()}_" for i in ids if guard_exists(f"test_w{i.lower()}_", names)],
                           "open_rows": open_by_slot.get(it["slot"], 0)})
    lists = {}
    for rel in ("docs/BEFORE_PUBLIC_RELEASE.json", "docs/SCHOLAR_REVIEW_LIST.json"):
        d = _json(root, rel)
        rows = d.get("items") if isinstance(d, dict) else d
        lists[rel] = len(rows or [])
    regs = {}
    for rel in ("docs/PERMITTED_USE.json", "docs/PRIVACY_FACTS.json", "docs/THREAT_MODEL.json",
                "docs/REGULATORY_APPLICABILITY.json"):
        if not (root / rel).exists():
            regs[rel] = "not in the tree (G43 builds the regulatory applicability register)" \
                if "REGULATORY" in rel else "not in the tree"
            continue
        d = _json(root, rel)
        regs[rel] = {k: (len(v) if isinstance(v, (list, dict)) else "a value") for k, v in sorted(d.items())
                     if k != "about"} if isinstance(d, dict) else len(d)
    kinds: Dict[str, int] = {}
    for c in _json(root, "docs/CAPABILITY_CENSUS.json").get("capabilities") or []:
        kinds[c.get("kind")] = kinds.get(c.get("kind"), 0) + 1
    instruments = []
    for n in I.names():
        rec = _json(root, f"docs/instruments/{n}.json")
        instruments.append({"name": n, "kind": rec.get("kind"),
                            "guards": [g for g in rec.get("guards") or [] if guard_exists(g, names)],
                            "guards_missing": [g for g in rec.get("guards") or [] if not guard_exists(g, names)]})
    counted = counted_records(root)
    graph = {
        "about": ("W2811 (V09, merged round G11; P13.6): the requirement graph, GENERATED by scripts/assurance_graph.py "
                  "from the sources it names; a hand edit fails --check. Requirements are the delivery plan's items, "
                  "each with the guards its block names (by prefix, each found in the tests) and its open rows; holds "
                  "with their release conditions; the slices with the census surfaces they hold; the registers it "
                  "joins; the instruments; the assurance cases with their computed strength; the acceptance census. "
                  "orphans lists the four kinds P13.6 refuses."),
        "generated_by": "scripts/assurance_graph.py",
        "sources": list(SOURCES),
        "requirements": item_nodes,
        "holds": [{"id": h, "built": bool(r.get("built")), "release_condition": bool(str(
            r.get("opens_to_the_public_when") or "").strip()), "released_on": r.get("released_on")}
            for h, r in holds.items()],
        "release_lists": lists,
        "slices": [{"id": sid, "routes": len(v["routes"]), "pages": len(v["pages"])}
                   for sid, v in sorted(part["slices"].items())],
        "census": {"routes": part["routes"], "pages": part["pages"], "capability_kinds": dict(sorted(kinds.items()))},
        "registers": regs,
        "retention": {"rows": len(retention.get("stores") or []) + len(retention.get("pending") or []),
                      "erasure_hooks": hook_keys()},
        "instruments": instruments,
        "cases": [{"id": c.get("id"), "strength": graded(c, counted), "holds": (c.get("scope") or {}).get("holds") or [],
                   "audience": (c.get("scope") or {}).get("audience"),
                   "evidence": [f"{e.get('class')} {e.get('kind')} {e.get('ref')}" for e in c.get("evidence") or []]}
                  for c in cases.get("cases") or []],
        "acceptance": [{"n": t.get("n"), "owner": sorted((t.get("owner") or {}).keys())}
                       for t in acceptance.get("tests") or []],
        "orphans": orphans(root, items, blocks, names, list(holds.values()), part, retention, hook_keys()),
        "claims_beyond_release": claims_beyond_release(cases, manifest_holds),
        "problems": sorted(case_problems(cases, root, names, slots, holds, manifest_holds)
                           + acceptance_problems(acceptance, names, register)
                           + [f"instrument {i['name']}: its guard {g} does not exist" for i in instruments
                              for g in i["guards_missing"]]
                           + I.check(root)),
    }
    graph["coverage"] = coverage_rows(root, slices_doc, items, blocks, names)
    return graph


def coverage_rows(root: Path, slices_doc: Dict[str, Any], items, blocks, names: Set[str]) -> List[Dict[str, Any]]:
    runs = _fidelity_runs(root)
    out = []
    for s in slices_doc.get("slices") or []:
        files = [m.replace(".", "/") + ".py" for m in s.get("modules") or []]
        reqs = sorted({it["slot"] for it in items if any(f in blocks.get(it["slot"], "") for f in files)},
                      key=lambda x: tuple(int(n) for n in x[1:].split(".")))
        out.append({"slice": s["id"], "requirements": reqs,
                    "configurations": {c: ("E3: a counted run record covers it" if s["id"] in runs[c]
                                           else "E3: not run (no counted audit run record)") for c in CONFIGURATIONS}})
    return out


def coverage_md(graph: Dict[str, Any]) -> str:
    lines = ["# Assurance coverage: configuration by slice by requirement", "",
             "Generated by `python scripts/assurance_graph.py` (W2811, V09, merged round G11; P13.6). Never edit by "
             "hand: `--check` fails on drift. Requirements are the plan items whose blocks name one of the slice's "
             "modules; their guards are E2. A configuration's column says whether a counted audit run record covers "
             "the slice (E3); none is recorded until the final audit runs.", "",
             "| slice | requirements | " + " | ".join(CONFIGURATIONS) + " |",
             "|---|---|" + "---|" * len(CONFIGURATIONS)]
    for r in graph["coverage"]:
        lines.append(f"| {r['slice']} | {', '.join(r['requirements']) or 'none named'} | "
                     + " | ".join(r["configurations"][c] for c in CONFIGURATIONS) + " |")
    lines += ["", f"Orphans: {sum(len(v) for v in graph['orphans'].values())}. Cases: {len(graph['cases'])} "
              f"(strength by the weakest class on each critical path: "
              + ", ".join(f"{c['id']} {c['strength']}" for c in graph["cases"]) + ").", ""]
    return "\n".join(lines)


def render(graph: Dict[str, Any]) -> Dict[str, str]:
    return {GRAPH: json.dumps(graph, indent=1, ensure_ascii=False) + "\n", COVERAGE: coverage_md(graph)}


def check(root: Path = ROOT, graph: Optional[Dict[str, Any]] = None) -> List[str]:
    graph = graph if graph is not None else build(root)
    out = []
    for rel, text in render(graph).items():
        p = root / rel
        if not p.exists() or p.read_text(encoding="utf-8").replace("\r\n", "\n") != text:
            out.append(f"{rel} is not what the sources give (a hand edit, or a source moved): run "
                       f"python scripts/assurance_graph.py")
    for kind, rows in graph["orphans"].items():
        out += [f"orphan ({kind}): {r}" for r in rows]
    out += graph["problems"]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python scripts/assurance_graph.py", description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    graph = build(ROOT)
    if not graph.get("requirements"):
        #  W749's census (the fix of PR 479's CI): a graph built from sources that gave no requirement holds no orphan
        #  because it examined nothing, never because every clause has its guard
        print("REFUSING: the sources gave no requirement, so the graph examined nothing (not a pass, nothing written)")
        return 2
    if a.check:
        problems = check(ROOT, graph)
        for p in problems:
            print(p)
        print(f"{len(problems)} problem(s)" if problems else "the assurance graph is current and holds no orphan")
        return 1 if problems else 0
    for rel, text in render(graph).items():
        (ROOT / rel).write_text(text, encoding="utf-8", newline="\n")
    print(f"written {GRAPH} and {COVERAGE}: {len(graph['requirements'])} requirements, "
          f"{sum(len(v) for v in graph['orphans'].values())} orphans, {len(graph['problems'])} problems")
    return 0


if __name__ == "__main__":
    sys.exit(main())
