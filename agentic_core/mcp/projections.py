"""W2903 (MCP-A03, P14.3, P14.4) - THE PROJECTIONS: what the platform's read-only stdio server answers, and nothing more.

Each answer is of one of the two non-personal classes an MCP host may carry (docs/PERMITTED_USE.json
mcp_host_owner_machine): platform_metadata or entity_metadata (agentic_core/ai/data_class.py). Each is built from
named fields only (never a description, an objective, an output, a prompt, a mission or a plan's title), filtered by
the exclusion list (agentic_core/mcp/exclusions.py), and then SCREENED (S5): data_class.why_kept over the answer in
kept_text_form (the one normalised form: NFKC, casefolded, marks and invisible characters stripped) AND
privacy_exposure.screen_bytes over its bytes. One finding withholds the whole answer with the fixed WITHHELD sentence.

  resources.list          every non-excluded registration: id, namespace and the three classes
  resources.contract      one registration's contract: version, digest, classes, inputs' names, yields, persists
  resources.availability  "endpoint not checked (no server process)" (C8): nothing is probed
  compositions.propose    requirement words screened FIRST (a kept word withholds before select() runs); select()'s
                          result filtered by the exclusion list; saves and runs nothing (platform scope)
  entity.overview         an entity's id, name, stage, status, created_at and its profile's mcp_profile
  entity.cascades         its cascade runs: ids, created_at, resource ids, outcome words, durations, digests; never
                          the mission, an output or a prompt
  plan.status             item ids and done states, and counts by phase: NEVER A TITLE (platform scope)
  person.entities         (W2917, MCP-B04; person scope) the entities the grant's person owns NOW: id, name, stage,
                          status and created_at (is_owner re-checked at every read; never may())
  person.grants           (W2917; person scope) that person's own grants and the agreements naming an entity they own:
                          ids, scopes, dates and state words (grants.of_owner)
  migration.status        (W3121, BM-20, merged round G41; an entity scope) the entity's migration mandates: ids,
                          state words, counts per zone, ledger counts by disposition, open exceptions and step
                          states; never a record, a name as stated, a header or any text of a mandate
  agreed.overview,        (W2912, MCP-C01; an entity scope) a PROVIDER entity's overview or cascades, read by the
  agreed.cascades         consumer entity's grant only while an agreement between exactly those two stands
                          (federation.allows): the same projections as entity.overview and entity.cascades

THE GOVERNANCE PANEL (W2917, P14.16): governance_panel(viewer) - the rows, the grants (scope and expiry) and the
agreements as ids, counts and state words only, never a result's text, a percentage or a single score; held for the
review accounts (holds.is_open on the panel's hold). Read by the one Centre page (merged round G41), not served here.

Children's, care and religious material, and money, never appear: their forms and the privileged resources are
excluded, the kept words withhold, and no projection reads a ledger, a person's record or a plan's text."""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

WITHHELD = ("withheld: this answer held material the platform keeps (a kept word or a person's detail), so none of "
            "it is given")
AVAILABILITY = "endpoint not checked (no server process)"
MAX_REQUIREMENTS = 20
MAX_REQUIREMENT_CHARS = 200
_WORD = re.compile(r"^[a-z][a-z0-9_ -]{0,39}\Z")
_RUN_ID = re.compile(r"^[A-Za-z0-9_.:-]{1,80}\Z")
_DIGEST = re.compile(r"^[0-9a-f]{16,128}\Z")
_CONTRACT_FIELDS = ("id", "contract_version", "namespace", "side_effect_class", "data_class", "trust_class",
                    "schema_digest", "yields", "persists", "takes_no_input", "required", "capabilities")


#  every projection, with the scope it is served in ("both": a platform grant and an entity grant; a person grant
#  serves the resources, its own entities' overview and cascades, and its two person projections: W2917)
PROJECTIONS = (("resources.list", "both"), ("resources.contract", "both"), ("resources.availability", "both"),
               ("compositions.propose", "platform"), ("entity.overview", "entity"), ("entity.cascades", "entity"),
               ("plan.status", "platform"), ("person.entities", "person"), ("person.grants", "person"),
               ("agreed.overview", "entity"), ("agreed.cascades", "entity"), ("migration.status", "entity"))
