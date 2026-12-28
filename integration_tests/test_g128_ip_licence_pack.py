"""G128 (P18.16): the IP and licence-history inventory, the solicitor's pack (scripts/ip_licence_pack.py). One guard each:

  test_g128_current_     the tracked pack is what the records say now;
  test_g128_names_       no name, email, web address, pound figure or model id can stand in an output: each is planted;
  test_g128_boundary_    the licence change is found by git (a made-up history with its own ids), never typed;
  test_g128_census_      the third-party part is the licence census's, not worked out again;
  test_g128_records_     the vendored part is the protocol register's; the templates part is the generator's source;
  test_g128_outside_     every file kept from an outside word list, data set or publication is listed (FU-3773);
  test_g128_stale_       --check is red on each way the outputs go stale;
  test_g128_history_     the history is read by one bounded git command, and a clone without it is refused;
  test_g128_questions_   questions only: neutral, tied to a part, no answer given;
  test_g128_registered_  the files are where the registers expect them, and the script reaches no network.

Every history here but the project's own is made up under tmp. Nothing connects outward."""
from __future__ import annotations

import ast
import builtins
import copy
import hashlib
import importlib.util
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
SCRIPT = ROOT / "scripts" / "ip_licence_pack.py"
_spec = importlib.util.spec_from_file_location("_g128_ip_licence_pack", SCRIPT)
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)

#  a made-up person: the address is joined here so that no email stands in this file
PERSON = ("Averil Madeupname", "averil.madeup" + "@" + "post.nowhere")
HELPER = ("some-helper[bot]", "1+some-helper" + "@" + "users.nowhere")
BUILD = ("round", "round" + "@" + "localhost")
APACHE = "The stack is released under the Apache License, Version 2.0.\nCopyright A Business\n"
RESERVED = ("Copyright the owner. All rights reserved.\n\nVersions published before 2031-02-03 were released under the "
            "Apache License 2.0 and remain under it for those who obtained them.\n")


def _g(root, *args, who=PERSON, day="2031-01-01"):
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull,
           "GIT_AUTHOR_NAME": who[0], "GIT_AUTHOR_EMAIL": who[1], "GIT_COMMITTER_NAME": who[0],
           "GIT_COMMITTER_EMAIL": who[1], "GIT_AUTHOR_DATE": f"{day}T10:00:00+00:00",
           "GIT_COMMITTER_DATE": f"{day}T10:00:00+00:00"}
    r = subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=" + os.devnull, *args], cwd=root,
                       env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def _commit(root, message, who=PERSON, day="2031-01-01", **files):
    for name, text in files.items():
        (root / name).write_text(text, encoding="utf-8", newline="\n")
        _g(root, "add", name)
    _g(root, "commit", "--allow-empty", "-q", "-m", message, who=who, day=day)
    return _g(root, "rev-parse", "HEAD")


@pytest.fixture
def made(tmp_path):
    """A made-up project of seven commits: two before any LICENSE, two under the Apache one, the change, two after."""
    root = tmp_path / "made"
    for rel in (P.CENSUS, "docs/PROTOCOL_REGISTER.json", "docs/SOURCES.json", P.GENERATOR):      # G187: the texts it lists
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, root / rel)
    _g(root, "init", "-q")
    ids = [_commit(root, "one", day="2031-01-01", a="1"),
           _commit(root, f"two\n\nCo-Authored-By: {HELPER[0]} <{HELPER[1]}>", day="2031-01-02", a="2"),
           _commit(root, "three", day="2031-01-03", LICENSE=APACHE),
           _commit(root, f"four\n\nCo-authored-by: {PERSON[0]} <{PERSON[1]}>", who=HELPER, day="2031-01-04", b="1"),
           _commit(root, "five", day="2031-02-03", LICENSE=RESERVED),
           _commit(root, "six", who=BUILD, day="2031-02-04", b="2"),
           _commit(root, "seven", day="2031-02-05", c="1")]
    return root, ids


