"""G133 (P18.21) - the archive classified: every tracked file under _archive/ has exactly one class, its live
references, its copies and its SHA-256; a personal file is named by its path only; nothing in the tree is changed.

The rules are driven on a small made-up repository; the committed report is held against the real tree once."""
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
A = "_archive/"
MAIL = b"someone.made.up" + b"@" + b"gmail.com"          # put together here, so this file holds no address


def _load(name):
    for p in (str(ROOT), str(ROOT / "scripts")):
        if p not in sys.path:
            sys.path.insert(0, p)
    spec = importlib.util.spec_from_file_location(f"_g133_{name}", ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def ac():
    return _load("archive_classify")


def _git(root, *args):
    r = subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                        "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args], capture_output=True)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    return r.stdout.decode("utf-8", "replace").strip()


WORK = b"def go(x):\n    y = x + 1\n    return y\n"
FILES = {
    #  the live tree
    "agentic_core/__init__.py": b"",
    "agentic_core/live.py": b'"""_archive/agentic_core/docstring_only.py is where this was."""\n'
                            b'from pathlib import Path\nBASE = Path("x") / "_archive"\n'
                            b'P = BASE / "agentic_core" / "read_at_run_time.py"\n'
                            b'SAID = "the old one is archived at _archive/agentic_core/in_a_message.py"\n',
    "agentic_core/wants.py": b"try:\n    from agentic_core.gone import thing\nexcept ImportError:\n    thing = None\n",
    "agentic_core/held_place.py": b"x = 1\n",
    "integration_tests/test_x.py": b'from pathlib import Path\nR = Path(".")\n\n\ndef test_a():\n'
                                   b'    for n in ("looped_a.py", "looped_b.py"):\n'
                                   b'        assert (R / "_archive" / "tools" / n).exists()\n',
    "scripts/keep.sh": b"# _archive/tools/only_a_comment.py\ncat _archive/tools/read_by_script.txt\n",
    "docs/a.md": b"See `_archive/agentic_core/in_a_document.py` and `_archive/old/pack/`, and "
                 b"`_archive/old/other/not_there.py`. The rest is under `_archive/old/` and `_archive/`.\n",
    "docs/live_copy.md": b"the same words, live\n",
    #  the archive
    A + "README.md": b"what was moved\n",
    A + "agentic_core/read_at_run_time.py": WORK + b"#1\n",
    A + "agentic_core/in_a_message.py": WORK + b"#2\n",
    A + "agentic_core/docstring_only.py": WORK + b"#3\n",
    A + "agentic_core/in_a_document.py": WORK + b"#4\n",
    A + "agentic_core/gone.py": WORK + b"#5\n",
    A + "agentic_core/held_place.py": WORK + b"#6\n",
    A + "agentic_core/working.py": WORK + b"#7\n",
    A + "agentic_core/hollow.py": b'def go():\n    """Says a lot."""\n    return {"score": 0.99}\n',
    A + "agentic_core/unparsable.py": b"def go(:\n",
    A + "agentic_core/dangling.py": b"import agentic_core.never_was\n" + WORK,
    A + "agentic_core/mock_ledger.py": WORK + b"#8\n",
    A + "agentic_core/empty_a.py": b"", A + "agentic_core/empty_b.py": b"",
    A + "agentic_core/torn.json": b"{not json",
    A + "tools/looped_a.py": WORK + b"#9\n", A + "tools/looped_b.py": WORK + b"#10\n",
    A + "tools/read_by_script.txt": b"words\n",
    A + "tools/only_a_comment.py": WORK + b"#11\n",
    A + "old/pack/one.txt": b"one\n", A + "old/other/two.txt": b"two\n",
    A + "old/copy of live.md": b"the same words, live\n",
    A + "old/a/first.txt": b"twice\n", A + "old/longer/second.txt": b"twice\n",
    A + "docs/background/notes \u00e9.txt": b"what a person wrote\n",
    A + "old/letter.txt": b"write to " + MAIL + b" about it\n",
    A + "old/CV 2020.docx": b"PK-made-up", A + "elsewhere/plain name.bin": b"PK-made-up",
}


@pytest.fixture()
def repo(tmp_path):
    root = tmp_path / "repo"
    for rel, data in FILES.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(data)
    _git(tmp_path, "init", "-q", str(root))
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "made up")
    return root


