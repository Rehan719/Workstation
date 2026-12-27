"""The archive, classified: every tracked file under _archive/ given exactly one class, with what still names it.

G133 (P18.21). `_archive/` holds what earlier rounds set aside. Nothing said, file by file, what may leave it. This
script says so, and it only reads: it moves, deletes, renames and rewrites nothing. The move to the sibling folder
"Workstation archived" is the Owner's act, after their decision; what this writes is a DRY RUN of it.

    python scripts/archive_classify.py              # the counts, from the tree as git's index holds it
    python scripts/archive_classify.py --write      # write the two outputs (and measure how long the reading took)
    python scripts/archive_classify.py --check      # exit 1 when either output is not what the tree gives now
    python scripts/archive_classify.py --manifest   # print the dry-run manifest (path, SHA-256, original commit) and
                                                    # the Owner's move command beside it; it runs neither

The outputs, and the only two files it ever opens for writing: docs/ARCHIVE_CLASSIFICATION.json and .md. The dry-run
manifest is the "dry_run_manifest" part of the first.

THE CLASSES are CLASSES below, in the order they are tried: the first rule that holds is the file's one class. What
else is true of it stays beside it in `facts`, so an order is never a loss.

HOW IT STAYS BOUNDED. Git's index is listed once and each distinct blob is read once, through one `git cat-file
--batch` (agentic_core/privacy_exposure.py's reader): files with the same bytes share a blob id, so a duplicate costs
nothing. The commit a file came from is kept in the manifest and read from history again only for a file it does not
hold yet. It reads the INDEX: `git add` a change before running this.

WHAT IT DOES NOT KNOW. A reference is a path, or a module's dotted name, written in a live file. A path put together
from parts that no literal gives is not seen (the files that read the whole archive are listed for that reason), and a
class is a reading of names, never a proof that a file is dead. Files git does not track are counted, never named.

A PERSONAL OR CONFIDENTIAL FILE IS NAMED BY ITS PATH ONLY. Its size, its facts and the shape that flagged it are left
out, here and in what is printed. The Owner's private marker list is not read, so that kind is NOT CHECKED here.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time
import warnings
from typing import Dict, Iterable, List, Optional, Set, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import recovery_audit as ra                              # noqa: E402  its reading of the archive is used, not repeated
from agentic_core import privacy_exposure as pe          # noqa: E402  the one screen, and the one blob reader

ARCH = "_archive/"
OUT_JSON = "docs/ARCHIVE_CLASSIFICATION.json"
OUT_MD = "docs/ARCHIVE_CLASSIFICATION.md"
#  what this round itself writes names archived files by design, so it is no reference to them
OWN = (OUT_JSON, OUT_MD, "scripts/archive_classify.py", "integration_tests/test_g133_archive_classified.py")

CLASSES: Dict[str, str] = {
    "personal-or-confidential":
        "flagged by its path: a folder kept private on the Owner's word, a document whose name says it is a personal "
        "paper, a folder of a person's own drafts or profiles, or a data store; or the privacy screen, or a shape for "
        "a private address or home folder, found something in it; or it holds the same bytes as such a file. A flag "
        "asks the Owner to look; it is not a finding",
    "active-and-required":
        "live code, a test, CI or a script holds its path (or its folder's, two or more levels below _archive/) as a "
        "value, so moving it may break that reader",
    "historical-but-referenced":
        "nothing live reads it, but a live document, comment, message, data file or import names its path, its folder "
        "or its module, so moving it leaves that reference pointing at nothing",
    "duplicate":
        "the same bytes (SHA-256) as a file in the live tree, or as another archived file that is the copy kept; an "
        "empty file is not a duplicate",
    "broken-or-misleading":
        "Python or JSON that does not parse, an import of this repository's own module that exists neither live nor "
        "archived, or a name or a recorded ruling that says it is a mock, a stub, a placeholder or a fixed answer",
    "potentially-recoverable":
        "code with working bodies whose place and name no live file holds, or source material a person wrote or "
        "gathered; recovering it is a person's decision",
    "superseded-and-unused":
        "everything else: a live file holds its place or name, or it is an old document, output, configuration, test "
        "or empty shell that nothing live names",
}
#  what the Owner's move would hold. A personal file is not here: it belongs in the Owner's private store, by their own
#  decision (scripts/move_to_private_store.py), and a file something live names stays where it is.
MOVABLE = ("superseded-and-unused", "duplicate", "broken-or-misleading")

#  flagged by path alone: folders of a person's own drafts, documents or profiles
PERSONAL_PATHS = ("_archive/ingest/Religion/sources/", "_archive/ingest/sources/docx/",
                  "_archive/ingest/sources/Religion/QuranEducation/teacher_cvs/")
STORE_SUFFIXES = (".db", ".sqlite", ".sqlite3")
#  a webmail address, and a home folder that names a person (each written so that it does not match itself)
PRIVATE_SHAPES = (
    re.compile(rb"(?i)[a-z0-9._%+-]+@(?:gmail|hotmail|outlook|yahoo|icloud|live|proton|protonmail)\.[a-z]{2,}"),
    re.compile(rb"(?i)(?:[a-z]:[\\/]+users[\\/]+|/home/|/users/)"
               rb"(?!(?:user|users|username|your|you|name|app|appuser|runner|ubuntu|root|node|me|public|default|shared|"
               rb"jules)\b)[a-z][a-z0-9._-]{2,}[\\/]"))

#  source material a person wrote or gathered: unreferenced, it is still not something a live file replaced
SOURCE_MATERIAL = ("_archive/docs/background/", "_archive/docs/background_text_files_sources/", "_archive/docs/archive/",
                   "_archive/ingest/")
SAYS_NOT_REAL = re.compile(r"(?i)(^|[^a-z])(mocks?|stubs?|placeholders?|fakes?|dummy|broken)([^a-z]|$)")
#  rulings already recorded in _archive/README.md: the file answers with a constant as if it were a finding
RECORDED_MISLEADING = {
    "_archive/agentic_core/reactor/science/cognitive_computing.py": "W2300: constants returned as findings",
    "_archive/products/capital_fund/adapters/institutional_banking.py": "W673: a fixed account answer",
    "_archive/products/capital_fund/adapters/mainnet_settlement.py": "W673: a fixed settlement answer",
}
CODE = (".py", ".ts", ".tsx", ".js", ".mjs", ".sh", ".ps1", ".sol", ".tla")
JS = (".ts", ".tsx", ".js", ".mjs", ".jsx")
HASH_COMMENTS = (".sh", ".ps1", ".yml", ".yaml", ".toml", ".cfg", ".ini", "Dockerfile")
PROSE = (".md", ".txt", ".html", ".css", ".json", ".jsonl", ".svg", ".gitignore", ".dockerignore", ".gitattributes")
TEXT = tuple(dict.fromkeys(CODE + JS + HASH_COMMENTS + PROSE + (".bat", "CODEOWNERS", ".githooks/pre-commit",
                                                                ".githooks/pre-push")))
#  the packages a dotted name may start with, as recovery_audit names them
PACKAGES = tuple(p.rstrip("/") for p in ra.PKG_PREFIXES)
DOTTED = re.compile(r"\b(?:%s)(?:\.[A-Za-z_]\w*)+" % "|".join(PACKAGES))
FROM_IMPORT = re.compile(r"\bfrom\s+((?:%s)(?:\.\w+)*)\s+import\s+(\([^)]*\)|[^\n#;]+)" % "|".join(PACKAGES))
UNKNOWN = "\0"
MANY = 400


class Refused(RuntimeError):
    """Nothing is classified, with the reason."""


# -- reading git, and nothing else --------------------------------------------------------------------------------------

def _git(root: pathlib.Path, *args: str) -> bytes:
    #  --no-optional-locks: a reader never refreshes the index file
    try:
        r = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], capture_output=True, timeout=300,
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        raise Refused(f"git {args[0]} could not be run ({type(e).__name__}), so nothing was classified") from None
    if r.returncode != 0:
        raise Refused(f"git {args[0]} could not read this tree, so nothing was classified")
    return r.stdout


def index(root: pathlib.Path) -> Dict[str, Tuple[str, str]]:
    """path -> (mode, blob id), from one reading of git's index."""
    out: Dict[str, Tuple[str, str]] = {}
    for rec in _git(root, "ls-files", "-s", "-z").split(b"\0"):
        if not rec:
            continue
        meta, path = rec.split(b"\t", 1)
        mode, blob, stage = meta.decode("ascii").split()
        if stage != "0":
            raise Refused("the index holds an unfinished merge, so nothing was classified")
        if mode != "160000":
            out[path.decode("utf-8", "surrogateescape")] = (mode, blob)
    return out


