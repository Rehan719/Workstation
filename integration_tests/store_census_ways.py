"""G186 step 4, review 1 (FU-9909) - THE WAYS OF WRITING A STORE THAT A WALK FOR data_path() DOES NOT SEE. Not a test module;
store_census.wrong() calls ways().

A store can be opened by a path joined another way: open(os.path.join(DATA_DIR, "x.json"), "w"), an f-string over the
variable, sqlite3.connect(...), joinpath in a helper, data_path under another name, a neighbour of a known store
(STORE.parent / "x"). Two readings of the parsed code, neither a guess at what a call does:
  names    every text in the code that is the name of a data file (".json", ".jsonl", ".db", ...), whatever is done with it;
  joins    every path joined to something that names the data folder, or to the folder a store stands in, by any spelling.
Each must be a store store_census already accounts for, a tracked file's name, or stand in SAID by its module, with why."""
from __future__ import annotations

import ast
import collections
import fnmatch
import functools
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
NAME = re.compile(r"[\w.*{}-]{1,80}\.(?:json|jsonl|ndjson|db|sqlite3?|log|key|pem|csv|txt|bin|pkl|zip|md|html|lock)")
ROOTED = re.compile(r"DATA_DIR|\bDATA\b|data_dir|data_root|data_path|_ROOT_SET|\broot\(\)|settings\.data")
#  {why: {the module: what it names}}
SAID = {
    "inside a mandate's folder (the register's migrations/**), which the erasure's hooks and a bundle's own rules reach": {
        "agentic_core/migration/authority.py": ("authority.json",),
        "agentic_core/migration/blueprint.py": ("blueprint.json",),
        "agentic_core/migration/bundle.py": ("authority.json", "blueprint.json", "crosswalk.json", "equivalence.json",
            "ex-*.json", "execution.json", "fidelity.json", "finance.json", "grants.ends.jsonl", "keys/*.key", "products.json",
            "progress.json", "reconcile.json", "recovery.jsonl", "rp-*.json", "run-*.jsonl", "staging.json",
            "workstation.json",),
        "agentic_core/migration/cdc.py": ("cdc-*.jsonl", "cdc_cursors.json",),
        "agentic_core/migration/crosswalk.py": ("crosswalk.json",),
        "agentic_core/migration/equivalence.py": ("equivalence.json",),
        "agentic_core/migration/execute.py": ("execution.json",),
        "agentic_core/migration/fidelity.py": ("fidelity.json", "keys/*.key",),
        "agentic_core/migration/finance.py": ("finance.json",),
        "agentic_core/migration/products.py": ("data.jsonl", "products.json",),
        "agentic_core/migration/profile_large.py": ("staged.csv", "staged.jsonl",),
        "agentic_core/migration/reconcile.py": ("reconcile.json",),
        "agentic_core/migration/restore.py": ("authority.json", "blueprint.json", "crosswalk.json", "equivalence.json",
            "execution.json", "finance.json", "products.json", "reconcile.json",),
        "agentic_core/migration/screens.py": ("vbaproject.bin",),
        "agentic_core/migration/sources/sql.py": ("sql_cursors.json",),
        "agentic_core/migration/staging.py": ("staging.json",),
        "agentic_core/migration/extract_text.py": ("extracted.txt",),
    },
    "a made-up file of the migration lab, the protocol lab or a test of the platform": {
        "agentic_core/migration/lab_scenarios.py": ("*_ledger.csv", "archive.zip", "bank_statement.csv", "fixed_assets.csv",
            "formula.csv", "intercompany.csv", "inventory_*.csv", "invoices.csv", "latin1_notes.csv", "notes.csv",
            "planted_header.csv", "takeout_contacts.csv", "xero_invoices.csv", "zeros.csv",),
        "agentic_core/interop/protocol_lab.py": ("made_up_addition.json",),
        "agentic_core/lab/harness.py": ("samples.json",),
    },
    "in a business's own repository (vsb_repos) or a business's own report, made as it is asked for": {
        "agentic_core/api/vsb.py": ("*.app_coverage.json", "*.manifest.json", "*.mobile.json", "*.ship.json", "*.webapp.json",
            "*.website.json", "ASSURANCE_PROFILE.json", "BOARD_PACK.json", "CHANGELOG.md", "EVIDENCE.md", "IDENTITY.md",
            "ORGANISATION.md", "OUTPUTS.md", "QUALITY.md", "RUN.md", "about.html", "app.json", "cascades.json",
            "coverage.json", "data.json", "genome.json", "latest.json", "sbom.json", "site.json", "solution.html",
            "versions.json",),
        "agentic_core/vbs/entity_repo.py": ("CHANGELOG.md", "DEPENDENCIES.md", "DEPLOY.md", "QUALITY.md", "app.json",
            "coverage.json", "sbom.json", "site.json",),
        "agentic_core/vbs/kits.py": ("data.json",),
        "agentic_core/organism/heartbeat.py": ("*.ship.json",),
        "agentic_core/assurance/entity.py": ("vsb-*.json",),
    },
    "a file of this repository, or its name in an answer, read and never a store": {
        "agentic_core/ai/native/coverage.py": ("*_REVIEW_CALIBRATION_RESULTS.json", "capacity_*.json",),
        "agentic_core/adapters/shapes.py": ("live_runs.json",),
        "agentic_core/api/instrument_cell.py": ("lead_model_*__llm__weights.json",),
        "agentic_core/ops/scorecard.py": (".fixture.json", "OPS_*.json",),
        "agentic_core/ops/inventory.py": ("requirements*.txt",),
        "agentic_core/ivva/requests.py": ("AUDIT_CALIBRATION.json",),
        "agentic_core/science/instruments.py": ("*_CLAIMS.json",),
        "agentic_core/owner_records.py": (".holdout-plants.json",),
        "agentic_core/synthesis/doc_linter.py": ("CONSTITUTION.md", "llms.txt",),
        "agentic_core/synthesis/grand_synthesis_engine.py": ("architecture_blueprint_*.md", "biomimetic_ingestion_*.md",
            "ecosystem_mastery_v127.0.md", "global_health_v126.0.md", "ingestion_*.md", "manifest_*.md", "synthesis_*.md",
            "web_scrape_report_*.md",),
        "agentic_core/interop/a2a/types.py": ("{package}.{name}.jsonschema.json",),
        "agentic_core/overload.py": ("openapi.json",),
        "agentic_core/privacy_facts.py": ("embed-test.html",),
        "agentic_core/site_hosts.py": ("robots.txt",),
        "agentic_core/api/scholar_review.py": ("pack.md",),
        "agentic_core/auth/core.py": ("pack.md",),
    },
    "the name of a download, an upload or a part of one, made in the answer": {
        "agentic_core/api/deliverables.py": ("slides.html", "video.html",),
        "agentic_core/api/v200/contribute.py": ("feedback-draft.txt",),
        "agentic_core/api/career.py": ("illustrative-listing-*.md",),
        "agentic_core/religious_domain/memorisation_extras/__init__.py": ("quran-portion-plan.json",),
        "agentic_core/mcp/projections.py": ("mcp-answer.json", "mcp-arguments.json", "vsb-*.json",),
    },
    "in a work folder of one call, which goes when the call ends": {
        "agentic_core/describe/_media_child.py": ("data.pkl",),
        "agentic_core/describe/media.py": ("input.bin", "request.json", "words.txt",),
        "agentic_core/ingestion/documents.py": ("request.json", "vbaproject.bin",),
        "agentic_core/religious_domain/recitation_scoring/acoustic_runtime.py": ("config.json", "request.json", "vocab.json",),
        "agentic_core/science/runs.py": ("request.json",),
        "agentic_core/ai/native/embeddings.py": ("texts.txt",),
        "agentic_core/adapters/agents/kit.py": ("gemini-settings.json", "recording.json",),
    },
    "in the register's jobs/*: a package of the platform's own work": {
        "agentic_core/api/commissions.py": ("close_notes.json",),
        "agentic_core/sandbox/package.py": ("close_notes.json", "k_line.txt", "message.txt", "notes.md",),
        "agentic_core/sandbox/replay.py": ("rp-*.json",),
    },
    "the end of a named store's name, or a copy set aside beside it when it could not be read": {
        "agentic_core/api/capital_fund.py": ("_created.json",),
        "agentic_core/economy/ledger.py": ("*.quarantine-*.json",),
        "agentic_core/organism/reconfiguration.py": ("*.quarantine-*-*.json",),
        "agentic_core/religious_domain/api.py": ("*.corrupt-*-*.json", "*.corrupt-*.json",),
        "agentic_core/religious_domain/memorisation_extras/plans.py": ("*.corrupt-*.json",),
        "agentic_core/interop/ledger_ends.py": (".ends.jsonl",),
        "agentic_core/ops/snapshots.py": ("grants.ends.jsonl",),
    },
    "in the register's agui/*, a movable root of the register, or the renderer's folder of NOBODYS": {
        "agentic_core/interop/agui/log.py": ("run-*.jsonl",),
        "agentic_core/api/genesis.py": ("*.json",),
        "agentic_core/api/marketplace.py": ("*.json",),
        "agentic_core/mcp/grants.py": ("*.json",),
        "agentic_core/synthesis/content_production.py": ("*.py",),
    },
    "a sale's receipt, in the register's marketplace/receipts/*": {
        "agentic_core/economy/book_reversals.py": ("*.json",),
    },
    "in the register's integration/*, whose rows are erased and carried by the person they are of": {
        "agentic_core/person_rows.py": ("bounty.json",),
        "agentic_core/api/integration_surface.py": ("bounty.json", "prefs_*.json",),
    },
    "in the platform's logs folder, which NOBODYS names": {
        "agentic_core/ai/ceo/autonomy_pipelines.py": ("introspection.json", "post_mortem_*.json", "v1.0_ROADMAP.md",),
    },
    "outside the data folder, on the Owner's machine: a key, a marker list, or the disk a witness is kept on": {
        "agentic_core/owner_signing.py": ("owner_signing_key.pem",),
        "agentic_core/privacy_exposure.py": ("private_markers.txt",),
        "agentic_core/interop/witness.py": ("*.*.witness.json",),
    },
}