def _rows(report):
    return {f["path"][len(A):]: f for f in report["files"]}


def _write(ac, root):
    rep = ac.build(root)
    rep["measured"] = {"seconds": 0, "machine": "none"}
    ac.put(root, ac.OUT_JSON, ac.as_json(rep))
    ac.put(root, ac.OUT_MD, ac.as_md(rep))


def test_g133_each_rule_gives_its_class_and_every_file_has_one(ac, repo):
    rep = ac.classify(repo)
    got = {p: r["class"] for p, r in _rows(rep).items()}
    want = {
        "README.md": "superseded-and-unused",
        "agentic_core/read_at_run_time.py": "active-and-required",
        "agentic_core/in_a_message.py": "historical-but-referenced",
        "agentic_core/docstring_only.py": "historical-but-referenced",
        "agentic_core/in_a_document.py": "historical-but-referenced",
        "agentic_core/gone.py": "historical-but-referenced",
        "agentic_core/held_place.py": "superseded-and-unused",
        "agentic_core/working.py": "potentially-recoverable",
        "agentic_core/hollow.py": "superseded-and-unused",
        "agentic_core/unparsable.py": "broken-or-misleading",
        "agentic_core/dangling.py": "broken-or-misleading",
        "agentic_core/mock_ledger.py": "broken-or-misleading",
        "agentic_core/torn.json": "broken-or-misleading",
        "agentic_core/empty_a.py": "superseded-and-unused", "agentic_core/empty_b.py": "superseded-and-unused",
        "tools/looped_a.py": "active-and-required", "tools/looped_b.py": "active-and-required",
        "tools/read_by_script.txt": "active-and-required",
        "tools/only_a_comment.py": "historical-but-referenced",
        "old/pack/one.txt": "historical-but-referenced", "old/other/two.txt": "superseded-and-unused",
        "old/copy of live.md": "duplicate",
        "old/a/first.txt": "superseded-and-unused", "old/longer/second.txt": "duplicate",
        "docs/background/notes \u00e9.txt": "potentially-recoverable",
        "old/letter.txt": "personal-or-confidential", "old/CV 2020.docx": "personal-or-confidential",
        "elsewhere/plain name.bin": "personal-or-confidential",
    }
    assert got == want, {p: (got.get(p), want.get(p)) for p in set(got) | set(want) if got.get(p) != want.get(p)}
    assert set(got.values()) == set(ac.CLASSES), "a class has no case here"
    assert sum(rep["counts"].values()) == rep["files_total"] == len(rep["files"]) == len(want)
    assert [r["class"] for r in rep["rules"]] == list(ac.CLASSES) and all(r["rule"] for r in rep["rules"])
    rows = _rows(rep)
    assert rows["tools/looped_a.py"]["refs"] == {"read": {"test": ["integration_tests/test_x.py"]}}
    assert rows["agentic_core/gone.py"]["refs"] == {"module": {"runtime": ["agentic_core/wants.py"]}}
    assert rows["tools/read_by_script.txt"]["refs"] == {"read": {"script": ["scripts/keep.sh"]}}
    assert rep["reads_the_whole_archive"] == ["agentic_core/live.py"]


def test_g133_copies_are_found_by_content_within_the_archive_and_against_the_live_tree(ac, repo):
    rows = _rows(ac.classify(repo))
    for rel, r in rows.items():
        assert r["sha256"] == hashlib.sha256(FILES[A + rel]).hexdigest(), rel
    assert rows["old/copy of live.md"]["same_bytes"] == ["docs/live_copy.md"]
    assert rows["old/a/first.txt"]["same_bytes"] == [A + "old/longer/second.txt"]
    assert "same_bytes" not in rows["agentic_core/empty_a.py"], "two empty files are no copies of each other"


