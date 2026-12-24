"""W2901 (MCP-A01, P14.1) - WHAT NO MCP SURFACE LISTS OR PROJECTS, derived from the registry and pinned.

Excluded (the integrated MCP design of 6 Dec 2026, section 3b, and 1b section 20):
  * the fifteen kept forms: every domain form of a domain whose material stays on the platform - religion, care and
    education (agentic_core/ai/data_class.py KEPT_IN_DOMAINS) and law (the live legal matter, BARRED legal_matter: a Law
    tool may be composed from the matter's folder, and the Law tools stay on the platform with it);
  * six privileged resources: the loop's sandbox, an entity's spawning and establishing, the capital fund, change
    control and sovereign evolution (each moves money, makes an entity, or changes what the platform may do);
  * any registration whose data class (resource_fabric._CONTRACT) the Owner's rulings keep on the platform (BARRED):
    G16's nine migration file readers (customer_import) among them, and (G20, FU-2689) the federated compliance
    check (religious_content).

EXCLUDED is pinned by hand; derive() computes it from the registry now; test_w2901_ holds the two equal, so a form
added to a kept domain, or a kept class given to a registration, fails the guard until it is pinned here. excluded()
reads both (the union), so a registration the pin has not caught up with is excluded all the same."""
from __future__ import annotations

from typing import Dict, Iterable, List

#  the domains whose forms are kept: KEPT_IN_DOMAINS's, and law for the legal matter
LEGAL_DOMAIN = "law"
PRIVILEGED: Dict[str, str] = {
    "sandbox": "the loop's sandbox: a worker-only build, run only by its own job kind",
    "vsb_spawn": "spawns an entity",
    "genesis_establish": "establishes an entity",
    "capital_fund": "the capital fund: money",
    "change_control": "change control: what the platform may change, and who approves it",
    "sovereign_evolution": "sovereign evolution: the platform's own change of itself",
}

EXCLUDED = frozenset({
    # the fifteen kept forms
    "form_law_analyse", "form_law_research", "form_law_generate",
    "form_edu_curriculum", "form_edu_lesson_plan", "form_edu_feedback", "form_edu_assessment",
    "form_care_plan", "form_care_risk_assess", "form_care_safeguarding", "form_care_handover",
    "form_rel_fiqh_research", "form_rel_hadith", "form_rel_halal", "form_rel_tafsir",
    # the six privileged resources
    "sandbox", "vsb_spawn", "genesis_establish", "capital_fund", "change_control", "sovereign_evolution",
    # G16 (BM-04): the nine migration file readers, whose data class customer_import is barred (never sent)
    "migration_reader_delimited", "migration_reader_xlsx", "migration_reader_json", "migration_reader_xml",
    "migration_reader_email", "migration_reader_calendar", "migration_reader_pdf", "migration_reader_docx",
    "migration_reader_zip",
    # G24 (BM-14, W3115 in part): the SQLite source, customer_import too
    "migration_reader_sqlite",
    # G20 (FU-2689): the federated compliance check declares religious_content (its Sharia and Halal frameworks), kept
    "compliance",
    # G86: the two protocol jobs that carry an outside peer's material (peer_material, barred)
    "protocol_a2a_task", "protocol_agui_run",
})


def _kept_form_domains() -> frozenset:
    from agentic_core.ai import data_class as _dc
    return frozenset(set(_dc.KEPT_IN_DOMAINS) | {LEGAL_DOMAIN})


def derive() -> Dict[str, str]:
    """Every excluded registration with why, computed from the registry and the data-class register now."""
    from agentic_core.ai import data_class as _dc
    from agentic_core.api import resource_fabric as _fab
    kept_domains = _kept_form_domains()
    out: Dict[str, str] = {}
    for f in _fab._FORMS:
        d = str(f.get("domain") or "").lower()
        if d in kept_domains:
            out[f["id"]] = (f"a kept form: the {d} domain's material stays on the platform"
                            + (" (the legal matter)" if d == LEGAL_DOMAIN else f" ({_dc.KEPT_IN_DOMAINS[d]})"))
    for rid, why in PRIVILEGED.items():
        if rid in _fab._BY_ID:
            out.setdefault(rid, f"a privileged resource: {why}")
    for r in _fab._REGISTRY:
        c = (_fab._CONTRACT.get(r["id"]) or {}).get("data_class")
        if c in _dc.BARRED:
            out.setdefault(r["id"], f"its data class {c} is kept on the platform: {_dc.BARRED[c]}")
    return out


def excluded(rid: str) -> bool:
    """True for a registration no MCP surface may list or project (the pin and the derivation both read)."""
    return rid in EXCLUDED or rid in derive()


def listable(ids: Iterable[str]) -> List[str]:
    """The ids an MCP surface may list, in the order given: every excluded one taken out."""
    gone = set(EXCLUDED) | set(derive())
    return [i for i in ids if i not in gone]
