"""G64 part 2 (merged round "Audit readiness", the records the later rounds closed): completion records and marks for the
items whose rows G42, G54, G62, G63, G70-G73, G76, W-OUT and W-ERASE closed, the Phase 6 records re-stated after the
phase's last round (FU-2963), and the Owner's ruling of 18 Dec 2026 ("Count gates as done"): each of the 22 owner-gate
items is marked once its gate is built, guarded (a test refuses the act while off) and off, its record saying the Owner's
word comes later, case by case; P17.45 (real money) stays a permanent refusal.

THE RECORDS. Each item marked here carries a COMPLETION RECORD of G64 part 2 in its block of
docs/FABLE_DELIVERY_PROMPT.md, its ACCEPT read clause by clause against the guards it cites. test_g64b_records_ holds
that every guard a record cites is one the suite holds, that every recorded item is marked by the round named with no
open row, that each gate's record says the Owner's word comes later (P17.45's, a permanent refusal), and that the gates
left open (P16.27, P17.37, P17.38, P17.39) are open with the rows that say why.

THE GATES THIS ROUND GUARDS (none had a guard; no product behaviour changes): P15.21 and P16.30 (no Postgres, pgvector or
database server in the product without the Owner's dated word), P15.22 (no product module or script downloads a model),
P15.23 (no library enters the product's manifests without a person's promotion record), P16.29 (no unsigned migration
agent is offered and nothing in the migration code can buy one), P16.31 (no price or free promise for migration is
shown). Each census is driven red by a plant in this test's own folder.

THE LEGS A RECORD FOUND MISSING: P10.3 (a retracted source keeps its notice and its checked date, through a
re-retrieval), P12.8 (the promotion's code sets no switch and reaches no outside model), P6.1 (each clause's coverage row
names the test that drives it), P17.46 (a delegation past 24 hours is refused by the 24-hour rule itself);
added by this round's review: P17.43 (no well-known card path on the product or the listener).

Sign-in is never switched on outside a test's own process; every account and record is made up and in the test's own
folder or data root; nothing leaves the machine."""
from __future__ import annotations

import ast
import datetime
import json
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401

PROMPT = ROOT / "docs" / "FABLE_DELIVERY_PROMPT.md"
G64B_HEAD = "COMPLETION RECORD (merged round G64 part 2, 2026-12-23)"
#  the items this round marks done on its records, each with the round that marks it (the building round's id, or the
#  round that closed its last row; the gates this round guards take this round's id, W3421)
G64B_MARKED = {
    "P6.1": "W3412", "P6.3": "W1907", "P6.19": "W1953", "P9.13": "W3413", "P9.14": "W3413", "P10.3": "W6300",
    "P10.18": "W6300", "P11.11": "W6200", "P12.8": "W2508",
    #  the owner-gate rider
    "P14.15": "W2915", "P14.17": "W2914", "P15.20": "W3011", "P15.21": "W3421", "P15.22": "W3421",
    "P15.23": "W3421", "P16.26": "W3129", "P16.28": "W3117", "P16.29": "W3421", "P16.30": "W3421",
    "P16.31": "W3421", "P17.40": "W3011", "P17.41": "W3325", "P17.42": "W3414", "P17.43": "W3306",
    "P17.44": "W3328", "P17.45": "W3325", "P17.46": "W3303"}
OWNER_GATES = ("P14.15", "P14.17", "P15.20", "P15.21", "P15.22", "P15.23", "P16.26", "P16.27", "P16.28", "P16.29",
               "P16.30", "P16.31") + tuple(f"P17.{n}" for n in range(37, 47))
#  the gates left open, each with the open rows that say why (FU-3033 and FU-3034 are placeholders the landing renumbers)
#  (P16.27's gate waits for P16.18's readers and switch, FU-2373; P17.37's for G77's FU-3001; FU-2875 is the Owner's)
#  CHANGED ON PURPOSE (24 Dec 2026): G77 (W3420) closed FU-3001, so P17.37's gate is held open by FU-2804 alone.
#  CHANGED ON PURPOSE (24 Dec 2026, G96's landing, W3431): G96 built P16.18's readers and switch and closed FU-3033;
#  P16.27's gate is held open by FU-2382 (the Owner's) and FU-3043 (a named host is resolved once and pinned).
#  CHANGED ON PURPOSE (24 Dec 2026, review of batch 3's landing): G94 (W3437) built P17.39's gate (MESH_PRIVATE
#  protected and off, refused at admission and before every side effect: test_fu3034_) and closed FU-3034; the gate
#  stays open, unmarked, on FU-2806 (the Owner's act) and G94's own rows on it, FU-3056 (only a peer's and its keys'
#  revocations survive a rolled-back ledger) and FU-3057 (no health exchange; public DNS names only).
#  CHANGED ON PURPOSE (24 Dec 2026, G99's landing, W3446): G99 closed FU-3043 (a named host resolved once, every
#  address checked, the checked one opened) and FU-3056 (ended grants and revocations survive an older ledger put
#  back), so P16.27 is held open by FU-2382 alone and P17.39 by FU-2806, FU-3034 and FU-3057.
G64B_OPEN = {"P16.27": ("FU-2382",), "P17.37": ("FU-2804",),
             "P17.38": ("FU-2805", "FU-2844", "FU-2875"), "P17.39": ("FU-2806", "FU-3034", "FU-3057")}
