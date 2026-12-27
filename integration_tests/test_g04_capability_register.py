"""G04 (merged round: V11 W2806 W2807, OS-01a W3001, OS-01b W3003 W3004; integrations I3 and I19) - the ONE capability
register, the threat model that indexes the attack census, the SBOM and licence census, the Python dependency record,
one lifecycle for every kind, and the Owner's search and watch. One guard per absorbed brief (test_w<id>_); W3002's
guard is in test_mvp_spine.py beside the W2002 census it extends. Nothing here touches the network: every answer a
registry would give is a saved one, and every Owner's step is driven with the agent-session markers removed in this
test's process only."""
from __future__ import annotations

import asyncio
import copy
import hashlib
import json
import os
import pathlib
import re
import shutil
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentic_core import capability_lifecycle as cl  # noqa: E402
from agentic_core import model_tag as mt  # noqa: E402
from scripts import capability_census as cc  # noqa: E402
from scripts import capability_watch as cw  # noqa: E402
from scripts import dependency_audit as da  # noqa: E402
from scripts import threat_model_check as tmc  # noqa: E402


def _owner_machine(monkeypatch):
    """This test's process only: no CI, not the release machine, no agent-session marker."""
    for k in ("CI", "WS_MACHINE_ROLE") + cl.AGENT_MARKERS:
        monkeypatch.delenv(k, raising=False)


def _j(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


# ── W2806 (V11, P13.22 ACCEPT 4; I19) ─────────────────────────────────────────────────────────────────────────────
def test_w2806_every_trust_boundary_names_its_attack_census_legs_or_says_untested_and_writes_no_attack_row():
    """W2806: docs/THREAT_MODEL.json has one row per trust boundary; each names legs of one planned partition of the ONE
    attack census (docs/ATTACK_CENSUS.json, I1) or says "untested"; a leg is cited only once its row exists; once a
    partition holds rows, "untested" must say why; every guard prefix names a real test; a crosswalk never claims
    conformity; and the threat model writes no attack row of its own."""
    model = _j(tmc.MODEL)
    tests = tmc._test_names(ROOT)
    census_path = ROOT / model["census"]
    census = json.loads(census_path.read_text(encoding="utf-8")) if census_path.is_file() else None
    assert tmc.problems(model, census, tests) == []
    assert len(model["boundaries"]) >= 10
    #  review 1: the real boundaries, each its own row (auth sits on browser-api; the gateway on the two model rows)
    by_id = {b["id"]: b for b in model["boundaries"]}
    assert {"browser-api", "platform-outside-model", "platform-local-model", "loop-sandbox", "uploads",
            "mcp-client-server", "preview", "money", "children-and-religious-release", "owner-records",
            "outbound-sources", "ci", "supply-chain"} <= set(by_id), sorted(by_id)
    assert {"agentic_core/mcp/server.py", "agentic_core/mcp/grants.py"} <= {
        c.split(" (")[0] for c in by_id["mcp-client-server"]["controls"]}, "the MCP boundary omits G03's server"
    for b in model["boundaries"]:
        for c in b["controls"]:
            path = c.split(" (")[0]
            if "/" in path:
                assert (ROOT / path).exists(), (b["id"], "a control names no file in the tree", path)
    for b in model["boundaries"]:
        assert set(b) == {"id", "from", "to", "crosses", "threats", "controls", "guards", "attack_census",
                          "crosswalk"}, (b["id"], "a boundary carries its own attack rows or an unknown field")
        assert b["attack_census"]["partition"] in model["partitions_planned"], b["id"]
    assert "rows" not in model and "attacks" not in model
    assert "mapping is not conformity" in model["crosswalk_basis"]

    first = model["boundaries"][0]["id"]

    def probs(mutate, census_=None):
        m = copy.deepcopy(model)
        mutate(m["boundaries"][0])
        return [p for p in tmc.problems(m, census_, tests) if p.startswith(first + ":")]
    part = model["boundaries"][0]["attack_census"]["partition"]
    with_rows = {"partitions": {part: {"rows": [{"id": "ATK-1"}, {"id": "ATK-2"}]}}}
    #  neither legs nor untested
    assert probs(lambda b: b.pop("attack_census"))
    assert probs(lambda b: b["attack_census"].update(legs=[]))
    assert probs(lambda b: b["attack_census"].update(legs="tested"))
    #  a leg cited before its partition is built; a leg not a row of it; a leg that is a row passes
    assert any("does not hold yet" in p for p in probs(lambda b: b["attack_census"].update(legs=["ATK-1"])))
    assert any("not rows of" in p for p in probs(lambda b: b["attack_census"].update(legs=["ATK-9"]), with_rows))
    assert probs(lambda b: b["attack_census"].update(legs=["ATK-1"]), with_rows) == []
    #  the census landed: untested must cite its legs or say why
    #  CHANGED ON PURPOSE (G18, W2118): the first boundary now cites its OPS legs, so the untested case sets the word
    assert any("now holds 2 leg(s)" in p for p in probs(lambda b: b["attack_census"].update(legs="untested"),
                                                         with_rows))
    assert probs(lambda b: b["attack_census"].update(legs="untested", untested_because="no leg reaches this boundary"),
                 with_rows) == []
    #  a partition the plan does not name; a guard that names no test; a crosswalk that claims conformity
    assert probs(lambda b: b["attack_census"].update(partition="MY_OWN_ATTACKS"))
    assert any("names no test" in p for p in probs(lambda b: b["guards"].append("test_w9999_")))
    assert any("claims conformity" in p for p in probs(lambda b: b["crosswalk"].append("ASVS: compliant")))
    assert tmc.problems({"boundaries": []}, None, tests)[0].endswith(tmc.NOTHING)
    import subprocess
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "threat_model_check.py")], capture_output=True,
                       text=True, timeout=120)
    assert r.returncode == 0 and "trust boundaries" in r.stdout, r.stdout + r.stderr


# ── W2807 (V11, P13.22 ACCEPT 1-3) ────────────────────────────────────────────────────────────────────────────────
def _supply_root(tmp_path, change_lock=None):
    """A root holding the locks, manifests and records (copied) and the source trees (linked)."""
    r = tmp_path / "supply_root"
    for rel in ("poetry.lock", "package-lock.json", "pyproject.toml", "package.json",
                "apps/workstation-superapp/package.json", "docs/DEPENDENCY_AUDIT.json", "docs/SOURCES.json",
                "docs/FOLLOWUPS.json", "Dockerfile",
                #  CHANGED ON PURPOSE (G105, FU-2241): the Owner's licence admissions are a source of the register's
                #  licences section (axe-core, for tests only, on the Owner's word of 23 Dec 2026)
                "docs/LICENCE_ADMISSIONS.json"):
        (r / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, r / rel)
    #  CHANGED ON PURPOSE (batch H landing, G136b W3478, FU-3106): the separate worker environments' pin files under
    #  locks/worker and the CI heavy tools' under .github/heavy are a source of the licences section (outside_product),
    #  so the root links them as well
    for rel in ("agentic_core", "apps/workstation-superapp/src", "packages", "scripts", "locks", ".github/heavy"):
        (r / rel).parent.mkdir(parents=True, exist_ok=True)
        (r / rel).symlink_to(ROOT / rel, target_is_directory=True)
    if change_lock:
        p = r / "poetry.lock"
        p.write_text(change_lock(p.read_text(encoding="utf-8")), encoding="utf-8")
    return r


