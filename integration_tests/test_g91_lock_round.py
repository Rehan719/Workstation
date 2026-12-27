"""W3423 (merged round G91, the lock round): the Owner's word of 23 Dec 2026, "yes, unfreeze the lockfile", for this one
round only (FU-2406, FU-2500, FU-2501, FU-2503, FU-2505 to FU-2510 on P2.40; FU-2293 on P11.8; FU-2289 on P4.5;
FU-2241 on P11.7 was not built: axe-core's MPL-2.0 does not pass the licence screen).

Held here, reading tracked files only (no network, no install, no npm, no poetry):
  L1  autogen and camel-tools are declared nowhere and locked nowhere, and nothing that left the lock with them is
      imported or probed by live code; the three packages only they brought in that the platform uses are declared
      at the versions the lock held;
  L2  the seven npm packages nothing imported are gone from the app's manifest, nothing imports them, and the lock
      holds none of the five whose only dependent was the app;
  L3  vitest is on the 4.1 line with tinypool and vite-node out of the lock, @types/node is declared and named by
      tsconfig, and vite stays on 6.x;
  L4  THE FREEZE: the three lock files are the ones this round wrote. Any later change to them needs the Owner's
      new word and changes this pin on purpose, naming that word.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import tomllib

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = "apps/workstation-superapp"

#  the 28 distributions that left poetry.lock with autogen and camel-tools (poetry lock, every kept version unchanged)
PY_GONE = {"ag2": "ag2", "autogen": "autogen", "cachetools": "cachetools", "camel-kenlm": "kenlm",
           "camel-tools": "camel_tools", "dill": "dill", "diskcache": "diskcache", "docker": "docker",
           "docopt": "docopt", "editdistance": "editdistance", "emoji": "emoji", "future": "future",
           "hf-xet": "hf_xet", "huggingface-hub": "huggingface_hub", "joblib": "joblib", "muddler": "muddler",
           "pyrsistent": "pyrsistent", "pywin32": "win32api", "requests": "requests", "safetensors": "safetensors",
           "scikit-learn": "sklearn", "tabulate": "tabulate", "termcolor": "termcolor",
           "threadpoolctl": "threadpoolctl", "tiktoken": "tiktoken", "tokenizers": "tokenizers",
           "transformers": "transformers", "urllib3": "urllib3"}
#  brought in by them alone, used by the platform: declared at the version the lock already held, and the site
PY_KEPT = {"python-dotenv": ("1.2.2", "agentic_core/app_mvp.py", "from dotenv import load_dotenv"),
           "regex": ("2026.2.28", "agentic_core/science/hazard.py", "import regex as _rx"),
           "charset-normalizer": ("3.4.6", "agentic_core/migration/sources/files.py",
                                  "from charset_normalizer import from_bytes")}
NPM_GONE = ("@noble/post-quantum", "@radix-ui/react-scroll-area", "@radix-ui/react-slot", "class-variance-authority",
            "clsx", "tailwind-merge", "yjs")
#  of the seven, the ones nothing else in the lock depends on (clsx is recharts' own; react-slot is nested under
#  @radix-ui/react-dialog and react-primitive at 1.2.3)
NPM_GONE_FROM_LOCK = ("@noble/post-quantum", "@radix-ui/react-scroll-area", "class-variance-authority",
                      "tailwind-merge", "yjs")
#  L4 - the lock files as W3423 wrote them (sha-256 of the bytes with CRLF read as LF, so a Windows checkout agrees)
#  CHANGED ON PURPOSE (G105, 24 Dec 2026): package-lock.json re-pinned on the Owner's word of 23 Dec 2026, "yes approve
#  axe-core for tests and allow the parse5 fix", which allowed this ONE lock change: axe-core 4.14.1 added as a root
#  devDependency (FU-2241) and parse5 8.0.1 -> 8.1.1 with its requirement entities 8.1.0 -> 9.0.0 (FU-3052); no other
#  lock entry moved (integration_tests/test_g105_axe_parse5.py P1). It was frozen at 38420db20a24 by W3423. poetry.lock
#  and requirements.txt are unchanged. The lockfile is FROZEN again: the next change needs the Owner's new word.
#  CHANGED ON PURPOSE (G134, 25 Dec 2026): poetry.lock and requirements.txt re-pinned on the Owner's word of 25 Dec 2026,
#  "i want to go with your recommendations", which allowed this ONE lock change: the four packages whose advisories reach
#  live code paths move to their fixed releases (starlette 0.52.1 -> 1.3.1, python-multipart 0.0.22 -> 0.0.31, pypdf
#  6.19.0 -> 7.2.0, cryptography 42.0.8 -> 50.0.0), with FastAPI 0.129.2 -> 0.133.1 as the one knock-on (every FastAPI
#  before 0.133.0 requires starlette below 1.0); no other lock entry moved (integration_tests/test_g134_security_four.py
#  S2). They were frozen at 84ad2ab41c61 (poetry.lock) and ce707d537e17 (requirements.txt) by W3423. package-lock.json
#  is unchanged. The lockfile is FROZEN again: the next change needs the Owner's new word.
#  CHANGED ON PURPOSE (G137a, 25 Dec 2026): re-pinned on the Owner's word of 25 Dec 2026, "follow recommendations", which
#  allowed ONE more lock change: each release-image package with a fixed version moves to the lowest release that fixes
#  every advisory a local scan named for it (integration_tests/test_g137a_security_rest.py). They were frozen at
#  50a841a130e7 (poetry.lock) and 3380181f3f85 (requirements.txt) by G134. package-lock.json is unchanged. FROZEN again.
FROZEN = {"poetry.lock": "ce266f6468aaad7f3b0e602b34df302d4ca3970b1ef2e15fa81b0d69c1b16fc9",
          "requirements.txt": "d9b7f12782aa7594e4c8e463ba5e4642e842adae24ab5d36a5320ce11e13c5d6",
          "package-lock.json": "87c5db50e0fa051d7745aee9e45d3105b3808fc56bf7fc2962119c11450e50e4"}
LIVE = ("agentic_core", "scripts", "deploy")   # live code; the tests guard their own optional imports


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _locked() -> dict:
    return {_norm(p["name"]): p["version"] for p in tomllib.loads(_read("poetry.lock"))["package"]}


def _pinned() -> dict:
    out = {}
    for ln in _read("requirements.txt").splitlines():
        if "==" in ln:
            n, v = ln.split("==", 1)
            out[_norm(n)] = v.split(";", 1)[0].strip()
    return out


def _live_python(root: pathlib.Path = ROOT):
    for base in LIVE:
        d = root / base
        if d.is_dir():
            for p in d.rglob("*.py"):
                if "node_modules" not in p.parts and "_archive" not in p.parts:
                    yield p
    for p in (root / "Dockerfile",):
        if p.is_file():
            yield p


def py_imports_of(mods, root: pathlib.Path = ROOT) -> list:
    """every live file that imports or probes one of mods (an import line, import_module, __import__, find_spec,
    importorskip)"""
    alt = "|".join(sorted((re.escape(m) for m in mods), key=len, reverse=True))
    imp = re.compile(r"^\s*(?:import|from)\s+(" + alt + r")(?:\.|\s|,|$)", re.M)
    probe = re.compile(r"(?:find_spec|import_module|__import__|importorskip)\(\s*['\"](" + alt + r")['\"]")
    me = pathlib.Path(__file__).resolve()
    hits = []
    for p in _live_python(root):
        if p.resolve() == me:
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        for m in list(imp.finditer(text)) + list(probe.finditer(text)):
            hits.append(f"{p.relative_to(root).as_posix()}: {m.group(1)}")
    return hits


def npm_imports_of(names, root: pathlib.Path = ROOT) -> list:
    """every page, package or script source that imports, requires or dynamically imports one of names"""
    alt = "|".join(re.escape(n) for n in names)
    pat = re.compile(r"""(?:\bfrom\s+|\bimport\s*\(\s*|\bimport\s+|\brequire\s*\(\s*)['"](""" + alt + r""")(?:/[^'"]*)?['"]""")
    hits = []
    for base in (APP + "/src", "packages", "scripts", APP):
        d = root / base
        if not d.is_dir():
            continue
        files = d.rglob("*") if base != APP else d.glob("*")
        for p in files:
            if p.is_file() and p.suffix in (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs") and "node_modules" not in p.parts:
                for m in pat.finditer(p.read_text(encoding="utf-8", errors="replace")):
                    hits.append(f"{p.relative_to(root).as_posix()}: {m.group(1)}")
    return sorted(set(hits))


def frozen_faults(root: pathlib.Path = ROOT) -> list:
    out = []
    for rel, want in FROZEN.items():
        got = hashlib.sha256((root / rel).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        if got != want:
            out.append(f"{rel} changed ({got[:12]}, frozen at {want[:12]})")
    return out


def test_g91_l1_autogen_and_camel_tools_are_gone_and_what_they_alone_brought_that_is_used_is_declared():
    declared = {_norm(k): v for k, v in tomllib.loads(_read("pyproject.toml"))["tool"]["poetry"]["dependencies"].items()}
    locked, pinned = _locked(), _pinned()
    for dist in ("autogen", "camel-tools", "chromadb"):
        assert dist not in declared and dist not in locked and dist not in pinned, (dist, "is back")
    back = sorted(set(PY_GONE) & (set(locked) | set(pinned)))
    assert not back, ("a package that left the lock with autogen and camel-tools is locked or pinned again", back)
    assert py_imports_of(set(PY_GONE.values())) == [], "live code imports a package the lock no longer holds"
    for dist, (ver, site, line) in PY_KEPT.items():
        assert declared.get(dist) == ver and locked.get(dist) == ver and pinned.get(dist) == ver, (
            dist, "is not declared, locked and pinned at the version the lock held", declared.get(dist),
            locked.get(dist), pinned.get(dist))
        assert line in _read(site), (site, "no longer imports", dist, "- if nothing does, it is a removal of its own")
    #  the requirements file is the lock's main-group export, CRLF kept
    assert set(pinned) <= set(locked) and _read("requirements.txt").count("\n") == len(pinned)
    assert (ROOT / "requirements.txt").read_bytes().count(b"\r\n") == len(pinned)
    #  the census maps the declared distribution to the module it imports
    assert '"python-dotenv": "dotenv"' in _read("scripts/capability_census.py")


def test_g91_l2_the_seven_npm_packages_nothing_imported_are_gone():
    app = json.loads(_read(APP + "/package.json"))
    listed = {n for k in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")
              for n in (app.get(k) or {})}
    assert not set(NPM_GONE) & listed, sorted(set(NPM_GONE) & listed)
    assert npm_imports_of(NPM_GONE) == [], npm_imports_of(NPM_GONE)
    lock = json.loads(_read("package-lock.json"))["packages"]
    top = {k[len("node_modules/"):] for k in lock if k.startswith("node_modules/") and "/node_modules/" not in k[13:]}
    assert not set(NPM_GONE_FROM_LOCK) & top, sorted(set(NPM_GONE_FROM_LOCK) & top)
    assert lock[APP].get("dependencies", {}).keys().isdisjoint(NPM_GONE)
    assert (ROOT / "package-lock.json").read_bytes().count(b"\r\n") > 1000, "package-lock.json lost its CRLF"


def test_g91_l3_vitest_on_4_1_tinypool_gone_and_node_types_named():
    app = json.loads(_read(APP + "/package.json"))
    dev = app["devDependencies"]
    assert dev["vitest"].startswith("^4.1") and dev["vite"].startswith("^6") and dev["@types/node"].startswith("^22"), dev
    lock = json.loads(_read("package-lock.json"))["packages"]
    assert lock["node_modules/vitest"]["version"] == "4.1.12", lock["node_modules/vitest"]["version"]
    assert lock["node_modules/vite"]["version"].startswith("6."), lock["node_modules/vite"]["version"]
    names = {k.rsplit("node_modules/", 1)[-1] for k in lock}
    assert "tinypool" not in names and "vite-node" not in names, "vitest 3's worker pool or module runner is back"
    tsconfig = _read(APP + "/tsconfig.json")
    assert '"types": ["vite/client", "node"]' in tsconfig, "tsc no longer reads node's types for the test files"
    assert "mockImplementation(watch.xhr as (...args: unknown[]) => void)" in _read(
        APP + "/src/components/HearYourself.test.tsx")
    audit = json.loads(_read("docs/DEPENDENCY_AUDIT.json"))
    status = {e["package"]: e["status"] for e in audit["entries"]}
    assert status["tinypool"] == status["vitest"] == status["@vitest/mocker"] == "fixed", status


def test_g91_l4_the_lockfile_is_frozen_again_after_the_owners_one_round_word(tmp_path):
    """the Owner's word of 23 Dec 2026 opened the lockfile for G91 only. A later change to poetry.lock,
    requirements.txt or package-lock.json fails here until a new word is recorded and this pin is changed on
    purpose, naming it."""
    assert frozen_faults() == [], ("the lockfile is FROZEN (rounds v2, rule 5): the Owner's word of 23 Dec 2026 "
                                   "opened it for round G91 only, a second word of that day allowed G105's one "
                                   "change (axe-core for tests, the parse5 fix), and the word of 25 Dec 2026 allowed "
                                   "G134's (the four security updates)", frozen_faults())
    #  the pin reads the bytes, and a Windows checkout's CRLF reads the same
    fake = tmp_path / "g91"
    for rel in FROZEN:
        (fake / rel).parent.mkdir(parents=True, exist_ok=True)
        (fake / rel).write_bytes((ROOT / rel).read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert frozen_faults(fake) == []
    (fake / "requirements.txt").write_bytes((fake / "requirements.txt").read_bytes() + b"autogen==0.9.10\r\n")
    assert [f for f in frozen_faults(fake) if f.startswith("requirements.txt changed")], frozen_faults(fake)