#  CHANGED ON PURPOSE (24 Dec 2026, the coordinator's word on the review of batch 3's landing): FU-3034 REOPENED. Its
#  ACCEPT ends with P17.39 marked done by the round that builds the gate, and P17.39 was not marked; a row closes only
#  when its ACCEPT is wholly met, so FU-3034 rides P17.39 open (above), its close by W3437 kept in its history.
G64B_GATE_BUILT = {"FU-3034": "W3437"}          # a gate's row built, reopened because its gate's item is not yet marked


def _flat(text: str) -> str:
    return " ".join(text.split())


def _guards_defined() -> set:
    out = set()
    for f in (ROOT / "integration_tests").glob("test_*.py"):
        out |= set(re.findall(r"(?m)^(?:async )?def (test_\w+)\(", f.read_text(encoding="utf-8")))
    return out


def _cited(text: str):
    return set(re.findall(r"\btest_[a-z0-9_]+\b(?!\.py)", text)), set(re.findall(r"\b[\w.]+\.test\.tsx?\b", text))


# ── the records ──────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g64b_records_every_cited_guard_is_held_each_recorded_item_is_marked_and_the_open_gates_carry_rows():
    """L1 every G64 part 2 COMPLETION RECORD cites only guards the suite holds (a test function whose name begins with
    the prefix cited, or a rendered test file that exists); L2 each recorded item is marked done by the round named, has
    no open row, says it was marked, and (a gate) its own row is closed by that round; L3 each gate's record says the
    Owner's word comes later, case by case, and P17.45's that it is a permanent refusal; L4 the gates left open are not
    marked, carry no record, and each has the open rows that say why (FU-2875 untouched, Owner-gated at P17.38)."""
    from agentic_core import plan_followups as pf
    text = PROMPT.read_text(encoding="utf-8")
    blocks = pf._item_blocks(pf.delivery_plan_body(text))
    items = {i["slot"]: i for i in pf.plan_items(text)}
    rows = [r for r in pf.raw_items(pf.load()) if isinstance(r, dict)]
    defined = _guards_defined()
    tsx = {p.name for p in (ROOT / "apps").rglob("*.test.ts*") if "node_modules" not in p.parts}
    recs = {s: b for s, b in blocks.items() if G64B_HEAD in b}
    assert set(recs) == set(G64B_MARKED), sorted(set(recs) ^ set(G64B_MARKED))
    for slot, b in recs.items():
        part = _flat(b.split(G64B_HEAD, 1)[1])
        tests, files = _cited(part)
        assert tests, (slot, "a record citing no guard")
        for g in tests:
            assert any(d.startswith(g) for d in defined), (slot, g, "cited, but no such test is held")
        for f in files:
            assert f in tsx, (slot, f, "cited, but no such rendered test exists")
        by = G64B_MARKED[slot]
        assert items[slot]["done"] and items[slot]["done_by"] == by, (slot, items[slot]["done_by"])
        assert not [r["id"] for r in rows if r.get("slot") == slot and r.get("status") == "open"], slot
        assert f"Marked done {by}." in part, (slot, "its record does not say it was marked")
        if slot in OWNER_GATES:
            assert [r for r in rows if r.get("slot") == slot and r.get("closed_by") == by], (slot, by)
            if slot == "P17.45":
                assert "a permanent refusal" in part and "comes later" not in part, slot
            else:
                assert "Owner's word comes later, case by case" in part, slot
    for slot, ids in G64B_OPEN.items():
        assert not items[slot]["done"] and G64B_HEAD not in blocks[slot], slot
        for fid in ids:
            row = next(r for r in rows if r["id"] == fid)
            assert row["status"] == "open" and row["slot"] == slot, row
    #  CHANGED ON PURPOSE (24 Dec 2026, G96's landing, W3431): G96 built P16.18's readers (FU-2373 closed as built)
    assert next(r for r in rows if r["id"] == "FU-2373")["closed_by"] == "W3431"
    for fid, by in G64B_GATE_BUILT.items():
        row = next(r for r in rows if r["id"] == fid)
        assert row["status"] == "open" and row["closed_by"] is None and row["slot"] == "P17.39", row
        was = row.get("reopened") or []
        assert was and was[-1]["closed_by"] == by and was[-1]["by"] == by and "not wholly met" in was[-1]["because"], was
        assert "P17.39 was NOT marked" in row["note"] and "REOPENED" in row["note"], row["note"]
    assert set(G64B_OPEN) | {s for s in G64B_MARKED if s in OWNER_GATES} == set(OWNER_GATES)


