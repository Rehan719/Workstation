"""G173 (merged round) - THE OWNER'S SITTING I OF 26 DECEMBER 2026, ACTS 1 TO 3, ENTERED.

ACT 1 (FU-3105): the Python package record is this lock's; every fixed entry says the move that was made, every open one its
reason and reachability; nothing is accepted for the Owner; a locked package with no licence says why, and stays unknown.
ACT 2 (FU-3423, P12.6): AE02's one run on a slot is kept as one run, with its seconds and its cap.
ACT 3 (FU-2954, P15.14): the two box tests skipped on the laptop are not counted as run there."""
from __future__ import annotations

import copy
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def _j(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _rows() -> dict:
    return {r["id"]: r for r in _j("docs/FOLLOWUPS.json")["items"]}


def _record():
    import dependency_audit as da
    return da, _j(da.RECORD), da.py_lock(ROOT / "poetry.lock")


# ── act 1 ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def done_problems(rec: dict) -> list:
    """A package of G137a's move whose fixed entry does not name the version the record saw and the one it moved to."""
    to = {e["package"]: e["after"] for e in rec["python_local_scan"]["packages"]}
    return [e["package"] for e in rec["python"]["entries"] if e["status"] == "fixed" and e["package"] in to
            and to[e["package"]] != e["installed"] and f"updated {e['installed']} -> {to[e['package']]} " not in e["done"]]


def test_g173_act1_each_entry_says_what_was_done_or_why_it_stays_and_nothing_is_accepted():
    da, rec, pk = _record()
    locked = {p["name"]: p["version"] for p in pk}
    py = rec["python"]
    assert da.python_problems(rec, pk) == [] and py["audited_on"] >= "2026-12-26"
    assert done_problems(rec) == []
    bad = copy.deepcopy(rec)
    next(e for e in bad["python"]["entries"] if e["package"] == "idna")["done"] = "updated 3.11 -> 3.12 in the lock"
    assert done_problems(bad) == ["idna"]
    for e in py["entries"]:
        #  the source states no severity, so none is claimed; the Owner accepted nothing at the sitting (a later dated
        #  acceptance by the Owner's command is dependency_audit.acceptance_problems' to judge)
        acc = e.get("owner_accepted")
        assert e["severity"] == "unknown" and (acc is None or acc["on"] > "2026-12-26"), e["package"]
    assert da.acceptance_problems(rec) == []
    for e in py["entries"]:
        if e["status"] == "open":
            assert locked[e["package"]] == e["installed"] and "no severity is stated" in e["reason"], e["package"]


def cited_line_problems(text: str) -> list:
    """Each `path.py:N` a reachability cites is a line of the tree that imports, decodes, encodes or names what is said."""
    out, seen = [], 0
    for path, n in re.findall(r"((?:[\w-]+/)+[\w-]+\.py):(\d+)", text):
        seen += 1
        p = next((q for q in (ROOT / path, ROOT / "agentic_core" / path) if q.is_file()), None)
        lines = p.read_text(encoding="utf-8").splitlines() if p else []
        line = lines[int(n) - 1] if int(n) <= len(lines) else ""
        if not re.search(r"(?:\bimport\b|jwt\.(?:de|en)code\b|_ALGORITHM\b)", line):
            out.append(f"{path}:{n}: {line.strip()[:80]!r}")
    return out if seen else ["no line is cited"]


def test_g173_act1_the_reachability_is_what_the_tree_shows():
    _da, rec, _pk = _record()
    by = {e["package"]: e for e in rec["python"]["entries"] if e["status"] == "open"}
    for n in {"ecdsa", "python-jose", "torch"} & set(by):
        assert cited_line_problems(by[n]["reachable"]) == [], (n, cited_line_problems(by[n]["reachable"]))
    assert cited_line_problems("agentic_core/auth/core.py:1") != []
    #  what each says is absent is absent
    for rx in (r"^\s*(import|from)\s+(ecdsa|setuptools|pkg_resources|pygments|black)\b", r"\bImageMath\b", r"torch\.jit"):
        r = subprocess.run(["git", "grep", "-lE", rx, "--", "agentic_core/*.py", "products/*.py", "scripts/*.py"], cwd=ROOT,
                           capture_output=True, text=True)
        assert r.returncode == 1 and not r.stdout, (rx, r.stdout, r.stderr)
    #  every decode in the product names one algorithm, so the python-jose words hold
    src = "".join((ROOT / "agentic_core" / f).read_text(encoding="utf-8") for f in (
        "auth/core.py", "auth/held_sign_in.py", "auth/outside_signin.py", "integrations/lti_launch.py"))
    calls = re.findall(r"jwt\.decode\([^)]*?algorithms=\[([^\]]*)\]", src, re.S)
    assert len(calls) == 4 and len(re.findall(r"jwt\.decode\(", src)) == 4 and not any("," in c for c in calls), calls
    others = subprocess.run(["git", "grep", "-lE", r"jwt\.decode\(", "--", "agentic_core/*.py"], cwd=ROOT,
                            capture_output=True, text=True).stdout.split()
    assert len(others) == 4, others


def test_g173_act1_a_locked_package_with_no_licence_says_why_and_stays_unknown():
    import capability_census as cc
    da, rec, pk = _record()
    assert da.licences_unread_problems(rec, pk) == []
    keys = sorted(rec[da.LICENCES_UNREAD]["packages"])
    rows = {r["id"]: r for r in cc.library_rows(ROOT)[0]}
    for k in keys:
        r = rows["library:pypi:" + k.rsplit("@", 1)[0]]
        assert r["licence_declared"] == "unknown" and "not taken as the licence here" in r["licence_basis"], k
    for cut, said in ((lambda d: d["packages"].pop(keys[0]), "no entry says why"),
                      (lambda d: d["packages"].update({"fastapi@0.0.0": {"why": "x"}}), "the lock does not hold it"),
                      (lambda d: d.update(about="read"), "not the Owner's")):
        bad = copy.deepcopy(rec)
        cut(bad[da.LICENCES_UNREAD])
        assert [p for p in da.licences_unread_problems(bad, pk) if said in p], said


def test_g173_act1_a_whole_licence_text_gives_the_classifiers_name():
    da, _rec, _pk = _record()
    info = {"license": "Copyright\n" + "words " * 60, "classifiers": ["License :: OSI Approved :: BSD License"]}
    py = da.build_python([{"name": "a", "version": "1", "runtime": True}], {"results": [{}]}, {"a@1": {"info": info}}, None,
                         "2026-12-26", "saved")
    assert py["licences"] == {"a@1": "BSD License"}
    info["classifiers"] = []
    py = da.build_python([{"name": "a", "version": "1", "runtime": True}], {"results": [{}]}, {"a@1": {"info": info}}, None,
                         "2026-12-26", "saved")
    assert py["licences"] == {}, "a whole licence text was kept as a name"


# ── act 2 ───────────────────────────────────────────────────────────────────────────────────────────────────────────
AE02 = "docs/lab_runs/env_AE02_lead_model_8_lab-env-d3c2511794.json"


def test_g173_act2_ae02s_one_run_is_kept_whole_and_said_as_one_run():
    run, env = _j(AE02), _j("docs/AGENT_ENVIRONMENTS.json")
    arm = run["arms"]["environments"]
    assert run["set_version"] == {"version": env["version"], "digest": env["digest"]}
    assert run["requests_signed"] is True and run["set_calibrated"] is True and run["model_slot"] == "lead_model_8"
    assert (arm["passing"], arm["denominator"], arm["of"], arm["not_finished"]) == (1, 1, 1, [])
    assert len(arm["not_run"]) == 11 and "AE02" not in arm["not_run"]
    m = arm["cases"][0]["measures"]
    cap = next(e for e in env["environments"] if e["id"] == "AE02")["caps"]["seconds"]
    assert m == {"seconds": 94.6, "cap_seconds": float(cap)} and m["seconds"] < cap
    #  one run with little to spare is said as that, in the row and in the item
    row = _rows()["FU-3423"]
    from agentic_core import plan_followups as pf
    item = pf._item_blocks(pf.delivery_plan_body((ROOT / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")))["P12.6"]
    for text in (row["note"], item):
        flat = " ".join(text.split())
        assert "94.6 s" in flat and "ONE run" in flat and "does not prove" in flat, flat[-400:]
    assert row["status"] == "done"
    cover = json.dumps(_j("docs/MODEL_COVERAGE.json"))
    assert AE02 in cover, "the coverage matrix does not count the run"


# ── act 3 ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g173_act3_a_skipped_box_test_is_not_counted_as_run_on_the_laptop():
    """The row closes only when its LEFT command's two tests ran there; until then the item is not marked."""
    from agentic_core import plan_followups as pf
    row = _rows()["FU-2954"]
    text = (ROOT / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
    done = {i["slot"]: i["done"] for i in pf.plan_items(text)}
    assert "20 passed, 0 failed, 2 skipped" in row["note"]
    if "2 passed on the laptop" not in row["note"]:
        assert row["status"] == "open" and not done["P15.14"]
        #  G183: a later round's dated words may follow the LEFT command, only while they say it is still to be run
        left, found, after = row["note"].partition("wanting 2 passed and none skipped.")
        assert found and "LEFT, one command" in left and (not after.strip() or after.rstrip().endswith("are still to be run.")), after
        assert "-k fu2622 -rs" in (ROOT / "docs/RESUME_ON_MY_MACHINE.md").read_text(encoding="utf-8")
    #  the two the note names are the file's own, and each drives or names the box
    src = (ROOT / "integration_tests/test_g72_mcp_sandbox.py").read_text(encoding="utf-8")
    names = re.findall(r"^def (test_fu2622_\w+)", src, re.M)
    assert len(names) == 2 and all(any(n.startswith(k) for n in names) for k in re.findall(r"test_fu2622_\w+", row["note"]))