def test_g133_a_personal_file_is_named_by_its_path_only(ac, repo):
    rep = ac.build(repo)
    rep["measured"] = {"seconds": 0, "machine": "none"}
    mine = [r for r in rep["files"] if r["class"] == "personal-or-confidential"]
    assert len(mine) == 3
    for r in mine:
        assert set(r) == {"path", "class", "why", "sha256"} and r["why"] == "flagged; see the class's rule", r
    said = ac.as_json(rep) + ac.as_md(rep)
    assert MAIL not in said and b"someone.made.up" not in said and b"PK-made-up" not in said
    assert not [m for m in rep["dry_run_manifest"]["files"] if A + m["path"] in {r["path"] for r in mine}]
    #  every folder already kept private on the Owner's word is flagged by its path, whatever the file holds
    for folder in ac.pe.PRIVATE_FOLDERS:
        if folder.startswith(A):
            assert ac.personal_by_path(folder + ("" if folder.endswith(".py") else "x.txt")), folder


def test_g133_the_manifest_is_a_dry_run_of_what_nothing_live_names(ac, repo):
    #  a file moved into the archive: its original commit and path are where its bytes first were
    _git(repo, "mv", "agentic_core/held_place.py", A + "agentic_core/moved_here.py")
    _git(repo, "commit", "-qm", "moved")
    first = _git(repo, "rev-list", "--max-parents=0", "HEAD")
    rep = ac.build(repo)
    man = {m["path"]: m for m in rep["dry_run_manifest"]["files"]}
    assert set(man) == {p for p, r in _rows(rep).items() if r["class"] in ac.MOVABLE}
    assert set(ac.MOVABLE) == {"superseded-and-unused", "duplicate", "broken-or-misleading"}
    assert (man["agentic_core/moved_here.py"]["original_commit"], man["agentic_core/moved_here.py"]["original_path"]) \
        == (first, "agentic_core/held_place.py")
    for m in man.values():
        assert m["sha256"] == hashlib.sha256((repo / A / m["path"]).read_bytes()).hexdigest()
    #  a history cut short gives no commit rather than a wrong one
    (repo / ".git" / "shallow").write_text(_git(repo, "rev-parse", "HEAD") + "\n", encoding="utf-8")
    assert {m["original_commit"] for m in ac.build(repo)["dry_run_manifest"]["files"]} == {None}


CHILD = r'''
import json, os, shlex, sys
sys.path[:0] = [sys.argv[1], os.path.join(sys.argv[1], "scripts")]
import platform; platform.system(); platform.python_version()
import archive_classify as ac
import recovery_audit as ra
from pathlib import Path
ac.ROOT = ra.ROOT = Path(sys.argv[2])
seen = {"wrote": [], "changed": [], "git": []}
def hook(event, args):
    if event == "open":
        path, mode, flags = args
        if isinstance(path, int):
            return
        if (mode and set(mode) & set("wax+")) or (flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC):
            seen["wrote"].append(os.fsdecode(path))
    elif event in ("os.remove", "os.rename", "os.rmdir", "os.mkdir", "os.link", "os.symlink", "os.truncate", "os.chmod",
                   "os.chown", "os.utime") or event.startswith("shutil."):
        seen["changed"].append(event)
    elif event == "subprocess.Popen":
        argv = args[1]
        #  on Windows Popen audits the command line list2cmdline made of the list (one string), not the list: it is
        #  split back here, so the same guard reads the same argv on every OS
        if isinstance(argv, (str, bytes)):
            argv = [t[1:-1] if len(t) > 1 and t[0] == t[-1] == '"' else t
                    for t in shlex.split(os.fsdecode(argv), posix=False)]
        seen["git"].append([os.fsdecode(a) for a in argv])
    elif event == "os.system":
        seen["changed"].append(event)
sys.addaudithook(hook)
codes = [ac.main(a) for a in ([], ["--write"], ["--check"], ["--manifest"], [])]
sys.stderr.write("SEEN" + json.dumps([codes, seen]))
'''


def _snapshot(root):
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            st = p.lstat()
            out[p.relative_to(root).as_posix()] = (st.st_mode, st.st_mtime_ns, p.read_bytes())
    return out