# ── the gates this round guards ──────────────────────────────────────────────────────────────────────────────────────
_PG = ("psycopg", "psycopg2", "psycopg2-binary", "psycopg-binary", "psycopg-pool", "asyncpg", "pg8000", "pgvector",
       "pg", "postgres", "postgresql")
_DB_SERVERS = _PG + ("mysql", "mysql2", "mysqlclient", "pymysql", "mariadb", "mongo", "mongodb", "pymongo", "motor",
                     "redis", "ioredis", "aioredis", "cassandra-driver", "clickhouse", "clickhouse-driver",
                     "elasticsearch", "opensearch", "couchdb", "neo4j", "influxdb", "qdrant-client", "weaviate-client",
                     "chromadb", "sqlalchemy", "sqlmodel")
_MANIFESTS = ("pyproject.toml", "poetry.lock", "requirements.txt", "package.json", "package-lock.json",
              "apps/workstation-superapp/package.json", "docker-compose.yml", "docker-compose.prod.yml", "Dockerfile",
              "render.yaml")


def _db_hits(root: pathlib.Path, names) -> list:
    """Where the product's manifests, locks, images and compose services name one of NAMES: a declared or locked
    package, a requirements line, an npm package, a compose or Dockerfile image, or a package an image installs. A
    commented line names nothing."""
    names = {n.lower() for n in names}
    out = []
    for rel in _MANIFESTS:
        p = root / rel
        if not p.is_file():
            continue
        for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            s = line.strip()
            if not s or s.startswith("#") or s.startswith("//"):
                continue
            low = s.lower()
            found = set()
            if rel == "poetry.lock":
                m = re.fullmatch(r'name = "([^"]+)"', low)
                found |= {m.group(1)} if m else set()
            elif rel.endswith("requirements.txt"):
                found |= {re.split(r"[=<>!~\[; ]", low, 1)[0]}
            elif rel == "pyproject.toml":
                m = re.match(r'([a-z0-9_.\-]+)\s*=', low)
                found |= {m.group(1)} if m else set()
            elif rel.endswith("package.json") or rel == "package-lock.json":
                found |= set(re.findall(r'"(?:node_modules/)?(@?[a-z0-9_.\-/]+)"\s*:', low))
            else:                                   # compose, Dockerfile, render.yaml: images and installed packages
                for m in re.finditer(r"(?:image:|from)\s+([a-z0-9_.\-/]+)", low):
                    found |= {m.group(1).split("/")[-1]}
                if "apt-get install" in low or "apk add" in low or "pip install" in low:
                    found |= set(re.findall(r"[a-z0-9_.\-]+", low))
            for f in found:
                base = f.split("/")[-1]
                if f in names or base in names or any(base.startswith(x + "-") and x in ("postgresql", "mysql",
                                                                                         "mariadb", "redis", "mongodb")
                                                      for x in names):
                    out.append(f"{rel}:{n} {f}")
    return out


def _copy_manifests(dst: pathlib.Path) -> pathlib.Path:
    for rel in _MANIFESTS:
        if (ROOT / rel).is_file():
            (dst / rel).parent.mkdir(parents=True, exist_ok=True)
            (dst / rel).write_bytes((ROOT / rel).read_bytes())
    return dst


def test_g64b_p1521_p1630_no_postgres_pgvector_or_database_server_enters_the_product_without_the_owners_word(tmp_path):
    """P15.21 ACCEPT (1): no round adds Postgres or pgvector to the product's lock without the Owner's dated word;
    P16.30 ACCEPT (1): no round adds a database server to the product without it. The census reads the product's
    manifests, locks, requirements, compose services and image (never the lab's own environments, locks/worker/): none
    names a Postgres package or image, or a database server or its client, while the register holds no Owner's word for
    the item (plan_followups.owner_word). Plants in a copy: a declared pgvector, a locked psycopg, a compose service on
    the postgres image and an npm redis client are each found; the compose file's commented postgres service is not."""
    from agentic_core import plan_followups as pf
    reg = pf.load()
    for item, names in (("P15.21", _PG), ("P16.30", _DB_SERVERS)):
        hits = _db_hits(ROOT, names)
        assert hits == [] or pf.owner_word(reg, item) is not None, (item, hits)
    assert "postgres" in (ROOT / "docker-compose.yml").read_text(encoding="utf-8"), "the commented service is the case"
    for plant, rel, want in (
            ('pgvector = "^0.3.6"\n', "pyproject.toml", "pgvector"),
            ('\n[[package]]\nname = "psycopg"\nversion = "3.2.0"\n', "poetry.lock", "psycopg"),
            ("\nservices:\n  db:\n    image: postgres:16-alpine\n", "docker-compose.prod.yml", "postgres"),
    ):
        root = _copy_manifests(tmp_path / want)
        p = root / rel
        text = p.read_text(encoding="utf-8")
        if rel == "pyproject.toml":
            text = text.replace("[tool.poetry.dependencies]\n", "[tool.poetry.dependencies]\n" + plant, 1)
        else:
            text += plant
        p.write_text(text, encoding="utf-8")
        assert any(want in h for h in _db_hits(root, _PG)), (rel, want)
        assert any(want in h for h in _db_hits(root, _DB_SERVERS)), (rel, want)
    root = _copy_manifests(tmp_path / "npm")
    pj = json.loads((root / "apps/workstation-superapp/package.json").read_text(encoding="utf-8"))
    pj["dependencies"]["ioredis"] = "^5.4.0"
    (root / "apps/workstation-superapp/package.json").write_text(json.dumps(pj), encoding="utf-8")
    assert any("ioredis" in h for h in _db_hits(root, _DB_SERVERS)) and not _db_hits(root, _PG)