def test_w2807_the_sbom_is_generated_from_the_locks_and_check_fails_on_drift(tmp_path):
    """W2807 ACCEPT (1): the library rows of the ONE register are every locked package (the SBOM's components, by purl
    and the lock's hashes), generated in-house; --check-supply fails on any drift; the CycloneDX export is made from the
    same rows and claims a licence only where one is declared."""
    held = _j("docs/CAPABILITY_CENSUS.json")
    rows, sections = cc.library_rows(ROOT)
    assert cc.supply_difference(rows, sections, held) is None, "the register is not what the locks hold"
    import tomllib
    lock = tomllib.loads((ROOT / "poetry.lock").read_text(encoding="utf-8"))
    py = {r["id"]: r for r in rows if r["ecosystem"] == "pypi"}
    assert len(py) == len(lock["package"]) and all(r["purl"][0].startswith("pkg:pypi/") for r in py.values())
    npm = [r for r in rows if r["ecosystem"] == "npm"]
    assert npm and all(h.startswith("sha512-") or h.startswith("sha1-") for r in npm for h in r["hashes"])
    assert sections["sbom"]["components"] == sum(len(r["versions"]) for r in rows)
    #  a version changed in the lock: the register no longer matches, first at the SBOM's locks then by row
    target = next(p for p in lock["package"] if p["name"] == "pyyaml")
    root2 = _supply_root(tmp_path, lambda t: t.replace(f'name = "pyyaml"\nversion = "{target["version"]}"',
                                                        'name = "pyyaml"\nversion = "0.0.1"', 1))
    rows2, sec2 = cc.library_rows(root2)
    where = cc.supply_difference(rows2, sec2, held)
    assert where and "supply_chain.sbom" in where, where
    sec2["sbom"] = held["supply_chain"]["sbom"]
    #  CHANGED ON PURPOSE (W3485): since the Owner's pip record (sitting H act 7, 25 Dec 2026) the licences section
    #  names each locked version's declared licence, so a changed version is seen there too; past it, the row itself
    assert cc.supply_difference(rows2, sec2, held) in ("supply_chain.licences", "supply_chain.findings")
    sec2["licences"], sec2["findings"] = held["supply_chain"]["licences"], held["supply_chain"]["findings"]
    assert "library:pypi:pyyaml" in str(cc.supply_difference(rows2, sec2, held))
    #  review 2: a hash-only change (same name, same version, one file's hash) is drift too
    one = next(re.finditer(r'hash = "sha256:([0-9a-f]{64})"', (ROOT / "poetry.lock").read_text(encoding="utf-8")))
    root3 = _supply_root(tmp_path / "h", lambda t: t.replace(one.group(1), "0" * 64, 1))
    rows3, sec3 = cc.library_rows(root3)
    assert [r["versions"] for r in rows3] == [r["versions"] for r in rows], "the hash plant changed a version"
    assert "supply_chain.sbom" in str(cc.supply_difference(rows3, sec3, held))
    sec3["sbom"] = held["supply_chain"]["sbom"]
    #  G191 (W3535): the planted root is no git tree, so it lists no font; this leg is the hash's alone
    assert sec3["licences"]["fonts"]["files"] == [] != held["supply_chain"]["licences"]["fonts"]["files"]
    sec3["licences"]["fonts"] = held["supply_chain"]["licences"]["fonts"]
    assert "column 'hashes'" in str(cc.supply_difference(rows3, sec3, held)), cc.supply_difference(rows3, sec3, held)
    bom = cc.cyclonedx(rows)
    assert bom["bomFormat"] == "CycloneDX" and len(bom["components"]) == sections["sbom"]["components"]
    #  CHANGED ON PURPOSE (W3485): a Python licence is claimed only where the Owner's pip record (sitting H act 7,
    #  25 Dec 2026; docs/DEPENDENCY_AUDIT.json python.licences) declares one, and then exactly as declared
    #  CHANGED ON PURPOSE (W3486): or where a delivery round read the moved package's own metadata, marked as such
    _dep = _j("docs/DEPENDENCY_AUDIT.json")
    declared = {**{k: v["licence"] for k, v in (_dep.get("python_licences_read_here") or {}).get("licences", {}).items()},
                **_dep["python"]["licences"]}
    for c in bom["components"]:
        if c["purl"].startswith("pkg:pypi/") and "licenses" in c:
            assert c["licenses"] == [{"expression": declared.get(f"{c['name']}@{c['version']}")}], (
                "a Python licence the Owner's record does not declare was written into the SBOM", c)
    import subprocess
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "capability_census.py"), "--check-supply"],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr


def test_w2807_a_critical_advisory_without_the_owners_acceptance_adds_a_release_item_narrowing_only(tmp_path,
                                                                                                   monkeypatch):
    """W2807 ACCEPT (2): each open critical advisory (npm or pip) the Owner has not accepted has its item in
    docs/BEFORE_PUBLIC_RELEASE.json (kind supply_chain), which release_gate counts; the items are only ever added; an
    acceptance is the Owner's command's alone (typed again), and a hand-typed one is refused and accepts nothing."""
    record = _j(da.RECORD)
    bpr = _j(da.RELEASE_LIST)
    #  CHANGED ON PURPOSE (W3423, merged round G91, FU-2289): vitest 4.1.12 fixed the last open criticals (vitest's and
    #  tinypool's), so the record holds none; the drive opens tinypool's entry again as it stood before G91 (its
    #  release item stays open until the Owner signs it off)
    if not da.criticals_unaccepted(record):
        next(e for e in record["entries"] if e["package"] == "tinypool")["status"] = "open"
        #  CHANGED ON PURPOSE (G136a, FU-3110): the item carries the audit's words (scripts/touch_census.py
        #  audit_words), so the drive renders tinypool's item from the entry it opened, as `write` would
        from scripts import touch_census as _tc136
        _ent = next(e for e in record["entries"] if e["package"] == "tinypool")
        next(i for i in bpr["items"] if i["what"].endswith("npm package tinypool")).update(_tc136.audit_words(_ent))
    crit = da.criticals_unaccepted(record)
    assert crit, "the record holds no open critical advisory to drive"
    assert da.release_problems(record, bpr) == []
    for eco, pkg, ids in crit:
        it = next(i for i in bpr["items"] if i["what"] == da.release_item(eco, pkg, ids)["what"])
        assert it["kind"] == "supply_chain" and it["status"] == "open" and it["advisories"] == ids
        #  review 1: the item says whether the package ships, as the record measured it, and the fix it names
        want = da.release_item(eco, pkg, ids, da._entry(record, eco, pkg))
        assert it.get("scope") == want["scope"] and want["scope"] != "not measured", (pkg, it.get("scope"))
        assert str(it.get("fix") or "").startswith(want["fix"]), (pkg, it.get("fix"))
    #  release_gate counts the items: public release stays refused while one is open
    from agentic_core import holds as H
    gate = H.release_gate()
    assert gate["refused"] is True and any(i.get("kind") == "supply_chain" for i in gate["before_public_release"])
    #  an item taken out is found
    cut = {**bpr, "items": [i for i in bpr["items"] if i.get("kind") != "supply_chain"]}
    assert len(da.release_problems(record, cut)) == len(crit)
    #  narrowing only: adding never removes or changes an item, a signed-off one included
    p = tmp_path / "bpr.json"
    extra = {"what": "a critical advisory open on the npm package gone-now", "kind": "supply_chain",
             "status": "signed off"}
    p.write_text(json.dumps({**cut, "items": cut["items"] + [extra]}, indent=1, ensure_ascii=False) + "\n",
                 encoding="utf-8")
    assert da.add_release_items(record, p) == len(crit)
    again = json.loads(p.read_text(encoding="utf-8"))
    assert extra in again["items"] and da.release_problems(record, again) == []
    assert da.add_release_items(record, p) == 0
    #  the Owner's acceptance: typed again, dated, the script's own words; it lifts the need for a new item
    eco, pkg, ids = crit[0]
    with pytest.raises(da.Refused):
        da.accept(copy.deepcopy(record), eco, pkg, ids[0], "the Owner's reason", "2026-12-12", typed="wrong")
    acc = da.accept(copy.deepcopy(record), eco, pkg, ids[0], "the Owner's reason", "2026-12-12", typed=ids[0])
    left = {(e, k): i for e, k, i in da.criticals_unaccepted(acc)}
    assert ids[0] not in left.get((eco, pkg), []) and da.acceptance_problems(acc) == []
    #  a hand-typed acceptance: refused by the check, and it accepts nothing
    forged = copy.deepcopy(record)
    e = next(x for x in forged["entries"] if x["package"] == pkg)
    e["owner_accepted"] = {"advisories": ids, "on": "2026-12-12", "by": "the Owner", "reason": "typed"}
    assert da.acceptance_problems(forged) and da.criticals_unaccepted(forged) == crit
    #  the acceptance is the Owner's step: refused in CI, on the release machine and in an agent session
    _owner_machine(monkeypatch)
    for k, v in (("CI", "true"), ("WS_MACHINE_ROLE", "release"), ("CLAUDECODE", "1")):
        monkeypatch.setenv(k, v)
        assert da.where_refused(True, needs_online=False), k
        monkeypatch.delenv(k)
    assert da.where_refused(True, needs_online=False) is None


