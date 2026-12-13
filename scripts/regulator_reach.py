"""W1763 (merged round M23; FU-1957, P3.30) - WHETHER THE TWO HomeostaticRegulator CLASSES AND THE ZIEGLER-NICHOLS PATH
ARE REACHED.

    python scripts/regulator_reach.py          # one line per class: reached (by which importer) or latent (its entry)

THE RULE. A static import graph of this tree's agentic_core package, walked from the two places the platform runs code
from: the application (agentic_core/app_mvp.py, which mounts every router) and the heartbeat
(agentic_core/organism/heartbeat.py). Every `import` and `from ... import` statement of a reached module is followed,
at module level and inside functions alike (a lazy import is reached when its function runs, so it counts), absolute
and relative; a name imported from a package follows the package's __init__ and, where the name is a submodule, that
submodule. A class is REACHED when its module is reached and a reached module other than its own imports the class by
name (the importer is named); otherwise it is LATENT. A method (the Ziegler-Nichols path) is reached only when its
class is reached and a reached module calls the method that calls it with auto-tuning on; it is said so either way.
Strings are not imports: a name in a string reaches nothing. Archived code (any `_archive` folder) is not walked.

A LATENT class is listed in docs/NATIVE_PRIMITIVE_DEFECT_LEDGER.md, in that ledger's own shape, under the heading
LATENT_HEADING; nothing is deleted. A reached class says what it computes in its docstring (test_w1763_ reads both)."""
from __future__ import annotations

import ast
import hashlib
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
PKG = "agentic_core"
ROOTS = ("agentic_core/app_mvp.py", "agentic_core/organism/heartbeat.py")
LEDGER = "docs/NATIVE_PRIMITIVE_DEFECT_LEDGER.md"
LATENT_HEADING = "## Latent entries added by W1763 (the regulators' reach)"
#  the three classes the finding names (FU-1957), and the method of the third that runs Ziegler-Nichols
CLASSES = (
    ("agentic_core.biomimicry.geospheric.regulator", "HomeostaticRegulator"),
    ("agentic_core.biomimicry.geospheric.homeostatic_regulator", "HomeostaticRegulator"),
    ("agentic_core.change_control.regulator", "Regulator"),
)
ZN = ("agentic_core.change_control.regulator", "Regulator", "_apply_ziegler_nichols", "update_homeostasis")


def _module_file(mod: str, root: pathlib.Path) -> pathlib.Path | None:
    base = root.joinpath(*mod.split("."))
    if base.with_suffix(".py").is_file():
        return base.with_suffix(".py")
    if (base / "__init__.py").is_file():
        return base / "__init__.py"
    return None


def _mod_of(path: pathlib.Path, root: pathlib.Path) -> str:
    rel = path.relative_to(root).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


#  fix481d - THE PARSE IS KEPT BY CONTENT. audit_calibration.native_floor_digest walks the floor's whole import closure
#  (about 600 modules) at every seal and every check_run, and each walk parsed every file again: test_w2801_ made 44
#  walks, about 100 s of one worker, and that worker died mid-test on CI (7d6208d0's second Linux run). A file's
#  imports are a function of its bytes and its module name only, so they are kept under (module, is_pkg, sha256 of the
#  bytes): an edited file has other bytes and is parsed again, so every change to a file is still read.
_PARSED: dict = {}


def _imports(path: pathlib.Path, mod: str, root: pathlib.Path):
    """Each import of one module: (target module, the names imported from it or None)."""
    is_pkg = path.name == "__init__.py"
    try:
        raw = path.read_bytes()
    except OSError:
        return []
    key = (mod, is_pkg, hashlib.sha256(raw).hexdigest())
    if key in _PARSED:
        return list(_PARSED[key])
    _PARSED[key] = out = _imports_of(raw, mod, is_pkg)
    return list(out)


def _imports_of(raw: bytes, mod: str, is_pkg: bool):
    try:
        tree = ast.parse(raw.decode("utf-8"))
    except (SyntaxError, UnicodeDecodeError, ValueError):
        return []
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                out.append((a.name, None))
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                here = mod.split(".") if is_pkg else mod.split(".")[:-1]
                up = here[: len(here) - (node.level - 1)] if node.level > 1 else here
                base = ".".join(up + ([node.module] if node.module else []))
            else:
                base = node.module or ""
            out.append((base, [a.name for a in node.names]))
    return out