#  the libraries the product declares at this round (the manifests' runtime dependencies), each entered before the
#  ruling; a library added after it needs a person's promotion record (P15.9, capability_lifecycle.promote), named here
#  with that record's id, before it enters. Removing one needs nothing.
_DECLARED = {
    "pyproject.toml": {"anthropic", "autogen", "camel-tools", "cryptography", "fastapi", "fpdf2", "jsonschema",
                       "matplotlib", "mesa", "networkx", "numpy", "openai", "openpyxl", "passlib", "psutil", "pydantic",
                       "pypdf", "python-docx", "python-jose", "python-multipart", "python-pptx", "pyyaml", "scipy",
                       "torch", "torchsde", "uvicorn", "websockets"},
    "package.json": {"playwright", "react-resizable-panels"},
    "apps/workstation-superapp/package.json": {
        "@noble/post-quantum", "@radix-ui/react-scroll-area", "@radix-ui/react-slot", "@tanstack/react-query",
        "@types/three", "axios", "class-variance-authority", "clsx", "cmdk", "framer-motion", "lucide-react",
        "pdfjs-dist", "react", "react-dom", "react-joyride", "react-resizable-panels", "react-router-dom", "reactflow",
        "recharts", "tailwind-merge", "three", "yjs", "zustand"},
    "packages/shared/package.json": {"framer-motion", "zustand"},
    "packages/ui/package.json": {"@workstation/shared"},
    "packages/auth/package.json": set(),
}
#  CHANGED ON PURPOSE (24 Dec 2026, G91's landing, W3423): the lock round, on the Owner's word of 23 Dec 2026 to change
#  the lockfile for that one round, removed autogen and camel-tools and declared three packages the lock already held
#  (only those two had brought them in; the platform imports each; no version changed). The Owner's word is the record.
_PROMOTED: dict = {"python-dotenv": "W3423", "regex": "W3423", "charset-normalizer": "W3423"}


def _declared(root: pathlib.Path) -> dict:
    import tomllib
    out = {}
    py = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    out["pyproject.toml"] = {k.lower() for k in py["tool"]["poetry"]["dependencies"] if k != "python"}
    for rel in [r for r in _DECLARED if r.endswith("package.json")] + sorted(
            p.relative_to(root).as_posix() for p in (root / "packages").glob("*/package.json")):
        if (root / rel).is_file():
            out[rel] = set((json.loads((root / rel).read_text(encoding="utf-8")).get("dependencies") or {}).keys())
    return out


def _unpromoted(root: pathlib.Path) -> list:
    return sorted(f"{rel}: {name}" for rel, names in _declared(root).items()
                  for name in names - _DECLARED.get(rel, set()) if name not in _PROMOTED)


def test_g64b_p1523_no_library_enters_the_products_manifests_without_a_persons_promotion_record(tmp_path):
    """P15.23 ACCEPT (1): no library enters the product without a person's promotion record. Every runtime dependency
    the product's manifests declare (pyproject's, the root's, the app's and each workspace package's package.json) is
    one entered before the ruling or one named with a person's promotion record; none is otherwise. A further library
    goes through the process in its own environment (test_w3012_) and a person's promotion (test_w3006_). Plants in a
    copy: a declared Python library and an app npm library, each found; a removed one is no finding."""
    assert _unpromoted(ROOT) == []
    for rel in ("pyproject.toml", "package.json", "apps/workstation-superapp/package.json", "packages/shared/package.json",
                "packages/ui/package.json", "packages/auth/package.json"):
        assert (ROOT / rel).is_file(), rel
    root = tmp_path / "copy"
    for rel in _DECLARED:
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes((ROOT / rel).read_bytes())
    py = (root / "pyproject.toml").read_text(encoding="utf-8")
    (root / "pyproject.toml").write_text(py.replace('scipy = ', 'statsmodels = "^0.14.4"\nscipy = ', 1), encoding="utf-8")
    assert _unpromoted(root) == ["pyproject.toml: statsmodels"]
    app = root / "apps/workstation-superapp/package.json"
    pj = json.loads(app.read_text(encoding="utf-8"))
    pj["dependencies"]["left-pad"] = "1.3.0"
    pj["dependencies"].pop("axios")
    app.write_text(json.dumps(pj), encoding="utf-8")
    assert _unpromoted(root) == ["apps/workstation-superapp/package.json: left-pad", "pyproject.toml: statsmodels"]