def test_w2807_unknown_licences_are_never_guessed_and_the_python_record_is_the_owners_offline_checked(tmp_path,
                                                                                                    monkeypatch):
    """W2807 ACCEPT (3) and the pip side of W2706: a licence class comes from V11's table for the words as declared,
    "unknown" otherwise (never from a part of the words); every Python row reads unknown until the Owner's pip record
    reads PyPI; the pip record is built from OSV's and PyPI's answers (saved here), a severity OSV does not state is
    unknown, and the offline check finds a lock it did not audit."""
    C = cl.classify_licence
    for words, want in (("MIT", "permissive"), ("Apache-2.0", "permissive"), ("MIT License", "permissive"),
                        ("LGPL-3.0", "weak_copyleft"), ("GPL-3.0-only", "strong_copyleft"),
                        ("AGPL-3.0", "network_copyleft"), ("SSPL-1.0", "source_available"),
                        ("CC-BY-NC-4.0", "non_commercial"), ("a research-only licence", "non_commercial"),
                        ("Llama 3.2 Community License", "model_community"),
                        ("MIT OR GPL-3.0", "permissive"), ("MIT AND GPL-3.0", "strong_copyleft"),
                        ("BSD-like", "unknown"), ("see LICENSE", "unknown"), ("BSD License", "unknown"),
                        ("MIT OR Foo-1.0", "unknown"), ("", "unknown"), (None, "unknown"),
                        ("UNLICENSED", "unknown"), ("Apache Software License", "unknown")):
        assert C(words)["class"] == want, (words, C(words))
    assert C("Foo")["commercial_use"] == "unknown" and C("CC-BY-NC-4.0")["commercial_use"] == "not"
    rows, sections = cc.library_rows(ROOT)
    if _j(da.RECORD).get("python") is None:
        assert all(r["licence_class"] == "unknown" for r in rows if r["ecosystem"] == "pypi")
    assert set(sections["licences"]["counts"]["npm"]) <= set(cl.LICENCE_CLASSES)
    assert all(d["licence_class"] == "unknown" for d in sections["licences"]["datasets"]), (
        "a dataset's terms read in prose were classed")
    #  review 1: a strong-copyleft package in the shipped product is flagged (a finding, raised by title); a
    #  development one is not; and the shipped product's unknown or flagged licences hold release (fail closed)
    gpl = copy.deepcopy(next(r for r in rows if r["scope"] == "runtime"))
    gpl.update(id="library:pypi:gpl-thing", licence_declared="GPL-3.0-only", licence_class="strong_copyleft")
    dev = {**copy.deepcopy(gpl), "id": "library:pypi:gpl-tool", "scope": "development"}
    lic_kind = "licence flagged in the shipped product"
    assert {f["id"] for f in sections["findings"] if f["kind"] == lic_kind} == {
        r["id"] for r in rows if r["scope"] == "runtime" and r["licence_class"] in cc.SHIP_FLAGGED}
    #  a lock whose shipped package declares GPL raises its finding; the same words on a development package do not
    sroot = _supply_root(tmp_path)
    lock = json.loads((sroot / "package-lock.json").read_text(encoding="utf-8"))
    pk = lock["packages"]
    run_p = next(p for p, v in pk.items() if p.startswith("node_modules/") and not v.get("dev") and v.get("license")
                 and not v.get("link"))
    dev_p = next(p for p, v in pk.items() if p.startswith("node_modules/") and v.get("dev") and v.get("license")
                 and not v.get("link") and p.rsplit("node_modules/", 1)[-1] != run_p.rsplit("node_modules/", 1)[-1])
    pk[run_p]["license"] = pk[dev_p]["license"] = "GPL-3.0-only"
    (sroot / "package-lock.json").write_text(json.dumps(lock, indent=2), encoding="utf-8")
    _rows2, sec2 = cc.library_rows(sroot)
    got = {f["id"] for f in sec2["findings"] if f["kind"] == lic_kind}
    run_id = "library:npm:" + run_p.rsplit("node_modules/", 1)[-1]
    dev_id = "library:npm:" + dev_p.rsplit("node_modules/", 1)[-1]
    assert run_id in got and dev_id not in got, (run_id, dev_id, got)
    assert "strong_copyleft" in next(f["title"] for f in sec2["findings"] if f["id"] == run_id)
    bpr = _j(da.RELEASE_LIST)
    assert any(i["what"] == cc.LICENCE_ITEM and i["kind"] == "supply_chain" for i in bpr["items"])
    assert cc.licence_release_problems(rows, ROOT) == []
    cut_root = tmp_path / "cut"
    (cut_root / "docs").mkdir(parents=True)
    (cut_root / "docs/BEFORE_PUBLIC_RELEASE.json").write_text(json.dumps(
        {**bpr, "items": [i for i in bpr["items"] if i["what"] != cc.LICENCE_ITEM]}), encoding="utf-8")
    assert cc.licence_release_problems([gpl], cut_root), "a strong-copyleft runtime package held nothing"
    assert cc.licence_release_problems([{**gpl, "licence_class": "unknown"}], cut_root), "unknown did not fail closed"
    assert cc.licence_release_problems([{**gpl, "licence_class": "permissive"}, dev], cut_root) == []
    #  the pip record, from saved answers
    pk = [{"name": "alpha", "version": "1.0", "runtime": True}, {"name": "beta", "version": "2.0", "runtime": False}]
    osv = {"results": [{"vulns": [{"id": "GHSA-aaaa", "summary": "s", "database_specific": {"severity": "CRITICAL"}},
                                  {"id": "PYSEC-1", "summary": "t"}]}, {}]}
    pypi = {"alpha@1.0": {"info": {"license_expression": "MIT", "description": "a README that is never kept"}},
            "beta@2.0": {"info": {"license": "", "classifiers": ["License :: OSI Approved :: BSD License"]}}}
    py = da.build_python(pk, osv, pypi, None, "2026-12-12", "saved")
    assert py["licences"] == {"alpha@1.0": "MIT", "beta@2.0": "BSD License"} and "README" not in json.dumps(py)
    #  review 2: a licence is read for one locked version; the census never carries it to another version
    lroot = _supply_root(tmp_path / "lic")
    lpk = next(p for p in da.py_lock(lroot / "poetry.lock") if p["runtime"])
    lrec = json.loads((lroot / da.RECORD).read_text(encoding="utf-8"))
    lrec["python"] = {"entries": [], "licences": {f"{lpk['name']}@{lpk['version']}": "MIT"}}
    (lroot / da.RECORD).write_text(json.dumps(lrec), encoding="utf-8")
    lid = f"library:pypi:{lpk['name']}"
    assert {r["id"]: r for r in cc.library_rows(lroot)[0]}[lid]["licence_class"] == "permissive"
    lrec["python"]["licences"] = {f"{lpk['name']}@0.0.0-another": "MIT"}
    (lroot / da.RECORD).write_text(json.dumps(lrec), encoding="utf-8")
    assert {r["id"]: r for r in cc.library_rows(lroot)[0]}[lid]["licence_class"] == "unknown", (
        "a licence read for another version was carried to the version locked now")
    e = py["entries"][0]
    assert e["package"] == "alpha" and e["severity"] == "critical"
    assert {a["id"]: a["severity"] for a in e["advisories"]} == {"GHSA-aaaa": "critical", "PYSEC-1": "unknown"}
    rec = {"entries": [], "python": py}
    assert any("not the one the record audited" in p for p in da.python_problems(rec, [pk[0]]))
    assert any("reason" in p for p in da.python_problems(rec, pk)), "an open pip advisory with no reason passed"
    assert da.criticals_unaccepted(rec) == [("pypi", "alpha", ["GHSA-aaaa"])]
    #  the pip run is the Owner's: refused without --online, in CI and in an agent session
    _owner_machine(monkeypatch)
    assert "without --online" in da.where_refused(False)
    monkeypatch.setenv("CLAUDECODE", "1")
    assert "agent session" in da.where_refused(True)
    with pytest.raises(da.Refused):
        da._fetch_json("https://elsewhere.example/x")


# ── W3001 (OS-01a, P15.1-P15.3) ───────────────────────────────────────────────────────────────────────────────────
def _lead(**over):
    row = {"lead_id": "lead_library_w3001-pkg", "kind": "library", "function": "statistics", "gap_ref": "FU-2333",
           "upstream": "w3001-pkg", "publisher": "pypi.org/project/w3001-pkg",
           "licence_as_read": {"words": "MIT", "quote": "MIT", "url": "https://pypi.org/pypi/w3001-pkg/json",
                               "read_on": "2026-12-10"},
           "code_licence_class": "permissive", "release": {"version": "1.0", "date": "2026-12-01"}, "advisories": [],
           "requires": {"python": ">=3.10", "shell": False, "docker": False, "gpu": False, "network": False,
                        "first_use_download": False, "remote_code": False, "weight_format": "not a model"},
           "disposition": "lead", "recorded_by": cl.RECORDED_BY, "recorded_on": "2026-12-10", "decisions": []}
    row.update(over)
    return row


def _person(kind, at, **kw):
    return {"lead_id": "lead_library_w3001-pkg", "kind": kind, "at": at, "decided_by_kind": cl.PERSON,
            "decided_by": "a person", **kw}


