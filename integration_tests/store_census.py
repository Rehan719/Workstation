"""G186 step 4 (FU-9909) - WHOSE EVERY STORE IS: NO STORE THE CODE WRITES GOES UNSAID. Not a test module.

Two of the stores that kept a person's words after their erasure stood in the retention register and in the bundle's own
table with a reason, and the reason was not so; the third's writer did not know an owner at all. So nothing here guesses from
a field's name which store has an owner. Every path the code joins to its data folder (paths(), read from the parsed code,
the register's own walk beside it) must be one of these, or wrong() says its name:
  the erasure has a method for it, or the register keeps it with its reason;
  a rule of a person's bundle carries it (PERSON_STORES, PERSON_PARTS, PERSON_READ);
  NOBODYS gives the reason it holds no person's record, for that store by its name;
  OPEN names it as a store that does hold one and that no erasure reaches yet, with the register row that is to mend it.
A row here for a store that has since been given an erasure, or that no code writes, is wrong too."""
from __future__ import annotations

import ast
import fnmatch
import functools
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
QMS, MARK = "computed:agentic_core/vbs/qms.py:", "computed:agentic_core/vbs/dcms.py:_marker_path"
OPEN = {"FU-9911": (
    "handoffs", "agent_messages", "evolution_proposals.json", "qms_state_vbs.json", QMS + "_load_state", QMS + "_save_state",
    "meeting_log.json", "board_directives.json", "delivery_acceptances.json", "avatars/ratifications.json", "horizon/intent.json",
    "integration")}
NOBODYS = {
    "a key, a lock, a mark or a counter: no person's words and no account": (
        "SANDBOX.json", "avatar_keys.json", "audit_model_tag.key", "jwt_secret.key", "economy_gate_locks", "lab/STOP", MARK,
        "recovery_slot.json", "science/egress_counts.json", "demo_seed.json", "dcms_ledger.anchor.json"),
    "the platform's settings, models, figures, catalogues and its own work: at most the name of the administrator who changed one": (
        "agent_hub_retention.json", "avatars/balance_objectives.json", "training_lineage.json", "chroma_db",
        "computed:agentic_core/api/economy.py:name_protected_entities", "governance/protected_entities.json",
        "frontier/platform_sessions.json", "genome_engine/constitution.json", "genomes", "l7_registry.json", "lab/runs",
        "lab/requests_signature.json", "model_baselines.json", "model_health_baselines.json", "model_lifecycle.json",
        "organism_autonomy.json", "organism_config.json", "organism_config_history.json", "organism_suspension.json",
        "sovereign_evolution_roadmap.json", "tier_development.json", "tier_identity.json", "science/hazard_screen/patterns.json",
        "science/calibration_set.json", "capability_evaluations.json", "capability_decisions.json", "capability_proposals.json",
        "horizon/consumption.json", "horizon/lessons.json", "horizon/asset_index.json", "horizon/inbox", "logs",
        "meta/genome_ledger.json", "meta/ueg_graph.json", "method_amendments.json", "method_breaches.json", "review_misses.json",
        "review_calibration_runs.json", "review_tier_records.json", "operations_outcomes.json", "ops_observations.json",
        "ops_briefs.json", "ops_sandbox/sink.jsonl", "ops_sandbox/dead_letter.jsonl", "ops_approvals.json", "request_log.jsonl",
        "science/hazard_screen/record.jsonl", "law_reads/reads.jsonl",
        "computed:agentic_core/science/observatory.py:_due_path"),
    "the platform's records of documents and acts under an entity's or a system's name, in a chain an entry cannot leave": (
        "dcms_ledger.jsonl", "dcms_registry.json", "ueg_audit.log", "token_ledger_snapshot.json"),
    "a business's own record, kept with it (decision 19) and in its own bundle or said there": (
        "computed:agentic_core/economy/profiles.py:_path", "deliverable_costs.json", "economy", "economy_invoices.json", "economy_venture_funding_share.json",
        "economy_charity_directives.json", "economy_charity_signals.json", "economy_owner_accruals_pending.json",
        "economy_pending_transfers.json", "economy_waterfall_overrides.json", "entity_signatures.json", "entity_specialists.json",
        "revenue_events.json", "vsb_compliance_history.json", "vsb_contracts.json", "vsb_repos", "transformation_runs",
        "compliance_certificates.json", "computed:agentic_core/org/observations.py:_kept_path"),
    "a drawing or a draft the platform renders, under a name that says nobody's; G188 names it where it is written": (
        "computed:agentic_core/synthesis/content_production.py:generate_manim_animation",
        "computed:agentic_core/synthesis/content_production.py:produce_scientific_draft"),
}
#  what the wider walk meets that no register entry names: a path the platform never writes under its data folder, or one that
#  a named store holds under another root
ELSEWHERE = {
    "a tracked file, a checked repository or a lab's own folder, read and not a store": (
        "Dockerfile", "agentic_core", "agentic_core/*", "docs", "docs/*", "scripts", "scripts/*", "models", "manifest.json", "pj", "lab_e3_result.json",
        "lab_protocol_result.json", "l", "rows", "ueg.json", "made_up_store.json", ".*.making", ".marker_key", "genome"),
    "the data folder itself, and the AI memory's file in it": ("data", "data/memory.json"),
    "a folder named between two entities (the register's org_between/*)": ("*__*",),
    "inside a mandate's folder (the register's migrations/**)": ("mandates", "mandates/*.json", "keys/bundle_signing.key", "customer_entities.json", "step_jobs.json", "synthetic",
                                                                 "upload_tickets.json"),
    "in the register's mcp/*": ("calls.json", "grants.json"),
    "a key's sidecar folder, named by its writer beside the key": ("capability_sidecar", "capability_sidecar/*"),
    "the held Sole Trader Pack's ledger: its hold is the Owner's, and nothing is written while it stands": (
        "sole_trader_pack/ledger.json",),
    "G188's (FU-9906)": ("realms",),
    "a store of OPEN or NOBODYS, by its file's own name": ("activity_*.json", "draft_*_*.tex"),
}