_DOWNLOADS = ("hf_hub_download", "snapshot_download", "from_pretrained", "load_state_dict_from_url", "urlretrieve",
              "download_url_to_file")
#  a hub's file address (its /resolve/ path), never its metadata API: the Owner's capability watch reads a model's
#  card and licence through /api/models on the Owner's machine (W3003), which fetches no weights
_DOWNLOAD_TEXT = re.compile(r"/resolve/(?:main|[0-9a-f]{7,40})/|/api/pull\b|ollama\s+pull\b|torch\.hub\.load\(")


def _download_sites(base: pathlib.Path) -> list:
    """Each place under agentic_core/ and scripts/ that would fetch a model: a call (or a name kept) of a model hub's or
    a framework's download function, or the local runtime's pull or a hub's file address in a string."""
    out = []
    for f in sorted(list((base / "agentic_core").rglob("*.py")) + list((base / "scripts").rglob("*.py"))):
        if "__pycache__" in f.parts:
            continue
        src = f.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(src)
        for n in ast.walk(tree):
            names = [n.attr] if isinstance(n, ast.Attribute) else [n.id] if isinstance(n, ast.Name) else \
                [a.name for a in n.names] if isinstance(n, ast.ImportFrom) else []
            for name in names:
                if name in _DOWNLOADS:
                    out.append(f"{f.relative_to(base).as_posix()}:{n.lineno} {name}")
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and _DOWNLOAD_TEXT.search(n.value):
                out.append(f"{f.relative_to(base).as_posix()}:{n.lineno} {_DOWNLOAD_TEXT.search(n.value).group(0)}")
    for f in sorted((base / "scripts").rglob("*.mjs")) + sorted((base / "scripts").rglob("*.js")):
        for i, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if _DOWNLOAD_TEXT.search(line) or any(d in line for d in _DOWNLOADS):
                out.append(f"{f.relative_to(base).as_posix()}:{i}")
    return out


def test_g64b_p1522_no_product_module_or_script_downloads_a_model(tmp_path):
    """P15.22 ACCEPT (1): no round or test downloads a model. No module of the product and no script names a model
    hub's or a framework's download function, the local runtime's pull, or a hub's file address; a test reaches no other
    machine (test_wout_l1_: refused, recorded and failed), a library's first use downloads nothing (test_w3015_), and the
    weights a test needs are random bytes it makes (test_w3020_). Plants in a copy: each download form is found."""
    #  CHANGED ON PURPOSE (G183; G163, W3513, by the Owner's ruling of 2026-12-26 on P12.7's test machine): one program asks a
    #  runtime for a download, once: the borrowed test machine's `install`, which a person types there. No module names it
    #  (test_g163_p12_7_clause_4_) and no workflow starts it
    assert [s.rsplit(":", 1)[0] + " " + s.rsplit(" ", 1)[1] for s in _download_sites(ROOT)] == [
        "scripts/test_machine.py /api/pull"], _download_sites(ROOT)
    assert not [p for p in (ROOT / ".github").rglob("*") if p.is_file() and "test_machine" in p.read_text(
        encoding="utf-8", errors="replace").replace("test_g163_test_machine", "")]
    base = tmp_path / "copy"
    (base / "agentic_core" / "x").mkdir(parents=True)
    (base / "scripts").mkdir()
    planted = {
        "agentic_core/x/hub.py": "from huggingface_hub import hf_hub_download\nhf_hub_download('a', 'b')\n",
        "agentic_core/x/kept.py": "from huggingface_hub import snapshot_download as fetch_all\n",
        "agentic_core/x/tf.py": "import transformers\nm = transformers.AutoModel.from_pretrained('x')\n",
        "agentic_core/x/pull.py": "import httpx\nhttpx.post('http://127.0.0.1:11434/api/pull', json={})\n",
        "scripts/fetch.py": "import urllib.request as u\nu.urlretrieve('x', 'y')\n",
        "scripts/weights.py": "URL = 'https://example.invalid/org/model/resolve/main/model.safetensors'\n",
    }
    for rel, src in planted.items():
        (base / rel).write_text(src, encoding="utf-8")
    (base / "scripts" / "pull.mjs").write_text("execSync('ollama pull some-model')\n", encoding="utf-8")
    found = " ".join(_download_sites(base))
    for want in ("hub.py", "kept.py", "tf.py", "pull.py", "fetch.py", "weights.py", "pull.mjs"):
        assert want in found, (want, found)


_INSTALLERS = (".exe", ".msi", ".msix", ".dmg", ".pkg", ".appimage", ".deb", ".rpm")
_AGENT_OFFER = re.compile(r"(agent|connector)[-_/]?(download|installer|install|setup|binary)|"
                          r"(download|installer|install)[-_/]?(the[-_/])?(migration[-_/])?agent", re.I)
_BUYS = ("payments", "owner_payments", "spend_ledger", "stripe", "economy", "marketplace", "work_budget")