def untracked(root: pathlib.Path) -> int:
    """How many files under _archive/ git does not track (ignored ones among them). Counted, never named."""
    return len([p for p in _git(root, "ls-files", "-o", "-z", "--", ARCH).split(b"\0") if p])


def blobs(root: pathlib.Path, ids: Iterable[str]):
    """(blob id, its bytes) for each distinct id, read once."""
    try:
        for blob, data, size in pe._blobs_read(root, sorted(set(ids))):
            if len(data) != size:
                raise Refused(f"blob {blob[:12]} is larger than {pe.MAX_BYTES} bytes and was not read whole")
            yield blob, data
    except Refused:
        raise
    except RuntimeError:
        raise Refused("git could not read every blob, so nothing was classified") from None


# -- the paths a text names ---------------------------------------------------------------------------------------------

class Archive:
    """The archived paths and folders, and the modules they were."""

    def __init__(self, paths: Iterable[str]):
        self.files: Set[str] = set(paths)
        self.folders: Dict[str, List[str]] = {}
        self.modules: Dict[str, List[str]] = {}
        for p in sorted(self.files):
            parts = p.split("/")
            for i in range(1, len(parts)):
                self.folders.setdefault("/".join(parts[:i]), []).append(p)
            if p.endswith(".py"):
                for name in modules_of(p):
                    self.modules.setdefault(name, []).append(p)
        self.longest = max((len(p) for p in self.files), default=0)

    def named(self, text: str) -> Set[Tuple[str, int]]:
        """(path or folder, where) for each archived place TEXT names. A folder counts only two or more levels below
        _archive/, and only when the text stops there or goes on with a wildcard: a path that is not in the archive is
        no reference to the folder it would have been in."""
        out: Set[Tuple[str, int]] = set()
        at = text.find(ARCH)
        while at >= 0:
            seg = text[at:at + self.longest + 1].split("\n", 1)[0]
            for j in range(len(seg), len(ARCH), -1):
                got, after = seg[:j], seg[j:j + 1]
                if after and re.match(r"[\w-]", after) and got[-1] != "/":
                    continue
                if got in self.files:
                    out.add((got, at))
                    break
                folder = got.rstrip("/")
                if folder in self.folders:
                    more = seg[len(folder):]
                    if folder.count("/") >= 2 and not re.match(r"/+[\w.-]", more):
                        out.add((folder, at))
                    break
            at = text.find(ARCH, at + 1)
        return out