def _text(n) -> str:
    """A path's own text, "*" where it is computed."""
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        return n.value
    if isinstance(n, ast.JoinedStr):
        return "".join(_text(v) for v in n.values)
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
        return _text(n.left) + _text(n.right)
    return "*"


def _joined(n) -> tuple:
    """(what a path is joined to, its parts) for one written with os.path.join, joinpath, "/", "+" or an f-string; else ()."""
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
        if n.func.attr == "join" and ast.unparse(n.func.value).endswith("path") and n.args:
            return n.args[0], [_text(a) for a in n.args[1:]]
        if n.func.attr == "joinpath":
            return n.func.value, [_text(a) for a in n.args]
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div):
        parts, x = [], n
        while isinstance(x, ast.BinOp) and isinstance(x.op, ast.Div):
            parts.insert(0, _text(x.right))
            x = x.left
        return x, parts
    if isinstance(n, ast.JoinedStr) and n.values and isinstance(n.values[0], ast.FormattedValue):
        rest = "".join(_text(v) for v in n.values[1:])
        return (n.values[0].value, [rest.lstrip("/")]) if rest.startswith("/") else ()
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add) and _text(n.right).startswith("/"):
        return n.left, [_text(n.right).lstrip("/")]
    return ()


@functools.lru_cache(maxsize=4)
def _found(root: pathlib.Path) -> dict:
    """{(module, what it names)}: as "names" and "joins" above."""
    out = collections.defaultdict(set)
    for p in sorted((root / "agentic_core").rglob("*.py")):
        rel, t = p.relative_to(root).as_posix(), ast.parse(p.read_text(encoding="utf-8"))
        within = {id(v) for n in ast.walk(t) if isinstance(n, ast.JoinedStr) for v in n.values}
        said = {id(n.value) for n in ast.walk(t) if isinstance(n, ast.Expr)}
        also = {a.asname for n in ast.walk(t) if isinstance(n, ast.ImportFrom) for a in n.names if a.name == "data_path" and a.asname}
        for n in ast.walk(t):
            if id(n) in within or id(n) in said:
                continue
            if isinstance(n, (ast.Constant, ast.JoinedStr)):
                name = _text(n).split("/")[-1]
                if NAME.fullmatch(name) and re.search(r"\w{2}", name.rsplit(".", 1)[0]):
                    out[(rel, name)].add("name")
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in also and n.args:
                out[(rel, "/".join(_text(a) for a in n.args))].add("join")
            got = _joined(n)
            if got:
                base = ast.unparse(got[0])
                if "__file__" not in base and (ROOTED.search(base) or re.search(r"\.parent$", base)):
                    first = "/".join(got[1]).strip("/")
                    if first and first.split("/")[0] not in ("*", "..", "."):
                        out[(rel, first)].add("join")
    return dict(out)