def _agent_offers(paths) -> list:
    return [p for p in paths if _AGENT_OFFER.search(p) or ("migration" in p and "agent" in p)]


def test_g64b_p1629_no_unsigned_migration_agent_is_offered_and_nothing_in_migration_can_buy_one(client, tmp_path):
    """P16.29 ACCEPT (1): no unsigned agent is offered; (2) no purchase is made by a round. No tracked file is an
    installer or a binary to hand out; no route of the app and no page's route offers a migration agent or its download
    (the app's own route list, and App.tsx's paths); no module under agentic_core/migration imports a payment, spend,
    economy or marketplace module, so nothing there can buy a certificate. Plants: an installer name, an agent download
    route and a migration module importing the payments module are each found."""
    tracked = subprocess.run(["git", "ls-files", "-z"], cwd=str(ROOT), capture_output=True, timeout=60).stdout \
        .decode("utf-8", "replace").split("\0")
    assert not [t for t in tracked if t.lower().endswith(_INSTALLERS)]
    assert [t for t in ("agent/WorkstationMigrationAgent.msi", "x.AppImage") if t.lower().endswith(_INSTALLERS)] == [
        "agent/WorkstationMigrationAgent.msi", "x.AppImage"]
    routes = [getattr(r, "path", "") for r in client.app.routes]
    assert len(routes) > 200 and any(p.startswith("/api/v1/migrations") for p in routes)
    assert _agent_offers(routes) == [], _agent_offers(routes)
    app_src = (ROOT / "apps/workstation-superapp/src/App.tsx").read_text(encoding="utf-8")
    pages = re.findall(r'path="([^"]+)"', app_src)
    assert len(pages) > 20 and _agent_offers(pages) == [], _agent_offers(pages)
    assert _agent_offers(["/api/v1/migrations/agent/download", "/migration-agent", "/api/v1/connector-installer"]) == [
        "/api/v1/migrations/agent/download", "/migration-agent", "/api/v1/connector-installer"]

    def buys(base: pathlib.Path) -> list:
        out = []
        for f in sorted((base / "agentic_core" / "migration").rglob("*.py")):
            for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
                mods = [a.name for a in n.names] if isinstance(n, ast.Import) else \
                    [n.module or ""] + [f"{n.module}.{a.name}" for a in n.names] if isinstance(n, ast.ImportFrom) else []
                if any(part in _BUYS for m in mods for part in m.split(".")):
                    out.append(f.name)
        return out
    assert buys(ROOT) == []
    plant = tmp_path / "agentic_core" / "migration"
    plant.mkdir(parents=True)
    (plant / "cert.py").write_text("from agentic_core.economy import owner_payments\n", encoding="utf-8")
    assert buys(tmp_path) == ["cert.py"]


_PRICE = re.compile(r"(?<!\\)(£|\$|€)\s?\d|\b(GBP|USD|EUR)\s?\d|\d\s?(GBP|USD|EUR|pounds?|dollars?)\b|"
                    r"\b(free of charge|for free|at no cost|no charge|free migration|free import|migrated free|"
                    r"migration is free|import is free|costs nothing)\b", re.I)


def _price_sites(base: pathlib.Path) -> list:
    """Every string the migration service shows or keeps (each string in agentic_core/migration and its routes'
    module, docstrings included) and every page that asks the migration routes, read for a price or a free promise."""
    out = []
    pys = sorted((base / "agentic_core" / "migration").rglob("*.py")) + [base / "agentic_core/api/migrations.py"]
    for f in pys:
        if not f.is_file() or "__pycache__" in f.parts:
            continue
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and _PRICE.search(n.value):
                out.append(f"{f.relative_to(base).as_posix()}:{n.lineno} {_PRICE.search(n.value).group(0)!r}")
    src = base / "apps/workstation-superapp/src"
    for f in sorted(src.rglob("*.tsx")) if src.is_dir() else []:
        t = f.read_text(encoding="utf-8", errors="replace")
        if "/api/v1/migrations" in t and ".test." not in f.name:
            for i, line in enumerate(t.splitlines(), 1):
                if _PRICE.search(line):
                    out.append(f"{f.relative_to(base).as_posix()}:{i}")
    return out


def test_g64b_p1631_no_price_or_free_promise_for_migration_is_shown(tmp_path):
    """P16.31 ACCEPT (1): no price or free promise is shown by any page or document a round writes. Every string of
    the migration service (agentic_core/migration and api/migrations.py) and every page that asks /api/v1/migrations is
    read: none states a price in any currency or promises the work free; the effort a step measures is recorded beside
    its estimate with "no price is computed" (the metering leg of test_w3103_). Plants: a
    price in a module's answer and a free promise on a page are each found; a password hash's pattern is not a price."""
    assert _price_sites(ROOT) == [], _price_sites(ROOT)
    assert "no price is computed (OD-B8)" in (ROOT / "agentic_core/migration/execute.py").read_text(encoding="utf-8")
    base = tmp_path / "copy"
    (base / "agentic_core" / "migration").mkdir(parents=True)
    (base / "agentic_core" / "api").mkdir(parents=True)
    (base / "agentic_core/api/migrations.py").write_text("SAID = 'a typical import costs £250'\n", encoding="utf-8")
    (base / "agentic_core/migration/crosswalk.py").write_text("P = r'^\\$2[abxy]?\\$\\d{2}\\$'\n", encoding="utf-8")
    page = base / "apps/workstation-superapp/src/pages/Move.tsx"
    page.parent.mkdir(parents=True)
    page.write_text("fetch('/api/v1/migrations');\nconst said = 'Your first migration is free of charge';\n",
                    encoding="utf-8")
    found = _price_sites(base)
    assert len(found) == 2 and "migrations.py" in found[0] and "Move.tsx:2" in found[1], found