def modules_of(path: str) -> List[str]:
    """The dotted names a Python file answers to: from each folder in its path that is one of PACKAGES."""
    parts = path[:-3].split("/")
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return [".".join(parts[i:]) for i, part in enumerate(parts) if part in PACKAGES]


def _where(path: str) -> str:
    name = path.rsplit("/", 1)[-1]
    if path.startswith(("integration_tests/", "fixtures/")) or ".test." in name or name.startswith("test_"):
        return "test"
    if path.startswith((".github/", ".githooks/", "deploy/")) or name.startswith(("Dockerfile", "docker-compose")) \
            or name == "render.yaml":
        return "ci"
    if path.startswith("scripts/"):
        return "script"
    if path.startswith("docs/") or name.endswith(".md"):
        return "docs"
    if path.startswith(("agentic_core/", "apps/", "packages/", "products/")):
        return "runtime"
    return "config"


# -- the values a Python file puts together -----------------------------------------------------------------------------

class _Values:
    """The strings one top-level statement of a Python file can put together from its literals: constants, `/`, `+`,
    f-strings, join and Path calls, and names bound to any of them, loops over literal lists included."""

    def __init__(self, shared: Dict[str, List[ast.AST]], node: ast.AST):
        self.names: Dict[str, List[ast.AST]] = {k: list(v) for k, v in shared.items()}
        bind(node, self.names)
        self.open: Set[str] = set()

    def of(self, n: Optional[ast.AST]) -> Optional[List[str]]:
        if isinstance(n, ast.Constant):
            return [n.value.replace("\\", "/")] if isinstance(n.value, str) else None
        if isinstance(n, ast.Name):
            if n.id in self.open or n.id not in self.names:
                return None
            self.open.add(n.id)
            try:
                got = [s for e in self.names[n.id][:MANY] for s in (self.of(e) or [])]
            finally:
                self.open.discard(n.id)
            return list(dict.fromkeys(got))[:MANY] or None
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Div, ast.Add)):
            return self._put([n.left, n.right], "/" if isinstance(n.op, ast.Div) else "")
        if isinstance(n, ast.JoinedStr):
            return self._put([v.value if isinstance(v, ast.FormattedValue) else v for v in n.values], "")
        if isinstance(n, ast.Call):
            name = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
            if name == "joinpath" and isinstance(n.func, ast.Attribute):
                return self._put([n.func.value, *n.args], "/")
            if name == "join" and len(n.args) > 1 or name in ("Path", "PurePosixPath", "PurePath") and n.args:
                return self._put(list(n.args), "/")
            if name in ("str", "as_posix", "resolve") and (n.args or isinstance(n.func, ast.Attribute)):
                return self.of(n.args[0] if n.args else n.func.value)
        return None

    def _put(self, parts: List[ast.AST], sep: str) -> Optional[List[str]]:
        got = [self.of(p) for p in parts]
        if all(g is None for g in got):
            return None
        out = [""]
        for i, g in enumerate(got):
            out = [(a + sep if i else a) + b for a in out for b in (g or [UNKNOWN])][:MANY]
        return out


def bind(node: ast.AST, names: Dict[str, List[ast.AST]]) -> None:
    """What each name in NODE may stand for, by assignment or by a loop over a literal list, added to NAMES."""
    def one(target: ast.AST, value: ast.AST) -> None:
        if isinstance(target, ast.Name):
            names.setdefault(target.id, []).append(value)
        elif isinstance(target, (ast.Tuple, ast.List)) and isinstance(value, (ast.Tuple, ast.List)):
            for t, v in zip(target.elts, value.elts):
                one(t, v)

    def each(target: ast.AST, it: ast.AST) -> None:
        if isinstance(it, ast.Call) and getattr(it.func, "attr", "") == "items" and isinstance(it.func.value, ast.Dict):
            for k, v in zip(it.func.value.keys, it.func.value.values):
                if k is not None:
                    one(target, ast.Tuple(elts=[k, v]))
        elif isinstance(it, ast.Name):
            for v in names.get(it.id, [])[:4]:
                if not isinstance(v, ast.Name):
                    each(target, v)
        else:
            for v in (it.keys if isinstance(it, ast.Dict) else getattr(it, "elts", None) or []):
                if v is not None:
                    one(target, v)

    loops = []
    for n in ast.walk(node):
        if isinstance(n, ast.Assign):
            for t in n.targets:
                one(t, n.value)
        elif isinstance(n, (ast.AnnAssign, ast.NamedExpr)) and n.value is not None:
            one(n.target, n.value)
        elif isinstance(n, (ast.For, ast.AsyncFor, ast.comprehension)):
            loops.append((n.target, n.iter))
    for t, it in loops:
        each(t, it)