def _reads(root, **changed):
    """The census of a made-up project, changed and put back in place."""
    p = root / P.CENSUS
    d = json.loads(p.read_text(encoding="utf-8"))
    for f in changed.values():
        f(d)
    p.write_text(json.dumps(d), encoding="utf-8")


def _outputs(root):
    return {r: (root / r).read_bytes() if (root / r).exists() else None for r in (P.OUT_JSON, P.OUT_MD)}


# ── the tracked pack ────────────────────────────────────────────────────────────────────────────────────────────────
def test_g128_current_the_tracked_pack_is_what_the_records_say_now():
    bad, later = P.problems(ROOT)
    assert bad == [], "run: python scripts/ip_licence_pack.py --write"
    d = json.loads((ROOT / P.OUT_JSON).read_text(encoding="utf-8"))
    a = d["authorship"]
    assert a["commits"] == sum(g["count"] for g in a["groups"].values()) > 3000
    assert all(len(g["commits"]) == g["count"] for g in a["groups"].values())
    b = d["licence_boundary"]
    assert a["commits"] == b["before"]["count"] + b["after"]["count"] + b["neither"]["count"]
    assert b["date"] == b["day_stated_in_licence"] and b["days_agree"] is True
    assert isinstance(d["timing"]["full_run_seconds"], float), "how long a full run takes is recorded"


def test_g128_current_a_made_up_history_is_counted_right(made):
    root, ids = made
    d, _ = P.build(root)
    n = {k: g["commits"] for k, g in d["authorship"]["groups"].items() if g["count"]}
    cut = [i[:P.SHOWN] for i in ids]
    assert n == {"owner, with AI trailer": [cut[1]], "owner, no AI trailer": [cut[0], cut[2], cut[4], cut[6]],
                 "ai_or_bot, no AI trailer": [cut[3]], "local_build, no AI trailer": [cut[5]]}
    assert d["authorship"]["trailers"] == {P.AI: 1, "the Owner (trailer)": 1, "another co-author (trailer)": 0}


# ── nobody is named ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_g128_names_the_projects_own_history_gives_names_and_none_is_in_an_output():
    names = P.forbidden_names(P.read_history(ROOT, "HEAD"))
    assert sum("@" in n for n in names) >= 3 and sum("@" not in n for n in names) >= 1
    for rel in (P.OUT_JSON, P.OUT_MD):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert P.refusals(rel, text, names) == []
        for n in names:                                       # each one planted among the page's own lines is refused
            assert P.refusals(rel, f"{text[:400]}\n{n}\n{text[-400:]}", names), "a planted identity of the history stood"


@pytest.mark.parametrize("planted", [
    PERSON[0], PERSON[0].upper(), PERSON[0].split()[1], PERSON[1], "someone.else" + "@" + "post.nowhere",
    "https:" + "//somewhere.nowhere/x", "www" + ".somewhere.nowhere", "\u00a3" + "12", "192.0" + ".2.7",
    "claude" + "-opus-4-1"])
def test_g128_names_a_planted_one_is_refused_at_the_write_and_at_the_check(made, planted):
    root, _ = made
    P.write(root)
    assert P.problems(root)[0] == []
    before = _outputs(root)
    #  through a record the pack carries: the write refuses, naming the line and never the matched text
    _reads(root, lic=lambda d: d["supply_chain"]["licences"].update(basis=f"as said by {planted}"))
    with pytest.raises(P.Refused) as e:
        P.write(root)
    assert e.value.code == 1 and "nothing was written" in str(e.value) and planted.lower() not in str(e.value).lower()
    assert _outputs(root) == before
    #  by hand, in the page: the check is red for what it holds, not only for being stale
    page = root / P.OUT_MD
    page.write_text(page.read_text(encoding="utf-8") + f"\n{planted}\n", encoding="utf-8")
    assert [p for p in P.problems(root)[0] if p.startswith(P.OUT_MD + ":")]


