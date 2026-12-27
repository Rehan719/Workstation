"""G105 (merged round; its round id is given at landing): the Owner's word in chat of 23 Dec 2026, "yes approve axe-core
for tests and allow the parse5 fix". FU-2241 (P11.7's MQ32) and FU-3052 (P4.5), both built and left open to close at
G105's landing.

Held here (tracked files; the one browser leg runs only where node, the installed engine and Playwright are present):
  A1  THE ADMISSION: axe-core's MPL-2.0 (weak_copyleft, held by V11's screen) is admitted by the Owner's dated word,
      recorded as the Owner's (a person's decision, never a machine's) in docs/LICENCE_ADMISSIONS.json, for development
      only; the census's licence check reads it and passes on this tree;
  A2  THE SCOPE: the licence check is red when axe-core reaches a shipped dependency set (a runtime lock row, a
      manifest's dependencies, optionalDependencies or peerDependencies, a page source that is not a test file, a
      script the image copies, the built bundle), when an admission is not the Owner's or not for development only,
      when the licence words change, and when any other held-class package has no admission;
  A3  THE ENGINE IN THE TESTS: axe-core pinned exactly as a root devDependency, used only by the rendered suite's test
      file and the appearance step's development script; the step runs it on every load and on a planted unlabelled
      control first, registered findings only by rule id and element, its seconds said; and the planted leg is red in
      Chromium;
  P1  THE PARSE5 FIX: parse5 8.1.1 (outside the advisory's range >=7.0.0 <8.1.1) and its requirement entities 9.0.0,
      within jsdom's own range (no override, no jsdom bump); no other lock entry moved; the record says fixed; and the
      lock is re-frozen (test_g91_lock_round.py L4's pin, re-pinned with its dated note).
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentic_core import capability_lifecycle as cl  # noqa: E402
from scripts import capability_census as cc  # noqa: E402
from scripts import dependency_audit as da  # noqa: E402

SAID = "yes approve axe-core for tests and allow the parse5 fix"
APP = "apps/workstation-superapp"
TEST_FILE = APP + "/src/a11y/axe.test.tsx"
#  CHANGED ON PURPOSE (G113, W3471): the Organisation tab's rendered tests (P18.7) run the same engine on their own
#  renders, for tests only as the Owner's word allows; each must hold the step's rules exactly (checked in a3)
ORG_TESTS = tuple(APP + "/src/components/org/" + n + ".test.tsx"
                  #  CHANGED ON PURPOSE (G145, landed with G164, W3521): the organisation at work's own test runs it too
                  for n in ("CoverageMatrix", "OrganisationTree", "OrganisationAtWork", "RoleActs", "RoleDetail")) + tuple(
    #  CHANGED ON PURPOSE (G136c): the Cockpit's make control and an entity's assets run the same engine, tests only
    #  CHANGED ON PURPOSE (G161): G147's (W3490) card of an entity's own IVVA runs it on its own render, tests only
    APP + "/src/components/enterprise/" + n + ".test.tsx" for n in ("ServiceIdentityPanel", "EntityAssetsPanel",
                                                                    "EntityIvvaCard"))
#  CHANGED ON PURPOSE (G162): the Safeguarding page's test asks the same engine, held to the same rules
ORG_TESTS = (*ORG_TESTS, APP + "/src/pages/Safeguarding.test.tsx")

#  the lock entries G105's one change moved; every other entry is as W3423 (G91) wrote it
MOVED = ("", "node_modules/axe-core", "node_modules/parse5", "node_modules/entities")
REST_SHA = "c26a3c9308f8488f5361335b1cbc4b3956bce0d001d192c4930aaa4af9d6c24d"


def _json(rel: str, root: pathlib.Path = ROOT):
    return json.loads((root / rel).read_text(encoding="utf-8"))


def _lock() -> dict:
    return _json("package-lock.json")["packages"]


def _axe_row() -> dict:
    reg = _json("docs/CAPABILITY_CENSUS.json")
    return copy.deepcopy(next(e for e in reg["capabilities"] if e["id"] == "library:npm:axe-core"))


def _rest_sha(pkgs: dict) -> str:
    rest = {k: v for k, v in pkgs.items() if k not in MOVED}
    return hashlib.sha256(json.dumps(rest, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def test_g105_a1_the_owners_admission_of_axe_core_is_recorded_as_the_owners_for_development_only():
    adm = _json(cc.LICENCE_ADMISSIONS)["admissions"]
    rows = [a for a in adm if a.get("package") == "axe-core"]
    assert len(rows) == 1, rows
    a = rows[0]
    assert a["said"] == SAID and a["on"] == "2026-12-23" and a["decided_by"] == "the Owner", a
    assert a["decided_by_kind"] == "person" and cl.decided_by_a_person(a), "the admission is not a person's decision"
    assert a["scope"] == "development" and a["licence"] == "MPL-2.0" and a["licence_class"] == "weak_copyleft", a
    assert cl.LICENCE_CLASSES["weak_copyleft"]["screen"] == "held", "V11's screen no longer holds weak copyleft"
    assert "tests only" in a["use"] and "never in the app bundle, the backend or any runtime dependency" in a["use"]
    assert "the Owner's" in a["recorded_as"] and "no machine decided" in a["recorded_as"], a["recorded_as"]
    assert a["gap_ref"] == "FU-2241"
    admitted, probs = cc.licence_admissions(ROOT)
    #  CHANGED ON PURPOSE (W3485): the Owner admitted four Python packages on 26 Dec 2026 (FU-3422, held by
    #  test_w3485_the_four_admitted_licences_); axe-core stays the one npm admission, for development only
    assert probs == [] and [x["package"] for x in admitted] == ["axe-core", "certifi", "fpdf2", "pathspec", "tqdm"], probs
    #  the licence check passes on this tree, and the register carries the Owner's words
    rows, sections = cc.library_rows(ROOT)
    assert cc.licence_admission_problems(rows, ROOT) == []
    axe = next(r for r in rows if r["id"] == "library:npm:axe-core")
    assert (axe["scope"], axe["licence_class"], axe["versions"]) == ("development", "weak_copyleft", ["4.14.1"]), axe
    assert sections["licences"]["admissions"][0] == {k: a[k] for k in ("ecosystem", "package", "licence",
                                                                       "licence_class", "scope", "decided_by", "on",
                                                                       "said", "gap_ref")}
    assert [x["package"] for x in sections["licences"]["admissions"]] == [x["package"] for x in admitted]   # W3485
    reg = _json("docs/CAPABILITY_CENSUS.json")
    assert reg["supply_chain"]["licences"]["admissions"] == sections["licences"]["admissions"]
    src = (ROOT / "scripts/capability_census.py").read_text(encoding="utf-8")
    for call in ("+ licence_admission_problems(libs))", "+ licence_admission_problems(rows))"):
        assert call in src, ("the census's --check or --check-supply does not run the licence check", call)


def _fake_root(tmp_path: pathlib.Path) -> pathlib.Path:
    root = tmp_path / "g105"
    for rel in (cc.LICENCE_ADMISSIONS, "Dockerfile"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, root / rel)
    for rel in ("package.json", APP + "/package.json", "packages/ui/package.json"):
        m = _json(rel)
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(json.dumps(m), encoding="utf-8")
    (root / TEST_FILE).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / TEST_FILE, root / TEST_FILE)
    (root / "scripts").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "scripts/a11y_axe.mjs", root / "scripts/a11y_axe.mjs")
    (root / "scripts/dev_tool.mjs").write_text("import axe from 'axe-core';\n", encoding="utf-8")
    return root


def test_g105_a2_the_licence_check_refuses_axe_core_wherever_it_would_ship(tmp_path):
    root = _fake_root(tmp_path)
    row = _axe_row()
    P = cc.licence_admission_problems
    assert P([row], root) == [], P([row], root)

    def red(rows, r, *words):
        got = P(rows, r)
        assert got and all(any(w in g for g in got) for w in words), (words, got)

    #  a runtime row of the lock (npm's dev flag gone: a production dependency)
    red([dict(row, scope="runtime")], root, "admitted for development only", "scope runtime")
    #  a manifest's shipped dependency sets
    for rel, key in (("package.json", "dependencies"), (APP + "/package.json", "dependencies"),
                     (APP + "/package.json", "optionalDependencies"), ("packages/ui/package.json", "peerDependencies")):
        was = (root / rel).read_text(encoding="utf-8")
        m = json.loads(was)
        m.setdefault(key, {})["axe-core"] = "4.14.1"
        (root / rel).write_text(json.dumps(m), encoding="utf-8")
        red([row], root, f"{rel} lists it in {key}")
        (root / rel).write_text(was, encoding="utf-8")
    #  a page source that is not a test file (the bundle would carry it)
    page = root / APP / "src/components/Page.tsx"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text("import axe from 'axe-core';\nexport const x = axe;\n", encoding="utf-8")
    red([row], root, "src/components/Page.tsx imports it")
    page.unlink()
    #  a script the image copies
    dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
    (root / "Dockerfile").write_text(dockerfile + "\nCOPY scripts/dev_tool.mjs ./scripts/\n", encoding="utf-8")
    red([row], root, "scripts/dev_tool.mjs imports it")
    (root / "Dockerfile").write_text(dockerfile, encoding="utf-8")
    #  the built bundle
    chunk = root / APP / "dist/assets/index-planted.js"
    chunk.parent.mkdir(parents=True, exist_ok=True)
    chunk.write_text("/*! axe v4.14.1\n * Copyright (c) 2015 - 2025 Deque Systems */\nvar a=1;\n", encoding="utf-8")
    red([row], root, "the built bundle carries it")
    chunk.unlink()
    assert P([row], root) == []
    #  the admission: absent, not a person's, not for development only, under other words
    adm_path = root / cc.LICENCE_ADMISSIONS
    good = adm_path.read_text(encoding="utf-8")
    for change, words in (({"admissions": []}, ("holds no admission",)),
                          ({"decided_by": "ai"}, ("not a person's decision",)),
                          ({"decided_by_kind": "machine"}, ("not a person's decision",)),
                          ({"decided_by": ""}, ("decided_by is missing",)),
                          ({"scope": "runtime"}, ("covers development only",)),
                          ({"licence_class": "permissive"}, ("is not V11's class",)),
                          ({"on": "23 Dec"}, ("on is not a date",)),
                          ({"approved_by_model": True}, ("not in the admission's schema",))):
        doc = json.loads(good)
        if "admissions" in change:
            doc.update(change)
        else:
            doc["admissions"][0].update(change)
        adm_path.write_text(json.dumps(doc), encoding="utf-8")
        red([row], root, *words)
    adm_path.write_text(good, encoding="utf-8")
    adm_path.unlink()
    red([row], root, "could not be read")
    adm_path.write_text(good, encoding="utf-8")
    #  the licence words change: the admission was for MPL-2.0's words only
    red([dict(row, licence_declared="MPL-2.0 AND GPL-3.0-only", licence_class="strong_copyleft")], root,
        "holds no admission of the Owner's for it")
    #  another held-class package, with no admission of its own
    other = dict(row, id="library:npm:planted-lgpl", licence_declared="LGPL-3.0-only", licence_class="weak_copyleft")
    red([row, other], root, "library:npm:planted-lgpl is licensed LGPL-3.0-only")
    #  permissive and unknown rows are not this check's (unknown is the release item's)
    assert P([dict(other, licence_declared="MIT", licence_class="permissive"),
              dict(other, licence_declared="unknown", licence_class="unknown")], root) == []


def test_g105_a3_axe_core_is_a_pinned_dev_dependency_used_by_the_tests_and_the_appearance_step_alone():
    root_pkg = _json("package.json")
    assert root_pkg["devDependencies"]["axe-core"] == "4.14.1", "axe-core is not pinned exactly"
    for rel in ("package.json", APP + "/package.json", "packages/ui/package.json", "packages/shared/package.json",
                "packages/auth/package.json"):
        if (ROOT / rel).is_file():
            m = _json(rel)
            for k in cc.SHIP_MANIFEST_KEYS:
                assert "axe-core" not in (m.get(k) or {}), (rel, k)
    lock = _lock()
    e = lock["node_modules/axe-core"]
    assert (e["version"], e.get("dev"), e.get("license")) == ("4.14.1", True, "MPL-2.0"), e
    assert lock[""].get("devDependencies") == {"axe-core": "4.14.1"}, lock[""]
    assert e["integrity"].startswith("sha512-") and e["resolved"].endswith("/axe-core-4.14.1.tgz"), e
    #  who names it: the rendered suite's test file and the step's script, nothing else
    hits = []
    for base in (APP + "/src", "packages", "scripts"):
        for p in (ROOT / base).rglob("*"):
            if p.is_file() and p.suffix in (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs") and "node_modules" not in p.parts:
                if "axe-core" in p.read_text(encoding="utf-8", errors="replace"):
                    hits.append(p.relative_to(ROOT).as_posix())
    assert sorted(hits) == sorted([TEST_FILE, *ORG_TESTS, "scripts/a11y_axe.mjs", "scripts/appearance_smoke.mjs"]), hits
    assert "a11y_axe" not in (ROOT / "Dockerfile").read_text(encoding="utf-8")
    test = (ROOT / TEST_FILE).read_text(encoding="utf-8")
    engine = (ROOT / "scripts/a11y_axe.mjs").read_text(encoding="utf-8")
    look = (ROOT / "scripts/appearance_smoke.mjs").read_text(encoding="utf-8")
    tags = re.search(r"AXE_TAGS = (\[[^\]]*\])", engine).group(1)
    assert f"const AXE_TAGS = {tags};" in test, "the rendered suite's rules are not the step's"
    for rel in ORG_TESTS:
        org = (ROOT / rel).read_text(encoding="utf-8")
        assert f"runOnly: {{ type: 'tag', values: {tags} }}" in org, ("an org test's rules are not the step's", rel)
        assert "rules: { 'color-contrast': { enabled: false } }" in org and "toEqual([])" in org, rel
        assert "rules: {" not in org.replace("rules: { 'color-contrast': { enabled: false } }", ""), rel
    for held in ("rules: { 'color-contrast': { enabled: false } }", "toEqual(['label (critical): #planted-unlabelled'])",
                 "<DecisionCard ", "<AskPerson ", "<AppearanceToggle />", SAID):
        assert held in test, ("the rendered suite's leg does not hold", held)
    for held in ("readFileSync(require.resolve('axe-core/axe.min.js'), 'utf-8')", "await page.evaluate(source);",
                 "export const AXE_RULES_OFF = { 'color-contrast': { enabled: false } };",
                 "f.rule === 'label' && f.target === '#planted-unlabelled'", "process.exit(1);", SAID,
                 "return `${f.rule} ${f.target}`.replace(/\"/g, \"'\");"):
        assert held in engine, ("the engine's script does not hold", held)
    #  the step: the seven checks kept, h. beside them, the planted leg first, every load, registered by rule and element
    for held in ("export const CHECKS = ['appearance', 'overflow', 'contrast', 'legibility', 'focus', 'motion', 'console'];",
                 "export const ENGINE_CHECKS = ['axe'];",
                 "(check !== 'axe' || k.text !== undefined)",
                 "failures.push('planted: axe: the engine did not name the planted unlabelled control');",
                 "for (const f of await axeFindings(page, AXE)) find('axe', axeKeyText(f),",
                 "axe (the rule engine, h.): ${Math.round(axeMs / 100) / 10} s of the ${seconds} s", SAID):
        assert held in look, ("the appearance step does not hold", held)
    assert look.index("planted unlabelled control (axe)") < look.index("for (const appearance of APPEARANCES)")
    said = " ".join(re.findall(r"'[^'\n]*'|`[^`]*`|\"[^\"\n]*\"", look + engine)).lower()
    for word in ("compliant", "conformant", "accessible"):
        assert word not in said, ("the engine's words claim", word)
    #  the engine's findings on the deep routes are findings: each registered by an open row, by its rule id, its route
    #  and the element axe names (never a wildcard route, never a key with no rule id or no element), so a new barrier -
    #  a new rule, a new route, or a new element under a listed rule on a listed route - still fails the step (G105
    #  review 1: registered by rule and route alone, a second unlabelled field on /economy was excused)
    reg = {r["id"]: r for r in _json("docs/FOLLOWUPS.json")["items"]}
    r61 = reg["FU-3053"]
    #  CHANGED ON PURPOSE (G99, FU-3053; W3446): the seven barriers are repaired in the pages, so when the row closes at
    #  G99's landing the matcher excuses none of them (it reads open rows only); until then the row lists exactly these
    assert r61["status"] in ("open", "done") and "scripts/appearance_smoke.mjs" in r61["files"], r61
    still = r61["status"] == "open"
    axe_keys = re.findall(r'`appearance smoke: axe (\S+) (dark|light|\*) (375|1280|\*)(?: "([^"`]*)")?`',
                          r61["title"] + " " + r61["why"])
    assert sorted((k[0], k[2], k[3]) for k in axe_keys) == [
        ("/economy", "*", "label input[value='1000']"), ("/economy", "*", "label input[value='10000']"),
        ("/economy", "*", "select-name .flex-wrap.gap-3.items-center > select"),
        ("/genesis", "1280", "scrollable-region-focusable .overflow-x-auto"),
        ("/genesis", "375", "scrollable-region-focusable .items-stretch"),
        ("/organism?tab=anatomy", "*",
         "scrollable-region-focusable div:nth-child(1) > .max-h-36.overflow-y-auto.space-y-0\\.5"),
        ("/organism?tab=anatomy", "*", "select-name select")], axe_keys
    for r in reg.values():
        if r.get("status") == "open" and "scripts/appearance_smoke.mjs" in (r.get("files") or []):
            for k in re.findall(r'`appearance smoke: axe (\S+) \S+ \S+(?: "([^"`]*)")?`', r.get("title", "") + " "
                                + r.get("why", "")):
                assert k[0] != "*" and k[1], (r["id"], "an axe key excuses a whole rule or every route", k)
                assert re.fullmatch(r"[a-z0-9-]+ \S.*", k[1]), (r["id"], "an axe key names no element", k)
    #  the step's own matcher, run in node on the register as it is: every listed barrier is excused, a new one is not
    node = shutil.which("node")
    if node:
        probe = (
            "import { readFileSync } from 'node:fs';\n"
            "import { pathToFileURL } from 'node:url';\n"
            "const W = process.argv[1];\n"
            "const js = readFileSync(W + '/scripts/appearance_smoke.mjs', 'utf-8');\n"
            "const body = js.slice(js.indexOf('const KEY = '), js.indexOf('const known = [];')).replace(\n"
            "  \"new URL('../docs/FOLLOWUPS.json', import.meta.url)\", JSON.stringify(W + '/docs/FOLLOWUPS.json'));\n"
            "const { axeKeyText } = await import(pathToFileURL(W + '/scripts/a11y_axe.mjs').href);\n"
            "const by = new Function('readFileSync', body + '; return registeredBy;')(readFileSync);\n"
            "const out = JSON.parse(process.argv[2]).map(([r, w, rule, target]) =>\n"
            "  !!by('axe', r, 'dark', w, axeKeyText({ rule, target })));\n"
            "console.log(JSON.stringify(out));\n")
        cases = [  # listed (as the engine names them) ...
                 ["/economy", 375, "label", 'input[value="1000"]'], ["/genesis", 1280, "scrollable-region-focusable",
                 ".overflow-x-auto"], ["/organism?tab=anatomy", 375, "select-name", "select"],
                 # ... and new barriers under a listed rule on a listed route
                 ["/economy", 375, "label", 'input[value="5"]'], ["/genesis", 375, "scrollable-region-focusable",
                 ".overflow-x-auto"], ["/organism?tab=anatomy", 1280, "select-name", "div > select:nth-child(2)"],
                 ["/genesis", 1280, "scrollable-region-focusable", ".a-new-strip"], ["/economy", 1280, "label", "#x"]]
        ran = subprocess.run([node, "--input-type=module", "-e", probe, str(ROOT), json.dumps(cases)], cwd=ROOT,
                             capture_output=True, text=True, timeout=60)
        assert ran.returncode == 0, ran.stderr[-600:]
        assert json.loads(ran.stdout) == [still] * 3 + [False] * 5, ("a new barrier is excused", ran.stdout)
    #  the planted leg in a real browser, where it can run
    if not node or not (ROOT / "node_modules/axe-core/axe.min.js").is_file() or \
            not (ROOT / "node_modules/playwright").is_dir():
        pytest.skip("node, the installed engine or Playwright is absent: the planted leg runs in the browser job")
    ran = subprocess.run([node, "scripts/a11y_axe.mjs", "--planted"], cwd=ROOT, capture_output=True, text=True,
                         timeout=180, env=dict(os.environ))
    assert ran.returncode == 0 and "ok - axe named the planted unlabelled control" in ran.stdout, (
        ran.returncode, ran.stdout[-600:], ran.stderr[-600:])


def test_g105_p1_the_parse5_fix_is_the_one_lock_change_and_the_lock_is_frozen_again():
    lock = _lock()
    p5, ent, jsdom = lock["node_modules/parse5"], lock["node_modules/entities"], lock["node_modules/jsdom"]
    assert (p5["version"], p5.get("dev")) == ("8.1.1", True) and p5["resolved"].endswith("/parse5-8.1.1.tgz"), p5
    assert p5["dependencies"] == {"entities": "^9.0.0"} and (ent["version"], ent.get("dev")) == ("9.0.0", True), ent
    assert jsdom["version"] == "29.1.1" and jsdom["dependencies"]["parse5"] == "^8.0.1", "jsdom moved"
    assert "overrides" not in _json("package.json") and "resolutions" not in _json("package.json")
    users = sorted(k for k, v in lock.items() if "entities" in (v.get("dependencies") or {}))
    assert users == ["node_modules/parse5"], ("entities has another dependant: its move is not parse5's alone", users)
    #  the advisory's range and its fixed version, from the record
    audit = {e["package"]: e for e in _json("docs/DEPENDENCY_AUDIT.json")["entries"]}
    rec = audit["parse5"]
    adv = rec["advisories"]
    assert [a["id"] for a in adv] == ["GHSA-wp8c-jm64-5g84"] and adv[0]["range"] == ">=7.0.0 <8.1.1", adv
    assert rec["status"] == "fixed" and rec["installed"] == {"node_modules/parse5": "8.1.1"}, rec
    assert da.in_range("8.0.1", adv[0]["range"]) and not da.in_range(p5["version"], adv[0]["range"])
    assert SAID in rec["done"] and "FU-3052" in rec["done"], rec["done"]
    assert not [e for e in audit.values() if e["status"] == "open" and e["severity"] in ("critical", "high")]
    #  nothing else in the lock moved: every other entry is as W3423 wrote it
    assert _rest_sha(lock) == REST_SHA, "a lock entry other than the four this change moved has changed"
    assert set(_json("package-lock.json")) == {"name", "lockfileVersion", "requires", "packages"}
    #  re-frozen: G91's pin is the lock as it is, re-pinned on purpose with the Owner's word and its date
    sys.path.insert(0, str(ROOT / "integration_tests"))
    import test_g91_lock_round as g91
    assert g91.frozen_faults() == [], g91.frozen_faults()
    src = (ROOT / "integration_tests/test_g91_lock_round.py").read_text(encoding="utf-8")
    note = src[src.index("#  CHANGED ON PURPOSE (G105, 24 Dec 2026)"):src.index("FROZEN = {")]
    assert "yes approve" in note and "axe-core for tests and allow the parse5 fix" in note and "ONE lock change" in note
    assert "38420db20a24" in note, "the note does not say what the lock was frozen at before"
    #  the registers
    reg = {r["id"]: r for r in _json("docs/FOLLOWUPS.json")["items"]}
    #  CHANGED ON PURPOSE (batch 3 landing, 24 Dec 2026): G105 landed as W3441, so both rows are closed under it
    #  (before the landing they were held open, the note ending "To close at G105's landing under its round id.")
    for fid in ("FU-2241", "FU-3052"):
        r = reg[fid]
        assert r["note"].startswith("BUILT 2026-12-24 (G105") and SAID in r["note"], r
        assert r["note"].endswith("To close at G105's landing under its round id."), r["note"][-120:]
        assert (r["status"], r.get("closed_by"), r.get("because")) == ("done", "W3441", "built"), r
        assert r["close_note"].startswith("G105 (W3441, landed 2026-12-24)"), r["close_note"][:80]
    assert reg["FU-3052"]["slot"] == "P4.5" and "GHSA-wp8c-jm64-5g84" in reg["FU-3052"]["title"]