def _parsed(text: str) -> Optional[ast.Module]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return ast.parse(text)
    except (SyntaxError, ValueError, RecursionError):
        return None


def _pieces(text: str) -> List[str]:
    """TEXT cut before each function or class at the left edge, its decorators with it."""
    out: List[List[str]] = [[]]
    held = False                                 # the piece so far is only decorators
    for ln in text.split("\n"):
        if re.match(r"(@|def |async def |class )", ln):
            if not held:
                out.append([])
            held = ln[0] == "@"
        out[-1].append(ln)
    return ["\n".join(p) for p in out if p]


def python_values(text: str) -> List[str]:
    """Every string holding "_archive" that the file's code can put together, docstrings left out.

    The suite's one file is over ten megabytes, so only the pieces that matter are parsed: one that says _archive,
    assigns a name at the left edge, or uses a name whose value holds _archive. A piece that does not parse by itself
    was cut inside a string: it is joined to the pieces after it until it does, and failing that the whole file is
    parsed."""
    cut, pieces, trees = _pieces(text), [], {}
    assigns = re.compile(r"(?m)^\w+\s*(?::[^=\n]+)?=[^=]")
    while cut:
        piece = cut.pop(0)
        if "_archive" in piece or assigns.search(piece):
            tree, more = _parsed(piece), 0
            while tree is None and more < min(len(cut), 40):
                more += 1
                tree = _parsed("\n".join([piece, *cut[:more]]))
            if tree is None:
                pieces, trees = [text], {0: _parsed(text)}
                if trees[0] is None:
                    return []
                break
            piece, cut = "\n".join([piece, *cut[:more]]), cut[more:]
            trees[len(pieces)] = tree
        pieces.append(piece)
    found: List[str] = []
    shared: Dict[str, List[ast.AST]] = {}
    for i in sorted(trees):
        for st in trees[i].body:
            if isinstance(st, (ast.Assign, ast.AnnAssign)):
                bind(st, shared)
    carriers = [k for k in shared if any("_archive" in ast.dump(e) for e in shared[k])]
    wanted = re.compile("|".join(["_archive"] + [rf"\b{re.escape(k)}\b" for k in carriers]))
    for i, piece in enumerate(pieces):
        if not wanted.search(piece):
            continue
        tree = trees.get(i) or _parsed(piece)
        lines = piece.split("\n")
        for st in tree.body if tree else []:
            first = min([st.lineno] + [d.lineno for d in getattr(st, "decorator_list", [])])
            if wanted.search("\n".join(lines[first - 1:st.end_lineno])):
                found += _said(st, _Values(shared, st))
    return list(dict.fromkeys(found))


def _said(st: ast.stmt, values: _Values) -> List[str]:
    """The strings holding "_archive" that one top-level statement puts together, its docstrings left out."""
    found: List[str] = []
    docs = {id(n.body[0].value) for n in ast.walk(st)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body
            and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    if isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant):
        docs.add(id(st.value))
    todo: List[ast.AST] = [st]
    while todo:
        n = todo.pop()
        if id(n) in docs:
            continue
        if isinstance(n, (ast.BinOp, ast.Call, ast.JoinedStr, ast.Constant, ast.Name)):
            got = values.of(n)
            if got is not None:
                found += [s for s in got if "_archive" in s]
                if not isinstance(n, ast.Call):
                    continue
        todo.extend(ast.iter_child_nodes(n))
    return found


def reads_and_mentions(path: str, text: str, arch: Archive) -> Tuple[Set[str], Set[str], bool]:
    """(places the live file at PATH holds as a value, places it only mentions, whether it names the whole archive)."""
    mentions = {p for p, _ in arch.named(text)}
    reads: Set[str] = set()
    whole = False
    name = path.rsplit("/", 1)[-1]
    if name.endswith(".py"):
        for s in python_values(text):
            hits = arch.named(s)
            #  a path after a space is a word in a sentence, not the string's value
            reads |= {p for p, at in hits if not re.search(r"\s", s[:at])}
            mentions |= {p for p, _ in hits}
            whole = whole or bool(re.search(r"(^|[/\0:])_archive/?(\*.*)?$", s))
    elif name.endswith(JS):
        code = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
        code = "\n".join(re.sub(r"(^|\s)//.*$", "", ln) for ln in code.split("\n"))
        reads = {p for p, at in arch.named(code) if at and code[at - 1] in "'\"`/"}
    elif name.endswith(HASH_COMMENTS) or path.startswith(".githooks/"):
        code = "\n".join(re.sub(r"(^|\s)#.*$", "", ln) for ln in text.split("\n"))
        reads = {p for p, _ in arch.named(code)}
    return reads, mentions - reads, whole


def modules_named(text: str, live: Set[str], arch: Archive) -> Set[str]:
    """Archived files whose module a live Python file names by its dotted name while no live file answers to it."""
    names = set(DOTTED.findall(text))
    for base, what in FROM_IMPORT.findall(text):
        names |= {f"{base}.{w.split(' as ')[0].strip()}" for w in what.strip("()").split(",")}
    out: Set[str] = set()
    for name in names:
        while "." in name and name not in live:
            if name in arch.modules:
                out |= set(arch.modules[name])
                break
            name = name.rsplit(".", 1)[0]
    return out


