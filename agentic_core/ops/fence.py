"""THE FENCE between ATS (and the service desk) and the simulated "self-repair" classes (W2101, P8.2 clause 5).

Two Reconfigulators simulate a repair: generate_patch returns a fixed string and test_patch passes any patch with an id
(agentic_core/change_control/reconfigulator.py, agentic_core/genetic_immune/reconfigulator.py); the Regulator's repair()
is what the UCI interceptor calls on an intercepted exception (agentic_core/change_control/regulator.py). None of them
repairs anything, so nothing under agentic_core/ops or agentic_core/support may reach them. breaches() reads those
packages' source (ast, never importing them) and names every import of a fenced module, absolute or relative, every
import_module/__import__ of one by name, and every attribute chain through a fenced name. The guard is test_w2101.
"""
from __future__ import annotations

import ast
from pathlib import Path
from typing import List

FENCED = (
    "agentic_core.change_control.reconfigulator",
    "agentic_core.genetic_immune.reconfigulator",
    "agentic_core.change_control.regulator",
)
#  names that reach the fenced classes however they were imported
FENCED_NAMES = ("Reconfigulator", "ConstitutionalReconfigulator", "Regulator")
PACKAGES = ("agentic_core/ops", "agentic_core/support")


def _fenced(module: str) -> bool:
    return any(module == f or module.startswith(f + ".") for f in FENCED)


def _module_of(path: Path, root: Path) -> List[str]:
    return list(path.relative_to(root).with_suffix("").parts)


def breaches(root, packages=PACKAGES) -> List[str]:
    """Every reach of a fenced module or class from the packages under `root`, as "path:line what" (POSIX paths)."""
    root = Path(root)
    out: List[str] = []
    for pkg in packages:
        for f in sorted((root / pkg).rglob("*.py")):
            rel = f.relative_to(root).as_posix()
            tree = ast.parse(f.read_text(encoding="utf-8"), filename=rel)
            here = _module_of(f, root)
            package = here[:-1]
            for n in ast.walk(tree):
                hits: List[str] = []
                if isinstance(n, ast.Import):
                    hits = [a.name for a in n.names if _fenced(a.name)]
                elif isinstance(n, ast.ImportFrom):
                    base = n.module or ""
                    if n.level:
                        up = package[:len(package) - (n.level - 1)]
                        base = ".".join(up + ([base] if base else []))
                    for a in n.names:
                        full = f"{base}.{a.name}" if base else a.name
                        if _fenced(base) or _fenced(full):
                            hits.append(full)
                        elif a.name in FENCED_NAMES:
                            hits.append(full)
                elif isinstance(n, ast.Call) and ast.unparse(n.func).split(".")[-1] in ("import_module", "__import__"):
                    hits = [a.value for a in n.args if isinstance(a, ast.Constant) and isinstance(a.value, str)
                            and _fenced(a.value)]
                elif isinstance(n, ast.Attribute):
                    chain = ast.unparse(n)
                    if any(p.split(".", 1)[1] in chain for p in FENCED):
                        hits = [chain]
                elif isinstance(n, ast.Name) and n.id in FENCED_NAMES:
                    hits = [n.id]
                out += [f"{rel}:{n.lineno} reaches {h}" for h in hits]
    return sorted(set(out))