def test_g128_names_a_surname_held_only_in_an_address_is_refused(made):
    root, _ = made
    _commit(root, "eight", who=("Handle77", "given.onlyinaddress" + "@" + "post.nowhere"), day="2031-02-10", e="1")
    names = P.forbidden_names(P.read_history(root, "HEAD"))
    for planted in ("Onlyinaddress", "given.onlyinaddress", "Handle77"):
        assert P.refusals(P.OUT_MD, f"as said by {planted} here", names), planted
    #  the project's own: each part of each person's address, planted in a page, is refused (never shown here)
    history = P.read_history(ROOT, "HEAD")
    parts = {p for c in history for n, e in (c["author"], c["committer"]) if P._kind((n, e)) is None and n != "GitHub"
             for p in re.findall(r"[^\W\d_]{4,}", e.split("@")[0])}
    names = P.forbidden_names(history)
    assert parts and all(P.refusals(P.OUT_MD, f"as said by {p} here", names) for p in parts), "a part of an address stood"


# ── the boundary ────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g128_boundary_is_found_by_git_in_a_history_with_its_own_ids(made):
    root, ids = made
    b = P.build(root)[0]["licence_boundary"]
    assert b["commit"] == ids[4] and b["date"] == "2031-02-03" == b["day_stated_in_licence"] and b["days_agree"]
    assert (b["before"]["count"], b["after"]["count"], b["neither"]["count"]) == (4, 3, 0)
    assert b["before_with_no_licence_file_yet"]["count"] == 2
    assert b["before"]["last"]["commit"] == ids[3][:P.SHOWN] and b["after"]["first"]["commit"] == ids[4][:P.SHOWN]
    f = b["files"]["whole tree"]
    assert (f["at_the_last_commit_before"], f["of_those_the_same_now"], f["of_those_changed_since"], f["added_since"]) \
        == (3, 1, 2, 1)