# -- what one archived file is ------------------------------------------------------------------------------------------

def personal_by_path(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    if path.startswith(PERSONAL_PATHS) or path.lower().endswith(STORE_SUFFIXES):
        return True
    return bool(pe.scan_one(path, b"")) or (
        not path.endswith(CODE) and bool(pe.PERSONAL_NAME.search(name) or pe.CHILD_DOCUMENT.search(name)))


def personal_by_content(data: bytes) -> bool:
    #  the path is left out on purpose: this answers for the bytes, wherever they lie
    return bool(pe.scan_one("", data)) or any(rx.search(data) for rx in PRIVATE_SHAPES)


def is_test(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    return bool(re.search(r"/tests?(-\w+)?/", path) or name.startswith("test_") or name == "conftest.py"
                or ".test." in name)


def _works(fn: ast.AST) -> bool:
    """A function that does something: more than a docstring, pass, a refusal or one constant answer."""
    for st in fn.body:
        if isinstance(st, (ast.Pass, ast.Raise)) or isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant):
            continue
        if isinstance(st, ast.Return):
            try:
                if st.value is not None:
                    ast.literal_eval(st.value)
                continue
            except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
                return True
        return True
    return False


def read_one(path: str, data: bytes, known: Set[str]) -> Dict:
    """What the bytes of one archived file say about it: {broken: [...], hollow: bool}."""
    broken: List[str] = []
    hollow = not data.strip()
    if path.endswith(".json") and not hollow:
        try:
            json.loads(data.decode("utf-8-sig"))
        except (ValueError, RecursionError):
            broken.append("does not parse as JSON")
    if path.endswith(".py") and not hollow:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                tree = ast.parse(data)
        except (SyntaxError, ValueError, RecursionError):
            return {"broken": ["does not parse as Python"], "hollow": False}
        missing = set()
        for n in ast.walk(tree):
            mods = [a.name for a in n.names] if isinstance(n, ast.Import) else (
                [n.module] if isinstance(n, ast.ImportFrom) and n.module and not n.level else [])
            missing |= {m for m in mods if m.split(".")[0] in PACKAGES and m not in known}
        broken += [f"imports {m}, which is neither live nor archived" for m in sorted(missing)]
        hollow = not any(_works(n) for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)))
    return {"broken": broken, "hollow": hollow}


def successor(path: str, live_places: Iterable[str], live_names: Dict[str, List[str]]) -> Optional[str]:
    """The live file that holds this one's place, or its name when the name is one of its own."""
    parts = path.split("/")
    for i in range(1, len(parts) - 1):
        if "/".join(parts[i:]) in live_places:
            return "/".join(parts[i:])
    name = parts[-1]
    stem = name.rsplit(".", 1)[0]
    if ("_" in stem.strip("_") or len(stem) >= 12) and path.endswith(CODE):
        return min(live_names.get(name, []), key=lambda p: (len(p), p), default=None)
    return None


def _with_parents(modules: Set[str]) -> Set[str]:
    #  a folder with no __init__.py is importable too
    return modules | {".".join(m.split(".")[:i]) for m in modules for i in range(1, m.count(".") + 1)}


def _placed(paths: Iterable[str]) -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = {}
    for p in sorted(paths):
        out.setdefault(_where(p), []).append(p)
    return dict(sorted(out.items()))


def references(root: pathlib.Path, live: Dict[str, Tuple[str, str]], arch: Archive,
               live_modules: Set[str]) -> Tuple[Dict[str, Dict[str, Set[str]]], Set[str]]:
    """archived path -> {read | mention | module: the live files}, and the live files that name the whole archive."""
    refs: Dict[str, Dict[str, Set[str]]] = {p: {} for p in arch.files}
    whole: Set[str] = set()
    readable: Dict[str, List[str]] = {}
    for p, (mode, blob) in live.items():
        if mode != "120000" and p not in OWN and p.endswith(TEXT):
            readable.setdefault(blob, []).append(p)
    for blob, data in blobs(root, readable):
        archive_said = b"_archive" in data
        if not archive_said and not any(pkg.encode() in data for pkg in PACKAGES):
            continue
        text = data.decode("utf-8", "replace")
        for p in readable[blob]:
            if archive_said:
                reads, mentions, all_of_it = reads_and_mentions(p, text, arch)
                if all_of_it:
                    whole.add(p)
                for kind, places in (("read", reads), ("mention", mentions)):
                    for place in places:
                        for f in ([place] if place in arch.files else arch.folders[place]):
                            refs[f].setdefault(kind, set()).add(p)
            if p.endswith(".py"):
                for f in modules_named(text, live_modules, arch):
                    refs[f].setdefault("module", set()).add(p)
    return refs, whole