def test_g133_nothing_in_the_tree_changes_and_only_the_two_outputs_are_opened_for_writing(ac, repo):
    (repo / A / "old" / "private word.txt").write_bytes(b"not tracked")
    before = _snapshot(repo)                             # git's own folder, its index among it, is in this too
    r = subprocess.run([sys.executable, "-B", "-c", CHILD, str(ROOT), str(repo)], capture_output=True, timeout=300)
    err = r.stderr.decode("utf-8", "replace")
    assert r.returncode == 0 and "SEEN" in err, err[-2000:]
    codes, seen = json.loads(err.split("SEEN", 1)[1])
    assert codes == [0, 0, 0, 0, 0], (codes, r.stdout[-1500:])
    outs = {ac.OUT_JSON, ac.OUT_MD}
    wrote = {Path(p).resolve() for p in seen["wrote"] if p != os.devnull}
    assert wrote == {(repo / o).resolve() for o in outs}, seen["wrote"]
    assert not seen["changed"], seen["changed"]
    verbs = set()
    for call in seen["git"]:
        rest = call[call.index("-C") + 2:]
        verbs.add(next(a for a in rest if not a.startswith("-")))
        assert call[0] == "git" and "--no-optional-locks" in call, ("a git call could refresh the index", call)
    assert verbs == {"ls-files", "cat-file", "log", "rev-parse"}, verbs
    after = _snapshot(repo)
    assert {p for p in set(before) | set(after) if before.get(p) != after.get(p)} == outs
    #  a file git does not track is counted, never named
    assert b"1 more under _archive/ are not tracked" in r.stdout
    assert b"private word" not in r.stdout + (repo / ac.OUT_JSON).read_bytes() + (repo / ac.OUT_MD).read_bytes()
    with pytest.raises(ac.Refused):
        ac.put(repo, A + "README.md", b"x")
    assert (repo / A / "README.md").read_bytes() == FILES[A + "README.md"]


def test_g133_a_run_is_bounded_each_blob_is_read_once_and_a_check_walks_no_history(ac, repo, monkeypatch):
    asked, walks, lists = [], [], []
    real_read, real_walk, real_git = ac.pe._blobs_read, ac.pe._attributed, ac._git
    monkeypatch.setattr(ac.pe, "_blobs_read", lambda root, ids: (asked.append(list(ids)), real_read(root, ids))[1])
    monkeypatch.setattr(ac.pe, "_attributed", lambda *a: (walks.append(1), real_walk(*a))[1])
    monkeypatch.setattr(ac, "_git", lambda root, *a: (lists.append(a[0]), real_git(root, *a))[1])
    _write(ac, repo)
    assert len(asked) == 2 and all(len(ids) == len(set(ids)) for ids in asked), "a blob was read more than once"
    assert len(walks) == 1 and lists.count("ls-files") <= 2, (walks, lists)
    walks.clear()
    assert ac.check(repo) == [] and not walks, "a check read the history for commits the manifest already gives"


def test_g133_the_check_goes_red_when_the_tree_or_an_output_moves(ac, repo):
    assert ac.check(repo) == [f"{ac.OUT_JSON} is missing or cannot be read"]
    _write(ac, repo)
    assert ac.check(repo) == []
    #  a live file comes to read an archived one
    (repo / "scripts" / "new.py").write_bytes(b'P = "_archive/agentic_core/working.py"\n')
    _git(repo, "add", "scripts/new.py")
    assert ac.check(repo) == [A + "agentic_core/working.py: recorded potentially-recoverable, now active-and-required"]
    _write(ac, repo)
    #  a file joins the archive, and one changes
    (repo / A / "new.txt").write_bytes(b"new\n")
    (repo / A / "old/other/two.txt").write_bytes(b"changed\n")
    _git(repo, "add", "-A", A)
    assert sorted(ac.check(repo)) == [A + "new.txt: not in the report", A + "old/other/two.txt: its row has changed"]
    _write(ac, repo)
    md = (repo / ac.OUT_MD).read_bytes()
    (repo / ac.OUT_MD).write_bytes(md.replace(b"Nothing was moved", b"All was moved"))
    assert ac.check(repo) == [f"{ac.OUT_MD} is not the rendering of {ac.OUT_JSON}"]