#  W2917 (P14.16) - the panel's hold: built, held from the public, open to the review accounts (docs/HOLDS_REGISTER.json)
PANEL_HOLD = "H56"
PANEL_HELD = ("held: the MCP governance panel is shown to the review accounts only while its hold stands "
              "(docs/HOLDS_REGISTER.json)")


class Withheld(Exception):
    """An answer one screen found material in."""


def screen(answer: Any) -> str:
    """The answer as the text sent, or Withheld when either screen finds anything."""
    from agentic_core import privacy_exposure
    from agentic_core.ai import data_class as dc
    text = json.dumps(answer, sort_keys=True, ensure_ascii=False)
    if dc.why_kept(None, dc.kept_text_form(text)) is not None:
        raise Withheld("kept")
    if privacy_exposure.screen_bytes("mcp-answer.json", text.encode("utf-8")):
        raise Withheld("privacy")
    return text


def _listable() -> List[str]:
    from agentic_core.api import resource_fabric as fab
    from agentic_core.mcp import exclusions
    return exclusions.listable([r["id"] for r in fab._REGISTRY])


def resource_known(rid: str) -> bool:
    return rid in set(_listable())


def resources_list() -> Dict[str, Any]:
    from agentic_core.api import instrument_cell as ic
    out = []
    for rid in _listable():
        c = ic.contract(rid)
        out.append({k: c.get(k) for k in ("id", "namespace", "side_effect_class", "data_class", "trust_class")})
    return {"class": "platform_metadata", "resources": out}


def resource_contract(rid: str) -> Dict[str, Any]:
    from agentic_core.api import instrument_cell as ic
    c = ic.contract(rid)
    body = {k: c.get(k) for k in _CONTRACT_FIELDS}
    body["inputs"] = sorted(str(k) for k in (c.get("inputs") or {}))          # the parameters' names only
    return {"class": "platform_metadata", "contract": body}


def resource_availability(rid: str) -> Dict[str, Any]:
    return {"class": "platform_metadata", "id": rid, "availability": AVAILABILITY}


def compositions_propose(requirements: Any) -> Dict[str, Any]:
    """Screened first; select() then filtered by the exclusions. Raises Withheld, or ValueError for arguments not
    taken (a list of 1..20 texts of at most 200 characters)."""
    from agentic_core.ai import data_class as dc
    from agentic_core.mcp import exclusions
    if not isinstance(requirements, list) or not 1 <= len(requirements) <= MAX_REQUIREMENTS or not all(
            isinstance(r, str) and 0 < len(r) <= MAX_REQUIREMENT_CHARS for r in requirements):
        raise ValueError("requirements")
    if dc.why_kept(None, *[dc.kept_text_form(r) for r in requirements]) is not None:
        raise Withheld("kept")                              # before select() ever reads them
    from agentic_core import privacy_exposure
    if privacy_exposure.screen_bytes("mcp-arguments.json", json.dumps(requirements).encode("utf-8")):
        raise Withheld("privacy")
    from agentic_core.api import instrument_cell as ic
    res = ic.select([dc.kept_text_form(r) for r in requirements])
    sel = [{"id": s["id"], "covers": len(s.get("covers") or [])} for s in res.get("selected") or []
           if not exclusions.excluded(s["id"])]
    return {"class": "platform_metadata", "selected": sel, "uncovered": len(res.get("uncovered") or []),
            "saved": False, "ran": False}


def entity_overview(entity: Dict[str, Any]) -> Dict[str, Any]:
    from agentic_core.assurance import entity as ae
    return {"class": "entity_metadata", "vsb_id": entity.get("vsb_id"), "name": entity.get("name"),
            "stage": entity.get("stage"), "status": entity.get("status"), "created_at": entity.get("created_at"),
            "mcp_profile": ae.mcp_profile(entity)}


def _word(v: Any) -> Optional[str]:
    return v if isinstance(v, str) and _WORD.match(v) else None