def test_w3001_every_state_is_reached_only_from_its_evidence_and_registration_alone_is_never_incumbent():
    """W3001 ACCEPT P15.1 (1), (2): derive() reads evidence only; a lead present in a lock or the runtime's list with
    no person's promotion is never the incumbent; a marker's, loop's, biobus's or AI's decision counts for nothing."""
    D = cl.derive
    lead = _lead()
    assert D(lead)["state"] == "screened"
    assert D(_lead(code_licence_class="unknown"))["state"] == "held"
    assert D(lead, present=True)["state"] == "screened", "registration alone made an incumbent"
    for who in cl.NOT_A_PERSON:
        d = {**_person("promote", "2026-12-12T10:00:00Z"), "decided_by_kind": who}
        assert D(lead, present=True, decisions=[d])["state"] == "screened", who
    ev = [{"lead_id": lead["lead_id"], "calibrated": True, "incumbent_ref": "library:pypi:scipy", "set_version": "1",
           "incumbent_set_version": "1", "digest": "e1"}]
    assert D(lead, evaluations=ev)["state"] == "evaluated"
    assert D(lead, evaluations=[{**ev[0], "incumbent_set_version": "2"}])["state"] == "screened", (
        "two arms on different set versions were taken for an evaluation")
    prom = _person("promote", "2026-12-12T10:00:00Z", evidence_digests=["e1"])
    assert D(lead, evaluations=ev, decisions=[prom])["state"] == "promoted"
    assert D(lead, present=True, evaluations=ev, decisions=[prom])["state"] == "incumbent"
    assert D(lead, present=True, evaluations=ev, decisions=[{**prom, "evidence_digests": ["other"]}])["state"] \
        == "evaluated", "a promotion citing evidence no evaluation holds was taken"
    watch = [{"lead_id": lead["lead_id"], "status": "open"}]
    assert D(lead, present=True, evaluations=ev, decisions=[prom], watch_rows=watch)["state"] == "quarantined"
    sup = _person("supersede", "2026-12-13T10:00:00Z")
    assert D(lead, present=True, evaluations=ev, decisions=[prom, sup])["state"] == "superseded"
    ret = _person("retire", "2026-12-14T10:00:00Z")
    rein = _person("reinstate", "2026-12-15T10:00:00Z")
    assert D(lead, present=True, evaluations=ev, decisions=[prom, ret])["state"] == "retired"
    assert D(lead, present=True, evaluations=ev, decisions=[prom, ret, rein])["state"] == "incumbent"
    assert D(_lead(disposition="proposed"))["state"] == "proposed"
    assert D({"id": "library:pypi:x", "kind": "library"}, present=True, adopted="declared")["state"] == "incumbent"
    #  the model column's events are the administrator's decisions
    evs = [{"event": "promoted", "model": "m1", "at": "1", "evaluation_digest": "e1"},
           {"event": "retired", "model": "m1", "at": "2"}, {"event": "reinstated", "model": "m1", "at": "3"}]
    assert [d["kind"] for d in cl.decisions_from_events(evs, "lead_model_1", "m1")] == ["promote", "retire",
                                                                                       "reinstate"]


def test_w3001_the_screens_hold_every_class_but_permissive_and_refuse_each_runtime_hazard():
    """W3001 ACCEPT P15.3: one leg per licence class (only permissive passes; unknown never), the stricter of code and
    weights governs, GPL/AGPL only as a separate service, and one leg per runtime refusal."""
    S = cl.screen
    for cls in cl.LICENCE_CLASSES:
        r = S(_lead(code_licence_class=cls))
        assert r["passed"] is (cls == "permissive"), cls
        assert r["separate_service_only"] is (cls in ("strong_copyleft", "network_copyleft")), cls
    model = _lead(kind="model", code_licence_class="permissive", weight_licence_class="model_community",
                  requires={**_lead()["requires"], "weight_format": "safetensors"})
    assert S(model)["licence_class"] == "model_community" and not S(model)["passed"]
    req = _lead()["requires"]
    for k, v, word in (("shell", True, "held"), ("docker", True, "refused"), ("remote_code", True, "refused"),
                       ("gpu", "required", "held"), ("first_use_download", True, "held"), ("network", True, "held"),
                       ("weight_format", "pkl", "refused"), ("python", ">=3.13", "refused")):
        r = S(_lead(requires={**req, k: v}))
        assert not r["passed"] and r[word], (k, r)
    tier = {"ram_mb": 8000}
    assert "NOT_RUNNABLE" in S(_lead(requires={**req, "ram_mb": 16000}), tier=tier)["hardware"]
    assert S(_lead(requires={**req, "ram_mb": 4000}), tier=tier)["hardware"].startswith("RUNNABLE")


def test_w3001_the_record_refuses_a_score_a_gapless_row_a_typed_recorder_and_a_model_by_name_and_rows_never_fall():
    """W3001 ACCEPT P15.2 (1)-(4) and P15.1 (4)."""
    gaps = {"FU-2333"}
    V = cl.validate_row
    assert V(_lead(), gap_ids=gaps) == []
    for key in ("score", "total_weight", "rank", "rating", "weighted_sum"):
        assert any("refused" in p for p in V({**_lead(), key: 1}, gap_ids=gaps)), key
    assert any("refused" in p for p in V(_lead(requires={**_lead()["requires"], "risk_score": 1}), gap_ids=gaps))
    assert V(_lead(gap_ref="FU-999999"), gap_ids=gaps) and V(_lead(gap_ref="none"), gap_ids=gaps)
    assert any("set only by the script" in p for p in V(_lead(recorded_by="the Owner"), gap_ids=gaps))
    assert V(_lead(recorded_on="2999-01-01"), gap_ids=gaps)
    mrow = _lead(lead_id="lead_model_1", kind="model", slot="lead_model_1", model_tag="a" * 64,
                 revision_digest="b" * 40, weight_licence_class="permissive", file_sha256="none", upstream="lead_model_1")
    assert V(mrow, gap_ids=gaps) == []
    assert any("never carries" in p for p in V({**mrow, "repo": "org/x"}, gap_ids=gaps))
    named = "-".join(("qwen", "3", "4b"))
    assert any("model id" in p for p in V({**mrow, "note": named}, gap_ids=gaps))
    assert any("keyed tag" in p for p in V({**mrow, "model_tag": "x"}, gap_ids=gaps))
    #  rows never fall
    block = {"first_count": 2, "rows": [_lead(), _lead(lead_id="lead_library_two")]}
    assert cl.validate_leads(block, gap_ids=gaps) == []
    assert cl.validate_leads({"first_count": 2, "rows": [_lead()]}, gap_ids=gaps)
    assert cl.validate_leads({"first_count": 1, "rows": [_lead()]}, gap_ids=gaps, previous=block)
    assert cl.count_guard({"events": [1, 2]}, {"events": [1]}, ["events"])
    assert cl.count_guard({"events": [1, 2]}, {"events": [1, 3, 4]}, ["events"])
    assert cl.count_guard({"events": [1]}, {"events": [1, 2]}, ["events"]) == []