def ways(root, known) -> list:
    """What the code names or joins that no table accounts for. known: the paths and names store_census has."""
    known = {k.strip("/") for k in known}
    #  a pattern that would match any name accounts for none
    sharp = {k for k in known if "*" not in k or len(re.sub(r"\.\w+$|\W", "", k.split("/")[-1])) > 2 or "/" in k}
    names = {k.split("/")[-1] for k in sharp if "*" not in k.split("/")[-1] or len(re.sub(r"\.\w+$|\W", "", k.split("/")[-1])) > 2}
    tracked = {x.split("/")[-1] for x in subprocess.run(["git", "ls-files"], cwd=str(ROOT), capture_output=True, text=True,
                                                         encoding="utf-8").stdout.split("\n")}
    said = {(m, x) for _why, rows in SAID.items() for m, xs in rows.items() for x in xs}
    out, used = [], set()
    for (rel, what), how in sorted(_found(pathlib.Path(root or ROOT)).items()):
        last = what.split("/")[-1]
        if any(fnmatch.fnmatchcase(last, k) or fnmatch.fnmatchcase(k, last) and "*" not in k and len(last) > 6 for k in names) \
                or last in tracked or any(fnmatch.fnmatchcase(what, k) or k.startswith(what + "/") for k in sharp):
            continue
        if (rel, what) in said:
            used.add((rel, what))
            continue
        out.append(f"{what}: named in {rel} ({' and '.join(sorted(how))}), and nothing says what is kept there")
    if root is None:
        out += [f"{x}: said of {m}, which no longer names it" for m, x in sorted(said - used)]
    return out