def entity_cascades(vsb_id: str) -> Dict[str, Any]:
    from agentic_core.config import data_path, read_json_strict
    from agentic_core.mcp import exclusions
    rows = read_json_strict(data_path("org_cascade_runs.json"), list, expect=list)
    out = []
    for r in rows:
        if not isinstance(r, dict) or str(r.get("business_plan_scope") or "") != vsb_id:
            continue
        reqs = [f for f in (r.get("fabric_requisitions") or []) if isinstance(f, dict)]
        rids = [str(f.get("resource")) for f in reqs if isinstance(f.get("resource"), str)]
        out.append({"run_id": r.get("run_id") if isinstance(r.get("run_id"), str) and _RUN_ID.match(r["run_id"])
                    else None,
                    "created_at": r.get("created_at") if isinstance(r.get("created_at"), str) else None,
                    "resources": exclusions.listable(rids),
                    "outcomes": sorted({w for w in (_word(f.get("outcome")) for f in reqs) if w}),
                    "governance": _word(r.get("governance")),
                    "duration_ms": r.get("duration_ms") if isinstance(r.get("duration_ms"), (int, float)) and
                    not isinstance(r.get("duration_ms"), bool) else None,
                    "delivery_sha256": r.get("delivery_sha256") if isinstance(r.get("delivery_sha256"), str) and
                    _DIGEST.match(r["delivery_sha256"]) else None})
    return {"class": "entity_metadata", "vsb_id": vsb_id, "cascades": out}


def migration_status(vsb_id: str) -> Dict[str, Any]:
    """W3121 (BM-20) - the entity's migration mandates as ids, state words and counts (never record content)."""
    import pathlib
    from agentic_core.migration import execute as X, fidelity as FI, mandate as M, staging as ST
    out = []
    folder = pathlib.Path(M.root()) / "mandates"
    for f in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        if not M.valid_id(f.stem):
            continue
        try:
            rec = M.current(f.stem)
        except Exception:                                   # noqa: BLE001 - a record not read whole is not listed
            continue
        if rec is None or M.entity_of(rec) != vsb_id:
            continue
        st = ST._read(f.stem)
        zones = {z: 0 for z in ST.ZONES + (ST.AFTER_VALIDATED,)}
        for r in st["records"].values():
            if not r.get("erased") and r.get("zone") in zones:
                zones[r["zone"]] += 1
        disp = {d: 0 for d in FI.DISPOSITIONS}
        for lg in FI._read(f.stem)["ledgers"].values():
            for d in FI.DISPOSITIONS:
                disp[d] += int(((lg.get("dispositions") or {}).get(d) or {}).get("count") or 0)
        ex = X.state(f.stem)
        steps: Dict[str, int] = {}
        for s in (ex.get("steps") or {}).values():
            w = _word(s.get("state")) if isinstance(s, dict) else None
            if w:
                steps[w] = steps.get(w, 0) + 1
        out.append({"mandate_id": f.stem, "state": M.answer(rec)["state"], "migration": _word(ex.get("state")),
                    "zones": zones, "dispositions": disp, "staging_exceptions": len(st["exceptions"]),
                    "steps": steps})
    return {"class": "entity_metadata", "vsb_id": vsb_id, "mandates": out}


def plan_status() -> Dict[str, Any]:
    """Item ids and done states, counts by phase: never a title (the plan's titles name the Qur'an and children's
    accounts)."""
    from agentic_core import plan_followups as pf
    items = pf.plan_items(pf.PROMPT.read_text(encoding="utf-8"))
    by: Dict[str, Dict[str, int]] = {}
    out = []
    for it in items:
        slot = str(it.get("slot") or "")
        if not re.match(r"^P\d+\.\d+\Z", slot):
            continue
        ph = slot.split(".")[0]
        c = by.setdefault(ph, {"items": 0, "done": 0})
        c["items"] += 1
        c["done"] += 1 if it.get("done") else 0
        out.append({"id": slot, "done": bool(it.get("done"))})
    return {"class": "platform_metadata", "items": out, "phases": by}