def test_w3001_the_model_column_is_append_only_and_the_cited_evaluation_outlives_the_cap(monkeypatch):
    """W3001 (critique F3): promote, retire and reinstate each append an event; reinstate keeps the retirement's;
    the evaluation a promotion cites is pinned outside EVALUATIONS_KEPT and survives 60 later evaluations; a write
    that would drop an event is refused; candidate_register's output is byte-identical on its cases."""
    from agentic_core.ai.native import model_resource as mr
    from agentic_core.api import native_ai as na
    lp = mr._lifecycle_path()
    saved = lp.read_bytes() if lp.exists() else None
    model = "w3001-model"
    #  CHANGED ON PURPOSE (G20, W2508, W3006): promoting needs the slot's environment runs and a person's approval, and
    #  retiring the promoted default a person's capability.retire (test_g20_models drives both); this guard holds
    #  W3001's append-only column, with those gates stood in as given
    monkeypatch.setattr(na, "_promotion_gate2508", lambda req, dg, user: None)
    monkeypatch.setattr(na, "_retire_gate3006", lambda req, st, user: None)
    monkeypatch.setattr(mr, "local_models", lambda: [model])
    monkeypatch.setattr(mr, "local_model_digest", lambda name: "sha256:w3001aaaa" if name == model else None)
    text = "W3001 MADE-UP LICENCE TEXT"
    monkeypatch.setattr(mr, "describe_installed_one", lambda name: {
        "name": name, "show_read": True, "show_basis": None, "licence": {
            "first_line": text, "chars": len(text), "sha256": hashlib.sha256(text.encode()).hexdigest()}})
    set_now = {"version": na._EVAL_PROBE_SET_VERSION, "digest": na._eval_probe_digest()}
    try:
        if lp.exists():
            lp.unlink()
        st = mr.lifecycle_state()
        st["evaluations"].append({"model": model, "can_serve": True, "control": {"marker_absent": True},
                                  "probe_set": set_now, "serving": {"identity": "sha256:w3001aaaa"},
                                  "at": "2026-12-12T10:00:00Z"})
        mr.save_lifecycle(st)
        req = na.LifecycleModelRequest(model=model)
        asyncio.run(na.promote_model(req))
        asyncio.run(na.retire_model(req))
        asyncio.run(na.reinstate_model(req))
        st = mr.lifecycle_state()
        assert [e["event"] for e in st["events"]] == ["promoted", "retired", "reinstated"], st["events"]
        assert st["events"][1]["promotion_then"]["digest"] == "sha256:w3001aaaa"
        assert model not in st["retired"], "reinstate did not reinstate"
        pinned = st["pinned_evaluations"]
        assert len(pinned) == 1 and pinned[0]["digest"] == st["events"][0]["evaluation_digest"]
        for i in range(60):
            s2 = mr.lifecycle_state()
            s2["evaluations"].append({"model": f"other-{i}", "can_serve": False, "at": f"2026-12-12T11:{i:02d}:00Z"})
            mr.save_lifecycle(s2)
        st = mr.lifecycle_state()
        assert len(st["evaluations"]) == mr.EVALUATIONS_KEPT
        assert not any(e.get("model") == model for e in st["evaluations"]), "the cap did not drop the original"
        assert st["pinned_evaluations"] == pinned, "the promotion's evaluation aged out"
        #  a write that drops an event or a pinned evaluation is refused, and nothing is written
        before = lp.read_bytes()
        for key in ("events", "pinned_evaluations"):
            bad = mr.lifecycle_state()
            bad[key] = bad[key][:-1]
            with pytest.raises(mr.LifecycleFell):
                mr.save_lifecycle(bad)
            assert lp.read_bytes() == before
        #  derive reads the events
        d = cl.derive({"lead_id": "lead_model_1", "kind": "model", "recorded_by": cl.RECORDED_BY,
                       "code_licence_class": "permissive", "weight_licence_class": "permissive",
                       "requires": {"weight_format": "gguf"}},
                      present=True, decisions=cl.decisions_from_events(st["events"], "lead_model_1", model))
        assert d["state"] == "incumbent", d
    finally:
        if saved is None:
            lp.unlink(missing_ok=True)
        else:
            lp.write_bytes(saved)
    #  candidate_register: the digest of its 360 cases is the one taken on int-base before this round
    tags = [x["runtime_tag"] for x in mr.CANDIDATE_LEADS if x.get("runtime_tag")]
    a, b = tags[0], tags[-1]
    cases = []
    inst_read = {"read": True, "read_at": "T1", "models": [{"name": a}, {"name": "x", "routing_name": b + ":latest"}]}
    for inst in (inst_read, {"read": True, "read_at": "T2", "models": []}, {"read": False, "basis": "runtime down"},
                 {}, None):
        for e in ([{"model": b, "can_serve": True}, {"model": a, "can_serve": False}], [],
                  [{"model": "z"}] * mr.EVALUATIONS_KEPT):
            for bl in ([{"tier": "ollama:" + a, "served_target": False}],
                       [{"tier": "ollama:" + a, "served_target": True}], []):
                for inc in (None, "partial"):
                    for cfg in (None, b, a + ":latest", "other"):
                        cases.append(mr.candidate_register(inst, e, bl, evaluations_incomplete=inc,
                                                           baselines_incomplete=None, configured=cfg))
    got = hashlib.sha256(json.dumps(cases, sort_keys=True).encode()).hexdigest()
    assert (len(cases), got) == (360, "c366962a12a1d9d07a09985956b07f4c56f6f411f9ce12d665495360fe8a2c3f")


# ── W3003 (OS-01b, P15.6) ─────────────────────────────────────────────────────────────────────────────────────────
def _watch_root(tmp_path):
    r = tmp_path / "watch_root"
    for rel in ("docs/CAPABILITY_CENSUS.json", "docs/FOLLOWUPS.json", "docs/CAPABILITY_WATCH.json",
                "docs/DEPENDENCY_AUDIT.json", "poetry.lock", "package-lock.json"):
        (r / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, r / rel)
    return r


class _Args:
    def __init__(self, **kw):
        self.__dict__.update({"gap": "FU-2338", "kind": "library", "function": "statistics", "ecosystem": "pypi",
                              "candidates": None, "keyword": None, "hub": None, "online": False, "native_ai": None})
        self.__dict__.update(kw)


def _pypi(name, version="1.0", licence="MIT", date="2026-11-01", **info):
    return {"info": {"version": version, "license_expression": licence, "requires_python": ">=3.10",
                     "description": "README TEXT NEVER KEPT", "summary": "A SUMMARY NEVER KEPT", **info},
            "releases": {version: [{"upload_time": date + "T00:00:00", "yanked": False}]}}