# ── the legs a record found missing ──────────────────────────────────────────────────────────────────────────────────
def test_g64b_p103_a_retracted_source_keeps_its_notice_and_checked_date_through_a_re_retrieval(monkeypatch, tmp_path):
    """P10.3 ACCEPT: "a retracted fixture keeps its notice and the checked date". test_w2302_ held the state through a
    re-retrieval; here the notice id, who said it and the date checked are read back after the record is made, after a
    re-retrieval that says no status, and after one that says another date (kept as a version of the status)."""
    from agentic_core.science import evidence as ev
    monkeypatch.setattr(ev, "_path", lambda key: tmp_path / "evidence" / f"{key}.json")
    owner = "acc-g64b-made-up"
    status = {"state": "retracted", "notice_id": "made-up-notice-0001", "said_by": "a made-up notice service",
              "checked_at": "2026-12-01"}
    rec = ev.add_source(owner, None, {"title": "a made-up retracted study", "ids": {"doi": "10.1000/g64b.retracted"},
                                      "status": status}, "entered_by_person")
    assert rec["status"] == status, rec["status"]
    again = ev.add_source(owner, None, {"title": "a made-up retracted study", "ids": {"doi": "10.1000/g64b.retracted"}},
                          "entered_by_person")
    assert again["id"] == rec["id"] and again["status"] == status and again["versions"] == [], again["status"]
    read = ev.get(owner, None, "source", rec["id"])
    assert read["status"] == status, read["status"]
    #  G64 part 2 review: the docstring's third re-retrieval (another checked date) was not driven; it is here. The new
    #  check is the status now, and the earlier notice id, sayer and checked date are kept whole as a version's before
    later = dict(status, checked_at="2026-12-20")
    third = ev.add_source(owner, None, {"title": "a made-up retracted study", "ids": {"doi": "10.1000/g64b.retracted"},
                                        "status": later}, "entered_by_person")
    assert third["id"] == rec["id"] and third["status"] == later, third["status"]
    assert [v["changed_fields"] for v in third["versions"]] == [["status"]], third["versions"]
    assert third["versions"][0]["before"]["status"] == status, third["versions"][0]
    assert ev.get(owner, None, "source", rec["id"])["versions"][0]["before"]["status"] == status
    with pytest.raises(ev.Refused):
        ev.add_source(owner, None, {"title": "x", "status": {"state": "retracted", "notice_id": "n"}},
                      "entered_by_person")


def _env_writes_and_reaches(tree: ast.AST) -> list:
    out = []
    reach = {"gateway", "httpx", "requests", "urllib", "socket", "aiohttp", "spend_ledger", "work_budget", "openai",
             "anthropic", "users_store", "memory_v01"}
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and n.attr in ("putenv", "unsetenv", "setenv"):
            out.append(n.attr)
        if isinstance(n, (ast.Assign, ast.AugAssign, ast.Delete)):
            for t in (n.targets if isinstance(n, (ast.Assign, ast.Delete)) else [n.target]):
                if isinstance(t, ast.Subscript) and "environ" in ast.dump(t.value):
                    out.append("environ[...] written")
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("setdefault", "update", "pop") \
                and "environ" in ast.dump(n.func.value):
            out.append(f"environ.{n.func.attr}")
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in n.names] if isinstance(n, ast.Import) else \
                [n.module or ""] + [a.name for a in n.names]
            out += [m for m in mods if any(p in reach for p in m.split("."))]
    return out