def classify(root: pathlib.Path) -> Dict:
    """The whole report but what was measured and the original commits."""
    idx = index(root)
    archived = {p: v for p, v in idx.items() if p.startswith(ARCH)}
    live = {p: v for p, v in idx.items() if not p.startswith(ARCH)}
    if not archived or not live:
        raise Refused(f"examined nothing: git's index lists {len(archived)} archived and {len(live)} live file(s)")
    arch = Archive(archived)
    live_modules = _with_parents({m for p in live if p.endswith(".py") for m in modules_of(p)})
    known = live_modules | _with_parents(set(arch.modules))
    refs, whole = references(root, live, arch, live_modules)

    by_blob: Dict[str, List[str]] = {}
    for p, (_, blob) in archived.items():
        by_blob.setdefault(blob, []).append(p)
    live_blob: Dict[str, List[str]] = {}
    live_names: Dict[str, List[str]] = {}
    for p, (_, blob) in live.items():
        live_names.setdefault(p.rsplit("/", 1)[-1], []).append(p)
        if blob in by_blob:
            live_blob.setdefault(blob, []).append(p)
    rows: List[Dict] = []
    for blob, data in blobs(root, by_blob):
        paths = sorted(by_blob[blob])
        sha = hashlib.sha256(data).hexdigest()
        empty = not data.strip()
        private = {p for p in paths if personal_by_path(p)}
        if personal_by_content(data) or private and not empty:
            private = set(paths)                 # the same bytes are as personal wherever they lie
        #  the copy kept: a live one, else one something live names, else the shortest path
        keep = min(live_blob.get(blob, []), default=None) or min(
            paths, key=lambda p: (not refs[p].get("read"), not refs[p], len(p), p))
        for p in paths:
            r = refs[p]
            row: Dict = {"path": p, "class": "", "why": "", "sha256": sha}
            if r:
                row["refs"] = {k: _placed(r[k]) for k in sorted(r)}
            rows.append(row)
            if p in private:
                row.update({"class": "personal-or-confidential", "why": "flagged; see the class's rule"})
                continue
            seen = read_one(p, data, known) if archived[p][0] != "120000" else {"broken": [], "hollow": False}
            notes = list(seen["broken"])
            if SAYS_NOT_REAL.search(p.rsplit("/", 1)[-1]):
                notes.append("its name says it is not the real thing")
            if p in RECORDED_MISLEADING:
                notes.append(f"recorded in _archive/README.md, {RECORDED_MISLEADING[p]}")
            took = successor(p, live.keys(), live_names)
            row["bytes"] = len(data)
            others = [] if empty else sorted(live_blob.get(blob, [])) + [q for q in paths if q != p]
            if others:
                row["same_bytes"] = others
            facts = notes + ([f"its place or name is held by {took}"] if took else []) + (
                ["empty"] if empty else ["no function in it does any work"] if seen["hollow"] else [])
            if facts:
                row["facts"] = facts
            if r.get("read"):
                cls, why = "active-and-required", f"its path is a value in {len(r['read'])} live file(s)"
            elif r:
                cls, why = "historical-but-referenced", f"named by {len(set().union(*r.values()))} live file(s)"
            elif not empty and keep != p:
                cls, why = "duplicate", f"the same bytes as {keep}"
            elif notes:
                cls, why = "broken-or-misleading", notes[0]
            elif took:
                cls, why = "superseded-and-unused", f"its place or name is held by {took}"
            elif not empty and p.startswith(SOURCE_MATERIAL):
                cls, why = "potentially-recoverable", "source material a person wrote or gathered"
            elif not empty and p.endswith(CODE) and not is_test(p) and not seen["hollow"]:
                cls, why = "potentially-recoverable", "working code whose place and name nothing live holds"
            else:
                cls, why = "superseded-and-unused", "nothing live names it: " + (
                    "an empty file" if empty else "an archived test" if is_test(p) else
                    "no function in it does any work" if seen["hollow"] else "an old document, output or setting")
            row.update({"class": cls, "why": why})
    rows.sort(key=lambda r: r["path"])
    counts = {c: 0 for c in CLASSES}
    for r in rows:
        counts[r["class"]] += 1
    return {
        "about": "G133 (P18.21). Every tracked file under _archive/ with one class, the live files that name it, its "
                 "copies and its SHA-256. Generated by scripts/archive_classify.py --write and held by --check; do "
                 "not edit by hand. Nothing was moved: the move is the Owner's act. A class is a reading of names, "
                 "never a proof that a file is dead.",
        "rules": [{"class": c, "rule": rule} for c, rule in CLASSES.items()],
        "counts": counts,
        "files_total": len(rows),
        "reads_the_whole_archive": sorted(whole),
        "not_checked": ["the Owner's private marker list (it is outside the repository)",
                        "files under _archive/ that git does not track (a run counts them, and names none)"],
        "files": rows,
    }


# -- the dry run of the Owner's move ------------------------------------------------------------------------------------

#  P18.21 (FU-3262) - the Owner's move command, PRINTED and never run: the platform's one mover (W732: copy, prove each
#  copy by its SHA-256, write the manifest beside the copies, only then `git rm`) over exactly the manifest's files. The
#  first is its own dry run and the second makes the move; the mover refuses the second to an AI agent's session. Both
#  lines read the same in a Windows and a Unix terminal, from the repository's folder.
SIBLING = "../Workstation archived"


def move_command(files_total: int) -> List[str]:
    """The Owner's two command lines, as text; none when the manifest holds no file."""
    line = f'python scripts/move_to_private_store.py --dest "{SIBLING}" --manifest {OUT_JSON}'
    return [line, line + " --apply"] if files_total else []