def test_g128_boundary_is_not_typed_in_the_script_and_the_real_one_changed_the_terms():
    d = json.loads((ROOT / P.OUT_JSON).read_text(encoding="utf-8"))["licence_boundary"]
    src = SCRIPT.read_text(encoding="utf-8")
    assert d["commit"][:7] not in src and d["date"] not in src and not re.search(r"\b[0-9a-f]{12,40}\b", src)
    said = [subprocess.run(["git", "show", f"{r}:LICENSE"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                           timeout=60).stdout for r in (d["commit"] + "^", d["commit"])]
    assert "Apache License" in said[0] and "All rights reserved" not in said[0] and "All rights reserved" in said[1]


def test_g128_boundary_a_line_of_work_beside_the_change_is_said_and_two_changes_are_reported(made):
    root, ids = made
    main = _g(root, "rev-parse", "--abbrev-ref", "HEAD")
    _g(root, "checkout", "-q", "-b", "side", ids[3])
    _commit(root, "beside", day="2031-02-06", d="1")
    _g(root, "checkout", "-q", main)
    _g(root, "merge", "-q", "--no-ff", "-m", "join", "side", day="2031-02-07")
    b = P.build(root)[0]["licence_boundary"]
    assert b["commit"] == ids[4] and b["neither"]["count"] == 1 and b["after"]["count"] == 4
    _commit(root, "back", day="2031-02-08", LICENSE=APACHE)
    _commit(root, "again", day="2031-02-09", LICENSE=RESERVED)
    b = P.build(root)[0]["licence_boundary"]                  # G146 (FU-3161): both, dated, and the day between them
    assert [(c["commit"], c["date"]) for c in b["changes"]] == [(ids[4], "2031-02-03"), (_g(root, "rev-parse", "HEAD"),
                                                                                          "2031-02-09")]
    assert [c["date"] for c in b["back_to_apache"]] == ["2031-02-08"] and "gave the Apache License again" in b["fact"]


# ── the census, reused ──────────────────────────────────────────────────────────────────────────────────────────────
def test_g128_census_the_third_party_part_is_the_censuss_own(made, monkeypatch):
    root, _ = made
    real = json.loads((ROOT / P.CENSUS).read_text(encoding="utf-8"))
    lib = [c for c in real["capabilities"] if c["kind"] == "library"]
    t = P.build(root)[0]["third_party"]                       # a project with no lock file at all: nothing to scan
    assert not (root / "poetry.lock").exists() and not (root / "package-lock.json").exists()
    assert t["packages"] == len(lib) and t["class_counts"] == real["supply_chain"]["licences"]["counts"]
    assert t["components"] == real["supply_chain"]["sbom"]["components"]

    def plant(d):
        row = copy.deepcopy(next(c for c in d["capabilities"] if c["kind"] == "library"))
        row.update(id="library:npm:only-in-the-census", licence_declared="Made-Up-1.0", licence_class="non_commercial",
                   ecosystem="npm", scope="runtime")
        d["capabilities"].append(row)
        d["supply_chain"]["licences"]["counts"]["npm"]["non_commercial"] = 41
        d["supply_chain"]["sbom"]["components"] = 4242
    _reads(root, lib=plant)
    t = P.build(root)[0]["third_party"]
    assert t["packages"] == len(lib) + 1 and t["components"] == 4242 and t["licence_words"]["Made-Up-1.0"] == 1
    assert t["class_counts"]["npm"]["non_commercial"] == 41
    assert "only-in-the-census" in [r["package"] for r in t["not_permissive_or_unknown"]]

    #  handed the census, it opens nothing and runs nothing
    def no(*a, **k):
        raise AssertionError("the third-party part read something of its own")
    with monkeypatch.context() as m:
        for owner, name in ((builtins, "open"), (pathlib.Path, "read_text"), (pathlib.Path, "read_bytes"),
                            (subprocess, "run")):
            m.setattr(owner, name, no)
        assert P.third_party(real)["packages"] == len(lib)


def test_g128_census_the_script_names_no_lock_and_an_empty_census_is_refused(made):
    strings = [n.value for n in ast.walk(ast.parse(SCRIPT.read_text(encoding="utf-8")))
               if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    assert not [s for s in strings if re.search(r"poetry\.lock|package-lock|node_modules|pyproject", s)]
    root, _ = made
    _reads(root, none=lambda d: d.update(capabilities=[]))
    with pytest.raises(P.Refused, match="examined nothing"):
        P.build(root)


# ── the protocol register and the generator ─────────────────────────────────────────────────────────────────────────
def test_g128_records_the_vendored_part_is_the_protocol_registers(made):
    root, _ = made
    reg = json.loads((ROOT / "docs/PROTOCOL_REGISTER.json").read_text(encoding="utf-8"))
    want = {(r["namespace"], f["path"], r["licence"], f["commit"], f["sha256"]) for r in reg["rows"]
            for f in r["schema_files"] if f["sha256"] and f["source_repo"] != "this repository"}
    got = json.loads((ROOT / P.OUT_JSON).read_text(encoding="utf-8"))["vendored"]
    assert want and {(f["protocol"], f["path"], f["licence"], f["source_commit"], f["sha256"]) for f in got["files"]} == want
    next(r for r in reg["rows"] if r["namespace"] == "AG_UI")["licence"] = "Made-Up-1.0"
    (root / "docs/PROTOCOL_REGISTER.json").write_text(json.dumps(reg), encoding="utf-8")
    assert P.build(root)[0]["vendored"]["by_licence"]["Made-Up-1.0"] == 1


def test_g128_records_the_templates_part_is_what_the_generator_writes(made):
    from agentic_core.api import vsb
    g = json.loads((ROOT / P.OUT_JSON).read_text(encoding="utf-8"))["templates"]
    assert g["statement"] == vsb._REPO_TERMS and g["statement_is_in"] == ["README.md"]
    assert g["licence_files_written"] == []
    wrote = vsb._build_repo_files({"vsb_id": "made-up-g128", "name": "Made up", "challenge": "made up"})
    assert set(wrote) - set(g["files"]) == set(), "a file the generator writes is not in the pack"
    assert [p for p, text in wrote.items() if vsb._REPO_TERMS in text] == g["statement_is_in"]
    root, _ = made
    src = (root / P.GENERATOR).read_text(encoding="utf-8")
    (root / P.GENERATOR).write_text(src.replace('    f["OUTPUTS.md"] =', '    f["LICENSE"] = "x"\n    f["OUTPUTS.md"] =', 1),
                                    encoding="utf-8")
    src = (root / P.GENERATOR).read_text(encoding="utf-8")
    (root / P.GENERATOR).write_text(src.replace('"No terms have been chosen for this', '"Made-up terms stand for this', 1),
                                    encoding="utf-8")
    t = P.build(root)[0]["templates"]                         # the generator's own words, as they stand now
    assert t["licence_files_written"] == ["LICENSE"] and "Made-up terms stand for this repository" in t["statement"]


def test_g128_outside_every_file_that_came_from_outside_is_listed_with_its_licence_and_source(made):
    """FU-3773: the WordNet terms the platform ships, and every other such file, by the file's own record of it."""
    v = json.loads((ROOT / P.OUT_JSON).read_text(encoding="utf-8"))["vendored"]
    rows = {r["file"]: r for r in v["outside_data"]["files"]}
    assert set(rows) == set(P.OUTSIDE), "a listed file is gone from the tree, or the pack is stale"
    word = rows["agentic_core/ai/kept_vocabulary.json"]
    held = json.loads((ROOT / word["file"]).read_text(encoding="utf-8"))["source"]
    assert word["source"] == held["name"] and "WordNet" in word["source"] and held["licence"][0] in word["licence"]
    assert word["goes_to"] == "the release image"
    assert "Princeton University" in " ".join(held["licence"]) and "All rights reserved" in " ".join(held["licence"])
    sample = rows["agentic_core/adapters/fixtures/processor_samples.json"]
    assert sample["licence"].startswith("MIT") and sample["goes_to"] == "the release image"
    assert "Open Government Licence v3.0" in rows["agentic_core/legal/nidirect_steps.json"]["licence"]
    for f in ("docs/SCIENCE_STATS_VALIDATION.json", "docs/owner_sitting1/stats_examples.json"):
        assert "CC BY-NC 4.0" in rows[f]["licence"] and "CC BY-NC-SA 4.0" in rows[f]["licence"], f
    #  the fonts, the schemas and the kept text stand in this pack's other tables, each named with the table
    other = {x["file"]: x for x in v["outside_data"]["listed_in_another_table"]}
    assert any(f.startswith("docs/quran/") for f in other) and any(f.endswith(".woff2") for f in other)
    assert {f["path"] for f in v["files"]} <= set(other)
    for r in rows.values():
        assert r["licence"] and r["source"] and hashlib.sha256((ROOT / r["file"]).read_bytes()).hexdigest() == r["sha256"]
    #  a file named as this project's own is there, and none is named twice
    assert not [f for f in P.NOT_OUTSIDE if not (ROOT / f).is_file()] and not set(P.NOT_OUTSIDE) & set(P.OUTSIDE)
    assert P.unlisted(ROOT, P._listed_elsewhere(*(json.loads((ROOT / P.OUT_JSON).read_text(encoding="utf-8"))[k]
                                                  for k in ("third_party", "vendored")))) == []
    #  a word list nobody listed, one that is not text, and a listed file that lost its licence: each is refused
    root, _ = made
    _commit(root, "words", **{"words.json": json.dumps({"from": "WordNet, Princeton University"})})
    with pytest.raises(P.Refused) as e:
        P.write(root)
    assert "words.json carries a licence's words" in str(e.value) and not (root / P.OUT_JSON).exists()
    (root / "words.json").write_bytes(b"\xff\xfe\x00")
    with pytest.raises(P.Refused) as e:
        P.write(root)
    assert "words.json is not text and is not listed" in str(e.value)
    #  W3549 review: each licence's word, short or whole, in a data file; and a document that ships, never one that does not
    for says in ("BSD licence", "GPL-3.0", "LGPL", "AGPL-3.0-only", "GNU General Public License", "ISC", "MPL-2.0",
                 "Mozilla Public License", "Apache-2.0", "Apache License", "Creative Commons Zero", "CC0", "CC BY 4.0",
                 "CC-BY-SA-4.0", "CC BY-NC 4.0", "ODbL", "Open Database License", "OGL v3", "OFL-1.1", "MIT"):
        (root / "words.json").write_text(json.dumps({"licence": says}), encoding="utf-8")
        with pytest.raises(P.Refused) as e:
            P.write(root)
        assert "words.json carries a licence's words" in str(e.value), says
    (root / "words.json").write_text("{}", encoding="utf-8")
    _commit(root, "a page", **{"Dockerfile": "FROM x\nCOPY docs ./docs\n", ".dockerignore": "\n",
                               "docs/page.md": "A table. CC BY 4.0.\n", "NOTES.md": "A table. CC BY 4.0.\n"})
    with pytest.raises(P.Refused) as e:
        P.write(root)
    assert "docs/page.md carries a licence's words" in str(e.value) and "NOTES.md" not in str(e.value)
    (root / "docs/page.md").write_text("A table.\n", encoding="utf-8")
    #  what is not read is said in the pack's own words
    basis = v["outside_data"]["basis"]
    for part in ("Markdown that does not ship", "program, page, style, script and settings files", "package locks",
                 "_archive/", "answer files", "names no licence"):
        assert part in basis and part in (ROOT / P.OUT_MD).read_text(encoding="utf-8"), part
    kept = root / word["file"]
    kept.parent.mkdir(parents=True, exist_ok=True)
    kept.write_text(json.dumps({"source": {"name": "a list"}}), encoding="utf-8")
    with pytest.raises(P.Refused) as e:
        P.write(root)
    assert "does not state its own source and licence" in str(e.value)
    kept.unlink()
    P.write(root)
    assert P.problems(root) == ([], 0)


# ── the check ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g128_stale_the_check_is_red_on_each_way_the_outputs_go_stale(made, monkeypatch, capsys):
    root, ids = made
    monkeypatch.setattr(P, "ROOT", root)
    assert P.main(["--write"]) == 0 and P.main(["--check"]) == 0 and P.main(["--check", "--at-head"]) == 0
    good, census = _outputs(root), (root / P.CENSUS).read_bytes()

    def back():
        for r, raw in good.items():
            (root / r).write_bytes(raw)
        (root / P.CENSUS).write_bytes(census)
    d = json.loads(good[P.OUT_JSON])
    d["timing"]["full_run_seconds"] = 99.9                    # another machine's time is not staleness
    (root / P.OUT_JSON).write_text(json.dumps(d), encoding="utf-8")
    assert P.problems(root)[0] == []
    for key in ("authorship", "licence_boundary", "third_party", "vendored", "templates", "questions", "about"):
        e = json.loads(good[P.OUT_JSON])
        e[key] = "changed by hand"
        (root / P.OUT_JSON).write_text(json.dumps(e), encoding="utf-8")
        assert f"{P.OUT_JSON}: {key} is stale" in P.problems(root)[0]
    back()
    (root / P.OUT_MD).write_bytes(good[P.OUT_MD] + b"one more line\n")
    assert P.problems(root)[0] == [f"{P.OUT_MD} is stale"]
    back()
    _reads(root, n=lambda c: c["supply_chain"]["sbom"].update(components=1))
    assert P.main(["--check"]) == 1 and "third_party is stale" in capsys.readouterr().out
    back()
    (root / "LICENSE").write_text(RESERVED + "And more.\n", encoding="utf-8")
    assert P.problems(root)[0] == ["LICENSE has changed since the commit the pack was read at"]
    _g(root, "checkout", "-q", "--", "LICENSE")
    _commit(root, "eight", day="2031-02-10", e="1")           # a later commit is said, and red only at the hand-over
    assert P.main(["--check"]) == 0 and "1 commit(s) are later" in capsys.readouterr().out
    assert P.main(["--check", "--at-head"]) == 1
    assert P.write(root)["as_of"]["commit"] == ids[6], "a write keeps the recorded commit unless it is moved"
    _g(root, "reset", "-q", "--hard", ids[5])                 # the commit it was read at is gone from the branch
    for r, raw in good.items():
        (root / r).write_bytes(raw)
    assert "not in this branch's history" in P.problems(root)[0][0]


def _deepen(root, n):
    """Append n made-up commits after the made-up history in one git fast-import stream (no LICENSE change among them):
    the history read is then thousands of commits long. Answers the commit count."""
    head = _g(root, "rev-parse", "HEAD")
    branch = _g(root, "symbolic-ref", "HEAD")
    lines = []
    for i in range(n):
        body = f"deep {i}".encode()
        lines.append(f"commit {branch}\nmark :{i + 1}\ncommitter {BUILD[0]} <{BUILD[1]}> {1928000000 + i * 60} +0000\n"
                     f"data {len(body)}\n".encode() + body + b"\n")
        lines.append((f"from {head}\n" if i == 0 else f"from :{i}\n").encode())
        data = f"{i}\n".encode()
        lines.append(f"M 100644 inline d.txt\ndata {len(data)}\n".encode() + data + b"\n")
    r = subprocess.run(["git", "fast-import", "--quiet"], cwd=root, input=b"".join(lines), capture_output=True,
                       timeout=120)
    assert r.returncode == 0, r.stderr
    _g(root, "reset", "-q", "--hard", branch)
    return int(_g(root, "rev-list", "--count", "HEAD"))


# ── the history ─────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g128_history_is_read_by_one_bounded_command_whatever_its_length(made, monkeypatch):
    root, _ = made
    calls, real = [], subprocess.run

    def seen(cmd, *a, **k):
        if cmd[0] == "git":
            calls.append((cmd, k))
        return real(cmd, *a, **k)
    monkeypatch.setattr(P.subprocess, "run", seen)
    P.build(root)
    small = len(calls)
    whole = [c for c, _k in calls if "log" in c and P.LICENCE_FILE not in c]
    assert len(whole) == 1 and [x for x in whole[0] if x.startswith("--max-count=")]
    assert all(k.get("timeout") for _c, k in calls)
    calls.clear()
    #  thousands of commits: not one command more. The long history is made up here (fast-import, one stream), so the
    #  leg holds in any clone CI makes: the project's own history may be shallow, or (a PR's merge ref) carry the
    #  licence change twice, and either is refused, which is the pack's honest answer and not a pass of this leg
    deep = _deepen(root, 3000)
    calls.clear()
    out, _ = P.build(root)
    assert len(calls) == small < 12
    assert out["licence_boundary"] and deep > 3000
    calls.clear()
    try:                                                      # the project's own history: built or refused, bounded
        P.build(ROOT)
        assert len(calls) == small
    except P.Refused:
        assert len(calls) <= small


def test_g128_history_a_shallow_clone_or_two_first_people_is_refused(made, tmp_path):
    root, _ = made
    _g(tmp_path, "clone", "-q", "--depth", "2", root.as_uri(), str(tmp_path / "shallow"))
    with pytest.raises(P.Refused, match="shallow") as e:
        P.build(tmp_path / "shallow")
    assert e.value.code == 2
    main = _g(root, "rev-parse", "--abbrev-ref", "HEAD")
    _g(root, "checkout", "-q", "--orphan", "other")
    _commit(root, "another beginning", who=("Second Madeupperson", "second" + "@" + "post.nowhere"), day="2031-03-01")
    _g(root, "merge", "-q", "--allow-unrelated-histories", "-X", "ours", "-m", "join", main)
    with pytest.raises(P.Refused, match="not one identity"):
        P.build(root)


def test_g128_history_a_partial_clone_is_refused_and_git_fetches_nothing(made, tmp_path):
    root, ids = made
    _g(root, "config", "uploadpack.allowFilter", "true")
    part = tmp_path / "partial"
    _g(tmp_path, "clone", "-q", "--no-checkout", "--filter=blob:none", root.as_uri(), str(part))

    def missing():
        return [x for x in _g(part, "rev-list", "--objects", "--all", "--missing=print").splitlines() if x[0] == "?"]
    before = missing()
    assert before, "the clone holds every object, so this guard would show nothing"
    with pytest.raises(P.Refused, match="examined nothing") as e:
        P.licence_changes(part, ids[-1], P.read_history(part, ids[-1]))
    assert e.value.code == 2 and missing() == before, "git reached the remote for an object"


# ── the questions ───────────────────────────────────────────────────────────────────────────────────────────────────
def test_g128_questions_are_asked_and_never_answered():
    d = json.loads((ROOT / P.OUT_JSON).read_text(encoding="utf-8"))
    qs = P.questions(d)                                       # as the generator asks them now, and as they are stored
    assert qs == d["questions"]
    assert {q["part"] for q in qs} == {"authorship", "licence_boundary", "third_party", "vendored", "templates"}
    leaning = re.compile(r"(?i)\b(?:we (?:think|believe|consider)|in our view|presumably|surely|clearly|likely|should be fine|"
                         r"the answer|recommend\w*|lawful|valid|enforceable|compliant)\b")
    for q in qs:
        assert set(q) == {"id", "part", "question"} and q["question"].endswith("?") and not leaning.search(q["question"])
    #  whether the change is effective is asked (part 2), so the page gives it as LICENSE's words, never as its own
    page = (ROOT / P.OUT_MD).read_text(encoding="utf-8")
    assert any("effective" in q["question"] for q in qs)
    part2 = page.split("## 2. The licence boundary", 1)[1].split("## 3.", 1)[0]
    says = [s for s in re.split(r"(?<=\.)\s+", part2) if re.search(r"(?i)all rights reserved|remain under", s)]
    assert says and all("LICENSE says" in s or "It also says" in s for s in says), says
    assert "Nothing here has been sent to anyone" in page and "not legal advice" in page
    tail = page.split("## 6. Questions for the solicitor", 1)[1].strip().splitlines()
    assert len([x for x in tail if re.match(r"\d+\. ", x)]) == len(qs)


# ── where the registers expect them ─────────────────────────────────────────────────────────────────────────────────
def test_g128_registered_and_reaches_no_network():
    globs = {r["glob"] for r in json.loads((ROOT / "docs/PROTECTED_PATHS.json").read_text(encoding="utf-8"))["paths"]}
    assert {"scripts/ip_licence_pack.py", P.OUT_JSON, P.OUT_MD} <= globs
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    names = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | \
            {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not names & {"socket", "ssl", "http", "urllib", "requests", "httpx", "smtplib", "ftplib", "aiohttp"}
    git = {n.args[1].value for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "_git"
           and len(n.args) > 1 and isinstance(n.args[1], ast.Constant)}
    #  CHANGED ON PURPOSE (W3549, FU-3773): ls-files too, a read, for the data files nobody listed
    assert git and git <= {"rev-parse", "log", "cat-file", "ls-tree", "rev-list", "ls-files"}, "git is only read"