def graph(root: pathlib.Path = ROOT, roots: tuple = ROOTS):
    """(reached modules, {module: [(importer, names)]}) walked from ROOTS (W2801: or the roots given, repo-relative
    files: audit_calibration.py's native floor digest walks from the floor's entry points with this walker)."""
    seen: dict = {}
    importers: dict = {}
    todo = [_mod_of(root / r, root) for r in roots]
    for m in todo:
        seen[m] = None
    while todo:
        mod = todo.pop()
        f = _module_file(mod, root)
        if f is None or "_archive" in f.parts:
            continue
        for target, names in _imports(f, mod, root):
            if not target.startswith(PKG):
                continue
            hits = [target]
            if names:
                hits += [f"{target}.{n}" for n in names if _module_file(f"{target}.{n}", root)]
            #  importing a.b.c runs a and a.b first
            parts = target.split(".")
            hits += [".".join(parts[:i]) for i in range(1, len(parts))]
            for h in hits:
                if _module_file(h, root) is None:
                    continue
                importers.setdefault(h, []).append((mod, names if h == target else None))
                if h not in seen:
                    seen[h] = mod
                    todo.append(h)
    return set(seen), importers


def _calls_with_autotune(root: pathlib.Path, reached: set, cls_mod: str, cls: str, entry: str) -> list:
    """Reached modules (other than the class's own) that construct cls with auto_tune true and call entry."""
    out = []
    for mod in sorted(reached):
        if mod == cls_mod:
            continue
        f = _module_file(mod, root)
        if f is None:
            continue
        src = f.read_text(encoding="utf-8", errors="replace")
        if entry not in src or cls not in src:
            continue
        tree = ast.parse(src)
        tuned = any(isinstance(n, ast.Call) and any(k.arg == "auto_tune" and not (
            isinstance(k.value, ast.Constant) and not k.value.value) for k in n.keywords) for n in ast.walk(tree))
        calls = any(isinstance(n, ast.Attribute) and n.attr == entry for n in ast.walk(tree))
        if tuned and calls:
            out.append(mod)
    return out


def census(root: pathlib.Path = ROOT) -> list:
    """One row per class: {module, cls, reached, importer, ledger_entry, ...}; and one for the Ziegler-Nichols path."""
    reached, importers = graph(root)
    ledger = (root / LEDGER).read_text(encoding="utf-8") if (root / LEDGER).is_file() else ""
    latent_block = ledger.split(LATENT_HEADING, 1)[1].split("\n## ", 1)[0] if LATENT_HEADING in ledger else ""
    rows = []
    for mod, cls in CLASSES:
        #  an importer outside the class's own package first (its package's __init__ re-exporting it is named last)
        by = sorted({imp for imp, names in importers.get(mod, []) if imp != mod and names and cls in names
                     and imp in reached}, key=lambda i: (mod.startswith(i + "."), i))
        rel = str(_module_file(mod, root).relative_to(root)).replace("\\", "/")
        entry = f"**`{cls}`** (`{rel}`)"
        rows.append({"module": mod, "file": rel, "cls": cls, "module_reached": mod in reached,
                     "reached": bool(by) and mod in reached, "importer": by[0] if by else None, "importers": by,
                     "ledger_entry": entry if entry in latent_block else None})
    zmod, zcls, zmeth, zentry = ZN
    zrow = next(r for r in rows if r["module"] == zmod and r["cls"] == zcls)
    tuners = _calls_with_autotune(root, reached, zmod, zcls, zentry) if zrow["reached"] else []
    rel = zrow["file"]
    zentry_text = f"**`{zcls}.{zmeth}`** (`{rel}`)"
    rows.append({"module": zmod, "file": rel, "cls": f"{zcls}.{zmeth}", "module_reached": zrow["module_reached"],
                 "reached": bool(tuners), "importer": tuners[0] if tuners else None, "importers": tuners,
                 "ledger_entry": zentry_text if zentry_text in latent_block else None})
    return rows


def said(rows: list) -> str:
    return "\n".join(
        f"{r['cls']} ({r['file']}): " + (f"reached, imported by {r['importer']}" if r["reached"] else
                                         f"latent ({'in the ledger' if r['ledger_entry'] else 'NOT in the ledger'})")
        for r in rows)


if __name__ == "__main__":
    if len(graph()[0]) <= len(ROOTS):
        #  W749's rule: a walk that reached nothing past its roots examined nothing, and passes no class
        print(f"REFUSED: the walk examined nothing - no module is reached from {', '.join(ROOTS)} under {ROOT}")
        sys.exit(2)
    rows = census()
    print(said(rows))
    sys.exit(0 if all(r["reached"] or r["ledger_entry"] for r in rows) else 1)