def manifest(root: pathlib.Path, report: Dict, kept: Optional[Dict]) -> Dict:
    """What the move WOULD hold. A row KEPT already gives (the same path and bytes) keeps its commit; history is walked
    once, only for the rows it does not give."""
    was = {(r["path"], r["sha256"]): r for r in ((kept or {}).get("dry_run_manifest") or {}).get("files", [])
           if r.get("original_commit")}
    rows = [{"path": f["path"][len(ARCH):], "sha256": f["sha256"]} for f in report["files"] if f["class"] in MOVABLE]
    new = [r for r in rows if (r["path"], r["sha256"]) not in was]
    came: Dict[str, Dict] = {}
    idx = index(root) if new else {}
    #  a clone cut short cannot say which commit was first, so it gives none
    if new and _git(root, "rev-parse", "--is-shallow-repository").strip() != b"true":
        try:
            came = pe._attributed(root, ["HEAD"], {idx[ARCH + r["path"]][1] for r in new})
        except RuntimeError:
            raise Refused("git could not read the history, so no manifest was built") from None
    for r in rows:
        old = was.get((r["path"], r["sha256"]))
        got = came.get(idx[ARCH + r["path"]][1]) if not old else None
        r["original_commit"] = old["original_commit"] if old else got["commit"] if got else None
        r["original_path"] = old["original_path"] if old else got["path"] if got else None
    return {"about": "A DRY RUN. What the Owner's move to the sibling folder \"Workstation archived\" would hold if "
                     "they decide on it: the classes " + ", ".join(MOVABLE) + ". Nothing has been moved. path is "
                     "relative to _archive/; original_commit is the first commit that held these bytes, at "
                     "original_path, and null when git does not give it.",
            "the_owners_command": move_command(len(rows)),
            "files_total": len(rows), "files": rows}


def build(root: pathlib.Path, kept: Optional[Dict] = None) -> Dict:
    report = classify(root)
    report["dry_run_manifest"] = manifest(root, report, kept)
    return report


# -- the two outputs ----------------------------------------------------------------------------------------------------

def as_json(report: Dict) -> bytes:
    """One row a line, so a change to one file is a change to one line."""
    def rows(items: List[Dict], pad: str) -> str:
        return "[\n" + ",\n".join(pad + json.dumps(r, ensure_ascii=False) for r in items) + "\n" + pad[:-1] + "]"
    out = []
    for k, v in report.items():
        if k == "files":
            body = rows(v, "  ")
        elif k == "dry_run_manifest":
            body = ("{\n  \"about\": " + json.dumps(v["about"], ensure_ascii=False)
                    + ",\n  \"the_owners_command\": " + json.dumps(v["the_owners_command"], ensure_ascii=False)
                    + ",\n  \"files_total\": "
                    f"{v['files_total']},\n  \"files\": " + rows(v["files"], "   ") + "\n }")
        else:
            body = json.dumps(v, ensure_ascii=False, indent=1).replace("\n", "\n ")
        out.append(f" {json.dumps(k)}: {body}")
    return ("{\n" + ",\n".join(out) + "\n}\n").encode("utf-8")


def _cell(s: str) -> str:
    return "`" + s.replace("|", "\\|").replace("`", "'") + "`"


def as_md(report: Dict) -> bytes:
    files, man, m = report["files"], report["dry_run_manifest"], report["measured"]
    size = {f["path"][len(ARCH):]: f.get("bytes", 0) for f in files}
    held = sum(size[r["path"]] for r in man["files"])
    lost = sum(1 for r in man["files"] if not r["original_commit"])
    L = ["# The archive, classified", "",
         "Generated by `python scripts/archive_classify.py --write` and held by `--check`. Do not edit by hand. Every "
         "row is in `docs/ARCHIVE_CLASSIFICATION.json`.", "",
         "**Nothing was moved, deleted or renamed.** The move to the sibling folder \"Workstation archived\" is the "
         "Owner's act. A class is a reading of names, never a proof that a file is dead.", "",
         f"{report['files_total']:,} tracked files. The full run that wrote this took {m['seconds']} seconds "
         f"({m['machine']}).", "", "## The classes", "",
         "The rules are tried in this order; the first that holds is the file's one class.", "",
         "| Class | Files | Rule |", "|---|---:|---|"]
    L += [f"| {r['class']} | {report['counts'][r['class']]:,} | {r['rule']} |" for r in report["rules"]]
    tops = sorted({f["path"].split("/")[1] for f in files if f["path"].count("/") > 1})
    L += ["", "## By folder", "", "| Folder | " + " | ".join(CLASSES) + " |", "|---|" + "---:|" * len(CLASSES)]
    for t in tops:
        n = {c: 0 for c in CLASSES}
        for f in files:
            if f["path"].startswith(f"{ARCH}{t}/"):
                n[f["class"]] += 1
        L.append(f"| {_cell(t)} | " + " | ".join(str(v or "-") for v in n.values()) + " |")
    L += ["", "## The dry run of the Owner's move", "",
          f"It would hold {man['files_total']:,} files, {held / 1e6:.1f} MB: the classes {', '.join(MOVABLE)}. For "
          f"{lost:,} of them git gives no original commit. A personal or confidential file is never in it: that is a "
          "separate decision, and its place is the Owner's private store. Git's history is not rewritten by a move, so "
          "the repository's past does not shrink.", "",
          "`python scripts/archive_classify.py --manifest` prints each file's path, SHA-256 and original commit, "
          "and the command below. This script runs neither line.", ""]
    L += (["The Owner's command, at the Owner's own terminal in the repository's folder, after their decision: the first "
           "line says what would move, the second moves it, each file copied and proved by its SHA-256 before it leaves "
           "the tree.", "", "```", *man["the_owners_command"], "```", ""] if man["the_owners_command"] else
          ["Nothing is left to move, so there is no command.", ""])
    L += [
          "## Personal or confidential, by path only", "",
          "A flag asks the Owner to look. What flagged a file is not said here.", ""]
    L += [f"- {_cell(f['path'])}" for f in files if f["class"] == "personal-or-confidential"] or ["None."]
    L += ["", "## Active and required", "", "| File | Read by |", "|---|---|"]
    for f in files:
        if f["class"] == "active-and-required":
            by = [p for v in f["refs"]["read"].values() for p in v]
            L.append(f"| {_cell(f['path'])} | " + ", ".join(_cell(p) for p in by[:3])
                     + (f" and {len(by) - 3} more" if len(by) > 3 else "") + " |")
    L += ["", "## Live files that read the whole archive", "",
          "Each walks `_archive/` or tests a path against it, so it names no file by itself. Read them before a move.", ""]
    L += [f"- {_cell(p)}" for p in report["reads_the_whole_archive"]] or ["None."]
    L += ["", "## Not checked", ""] + [f"- {n}" for n in report["not_checked"]]
    return ("\n".join(L) + "\n").encode("utf-8")