def test_w3003_the_owners_search_runs_only_on_the_owners_machine_and_keeps_structured_fields_only(tmp_path,
                                                                                                monkeypatch):
    """W3003 ACCEPT P15.6 (1)-(4): each refusal (CI, the release machine, an agent session, no --online, no gap, a gap
    that does not resolve); a redirect off the fixed hosts and an answer over 2 MB refused; no README or description
    stored; a model lead by slot, keyed tag and revision only, its id in the untracked sidecar; a home path scrubbed;
    a person's words kept; the check fails on a hand-edited recorded_by and passes on what the search wrote."""
    root = _watch_root(tmp_path)
    data = tmp_path / "data"
    url = "https://pypi.org/pypi/w3003-pkg/json"
    home = "/" + "home" + "/somebody"
    saved = {url: {"body": _pypi("w3003-pkg", licence="MIT " + home + "/LICENSE")}}
    f = cw.Fetcher(saved)
    #  refusals (each before anything is asked)
    _owner_machine(monkeypatch)
    with pytest.raises(cw.Refused, match="without --online"):
        cw.search(_Args(candidates=["w3003-pkg"]), root=root)
    for k, v, said in (("CI", "1", "CI"), ("WS_MACHINE_ROLE", "release", "release machine"),
                       ("CLAUDECODE", "1", "agent session")):
        monkeypatch.setenv(k, v)
        with pytest.raises(cw.Refused, match=said):
            cw.search(_Args(candidates=["w3003-pkg"], online=True), root=root, fetcher=f)
        monkeypatch.delenv(k)
    with pytest.raises(cw.Refused, match="named gap"):
        cw.search(_Args(gap=None, candidates=["w3003-pkg"]), root=root, fetcher=f)
    with pytest.raises(cw.Refused, match="does not resolve"):
        cw.search(_Args(gap="FU-999999", candidates=["w3003-pkg"]), root=root, fetcher=f)
    with pytest.raises(cw.Refused, match="function vocabulary"):
        cw.keyword_hits(f, "npm", "anything a person types")
    assert f.asked == [], "a refused search asked a host"
    #  a redirect off the list, and an oversize answer
    with pytest.raises(cw.Refused, match="not one of the fixed hosts"):
        cw.Fetcher({url: {"redirect": "https://elsewhere.example/x"}}).get(url)
    with pytest.raises(cw.Refused, match="over 2 MB"):
        cw.Fetcher({url: {"body": "x" * (cw.MAX_BYTES + 10)}}).get(url)
    with pytest.raises(cw.Refused):
        cw.Fetcher({}).get("https://elsewhere.example/pypi/x/json")
    #  a library lead: structured fields only, scrubbed
    res = cw.search(_Args(candidates=["w3003-pkg"]), root=root, fetcher=f, today="2026-12-10", data_dir=data)
    held = json.loads((root / cw.REGISTER).read_text(encoding="utf-8"))
    row = next(r for r in held["leads"]["rows"] if r["lead_id"] == res["written"][0])
    text = json.dumps(held["leads"])
    assert "README" not in text and "SUMMARY" not in text and home not in text
    assert row["recorded_by"] == cl.RECORDED_BY and row["gap_ref"] == "FU-2338" and row["disposition"] == "lead"
    assert row["code_licence_class"] == "unknown", "words with a path in them were classed"
    assert any(e["id"] == "lead:" + row["lead_id"] for e in held["capabilities"])
    assert "lead:" + row["lead_id"] in held["functions"]["statistics"]["alternatives"]
    probs, _ = cw.check(root, today="2026-12-10")
    assert probs == [], probs
    #  a person's words on the row are kept across a second search
    for r in held["leads"]["rows"]:
        if r["lead_id"] == row["lead_id"]:
            r.update(disposition="kept for later", note="the Owner's note")
    (root / cw.REGISTER).write_text(cw._dumps(held), encoding="utf-8")
    cw.search(_Args(candidates=["w3003-pkg"]), root=root, fetcher=f, today="2026-12-10", data_dir=data)
    again = json.loads((root / cw.REGISTER).read_text(encoding="utf-8"))
    r2 = next(r for r in again["leads"]["rows"] if r["lead_id"] == row["lead_id"])
    assert (r2["disposition"], r2.get("note")) == ("kept for later", "the Owner's note")
    assert len(again["leads"]["rows"]) == len(held["leads"]["rows"])
    #  a model lead: slot, keyed tag, revision; the repository id only in the untracked sidecar
    repo = "w3003-org/" + "-".join(("llama", "3", "w3003"))
    hub = f"https://huggingface.co/api/models/{repo}"
    fm = cw.Fetcher({hub: {"body": {"sha": "c" * 40, "lastModified": "2026-11-01T00:00:00Z",
                                    "tags": ["license:apache-2.0"], "gated": False,
                                    "siblings": [{"rfilename": "model.safetensors"}]}}})
    res = cw.search(_Args(kind="model", hub=repo, function="small local model"), root=root, fetcher=fm,
                    today="2026-12-10", data_dir=data)
    held = json.loads((root / cw.REGISTER).read_text(encoding="utf-8"))
    mrow = next(r for r in held["leads"]["rows"] if r["lead_id"] == res["written"][0])
    assert mrow["slot"] == mrow["lead_id"] and mt.well_formed_tag(mrow["model_tag"])
    assert mrow["model_tag"] == mt.model_tag(repo, mt.tag_key(data)) and mrow["revision_digest"] == "c" * 40
    whole = (root / cw.REGISTER).read_text(encoding="utf-8")
    assert repo not in whole and not mt.MODEL_ID.search(json.dumps(held["leads"]))
    side = json.loads(mt.sidecar_path(mrow["lead_id"], data).read_text(encoding="utf-8"))
    assert side["repo_id"] == repo
    assert cw.check(root, today="2026-12-10")[0] == []
    #  the check fails on a hand-edited recorded_by
    held["leads"]["rows"][0]["recorded_by"] = "the Owner, by hand"
    (root / cw.REGISTER).write_text(cw._dumps(held), encoding="utf-8")
    assert any("set only by the script" in p for p in cw.check(root, today="2026-12-10")[0])
    #  scrub: a home path and the machine's names
    win = "C:" + "\\" + "Users" + "\\someone\\x"
    assert cw.scrub({"p": home + "/x", "q": win}, names=[]) == {"p": "<home>/x", "q": "<home>\\x"}
    assert cw.scrub("built on w3003host", names=["w3003host"]) == "built on <scrubbed>"


# ── W3004 (OS-01b, P15.7) ─────────────────────────────────────────────────────────────────────────────────────────
def _answers(held, overrides=None):
    """A saved answer per incumbent library: the installed version is the latest, its licence unchanged."""
    out = {}
    for e in held["capabilities"]:
        if e.get("kind") != "library" or e.get("lifecycle") != "incumbent":
            continue
        name, v = e["id"].split(":", 2)[2], e["versions"][-1]
        lic = e["licence_declared"] if e["licence_declared"] != "unknown" else ""
        if e["ecosystem"] == "pypi":
            out[f"https://pypi.org/pypi/{name}/json"] = {"body": _pypi(name, v, lic)}
        else:
            out["https://registry.npmjs.org/" + __import__("urllib.parse").parse.quote(name, safe="@")] = {"body": {
                "dist-tags": {"latest": v}, "versions": {v: {"license": lic}}, "time": {v: "2026-11-01T00:00:00Z"}}}
    out.update(overrides or {})
    return out


