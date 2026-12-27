"""G126 (P18.17, merged round: supply-chain closure as checks IVVA can run). FU-3098..FU-3103.

The SBOM, the licence census and the dependency audit exist (P13.22, W2807); G126 adds no second register. Its guards:
the release image's contents against the SBOM (what is in the image and nothing else), the four checks named for IVVA
(offline, started by a person, nothing scheduled), the release list's advisory items agreeing with the audit (a fixed
advisory's item is marked, never closed), the dated local scan kept out of the Owner's record, and the README's test
count re-based from a counted collection. Nothing here touches the network or writes a tracked file."""
from __future__ import annotations

import copy
import json
import pathlib
import re
import shutil
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import dependency_audit as da  # noqa: E402
from scripts import supply_chain_checks as sc  # noqa: E402


def _j(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _tracked():
    return sc._tracked(ROOT)


def _image_root(tmp_path, *, dockerfile=None, ignore=None, req=None, census=None):
    """A copy of the four inputs the image check reads (and the answer files' tuple), any of them changed."""
    r = tmp_path / "repo"
    (r / "docs").mkdir(parents=True)
    (r / "scripts").mkdir()
    shutil.copy(ROOT / "scripts" / "tester_sandbox.py", r / "scripts" / "tester_sandbox.py")
    (r / sc.DOCKERFILE).write_text(dockerfile if dockerfile is not None else
                                   (ROOT / sc.DOCKERFILE).read_text(encoding="utf-8"), encoding="utf-8")
    (r / sc.DOCKERIGNORE).write_text(ignore if ignore is not None else
                                     (ROOT / sc.DOCKERIGNORE).read_text(encoding="utf-8"), encoding="utf-8")
    (r / sc.REQUIREMENTS).write_text(req if req is not None else
                                     (ROOT / sc.REQUIREMENTS).read_text(encoding="utf-8"), encoding="utf-8")
    (r / sc.CENSUS).write_text(json.dumps(census if census is not None else _j(sc.CENSUS)), encoding="utf-8")
    return r


# ---- FU-3098: the release image against the SBOM ------------------------------------------------------------------

def test_g126_the_release_image_is_the_sboms_runtime_rows_and_nothing_else():
    """Every Python package the image installs is an SBOM row of scope runtime at the same version, every runtime row
    is installed or left out by the floor's own rule, only the built pages come from another stage (no Node package),
    and no file it copies is refused."""
    res = sc.image_contents(ROOT)
    assert res["ok"], res["problems"]
    ex = res["examined"]
    assert ex["python_packages"] >= 50 and ex["files"] >= 500 and ex["sbom_rows"] >= ex["python_packages"], ex
    c = sc.contents(ROOT)
    rows = {r["id"].split(":", 2)[2]: r for r in sc.sbom_rows(ROOT) if r["ecosystem"] == "pypi"}
    for pkg, ver in c["python"].items():
        assert rows[pkg]["scope"] == "runtime" and ver in rows[pkg]["versions"], pkg
    assert "torch" not in c["python"] and rows["torch"]["scope"] == "runtime", "the floor leaves the GPU stack out"
    assert c["from_other_stages"] == [{"from": "pages", "sources": ["build/apps/workstation-superapp/dist"]}]


def test_g126_a_package_the_sbom_does_not_hold_or_at_another_version_or_development_only_is_found(tmp_path):
    req = (ROOT / sc.REQUIREMENTS).read_text(encoding="utf-8")
    first = next(ln for ln in req.splitlines() if sc._REQ.match(ln))
    name, ver = sc._REQ.match(first).group(1, 2)
    #  an extra pin nothing locked
    r = _image_root(tmp_path / "a", req=req + "\nnot-in-the-lock==1.0.0\n")
    assert any("not-in-the-lock 1.0.0" in p and "no row" in p for p in sc.image_contents(r, _tracked())["problems"])
    #  a pin at another version than the SBOM's
    r = _image_root(tmp_path / "b", req=req.replace(first, f"{name}==999.0.0", 1))
    assert any(f"{sc._norm(name)} 999.0.0" in p for p in sc.image_contents(r, _tracked())["problems"])
    #  a development-only package installed in the image
    census = _j(sc.CENSUS)
    dev = next(e for e in census["capabilities"] if e.get("kind") == "library" and e.get("ecosystem") == "pypi"
               and e.get("scope") == "development")
    r = _image_root(tmp_path / "c", req=req + f"\n{dev['id'].split(':', 2)[2]}=={dev['versions'][0]}\n")
    assert any("development only" in p for p in sc.image_contents(r, _tracked())["problems"])
    #  a runtime row the image neither installs nor leaves out by the floor's rule
    r = _image_root(tmp_path / "d", req=req.replace(first + "\n", "", 1))
    assert any("neither installs it" in p for p in sc.image_contents(r, _tracked())["problems"])


def test_g126_nothing_but_the_built_pages_comes_from_another_stage(tmp_path):
    df = (ROOT / sc.DOCKERFILE).read_text(encoding="utf-8")
    line = "COPY --from=pages /build/apps/workstation-superapp/dist ./apps/workstation-superapp/dist"
    assert line in df
    r = _image_root(tmp_path, dockerfile=df.replace(line, line + "\nCOPY --from=pages /build/node_modules ./node_modules"))
    probs = sc.image_contents(r, _tracked())["problems"]
    assert any("build/node_modules" in p and "no Node package" in p for p in probs), probs


def test_g126_the_image_copies_no_answer_file_test_archive_fidelity_run_or_secret_shaped_file(tmp_path):
    """FU-3099: the audit's answer files and the products' own tests were in the image; .dockerignore leaves them
    out now. Each refused class is found when a file of it would be copied."""
    answer = sc._answer_files(ROOT)
    rules = sc.ignore_rules((ROOT / sc.DOCKERIGNORE).read_text(encoding="utf-8"))
    for a in answer:
        assert any(r.match(a) for r in rules), f"{a}: an answer file is not left out of the image"
    files = sc.image_files(ROOT, sc.last_stage((ROOT / sc.DOCKERFILE).read_text(encoding="utf-8")))
    assert sc.refused_files(files, answer) == []
    planted = ["docs/TESTER_PASSES.json", "products/x/tests/test_a.py", "agentic_core/conftest.py",
               "products/fidelity_runs/r.json", "knowledge/_archive/old.md", "config/server.pem", "docs/.env.local"]
    got = dict((f, cls) for cls, f in sc.refused_files(planted, answer))
    assert got == {"docs/TESTER_PASSES.json": "an answer file", "products/x/tests/test_a.py": "a test",
                   "agentic_core/conftest.py": "a test", "products/fidelity_runs/r.json": "a fidelity run",
                   "knowledge/_archive/old.md": "_archive", "config/server.pem": "secret-shaped",
                   "docs/.env.local": "secret-shaped"}, got
    #  the answer files' lines taken out of .dockerignore: the image check is red
    ig = "\n".join(ln for ln in (ROOT / sc.DOCKERIGNORE).read_text(encoding="utf-8").splitlines()
                   if "TESTER_PASSES" not in ln)
    r = _image_root(tmp_path, ignore=ig)
    probs = sc.image_contents(r, _tracked())["problems"]
    assert any("docs/TESTER_PASSES.json (an answer file)" in p for p in probs), probs


def test_g126_what_the_check_cannot_read_is_refused_never_a_pass(tmp_path):
    r = _image_root(tmp_path / "a", ignore="!keep-this\n")
    res = sc.image_contents(r, _tracked())
    assert res["ok"] is False and res["examined"] == {} and "exception" in res["problems"][0]
    r = _image_root(tmp_path / "b", census={"capabilities": []})
    res = sc.image_contents(r, _tracked())
    assert res["ok"] is False and "no library row" in res["problems"][0]
    df = (ROOT / sc.DOCKERFILE).read_text(encoding="utf-8").replace("--no-deps -r", "-r")
    res = sc.image_contents(_image_root(tmp_path / "c", dockerfile=df), _tracked())
    assert res["ok"] is False and "--no-deps" in res["problems"][0]



def test_g126_review_a_copy_or_install_the_check_cannot_follow_is_refused_never_passed_over(tmp_path):
    """G126 review: an ADD, a COPY glob, a COPY of a path no tracked file is, and a pip install of a package named on
    the command line were each passed over (the check said ok), and a dotfile's dot was stripped (.env.prod read as
    env.prod), so a secret-shaped dotfile the build would copy was never seen. Each is refused or found now."""
    df = (ROOT / sc.DOCKERFILE).read_text(encoding="utf-8")
    at = "COPY locks ./locks"
    assert at in df
    tracked = _tracked() + [".env.prod", "certs/server.pem", "extra/x.py"]
    for i, (extra, said) in enumerate([("ADD extra ./extra", "an ADD"),
                                       ("COPY certs/*.pem ./certs/", "a COPY source"),
                                       ("COPY nothere ./nothere", "no tracked file"),
                                       ("RUN pip install requests-toolbelt", "not the list alone"),
                                       ("RUN pip install --no-deps -r other.txt", "another list")]):
        res = sc.image_contents(_image_root(tmp_path / str(i), dockerfile=df.replace(at, at + "\n" + extra)), tracked)
        assert res["ok"] is False and res["examined"] == {} and said in res["problems"][0], (extra, res)
    #  a dotfile copied, and .dockerignore no longer leaving .env.* out: found as secret-shaped
    ig = "\n".join(ln for ln in (ROOT / sc.DOCKERIGNORE).read_text(encoding="utf-8").splitlines() if ln != ".env.*")
    r = _image_root(tmp_path / "dot", dockerfile=df.replace(at, at + "\nCOPY .env.prod ./"), ignore=ig)
    probs = sc.image_contents(r, tracked)["problems"]
    assert any(".env.prod (secret-shaped)" in p for p in probs), probs

# ---- FU-3100: the checks IVVA can call, offline and by a person ---------------------------------------------------

def test_g126_the_four_supply_chain_checks_are_named_offline_and_run_only_by_a_person():
    assert set(sc.CHECKS) == {"supply_chain.sbom", "supply_chain.dependency_audit", "supply_chain.image_contents",
                              "supply_chain.release_register"}
    assert sc.RUNS_BY == "a person" and sc.SCHEDULED is False
    src = (ROOT / "scripts" / "supply_chain_checks.py").read_text(encoding="utf-8")
    for word in ("urllib", "socket", "http.client", "requests", "httpx", "sched", "threading", "asyncio"):
        assert not re.search(rf"^\s*(?:import|from)\s+{re.escape(word)}\b", src, re.M), word
    #  nothing in the application imports or schedules them (a job kind is G119's, with its switch off)
    #  CHANGED ON PURPOSE (G153, FU-3442): IVVA's registry names the script for its four checks (it runs nothing: the
    #  Owner's worker does); nothing imports it still
    for p in (ROOT / "agentic_core").rglob("*.py"):
        if p == ROOT / "agentic_core" / "ivva" / "checks.py":
            assert not re.search(r"^\s*(?:import|from)\b.*supply_chain_checks", p.read_text(encoding="utf-8"), re.M)
            continue
        assert "supply_chain_checks" not in p.read_text(encoding="utf-8", errors="replace"), p
    with pytest.raises(KeyError):
        sc.run("supply_chain.nothing")
    for name in ("supply_chain.image_contents", "supply_chain.release_register"):
        res = sc.run(name, ROOT)
        assert set(res) == {"check", "ok", "problems", "examined"} and res["check"] == name and res["ok"], res


# ---- FU-3101: the release list agrees with the audit --------------------------------------------------------------

def test_g126_a_fixed_advisorys_release_item_is_marked_awaiting_the_owner_never_closed():
    record, bpr = _j(da.RECORD), _j(da.RELEASE_LIST)
    assert da.register_agreement_problems(record, bpr) == []
    for pkg in ("tinypool", "vitest"):
        e = next(x for x in record["entries"] if x["package"] == pkg)
        it = next(i for i in bpr["items"] if i["what"] == f"a critical advisory open on the npm package {pkg}")
        assert e["status"] == "fixed" and it["status"] == "open", pkg
        note = it[da.FIXED_IN_TREE]
        assert note["state"] == da.AWAITING and note["on"] == e["fixed_on"] and da.RECORD in note["evidence"]
        assert note["commit"].startswith("56b97620")
    #  the gate still counts them: public release stays refused
    from agentic_core import holds as H
    gate = H.release_gate()
    assert gate["refused"] is True
    assert {i["what"] for i in gate["before_public_release"]} >= {
        "a critical advisory open on the npm package tinypool", "a critical advisory open on the npm package vitest"}


def test_g126_the_two_registers_never_disagree_silently(tmp_path):
    record, bpr = _j(da.RECORD), _j(da.RELEASE_LIST)

    def item(b, pkg):
        return next(i for i in b["items"] if i["what"] == f"a critical advisory open on the npm package {pkg}")

    #  the mark taken off a fixed advisory's item
    b = copy.deepcopy(bpr)
    del item(b, "tinypool")[da.FIXED_IN_TREE]
    assert any("tinypool" in p and "does not say so" in p for p in da.register_agreement_problems(record, b))
    #  the mark at another date than the record's
    b = copy.deepcopy(bpr)
    item(b, "vitest")[da.FIXED_IN_TREE]["on"] = "2026-01-01"
    assert any("vitest" in p for p in da.register_agreement_problems(record, b))
    #  a mark closing the item by another word than the Owner's sign-off
    b = copy.deepcopy(bpr)
    item(b, "vitest")["status"] = "closed"
    assert any("only the Owner's dated sign-off" in p for p in da.register_agreement_problems(record, b))
    #  the Owner's sign-off itself is never a disagreement
    b = copy.deepcopy(bpr)
    item(b, "vitest")["status"] = "signed off"
    assert da.register_agreement_problems(record, b) == []
    #  the record opens the package again: the item's mark is now false
    r = copy.deepcopy(record)
    next(e for e in r["entries"] if e["package"] == "tinypool")["status"] = "open"
    assert any("tinypool" in p and "holds the package 'open'" in p for p in da.register_agreement_problems(r, bpr))
    #  an item for a package the record does not hold
    b = copy.deepcopy(bpr)
    b["items"].append({"what": "a critical advisory open on the npm package gone-now", "kind": "supply_chain",
                       "status": "open"})
    assert any("gone-now" in p for p in da.register_agreement_problems(record, b))
    #  dependency_audit.py --check (the spine's guard) runs the agreement
    b = copy.deepcopy(bpr)
    del item(b, "vitest")[da.FIXED_IN_TREE]
    p = tmp_path / "bpr.json"
    p.write_text(json.dumps(b), encoding="utf-8")
    assert da.main(["--check", "--bpr", str(p)]) == 1
    assert da.main(["--check"]) == 0


# ---- FU-3102: the dated local scan, kept out of the Owner's record ------------------------------------------------

def test_g126_the_local_scan_is_dated_and_the_python_record_stays_the_owners():
    record = _j(da.RECORD)
    #  CHANGED ON PURPOSE (W3485): the Owner made the Python record at their own machine at sitting H (act 7,
    #  25 Dec 2026); it is the Owner's (--write-pip --online), never this local scan's
    py = record.get("python")
    #  CHANGED ON PURPOSE (G173): the Owner made it again for the new lock at sitting I (act 1, 26 Dec 2026)
    assert py and py["audited_on"] == "2026-12-26" and "on the Owner's machine" in py["source"], (
        "the Python dependency record is the Owner's step")
    md = (ROOT / da.MD).read_text(encoding="utf-8")
    sec = md.split("<!-- g126:local-scan -->", 1)[1].split("## The table", 1)[0]
    assert "2026-12-24" in sec and "not the Owner's record" in md.split("<!-- g126:local-scan -->")[0][-200:]
    assert "npm audit --json --package-lock-only" in sec and "pip-audit" in sec and "FU-3102" in sec
    assert record["counts"]["total"] == 1 and "1 vulnerable package" in sec
    rows = [ln for ln in sec.splitlines() if ln.startswith("| ") and not ln.startswith("| Package")]
    assert len(rows) == 19 and sum(int(ln.split("|")[2]) for ln in rows) == 158
    fu = {r["id"]: r for r in _j("docs/FOLLOWUPS.json")["items"]}
    assert fu["FU-3102"]["status"] == "open" and fu["FU-3102"]["owner_gated"] is True


# ---- FU-3103: the README's test count, re-based from a counted collection -----------------------------------------

README_COUNT = re.compile(r"\*\*([\d,]+) integration tests collected\*\* \(counted by `pytest --collect-only` on "
                          r"(\d{4}-\d{2}-\d{2}); collected, not passed")


def test_g126_the_readmes_test_count_is_a_dated_collection_not_a_pass_count():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    m = README_COUNT.search(text)
    assert m, "the README's test count says what it is: collected, dated, not a pass count"
    #  CHANGED ON PURPOSE (PR 501 CI fix, 2026-12-25): the count is recollected on the wave-4 tree (3,391, was 3,008 of
    #  2026-12-24), so its date moves with it; a count is only true of the tree it was taken on
    #  CHANGED ON PURPOSE (G183): recollected after wave 5's rounds (4,060; the tree defines more tests than 3,391)
    #  CHANGED ON PURPOSE (the landing of G186, G193, G194, G184): recollected on the joined tree (5,196)
    assert m.group(2) == "2026-12-27"
    assert "1,330 integration tests passing" not in text, "the 22 Nov pass count is not today's tree"
    n = int(m.group(1).replace(",", ""))
    #  a collection is never below the test functions the tree defines at module level (parametrised ones add more)
    defined = 0
    for p in (ROOT / "integration_tests").glob("test_*.py"):
        defined += len(re.findall(r"^def test_", p.read_text(encoding="utf-8", errors="replace"), re.M))
    assert n >= defined * 0.95, (n, defined)
