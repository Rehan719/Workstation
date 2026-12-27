"""G116 (P18.10, "the entity's repository complete: tests in the box, dependencies, deploy notes, reproducible bytes").
Rows FU-3194 (the app's own tests in the repository, run from a clean clone in the namespace box with the network
none), FU-3195 (package.json, .node-version, DEPENDENCIES.md and sbom.json: no third-party component and no host, a
planted one refused), FU-3196 (DEPLOY.md: static serving, not hosted by the platform, the platform's planned hosting
named as a plan; no secret, no account; the README names no licence), FU-3197 (reproducible bytes: SHA256SUMS and the
build digest, the same for two builds of one entity) and FU-3198 (nothing of another entity's or the platform's own in
the repository: scanned before it is written and before it is committed).

P18.10's ACCEPT: (1) P5.4's clean clone runs the app's tests in the box; (2) two builds of one entity give the same
digest; (3) a host in the SBOM is refused.

Made-up concepts only, in this test's own data root. Nothing connects outward, is published or deployed; no switch is
flipped (WS_LOOP_WORKER, the sandbox's worker setting, is set by monkeypatch in this test's own process); no entity is
deleted (a repository folder in this test's own data root is removed to build it again from nothing)."""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import shutil
import stat
import subprocess
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401

#  made-up concepts, one per kit
CONCEPTS = {
    "appointments": {"problem": "Clients of our small massage studio cannot book an appointment outside opening hours.",
                     "domain": "enterprise",
                     "concept": "A studio offering sports massage and relaxation treatment sessions, booked by the client."},
    "catalogue_orders": {"problem": "Neighbours want to order fresh bread from our bakery the night before.",
                         "domain": "enterprise", "concept": "A bakery shop that takes orders for bread and cake boxes."},
    "courses": {"problem": "Adults returning to work want evening bookkeeping courses.", "domain": "education",
                "concept": ""},
    "intake_proposals": {"problem": "Small firms wait weeks for a quote for a new garden design.", "domain": "enterprise",
                         "concept": "We write a proposal for each client brief, with a fixed quote."},
    "requests_reports": {"problem": "Tenants in our block cannot report a repair when the office is shut.",
                         "domain": "enterprise",
                         "concept": "Residents report faults and request repairs; the caretaker works through them."},
}
SURFACES = ("website", "webapp", "mobile")


def _establish(client, kit, name=None):
    c = CONCEPTS[kit]
    body = {**c, "design": "", "commercialisation": "", "name": name or f"G116 {kit} {uuid.uuid4().hex[:6]}",
            "ship_output": False}
    if c["domain"] == "education":
        body["adult_learners_confirmed"] = True
    r = client.post("/api/v1/genesis/establish", json=body)
    assert r.status_code == 200, r.text[:400]
    return r.json()["vsb_id"]


def _build(client, vid, surfaces=SURFACES):
    for s in surfaces:
        r = client.post(f"/api/v1/vsb/{vid}/{s}")
        assert r.status_code == 200, (s, r.text[:400])
    r = client.post(f"/api/v1/vsb/{vid}/repo")
    assert r.status_code == 200, r.text[:600]
    return r.json()


def _root(vid):
    from agentic_core.api import vsb
    return vsb._REPO_STORE / vid