def test_w3004_the_watch_raises_one_row_per_finding_dedupes_and_changes_nothing(tmp_path, monkeypatch):
    """W3004 ACCEPT P15.7 (1)-(3): a planted licence change raises exactly one row and a second run none; an advisory
    on an installed incumbent raises one; a newer release only a low row; a digest that no longer matches its
    promotion raises one; no row is closed; the record's lock fingerprints are the locks', and the check says
    "watch stale" when they are not, never "current"."""
    _owner_machine(monkeypatch)
    root = _watch_root(tmp_path)
    held = json.loads((root / cw.REGISTER).read_text(encoding="utf-8"))
    raised = []

    def raise_row(title, why, sev):
        raised.append((title, sev))
        return f"FU-T{len(raised)}"
    #  a first run on unchanged answers raises nothing but what the record already holds open
    ans = _answers(held)
    with pytest.raises(cw.Refused, match="without --online"):
        cw.watch(_Args(), root=root, raise_row=raise_row)
    base = cw.watch(_Args(), root=root, fetcher=cw.Fetcher(ans), raise_row=raise_row, today="2026-12-10")
    first = list(raised)
    assert base["incumbents"] > 20 and all("advisory" in t for t, _ in first), first
    rec = json.loads((root / cw.WATCH_RECORD).read_text(encoding="utf-8"))
    assert rec["last_run"]["lock_fingerprints"] == cw.lock_fingerprints(root) and rec["status"] == "run"
    assert cw.check(root)[0] == []
    #  a licence change on fastapi and a newer release of pydantic: one row each, the newer release low
    raised.clear()
    v = next(e for e in held["capabilities"] if e["id"] == "library:pypi:pydantic")["versions"][-1]
    ans2 = _answers(held, {"https://pypi.org/pypi/fastapi/json": {"body": _pypi("fastapi", next(
        e for e in held["capabilities"] if e["id"] == "library:pypi:fastapi")["versions"][-1], "GPL-3.0-only")},
        "https://pypi.org/pypi/pydantic/json": {"body": _pypi("pydantic", v + ".post9", "MIT")}})
    rec["last_run"]["incumbents"]["library:pypi:fastapi"]["licence_now"] = "MIT"
    (root / cw.WATCH_RECORD).write_text(cw._dumps(rec), encoding="utf-8")
    cw.watch(_Args(), root=root, fetcher=cw.Fetcher(ans2), raise_row=raise_row, today="2026-12-10")
    kinds = sorted((t.split(" for ")[0], s) for t, s in raised)
    assert kinds == [("The capability watch found a licence change", "medium"),
                     ("The capability watch found a newer release", "low")], raised
    #  a second run raises none
    raised.clear()
    cw.watch(_Args(), root=root, fetcher=cw.Fetcher(ans2), raise_row=raise_row, today="2026-12-10")
    assert raised == [], raised
    #  an advisory on an installed incumbent (the dependency record's python side) raises one
    dep = json.loads((root / "docs/DEPENDENCY_AUDIT.json").read_text(encoding="utf-8"))
    dep["python"] = {"entries": [{"package": "pyyaml", "status": "open", "advisories": [
        {"id": "GHSA-w3004", "severity": "high"}]}]}
    (root / "docs/DEPENDENCY_AUDIT.json").write_text(json.dumps(dep), encoding="utf-8")
    cw.watch(_Args(), root=root, fetcher=cw.Fetcher(ans2), raise_row=raise_row, today="2026-12-10")
    assert raised == [("The capability watch found the advisory GHSA-w3004 for library:pypi:pyyaml ("
                       + next(e for e in held["capabilities"] if e["id"] == "library:pypi:pyyaml")["versions"][-1]
                       + ")", "high")], raised
    #  a promoted model's digest that no longer matches raises one, once
    raised.clear()
    native = {"promoted": "m", "digest_then": "sha256:aaaa", "digest_now": "sha256:bbbb"}
    for _ in range(2):
        cw.watch(_Args(), root=root, fetcher=cw.Fetcher(ans2), raise_row=raise_row, today="2026-12-10", native=native)
    assert len(raised) == 1 and "digest" in raised[0][0] and raised[0][1] == "high"
    #  stale: the locks changed since the watch
    lock = root / "poetry.lock"
    lt = lock.read_text(encoding="utf-8")
    h = re.search(r'hash = "sha256:([0-9a-f]{64})"', lt).group(1)
    lock.write_text(lt.replace(h, "0" * 64, 1), encoding="utf-8")       # review 2: a hash-only change
    probs, said = cw.check(root)
    assert any(p.startswith(cw.STALE) for p in probs) and not any("current" in s for s in said), (probs, said)
    #  the tracked record before the first watch: "not run", which is not a fail
    assert _j(cw.WATCH_RECORD)["status"] == "not run"
    probs, said = cw.check(ROOT)
    assert probs == [] and cw.NOT_RUN in said, (probs, said)


def test_w3004_no_path_in_the_watch_writes_a_lock_a_flag_a_switch_or_a_lifecycle_state():
    """W3004 ACCEPT P15.7 (3), static: every write in scripts/capability_watch.py is the register's, the watch
    record's or the model sidecar's (model_tag.write_sidecar); nothing closes, drops or reopens a row; no environment
    variable is set; nothing names the model lifecycle store or a switch."""
    import ast
    src = (ROOT / "scripts" / "capability_watch.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    allowed = {"_write_register", "_write_watch"}
    for fn in ast.walk(tree):
        if not isinstance(fn, ast.FunctionDef):
            continue
        for n in ast.walk(fn):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in (
                    "write_text", "write_bytes", "unlink", "rename", "replace", "rmtree", "mkdir", "touch"):
                if n.func.attr == "replace" and isinstance(n.func.value, (ast.Constant, ast.Name, ast.Call)) and \
                        not (isinstance(n.func.value, ast.Name) and n.func.value.id == "os"):
                    continue                            # str.replace / re.sub-like, not a file move
                assert fn.name in allowed, (fn.name, n.func.attr, "writes outside the register and the record")
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open":
                mode = n.args[1].value if len(n.args) > 1 and isinstance(n.args[1], ast.Constant) else "r"
                assert "w" not in mode and "a" not in mode, (fn.name, "opens a file to write")
    for word in ("save_lifecycle", "model_lifecycle", "os.environ[", "putenv", "setenv", "AUTH_ENABLED",
                 "SELF_SERVE_SIGNUP", "REAL_MONEY_ENABLED", "SOLE_TRADER_PACK_ENABLED", "AI_ALLOW_" + "EXTERNAL",
                 '"close"', '"drop"', '"reopen"', "pip install", "npm install"):
        assert word not in src, word
    assert re.findall(r'"followups\.py"\), "(\w+)"', src) == ["add"], "the watch calls followups.py for more than add"
