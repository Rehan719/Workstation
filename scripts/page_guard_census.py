"""W1738 (merged round M23; FU-399 part 112, P5.1) - THE PAGE-GUARD CENSUS: which spine tests read a page's source, what
each claims, which rendered tests render the same page, and which declared data-testids a rendered test exercises.

    python scripts/page_guard_census.py            # ok, or what is stale (docs/PAGE_GUARD_CENSUS.json against the tree)
    python scripts/page_guard_census.py --write    # write docs/PAGE_GUARD_CENSUS.json from the tree (never by hand)

A count of guards read as coverage: FU-399's row still quoted W579's counts. This is the reading that replaces the
count. It is written by this script only; a round that adds or changes a spine test naming a page, a page, or a
rendered test re-runs it with --write (test_w1738_ fails while it is stale).

WHAT IS READ
- integration_tests/test_mvp_spine.py, cut into its top-level test functions (each from its `def test_` line to the
  next line at column 0 that starts a definition, a decorator or a class). A test NAMES A PAGE when its text holds a
  string literal ending in .tsx that is the path, or the end of the path, of a non-test .tsx file under
  apps/workstation-superapp/src (a bare file name naming two files names both). A test that names only rendered test
  files (*.test.tsx) is listed by them and names no page.
- DRIVES A ROUTE: its text calls the test client (`client.get(`, `.post(`, `.put(`, `.patch(`, `.delete(`).
- RENDERED TESTS of a page: the *.test.tsx files under src whose relative imports resolve to that page's file.
- CLAIM KIND, by this rule, on the test's own text (a test may make both kinds; the kind is the first that applies):
    seen    - it reads what a person sees: a page's data-testid, an element's markup (a closing tag `</x>`), an
              aria-label, a placeholder or a title attribute (page text, a chip, an empty state, an order);
    source  - otherwise, it reads the page's code: a call (axios., fetch(), a hook (useState, useEffect), an
              arrow function, a const binding, a `disabled={` binding, an interface (a binding, an import, a gate
              not disabled, a literal absent);
    unclassified - neither marker: counted, never dropped.
  OVERRIDES (below, each with its reason) replace the rule's kind for a named test; nothing else does.
- HELD BY A RENDER: RENDERS names each scan-held claim a rendered test now stands beside (the scan stays): the claim,
  the scan test, the rendered test file and the data-testids it queries.
- TESTIDS: every literal data-testid="x" in a non-test .tsx file. EXERCISED when a rendered test queries it by a
  Testing Library call, `(get|find|query)(All)?ByTestId('x')` (quotes or backticks, no ${...}), as test_w909 reads
  them; a test file that merely mentions the id does not exercise it. An id a page builds (data-testid={`a-${i}`}) is
  counted apart, by its template's fixed prefix, as exercised when a rendered test queries a template or literal that
  starts with that prefix.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPINE = "integration_tests/test_mvp_spine.py"
SRC = "apps/workstation-superapp/src"
OUT = "docs/PAGE_GUARD_CENSUS.json"

SEEN = re.compile(r"data-testid=|</[A-Za-z][A-Za-z0-9]*>|aria-label=|placeholder=|\btitle=")
SOURCE = re.compile(r"axios\.|fetch\(|useState|useEffect|=> |\bconst \w+ =|disabled=\{|interface \w+ \{")
DRIVES = re.compile(r"\bclient\.(?:get|post|put|patch|delete)\(")
TSX_LIT = re.compile(r"""["']([\w./@-]*?[\w@-]+\.tsx)["']""")
DECLARED = re.compile(r'data-testid="([^"]+)"')
TEMPLATE = re.compile(r"data-testid=\{`([^`$]*)\$\{")
QUERIED = re.compile(r"(?:get|find|query)(?:All)?ByTestId\(\s*(['\"`])([^'\"`]*?)\1")
IMPORT = re.compile(r"""from\s+['"](\.{1,2}/[^'"]+)['"]""")
TEST_START = re.compile(r"^def (test_\w+)\(", re.M)
TOP = re.compile(r"^(?:def |async def |class |@)", re.M)

#  the rule's kind replaced for a named test, each with why
OVERRIDES = {
    "test_t2_the_memorization_card_names_what_is_not_built": (
        "seen", "it reads a card's own sentences (\"Flashcards, progress heatmaps and audio looping are not built.\"): "
                "page text a person reads, held in an object literal the rule's markup markers do not see"),
}

#  W1738 - the scan-held disclosures P3.30 still needed (REMAINING_WORK_MEASURED, P3.30), each now beside a render
RENDERS = (
    {"claim": "the Genesis gate list (what a pending or rejected gate holds, from the server's list)",
     "scan": "test_p3b_r4_domain_qep_and_genesis_surfaces_say_what_exists",
     "rendered": f"{SRC}/pages/synthesis/GenesisJourney.gates.test.tsx", "testids": ["gates-holds"]},
    {"claim": "the Genesis template notes (the web app's and the phone app's, in the server's words)",
     "scan": "test_p3b_r4_domain_qep_and_genesis_surfaces_say_what_exists",
     "rendered": f"{SRC}/pages/synthesis/GenesisJourney.gates.test.tsx",
     "testids": ["webapp-template-note", "pwa-template-note"]},
    {"claim": "the Genesis attach line (what the attach control does not read)",
     "scan": "test_p3b_r4_domain_qep_and_genesis_surfaces_say_what_exists",
     "rendered": f"{SRC}/pages/synthesis/GenesisJourney.gates.test.tsx", "testids": ["attach-not-read"]},
    {"claim": "the Cockpit's review-gates panel (what a gate holds, each gate's status, decided there)",
     "scan": "test_t2b_eight_statements_say_what_the_code_beside_them_does",
     "rendered": f"{SRC}/pages/enterprise/VSBCockpit.gates.test.tsx",
     "testids": ["cockpit-review-gates", "cockpit-gate-holds", "cockpit-gate-status"]},
)


def spine_tests(text: str) -> dict:
    """{test name: its text}, the top-level test functions of the spine."""
    out = {}
    starts = [m for m in TEST_START.finditer(text)]
    tops = [m.start() for m in TOP.finditer(text)]
    for m in starts:
        end = next((t for t in tops if t > m.start()), len(text))
        out[m.group(1)] = text[m.start():end]
    return out


def _frontend(root: pathlib.Path):
    src = root / SRC
    pages, tests = {}, {}
    for p in sorted(src.rglob("*.tsx")):
        if "node_modules" in p.parts:
            continue
        rel = p.relative_to(root).as_posix()
        (tests if p.name.endswith(".test.tsx") else pages)[rel] = p.read_text(encoding="utf-8", errors="replace")
    return pages, tests


def _resolve(lit: str, pages: dict) -> list:
    lit = lit.lstrip("./")
    return sorted(p for p in pages if p == lit or p.endswith("/" + lit))


def _imports_of(test_rel: str, text: str, pages: dict) -> list:
    here = pathlib.PurePosixPath(test_rel).parent
    out = set()
    for spec in IMPORT.findall(text):
        parts = list(here.parts)
        for seg in spec.split("/"):
            if seg == "..":
                parts = parts[:-1]
            elif seg not in (".", ""):
                parts.append(seg)
        cand = "/".join(parts)
        for c in (cand, cand + ".tsx", cand + "/index.tsx"):
            if c in pages:
                out.add(c)
    return sorted(out)


def census(root: pathlib.Path = ROOT, spine_text: str | None = None) -> dict:
    text = spine_text if spine_text is not None else (root / SPINE).read_text(encoding="utf-8")
    pages, rtests = _frontend(root)
    renders_of = {p: [] for p in pages}
    for t, body in rtests.items():
        for p in _imports_of(t, body, pages):
            renders_of[p].append(t)
    queried = {}
    for t, body in rtests.items():
        for _q, tid in QUERIED.findall(body):
            queried.setdefault(tid, set()).add(t)
    held = {}
    for r in RENDERS:
        held.setdefault(r["scan"], []).append(r["claim"])

    tests = {}
    for name, body in spine_tests(text).items():
        lits = set(TSX_LIT.findall(body))
        named = sorted({p for lit in lits if not lit.endswith(".test.tsx") for p in _resolve(lit, pages)})
        if not named:
            continue
        kind = "seen" if SEEN.search(body) else "source" if SOURCE.search(body) else "unclassified"
        row = {"pages": named, "drives_route": bool(DRIVES.search(body)), "kind": kind,
               "rendered_tests": sorted({t for p in named for t in renders_of[p]})}
        if name in OVERRIDES:
            row["kind"], row["override"] = OVERRIDES[name][0], OVERRIDES[name][1]
        if name in held:
            row["held_by_render"] = held[name]
        tests[name] = row

    testids = {}
    for p, body in pages.items():
        for tid in DECLARED.findall(body):
            e = testids.setdefault(tid, {"pages": [], "exercised": False, "queried_by": []})
            if p not in e["pages"]:
                e["pages"].append(p)
    for tid, e in testids.items():
        e["queried_by"] = sorted(queried.get(tid, ()))
        e["exercised"] = bool(e["queried_by"])
    templates = {}
    for p, body in pages.items():
        for pre in TEMPLATE.findall(body):
            if not pre:
                continue
            e = templates.setdefault(pre, {"pages": [], "exercised": False})
            if p not in e["pages"]:
                e["pages"].append(p)
    for pre, e in templates.items():
        e["exercised"] = any(q.startswith(pre) for q in queried)

    by_page = {}
    for name, row in tests.items():
        for p in row["pages"]:
            b = by_page.setdefault(p, {"tests": 0, "seen": 0, "source": 0, "unclassified": 0, "driving_a_route": 0,
                                       "rendered_tests": len(renders_of[p]), "testids": 0, "testids_exercised": 0})
            b["tests"] += 1
            b[row["kind"]] += 1
            b["driving_a_route"] += row["drives_route"]
    for tid, e in testids.items():
        for p in e["pages"]:
            b = by_page.setdefault(p, {"tests": 0, "seen": 0, "source": 0, "unclassified": 0, "driving_a_route": 0,
                                       "rendered_tests": len(renders_of[p]), "testids": 0, "testids_exercised": 0})
            b["testids"] += 1
            b["testids_exercised"] += e["exercised"]

    kinds = Counter(r["kind"] for r in tests.values())
    totals = {
        "spine_tests": len(spine_tests(text)),
        "tests_naming_a_page": len(tests),
        "of_them_driving_no_route": sum(1 for r in tests.values() if not r["drives_route"]),
        "seen": kinds.get("seen", 0), "source": kinds.get("source", 0), "unclassified": kinds.get("unclassified", 0),
        "overridden": sum(1 for r in tests.values() if "override" in r),
        "scan_only_seen_claims": sum(1 for r in tests.values() if r["kind"] == "seen" and "held_by_render" not in r),
        "held_by_render": len(RENDERS),
        "pages": len(pages), "rendered_test_files": len(rtests),
        "testids_declared": len(testids), "testids_exercised": sum(1 for e in testids.values() if e["exercised"]),
        "testids_not_exercised": sum(1 for e in testids.values() if not e["exercised"]),
        "testid_templates": len(templates),
        "testid_templates_exercised": sum(1 for e in templates.values() if e["exercised"]),
    }
    return {"about": ("W1738 (FU-399 part 112): written by scripts/page_guard_census.py --write, never by hand; the "
                      "rule is the script's docstring"),
            "totals": totals, "overrides": {k: {"kind": v[0], "why": v[1]} for k, v in OVERRIDES.items()},
            "renders": list(RENDERS), "by_page": dict(sorted(by_page.items())),
            "tests": dict(sorted(tests.items())), "testids": dict(sorted(testids.items())),
            "testid_templates": dict(sorted(templates.items()))}


def dumps(d: dict) -> str:
    """The file's text. W1738 review 1: the spine's total test count is said by the script and not written, since
    every round adds spine tests, and a census gone stale on a test that names no page would fail a round that
    touched no page; what the file holds changes only with a test naming a page, a page or a rendered test."""
    written = {**d, "totals": {k: v for k, v in d["totals"].items() if k != "spine_tests"}}
    return json.dumps(written, indent=1, ensure_ascii=False) + "\n"


def main(argv):
    d = census()
    if not d["totals"]["spine_tests"] or not d["totals"]["pages"]:
        #  W749's rule: an instrument that read nothing says so, and never writes or passes an empty census
        print(f"REFUSED: the census examined nothing - {d['totals']['spine_tests']} spine tests and "
              f"{d['totals']['pages']} pages read under {ROOT}")
        return 2
    out = ROOT / OUT
    if "--write" in argv:
        out.write_bytes(dumps(d).encode("utf-8"))
        print(f"written {OUT}: " + ", ".join(f"{k} {v}" for k, v in d["totals"].items()))
        return 0
    if not out.is_file():
        print(f"{OUT} is missing: run scripts/page_guard_census.py --write")
        return 1
    if out.read_text(encoding="utf-8") != dumps(d):
        old = json.loads(out.read_text(encoding="utf-8"))
        gone = sorted(set(old.get("tests", {})) - set(d["tests"]))
        new = sorted(set(d["tests"]) - set(old.get("tests", {})))
        print(f"{OUT} is stale: re-run scripts/page_guard_census.py --write, in the round's part 2 once its spine "
              f"tests are in (tests added {new[:5]}, gone {gone[:5]})")
        return 1
    print("ok - " + ", ".join(f"{k} {v}" for k, v in d["totals"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