# ── W2917 (MCP-B04): person scope ───────────────────────────────────────────────────────────────────────────────────
def person_entities(grant: Dict[str, Any]) -> Dict[str, Any]:
    """The entities the grant's person owns now (grants.person_owns at this read; never may()): named fields only."""
    import pathlib
    from agentic_core.config import data_path
    from agentic_core.mcp import grants
    out = []
    folder = pathlib.Path(data_path("vsb_entities"))
    for f in sorted(folder.glob("vsb-*.json")) if folder.is_dir() else []:
        vid = f.stem
        if not grants.person_owns(grant, vid):
            continue
        ent = grants._entity(vid) or {}
        out.append({"vsb_id": vid, "name": ent.get("name"), "stage": ent.get("stage"), "status": ent.get("status"),
                    "created_at": ent.get("created_at")})
    return {"class": "entity_metadata", "entities": out}


def person_grants(grant: Dict[str, Any]) -> Dict[str, Any]:
    """That person's own grants and agreements (per-owner grants): ids, scopes, dates and state words."""
    from agentic_core.mcp import grants
    acct = grants._account_by_id(grant.get("account_id"))
    mine = grants.of_owner(acct) if acct is not None else {"grants": [], "agreements": []}
    return {"class": "platform_metadata", **mine}


# ── W2917 (P14.16): the governance panel, held for the review accounts ─────────────────────────────────────────────
def governance_panel(viewer: Any) -> Dict[str, Any]:
    """The MCP governance panel: the rows of docs/MCP_SERVERS.json (ids and admission words), the grants (id, kind,
    scope, expiry, state word) and the agreements (ids, tools, expiry, state word), and counts by state. Ids, counts
    and words only: never a result's text, a percentage or a single score. Held: shown only to a viewer the panel's
    hold opens for (the review accounts); anyone else gets the held sentence and nothing more."""
    import pathlib
    from agentic_core import holds
    from agentic_core.mcp import federation, grants
    if not holds.is_open("H56", viewer):                # PANEL_HOLD
        return {"held": True, "said": PANEL_HELD}
    root = pathlib.Path(__file__).resolve().parents[2]
    try:
        servers = json.loads((root / "docs" / "MCP_SERVERS.json").read_text(encoding="utf-8"))
        rows_ = (servers.get("rows") or []) if isinstance(servers, dict) else []
    except (OSError, ValueError):
        rows_ = []
    from agentic_core.ai import use_register
    srv = [{"id": r.get("id"), "lifecycle": _word(r.get("lifecycle")) or "proposed",
            "tools": len(r.get("tools") or []),
            "admitted": "admitted" if use_register.mcp_admitted("mcp_reference_synthetic") else "not admitted"}
           for r in rows_ if isinstance(r, dict) and isinstance(r.get("id"), str)]
    ledger = grants.read()
    gs = [{"id": r.get("id"), "scope": r.get("scope"), "expires_at": r.get("expires_at"),
           "state": grants.state_word(r)} for r in ledger if r.get("kind") == grants.KIND_MCP]
    ags = [{"id": r.get("id"), "provider": r.get("provider"), "consumer": r.get("consumer"),
            "tools": list(r.get("tools") or []), "expires_at": r.get("expires_at"),
            "state": federation.refusal(r, ledger) or "in_force"}
           for r in ledger if r.get("kind") == grants.KIND_AGREEMENT]
    counts: Dict[str, Dict[str, int]] = {"grants": {}, "agreements": {}}
    for k, items in (("grants", gs), ("agreements", ags)):
        for it in items:
            counts[k][it["state"]] = counts[k].get(it["state"], 0) + 1
    return {"held": False, "rows": srv, "grants": gs, "agreements": ags, "counts": counts,
            "calls": _calls_shown()}


def _calls_shown() -> Dict[str, Any]:
    """G58 (FU-2871) - the stdio server's record of its calls: the last entries (when, the grant's id, read or call, the
    projection's word, the outcome word) and the counts by outcome. Ids, counts and words only."""
    from agentic_core.mcp import calls
    return calls.last()