def test_g133_an_empty_archive_is_refused_not_passed(ac, tmp_path, monkeypatch, capsys):
    _git(tmp_path, "init", "-q", str(tmp_path))
    (tmp_path / "a.py").write_bytes(b"x = 1\n")
    _git(tmp_path, "add", "a.py")
    monkeypatch.setattr(ac, "ROOT", tmp_path)
    for how in ([], ["--write"], ["--manifest"]):
        assert ac.main(how) == 2 and "examined nothing" in capsys.readouterr().out
    assert not (tmp_path / "docs").exists()


def test_g133_a_long_file_read_in_pieces_is_read_as_a_whole_one_is(ac):
    #  the suite's one file is read in pieces; a piece cut inside a string is joined until it parses
    text = ('import os\nSUB = "tools"\n\n\ndef a():\n    s = """\ndef not_code():\n    pass\n"""\n'
            '    return "_archive/x/" + s\n\n\n@deco(\n    1,\n)\ndef b():\n    return os.path.join("_archive", SUB, "f.py")\n')
    got = ac.python_values(text)
    assert "_archive/tools/f.py" in got and any(s.startswith("_archive/x/") for s in got), got


def test_g133_the_recovery_audits_archived_part_searches_once_and_answers_the_same(monkeypatch):
    ra = _load("recovery_audit")
    live = "import alpha\nx = beta_two\nrun('v8.1', \"gamma-delta\")\nnot_alpha2 = 3\ngamma\nv8 1\n"
    words = {m.group() for m in re.finditer(r"\w+", live)}
    names = ["alpha", "beta", "beta_two", "alpha2", "v8.1", "v8.2", "gamma-delta", "delta-gamma", "gamma", "(1)", "\u00e9"]
    for n in names:
        assert ra._named(n, words, live) == bool(re.search(rf"\b{re.escape(n)}\b", live)), n
    #  an ordinary module name costs no search of the live text at all, and the finder asks this
    def searched(*_a, **_k):
        raise AssertionError("the whole live text was searched for one name")
    monkeypatch.setattr(ra.re, "search", searched)
    assert ra._named("alpha", words, live) and not ra._named("beta", words, live)
    monkeypatch.undo()
    asked = []
    monkeypatch.setattr(ra, "_named", lambda n, w, t: bool(asked.append(n)) or True)
    assert ra.find_archived_unreferenced(live) == [] and len(asked) > 1000


def test_g133_the_committed_report_is_what_the_tree_gives(ac):
    """The real archive, once: the check is green, every tracked file is there once with one known class, the original
    commits hold the bytes they are given for, and the time a full run took is recorded."""
    assert ac.check(ROOT) == []
    rep = ac.stored(ROOT)
    tracked = {p for p in ac.index(ROOT) if p.startswith(A)}
    paths = [f["path"] for f in rep["files"]]
    #  CHANGED ON PURPOSE (W3485): the floor was > 2000 while 2,648 files were archived; the Owner's act 9 of 2026-12-25
    #  (FU-3097) moved the 1,099 obsolete ones out (docs/ARCHIVE_MOVED.json) and 8 flagged ones left (FU-3115), leaving
    #  1,541. The floor still means what it meant: the real archive was read, not an empty or cut-short index.
    assert len(paths) == len(set(paths)) and set(paths) == tracked and len(tracked) > 1500
    assert all(f["class"] in ac.CLASSES and re.fullmatch(r"[0-9a-f]{64}", f["sha256"]) for f in rep["files"])
    held = [m for m in rep["dry_run_manifest"]["files"] if m["original_commit"]]
    assert held
    for m in held[::max(1, len(held) // 12)]:
        r = subprocess.run(["git", "-C", str(ROOT), "cat-file", "blob", f"{m['original_commit']}:{m['original_path']}"],
                           capture_output=True)
        if r.returncode == 0:                            # a history cut short does not hold the older commits
            assert hashlib.sha256(r.stdout).hexdigest() == m["sha256"], m["path"]
    assert 0 < rep["measured"]["seconds"] < 170, "slower than the audit part it was written beside"
    text = (ROOT / ac.OUT_MD).read_text(encoding="utf-8")
    assert f"took {rep['measured']['seconds']} seconds" in text and "Nothing was moved" in text
