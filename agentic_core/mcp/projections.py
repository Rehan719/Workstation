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


#  every projection, with the scope it is served in ("both": a platform grant and an entity grant)
PROJECTIONS = (("resources.list", "both"), ("resources.contract", "both"), ("resources.availability", "both"),
               ("compositions.propose", "platform"), ("entity.overview", "entity"), ("entity.cascades", "entity"),
               ("plan.status", "platform"))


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