def _clone(m, dest):
    assert m["version_control"]["mechanism"] == "git" and shutil.which("git"), (
        "the repository was not committed with git here, so P5.4's clean clone cannot be made")
    r = subprocess.run(["git", "clone", "-q", m["repo_root"], str(dest)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[:300]
    return dest


def _box(monkeypatch, repo, work):
    from agentic_core.sandbox import namespace
    from agentic_core.vbs import entity_repo
    monkeypatch.setenv("WS_LOOP_WORKER", "on")
    a = namespace.availability()
    if not a["available"] or not shutil.which("node"):
        pytest.skip(f"the namespace box is not evaluable here: {a['why']}")
    work.mkdir(parents=True, exist_ok=True)
    return entity_repo.run_tests_in_box(repo, work)


def _writable_then_again(fn, path, exc):
    """shutil.rmtree's onexc: git writes its object files read-only and Windows refuses to delete a read-only file
    (WinError 5), so the file's read-only flag is cleared (never through a link) and the delete tried once more; a
    second refusal is raised, so nothing is left behind silently."""
    if os.path.islink(path):
        raise exc
    os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
    fn(path)


def _edit_record(vid, change):
    from agentic_core.api import vsb
    from agentic_core.config import atomic_write_json
    p = vsb._VSB_STORE / f"{vid}.json"
    rec = json.loads(p.read_text(encoding="utf-8"))
    change(rec)
    atomic_write_json(p, rec)


def _head(vid):
    return subprocess.run(["git", "-C", str(_root(vid)), "rev-parse", "HEAD"], capture_output=True, text=True).stdout


# ── FU-3194: the app's own tests, run from P5.4's clean clone in the box ──────────────────────────────────────────
def test_g116_fu3194_a_clean_clone_runs_the_apps_own_tests_in_the_box(client, tmp_path, monkeypatch):
    """ACCEPT (1). For each of the five kits an entity's three surfaces and its repository are generated; the
    repository is cloned with git into a clean folder (P5.4's clean clone) and its own tests are run there by the
    command the repository states, in the namespace box (network none, the clone read-only, an environment built
    from nothing). Each passes, with one workflow per kit on each app surface. A defect planted in a clone's kit
    script (the adults-only refusal removed) turns the same tests red, so they test the app. Off a worker the box
    refuses, and the tests are never run outside it."""
    from agentic_core.vbs import entity_repo
    for kit in CONCEPTS:
        vid = _establish(client, kit)
        m = _build(client, vid)
        clone = _clone(m, tmp_path / kit)
        for f in entity_repo.TEST_FILES:
            assert (clone / f).is_file(), (kit, f)
        assert json.loads((clone / "package.json").read_text(encoding="utf-8"))["scripts"]["test"] == \
            entity_repo.TEST_COMMAND
        assert m["build"]["tests"]["command"] == entity_repo.TEST_COMMAND
        r = _box(monkeypatch, clone, tmp_path / f"work-{kit}")
        assert r["passed"] and r["in_box"] and r["network"] == "none", (kit, r["stdout"][-1500:], r["stderr"][-800:])
        out = r["stdout"]
        for surface in ("webapp", "mobile"):
            assert re.search(rf"(?m)^ok \d+ - {surface}: one {kit} workflow is completed and survives a reload$", out), (
                kit, out[-1500:])
        assert r["counts"].get("pass", 0) >= 9 and r["counts"].get("fail") == 0, (kit, r["counts"])
        if kit == "courses":
            broken = tmp_path / "courses-broken"
            shutil.copytree(clone, broken, ignore=shutil.ignore_patterns(".git"))
            js = (broken / "webapp" / "kit.js").read_text(encoding="utf-8")
            planted = js.replace("if (!(box && box.checked === true))", "if (false)")
            assert planted != js, "the adults-only refusal was not found in the kit's script"
            (broken / "webapp" / "kit.js").write_text(planted, encoding="utf-8")
            rb = _box(monkeypatch, broken, tmp_path / "work-broken")
            assert not rb["passed"] and re.search(
                r"(?m)^not ok \d+ - webapp: one courses workflow is completed and survives a reload$", rb["stdout"]), (
                "the planted defect was not caught by the app's own workflow test", rb["stdout"][-1500:])
    monkeypatch.delenv("WS_LOOP_WORKER", raising=False)
    with pytest.raises(entity_repo.Refused) as e:
        entity_repo.run_tests_in_box(tmp_path / "courses", tmp_path / "work-off")
    assert "not evaluable here" in e.value.detail


# ── FU-3195: dependencies declared, pinned, and nothing third-party; a host in the SBOM refused ───────────────────
def test_g116_fu3195_the_repository_declares_no_dependency_and_a_host_or_component_in_the_sbom_is_refused(
        client, monkeypatch):
    """ACCEPT (3). The repository's package.json declares no dependency and no development dependency, pins the
    test runner's Node.js major (.node-version and engines agree), and sbom.json (CycloneDX) lists the app and no
    component, naming no host. A planted third-party component is refused 409 and nothing is written; so is a host
    in the SBOM (an entity named as a domain name), and the repository on disk is as it was."""
    from agentic_core.vbs import entity_repo
    vid = _establish(client, "catalogue_orders")
    m = _build(client, vid)
    root = _root(vid)
    pkg = json.loads((root / "package.json").read_text(encoding="utf-8"))
    assert pkg["dependencies"] == {} and pkg["devDependencies"] == {}, pkg
    assert pkg["engines"]["node"] == (root / ".node-version").read_text(encoding="utf-8").strip() + ".x"
    bom = json.loads((root / "sbom.json").read_text(encoding="utf-8"))
    assert bom["bomFormat"] == "CycloneDX" and bom["components"] == [] and "serialNumber" not in bom, bom
    assert bom["metadata"]["component"]["bom-ref"] == vid and "timestamp" not in bom["metadata"]
    assert not entity_repo.HOST.search(json.dumps(bom)) and not entity_repo.HOST.search(json.dumps(pkg))
    deps = (root / "DEPENDENCIES.md").read_text(encoding="utf-8")
    assert "Third-party components: none" in deps and entity_repo.TEST_COMMAND in deps, deps
    assert m["build"]["dependencies"] == {"components": 0, "hosts": 0, "sbom": "sbom.json"}

    before = {p: (root / p).read_bytes() for p in ("sbom.json", "README.md", "SHA256SUMS")}
    head = _head(vid)
    monkeypatch.setattr(entity_repo, "COMPONENTS", ({"type": "library", "name": "a-made-up-library",
                                                     "purl": "pkg:npm/a-made-up-library@1.0.0"},))
    r = client.post(f"/api/v1/vsb/{vid}/repo")
    assert r.status_code == 409 and "third-party component" in r.text, r.text[:300]
    monkeypatch.setattr(entity_repo, "COMPONENTS", ())
    hosted = _establish(client, "catalogue_orders", name="Bread at bakery" + "." + "example" + ".com")
    rh = client.post(f"/api/v1/vsb/{hosted}/repo")
    assert rh.status_code == 409 and "would name a host" in rh.text, rh.text[:300]
    assert not (_root(hosted) / "sbom.json").exists()
    with pytest.raises(entity_repo.Refused):
        entity_repo.refuse_hosts({"externalReferences": [{"url": "https" + "://" + "downloads.example" + ".org/lib.js"}]}, "sbom.json")
    assert {p: (root / p).read_bytes() for p in before} == before and _head(vid) == head


# ── FU-3196: the deploy notes, and terms the README does not invent ───────────────────────────────────────────────
def test_g116_fu3196_deploy_notes_serve_it_statically_and_say_it_is_not_hosted(client):
    """DEPLOY.md says how to serve the folder as static files, that it is not hosted by the platform, and names the
    platform's Google Cloud static hosting only as a plan, not done; it keeps no secret and asks for no account.
    The README lists the new files and names no licence (FU-1880). The manifest says which part each new file is,
    and the kit's script is a generated part of the app."""
    vid = _establish(client, "requests_reports")
    m = _build(client, vid)
    root = _root(vid)
    d = (root / "DEPLOY.md").read_text(encoding="utf-8")
    assert "not hosted by the platform" in d and "python3 -m http.server 8000" in d, d
    assert "No secret, no key and no account" in d and "That is a plan, not done" in d, d
    gc = [ln for ln in d.splitlines() if "Google Cloud" in ln]
    assert gc and all("plans to offer" in ln for ln in gc), gc
    assert not re.search(r"(?i)\b(?:is|was|has been) (?:deployed|hosted|published) (?:to|on|at)\b", d), d
    assert not re.search(r"(?i)(api[_-]?key|token|password)\s*[:=]", d)
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert "no licence has been chosen" in readme and not re.search(
        r"(?i)\b(MIT|Apache|GPL|BSD|licensed under|UNLICENSED)\b", readme), readme[-600:]
    for f in ("tests/", "DEPENDENCIES.md", "DEPLOY.md", "SHA256SUMS", "sbom.json"):
        assert f"`{f}`" in readme, f
    assert "license" not in json.loads((root / "package.json").read_text(encoding="utf-8"))
    parts = {p["path"]: p["part"] for p in m["parts"]}
    for f in ("DEPLOY.md", "DEPENDENCIES.md", "package.json", ".node-version", "sbom.json", "tests/app.test.mjs",
              "tests/repository.test.mjs"):
        assert parts[f] == "layout", (f, parts.get(f))
    assert parts["SHA256SUMS"] == "record" and parts["webapp/kit.js"] == "generated", parts


# ── FU-3197: reproducible bytes ───────────────────────────────────────────────────────────────────────────────────
def test_g116_fu3197_two_builds_of_one_entity_give_the_same_digest(client):
    """ACCEPT (2). The repository's SHA256SUMS lists the sha256 of every file but the records of a generation, each
    the bytes on disk; the build digest is its sha256. The same entity generated again gives the same digest, and
    so does a build from nothing (its repository folder and the platform's record of it removed in this test's own
    data root): every file listed is byte-identical."""
    from agentic_core.api import vsb
    from agentic_core.vbs import entity_repo
    vid = _establish(client, "courses")
    m1 = _build(client, vid)
    root = _root(vid)
    sums1 = (root / "SHA256SUMS").read_bytes()
    assert m1["build"]["digest"] == hashlib.sha256(sums1).hexdigest()
    rows = [ln.split("  ", 1) for ln in sums1.decode("utf-8").splitlines()]
    listed = [p for _, p in rows]
    assert listed == sorted(listed) and "manifest.json" not in listed and "SHA256SUMS" not in listed
    on_disk = sorted(p.relative_to(root).as_posix() for p in root.rglob("*")
                     if p.is_file() and ".git" not in p.relative_to(root).parts)
    assert listed == [p for p in on_disk if p not in entity_repo.BUILD_RECORDS], set(on_disk) ^ set(listed)
    for d, p in rows:
        assert hashlib.sha256((root / p).read_bytes()).hexdigest() == d, p
    files1 = {p: (root / p).read_bytes() for p in listed}

    m2 = _build(client, vid)
    assert m2["build"]["digest"] == m1["build"]["digest"], "a second build of the same entity gave another digest"

    shutil.rmtree(root, onexc=_writable_then_again)
    for kind in ("manifest", "website", "webapp", "mobile"):
        (vsb._REPO_STORE / f"{vid}.{kind}.json").unlink(missing_ok=True)
    m3 = _build(client, vid)
    assert m3["build"]["digest"] == m1["build"]["digest"], "a build from nothing gave another digest"
    assert {p: (root / p).read_bytes() for p in listed} == files1


# ── FU-3198: nothing of another entity's or the platform's own ────────────────────────────────────────────────────
def test_g116_fu3198_the_repository_carries_nothing_of_another_entity_or_of_the_platform(client):
    """Every file of two entities' repositories is scanned: no other entity's id, no folder of the platform's own
    (the repository's copies of the manifests name no repo_root), no home folder, email or network address. Another
    entity's id planted in one entity's record, or the platform's data root, or an email address, is refused 409
    naming the file and the kind, never the value, and nothing is committed."""
    from agentic_core import store_paths
    from agentic_core.vbs import entity_repo
    a = _establish(client, "appointments")
    b = _establish(client, "intake_proposals")
    ma, mb = _build(client, a), _build(client, b)
    for vid, other in ((a, b), (b, a)):
        texts = entity_repo.tree_texts(_root(vid))
        assert entity_repo.foreign(texts, vid, [other]) == [], entity_repo.foreign(texts, vid, [other])
        for p, t in texts.items():
            assert other not in t and str(store_paths.DATA_DIR) not in t, (vid, p)
    for f in ("manifest.json", "web/site.json", "webapp/app.json", "mobile/app.json"):
        assert "repo_root" not in json.loads((_root(a) / f).read_text(encoding="utf-8")), f
    assert ma["repo_root"] and mb["repo_root"]          # the platform's copy, and the response, keep it

    head = _head(a)
    for value, kind in ((b, "another entity's id"),
                        (f"{store_paths.DATA_DIR}/x", "a folder of the platform's own"),
                        ("someone" + "@" + "example" + ".org", "an email address"),
                        (".".join(("10", "20", "30", "40")), "a network address other than loopback")):
        plant = f"We can be found at {value} too."
        _edit_record(a, lambda r, plant=plant: r.update(challenge=plant))
        r = client.post(f"/api/v1/vsb/{a}/repo")
        assert r.status_code == 409, (plant, r.text[:300])
        det = r.json()["detail"]
        assert any(f["kind"].startswith(kind) for f in det["findings"]), (plant, det)
        assert "README.md" in [f["path"] for f in det["findings"]], det
        assert value not in json.dumps(det), "the refusal quoted the value it found"
        assert _head(a) == head, "a refused generation was committed"
    _edit_record(a, lambda r: r.update(challenge=CONCEPTS["appointments"]["problem"]))
    assert client.post(f"/api/v1/vsb/{a}/repo").status_code == 200



def test_g116_fu3198_a_failure_another_entity_had_in_the_window_is_not_carried_into_this_ones_repository(client):
    """PR 500 (Windows CI): the quality record each generation writes into its manifest read the platform's immune
    status whole, and that status names the hottest failing endpoint of the last five minutes - on a busy worker
    another entity's (compliance:vsb:<its id>), so the repository would carry that entity's id and was refused 409.
    The record now keeps the counts and names an endpoint only when it is this delivery's own; the scan still
    refuses another entity's id planted in the record (FU-3198 above)."""
    from agentic_core.organism.immune import immune
    from agentic_core.vbs import entity_repo
    a = _establish(client, "appointments")
    b = _establish(client, "intake_proposals")
    for _ in range(3):
        immune.record(f"compliance:vsb:{b}", "compliance_regression")
    assert immune.status()["hot_endpoint"] == f"compliance:vsb:{b}", "the condition was not set up"
    m = _build(client, a, surfaces=())
    texts = entity_repo.tree_texts(_root(a))
    assert entity_repo.foreign(texts, a, [b]) == [] and not any(b in t for t in texts.values())
    imm = m["quality_assurance"]["biomimetic"]["immune"]
    assert imm["hot_endpoint"] is None and imm["hot_endpoint_errors"] >= 3 and imm["errors_in_window"] >= 3, imm
    assert imm["endpoint_names_withheld"] >= 1, imm
    #  the scan itself is not weakened: the same id, put into the record, is still refused
    _edit_record(a, lambda r: r.update(challenge=f"see {b}"))
    r = client.post(f"/api/v1/vsb/{a}/repo")
    assert r.status_code == 409 and any(f["kind"] == "another entity's id" for f in r.json()["detail"]["findings"])

# ── G116 review 2 ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_g116_review2_an_adults_only_courses_apps_folder_carries_no_childrens_sentence_and_asks_no_age(client):
    """G116 review 2. G115b's reviews left a sentence offering a course to children out of an adults-only courses
    app's page, but the app's folders (webapp/, mobile/) also carry data.json, the record as the template app reads
    it, served with the page: it still held the founder's sentence naming children. The repository's app folders now
    carry none of it, and still ask no age (the learner ticks "I am 18 or over")."""
    from agentic_core.api import vsb
    vid = _establish(client, "courses")
    e = vsb._load_vsb(vid)
    e["genesis_blueprint"]["concept"] = "Evening bookkeeping courses. We also run maths tutoring for children aged 8 to 11."
    e["concept_source"] = "founder"
    vsb._save_vsb(e)
    _build(client, vid)
    root = _root(vid)
    for app in ("webapp", "mobile"):
        for p in sorted((root / app).rglob("*")):
            if p.is_file():
                t = p.read_text(encoding="utf-8", errors="replace")
                assert "tutoring for children" not in t and "aged 8" not in t, p.relative_to(root).as_posix()
        js = (root / app / "kit.js").read_text(encoding="utf-8")
        assert 'id="en-adult" type="checkbox"' in js and "en-age" not in js, app
        data = json.loads((root / app / "data.json").read_text(encoding="utf-8"))
        assert data["concept"] == "Evening bookkeeping courses.", data["concept"]


def test_g116_review2_an_ipv6_address_is_refused_like_any_other_network_address(client):
    """G116 review 2. foreign() refused an IPv4 address other than loopback but not an IPv6 one: a record naming
    one was committed into the entity's repository. It is refused 409 now, naming the file and the kind; loopback
    (::1) and times of day are not addresses."""
    from agentic_core.vbs import entity_repo
    assert entity_repo.foreign({"a.md": "Open 10:30:45 till late; ::1 is here; a::before {}"}, "x", []) == []
    vid = _establish(client, "appointments")
    _build(client, vid)
    head = _head(vid)
    value = ":".join(("2001", "db8", "", "7"))
    _edit_record(vid, lambda r: r.update(challenge=f"We can be found at {value} too."))
    r = client.post(f"/api/v1/vsb/{vid}/repo")
    assert r.status_code == 409, r.text[:300]
    det = r.json()["detail"]
    assert any(f["kind"] == "a network address other than loopback" for f in det["findings"]), det
    assert value not in json.dumps(det) and _head(vid) == head


# ── G116 landing (W3467) ──────────────────────────────────────────────────────────────────────────────────────────
def test_g116_landing_an_adults_only_courses_website_carries_no_childrens_sentence(client):
    """G116 landing. G115b's reviews and G116 review 2 left a sentence offering a course to children out of an
    adults-only courses entity's app pages and data.json, but the entity's WEBSITE (web/index.html, about.html,
    solution.html) still printed the founder's sentence. The website now leaves out what the apps leave out
    (kits.omit_left_out), and keeps the rest of the founder's words."""
    from agentic_core.api import vsb
    vid = _establish(client, "courses")
    e = vsb._load_vsb(vid)
    e["challenge"] = "Adults who missed bookkeeping at school. We also run maths tutoring for children aged 8 to 11."
    e["genesis_blueprint"]["concept"] = "Evening bookkeeping courses. We also run maths tutoring for children aged 8 to 11."
    e["concept_source"] = "founder"
    vsb._save_vsb(e)
    _build(client, vid, ("website",))
    root = _root(vid)
    pages = sorted((root / "web").rglob("*"))
    assert any(p.name == "about.html" for p in pages), [p.name for p in pages]
    seen = ""
    for p in pages:
        if p.is_file():
            t = p.read_text(encoding="utf-8", errors="replace")
            seen += t
            assert "tutoring for children" not in t and "aged 8" not in t, p.relative_to(root).as_posix()
    assert "Evening bookkeeping courses." in seen and "missed bookkeeping" in seen
    r = client.get(f"/api/v1/vsb/{vid}/website/page/about")
    assert r.status_code == 200 and "tutoring for children" not in r.text


def test_g171_a_commit_git_refused_is_said_as_refused(client, monkeypatch):
    """FU-3452 - git's own refusal, two ways, on the routes: a signer that is not there (git commit refuses) and a
    locked index (git add refuses). Each answered 200 with mechanism 'git' and the id of the commit before, or none.
    Now the answer carries no id and says which step refused, with no path of the server's; the next commit that git
    takes carries the files; and a generation with nothing to commit is not called refused."""
    assert shutil.which("git"), "this guard reads git's own refusals: git is needed"
    vid = _establish(client, "appointments")
    root = _root(vid)
    n = int(os.environ.get("GIT_CONFIG_COUNT") or 0)
    head = lambda: subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(root), capture_output=True,  # noqa: E731
                                  text=True, timeout=30).stdout.strip()[:12]
    with monkeypatch.context() as m:
        for i, (k, v) in enumerate((("commit.gpgsign", "true"), ("gpg.format", "openpgp"),
                                    ("gpg.program", "g171-no-such-signer"))):
            m.setenv(f"GIT_CONFIG_KEY_{n + i}", k)
            m.setenv(f"GIT_CONFIG_VALUE_{n + i}", v)
        m.setenv("GIT_CONFIG_COUNT", str(n + 3))
        r = client.post(f"/api/v1/vsb/{vid}/repo")
        assert r.status_code == 200, r.text[:400]
        first = r.json()["version_control"]
    assert (first["mechanism"], first["commit"], first["commits_total"], first["recorded"]) == ("git", None, 0, False), first
    assert "git refused this commit (git commit ended " in first["note"] and str(root) not in first["note"], first
    assert not (root / "versions.json").exists()

    made = client.post(f"/api/v1/vsb/{vid}/repo").json()["version_control"]
    assert made["commit"] and made["commit"] == head() and made["commits_total"] == 1, made
    assert "recorded" not in made and made["no_changes"] is False, made

    lock = root / ".git" / "index.lock"
    lock.write_bytes(b"")
    try:
        s = client.post(f"/api/v1/vsb/{vid}/repo/ship").json()
    finally:
        lock.unlink()
    held = s["version_control"]
    assert (held["commit"], held["recorded"], held["commits_total"]) == (None, False, 1), held
    assert "(git add ended " in held["note"] and str(root) not in held["note"], held
    assert head() == made["commit"], "the commit before is git's own, and is not answered as this one"

    from agentic_core.api import vsb
    assert vsb._commit_said(held) == {"commit": None, "commit_refused": held["note"]}
    assert vsb._commit_said(made) == {"commit": made["commit"]}
    taken = vsb._version_control_commit(root, vid, "g171", None)
    assert taken["commit"] == head() != made["commit"] and taken["commits_total"] == 2, taken
    same = vsb._version_control_commit(root, vid, "g171", None)
    assert same["no_changes"] is True and same["commit"] == taken["commit"] and "recorded" not in same, same