@functools.lru_cache(maxsize=4)
def _walk(package: pathlib.Path) -> dict:
    from agentic_core import retention as R
    return R.enumerate_stores(package)


@functools.lru_cache(maxsize=4)
def paths(root=None) -> dict:
    """{a path as the code spells it ("*" where it is computed): the files that join it to the data folder}."""
    root, found = pathlib.Path(root or ROOT), {}
    for p in sorted((root / "agentic_core").rglob("*.py")):
        t = ast.parse(p.read_text(encoding="utf-8"))
        consts = {n.targets[0].id: n.value.value for n in t.body if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(
            n.targets[0], ast.Name) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)}

        def val(n):
            if isinstance(n, ast.Constant) and isinstance(n.value, str):
                return n.value
            if isinstance(n, ast.JoinedStr):
                return "".join(v.value if isinstance(v, ast.Constant) else "*" for v in n.values)
            return consts.get(n.id, "*") if isinstance(n, ast.Name) else "*"
        for n in ast.walk(t):
            got = None
            if isinstance(n, ast.Call) and n.args:
                f = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
                if re.search(r"data_path|data_dir|_data\b|data_file|_store_path|instance_path", f):
                    got = "/".join(val(a) for a in n.args)
            elif isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div):
                parts, x = [], n
                while isinstance(x, ast.BinOp) and isinstance(x.op, ast.Div):
                    parts.insert(0, val(x.right))
                    x = x.left
                if re.search(r"data|root\(\)|_root|base", ast.unparse(x), re.I):
                    got = "/".join(parts)
            if got and got.split("/")[0] not in ("*", ""):
                found.setdefault(got, set()).add(p.relative_to(root).as_posix())
    return found


def wrong(root=None, register=None) -> list:
    """What is not so, said by its store; [] when every store the code writes is accounted for."""
    from agentic_core import retention as R
    from agentic_core.auth import erase_person as EP
    from agentic_core.migration import bundle as B
    register = register or R.load_register()
    reg = {e["store"]: e for e in register["stores"] + (register.get("pending") or [])}
    nobodys = [s for v in NOBODYS.values() for s in v]
    opened = [s for v in OPEN.values() for s in v]
    carried = [r[0] for r in B.PERSON_STORES] + [r[0] for r in B.PERSON_PARTS] + list(B.PERSON_READ)

    def met(store: str, e: dict) -> bool:
        lives = [re.sub(r"\{[a-z_]+\}|<[^>]+>", "*", p) for p in (e.get("lives") or [store])]
        return bool(e.get("erasure") or e.get("kept") or store in R.ERASERS or store in EP.HOOKS or any(
            fnmatch.fnmatchcase(x, c) for p in lives for x in B._samples(p) for c in carried))
    out, walk = [], _walk(pathlib.Path(root or ROOT) / "agentic_core")
    for s in walk:
        if s.startswith("root:"):
            continue                                        # the variable that moves a store named here itself
        n = (nobodys + opened).count(s) + met(s, reg.get(s, {}))
        if n != 1:
            out.append(f"{s}: " + ("no erasure, no reason and no bundle rule names it" if n == 0 else "said twice"))
    if root is None:
        out += [f"{s}: named here, and no code writes it" for s in nobodys + opened if s not in walk]
    lives = [re.sub(r"\{[a-z_]+\}|<[^>]+>", "*", p) for e in reg.values() for p in (e.get("lives") or [e["store"]])]
    names = {s for s in reg}
    other = [p for v in ELSEWHERE.values() for p in v]
    for p, files in sorted(paths(root).items()):
        if p in names or any(fnmatch.fnmatchcase(p, q) or q.startswith(p.rstrip("/") + "/") or fnmatch.fnmatchcase(q, p) for q in lives) \
                or any(fnmatch.fnmatchcase(p, q) for q in other):
            continue
        out.append(f"{p}: joined to the data folder in {sorted(files)[0]}, and nothing says whose it is")
    #  review 1 - and what is opened by a path no walk for data_path() sees
    from integration_tests import store_census_ways
    return out + store_census_ways.ways(root, [*lives, *names, *other, *nobodys, *opened, *carried])


if __name__ == "__main__":
    for line in wrong():
        print(line)