def put(root: pathlib.Path, rel: str, data: bytes) -> None:
    """The one place this script writes, and the two files it may write."""
    if rel not in (OUT_JSON, OUT_MD):
        raise Refused(f"{rel} is not one of the two outputs, so it is not written")
    (root / rel).write_bytes(data)


def stored(root: pathlib.Path) -> Optional[Dict]:
    try:
        return json.loads((root / OUT_JSON).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def check(root: pathlib.Path) -> List[str]:
    """Why the outputs are not what the tree gives now; empty when they are."""
    kept = stored(root)
    if kept is None:
        return [f"{OUT_JSON} is missing or cannot be read"]
    now = build(root, kept)
    out = []
    was = {f["path"]: f for f in kept.get("files", [])}
    for f in now["files"]:
        old = was.pop(f["path"], None)
        if old != f:
            out.append(f"{f['path']}: " + ("not in the report" if old is None else f"recorded {old.get('class')}, now "
                                           f"{f['class']}" if old.get("class") != f["class"] else "its row has changed"))
    out += [f"{p}: in the report, not in the archive" for p in was]
    if not out and {**now, "measured": kept.get("measured")} != kept:
        out.append(f"{OUT_JSON}: the rules, the counts, the whole-archive readers or the manifest have changed")
    if not out and (root / OUT_JSON).read_bytes().replace(b"\r\n", b"\n") != as_json(kept):
        out.append(f"{OUT_JSON} is not as this script writes it")
    if not out:
        try:
            md = (root / OUT_MD).read_bytes().replace(b"\r\n", b"\n")
        except OSError:
            md = b""
        if md != as_md(kept):
            out.append(f"{OUT_MD} is not the rendering of {OUT_JSON}")
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    how = ap.add_mutually_exclusive_group()
    how.add_argument("--write", action="store_true", help="write the two outputs")
    how.add_argument("--check", action="store_true", help="exit 1 when an output is stale")
    how.add_argument("--manifest", action="store_true", help="print the dry-run manifest as JSON, with the Owner's move command in it")
    a = ap.parse_args(argv)
    try:
        if a.check:
            stale = check(ROOT)
            for s in stale[:40]:
                print(f"  {s}")
            if stale:
                print(f"STALE: {len(stale)} difference(s). Run: python scripts/archive_classify.py --write")
                return 1
            print("ok - every archived file has one class, and both outputs are what the tree gives")
            return 0
        t0 = time.perf_counter()
        report = build(ROOT, None if a.write else stored(ROOT))      # a write reads the history afresh
        took = round(time.perf_counter() - t0, 1)
        if a.manifest:
            sys.stdout.buffer.write((json.dumps(report["dry_run_manifest"], indent=1, ensure_ascii=False)
                                     + "\n").encode("utf-8"))
            return 0
        for c, n in report["counts"].items():
            print(f"{n:6,}  {c}")
        print(f"{report['files_total']:6,}  files, in {took} seconds; {untracked(ROOT):,} more under {ARCH} are not "
              "tracked by git and are not named here")
        if a.write:
            import platform
            report["measured"] = {
                "seconds": took, "machine": f"{platform.system()}, Python {platform.python_version()}",
                "what": "one full run: the index once, every blob it needs once, the history once",
                "archived_modules_unnamed_live": len(ra.find_archived_unreferenced(ra._live_text()))}
            put(ROOT, OUT_JSON, as_json(report))
            put(ROOT, OUT_MD, as_md(report))
            print(f"written: {OUT_JSON} and {OUT_MD}")
        return 0
    except Refused as e:
        print(f"REFUSING: {e}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