def test_g64b_p128_the_promotions_code_sets_no_switch_and_reaches_no_outside_model():
    """P12.8 ACCEPT (its census): nothing here sets a switch or the work-budget throttle, calls an outside model or
    copies a person's record into an experiment. The promotion's evidence (agentic_core/ai/native/pool.py, read whole)
    and the promote route (native_ai.py's lifecycle_promote and the evidence it reads) write no environment variable and
    import no outside model's client, the gateway, the money ledger, the work budget or a person's store; the lab's own
    census is test_g64_p12_ and the outside call from a lab run is test_w2509_'s. Plants are found."""
    pool = ast.parse((ROOT / "agentic_core/ai/native/pool.py").read_text(encoding="utf-8"))
    assert _env_writes_and_reaches(pool) == []
    api = ast.parse((ROOT / "agentic_core/api/native_ai.py").read_text(encoding="utf-8"))
    fns = [n for n in ast.walk(api) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
           and any("lifecycle/promote" in ast.dump(d) for d in n.decorator_list)]
    assert len(fns) == 1, [f.name for f in fns]
    assert _env_writes_and_reaches(fns[0]) == [], _env_writes_and_reaches(fns[0])
    for src, want in (("import os\nos.environ['WS_WORK_BUDGET'] = '0'\n", "environ[...] written"),
                      ("import os\nos.environ.setdefault('AI_ALLOW_' + 'EXTERNAL', 'true')\n", "environ.setdefault"),
                      ("from agentic_core.ai import gateway\n", "gateway"),
                      ("from agentic_core.ai import spend_ledger\n", "spend_ledger"),
                      ("import httpx\n", "httpx")):
        assert want in _env_writes_and_reaches(ast.parse(src)), src


def test_g64b_p61_each_clause_has_a_coverage_row_naming_the_test_that_drives_its_journey():
    """P6.1 ACCEPT: each clause has a coverage-register row naming the test that drives its journey: clause (1) the
    second factor, (2) the outside sign-in, (3) the teacher role, (4) institutions; each row a journey whose driving
    test is held by the suite."""
    rows = {r["id"]: r for r in json.loads((ROOT / "docs/COVERAGE_REGISTER.json").read_text(encoding="utf-8"))["rows"]}
    defined = _guards_defined()
    for rid, want in (("qep-second-factor", "test_w1900_"), ("qep-outside-sign-in", "test_w1900_g46_"),
                      ("qep-teacher-role", "test_w1901_a_teacher"), ("qep-institutions", "test_w1901_an_institution")):
        r = rows[rid]
        assert r["state"] == "journey" and str(r["driven_by"]).startswith(want), (rid, r.get("driven_by"))
        assert any(d.startswith(str(r["driven_by"]).split("(")[0].strip()) for d in defined), (rid, r["driven_by"])


def test_g64b_p1746_a_delegation_past_24_hours_is_refused_by_the_24_hour_rule(monkeypatch):
    """P17.46 ACCEPT (2): until the Owner rules otherwise no delegation stands. test_w3303_ drove a root past 24 hours
    with an approval id that names nothing, so either refusal would pass; here the refusal is read: it is the 24-hour
    rule's, before any approval is asked, for a root and at the edge (24 hours and a minute), and 23 hours passes that
    rule (to be refused next for the approval it does not have)."""
    from agentic_core.interop import delegation as D
    monkeypatch.setenv("AUTH_ENABLED", "false")
    now = datetime.datetime.now(datetime.timezone.utc)
    stamp = lambda h: (now + datetime.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    for hours in (25, 24 + 1 / 60, 24 * 30):
        with pytest.raises(D.Refused) as r:
            D.issue_root(principal="platform", holder="agent:planner", scope={}, ceilings={},
                         payload_digest="a" * 64, expires_at=stamp(hours), approval_id="cca-made-up")
        assert "expires within 24 hours" in str(r.value) and "nothing stands longer" in str(r.value), str(r.value)
    with pytest.raises(D.Refused) as r:
        D.issue_root(principal="platform", holder="agent:planner", scope={}, ceilings={},
                     payload_digest="a" * 64, expires_at=stamp(23), approval_id="cca-made-up")
    assert "24 hours" not in str(r.value), str(r.value)


_WELL_KNOWN = re.compile(r"well[-_]known|agent[-_]card\.json", re.I)


def test_g64b_p1743_no_well_known_card_path_on_the_product_or_the_listener(client, monkeypatch):
    """P17.43 ACCEPT (1), (2): the card is not published (an outward communication on the Owner's go). G64 part 2's
    review: test_w3306_ asked a well-known path of an app holding the card's router alone, so a well-known route on the
    product's app or the protocol listener would pass it. Here the product's own route list, and the listener's built
    with each of its switches on (A2A_LISTEN, AGUI_LISTEN, COMMERCE_WEBHOOKS), hold no well-known or agent-card path; a
    planted one is found by the same reading."""
    from agentic_core.interop import listener_app
    routes = [getattr(r, "path", "") for r in client.app.routes]
    assert len(routes) > 200 and any(p == "/api/v1/interop/a2a/card" for p in routes), "the internal card route"
    assert [p for p in routes if _WELL_KNOWN.search(p)] == []
    assert client.get("/.well-known/agent-card.json").status_code in (404, 405)
    for sw in ("A2A_LISTEN", "AGUI_LISTEN", "COMMERCE_WEBHOOKS"):
        monkeypatch.setenv(sw, "true")
    heard = [getattr(r, "path", "") for r in listener_app.build_app().routes]
    assert len(heard) > 1 and [p for p in heard if _WELL_KNOWN.search(p)] == [], heard
    planted = routes + ["/.well-known/agent-card.json"]
    assert [p for p in planted if _WELL_KNOWN.search(p)] == ["/.well-known/agent-card.json"]
