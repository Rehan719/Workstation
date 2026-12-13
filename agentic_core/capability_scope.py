"""OS-02b (W3007; P15.10, merged round G29) - AN ENTITY INHERITS THE PLATFORM'S CAPABILITIES BY REFERENCE, LICENCE-SCOPED.

THE RULE (the OSICAE design, section 5): a generated entity inherits the platform's CONTROLS and NO capability
authority. Its runs are served by the platform's current incumbents, filtered by the licence scope; it has no lead, no
search, no promotion, no retirement and no credential of its own, and nothing of another entity's (its parent's
among them). This module is the scope's one reader:

  incumbents_digest()       the JCS sha256 of the ONE register's incumbents section (docs/CAPABILITY_CENSUS.json
                            "functions"): the capability set in force. Each entity's profile records it at birth
                            (agentic_core/assurance/entity.py, the key capability_profile), and each cascade record and
                            run carries it (capability_digest), so an entity's history says which capability set
                            produced it after any later promotion or retirement. Never rewritten.
  profile_default(parent)   the profile's capability_profile key: profile_version 1, the digest at birth, the licence
                            scope, leads / search / promotion / credentials none, inherits "by reference". A child
                            (mitosis) gets a fresh default naming its parent; nothing of the parent's is copied.
  serving_licence()         the licence class of what serves a model stage NOW: the native floor (the platform's own
                            code) when no local model serves, else the promoted or configured local model's class read
                            from the pool slot whose tag it is (V11's table, capability_lifecycle.classify_licence).
                            A model that matches no slot is "unknown": never guessed.
  entity_stage_refusal()    None, or the refusal of a model stage run for an entity whose serving class is not in the
                            licence scope (permissive, or a class the Owner has ruled commercial-use permitted: none
                            yet). The refusal names the CLASS, never the model. The platform's own runs (no entity) are
                            not scoped: a non-commercial incumbent may still serve the platform's own work.

Nothing here reads the network beyond the local runtime's own list the gateway already reads, writes a file, sets a
switch, promotes or approves anything."""
from __future__ import annotations

import json
import pathlib
import threading
from typing import Any, Dict, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
CENSUS = ROOT / "docs" / "CAPABILITY_CENSUS.json"
PROFILE_VERSION = 1
LICENCE_SCOPE = "commercial-use classes only"
#  the classes an entity's stage may be served by: permissive (V11's one passing class), and the classes the Owner has
#  ruled commercial-use permitted for an entity's work (none is ruled: the tuple is empty, so it fails closed)
SCOPE_CLASSES: Tuple[str, ...] = ("permissive",)
OWNER_RULED_COMMERCIAL: Tuple[str, ...] = ()
INHERITS = "the platform's incumbents as served, by reference"
#  the fabric's resources whose stage reaches a model: the four _stage_admit callers in api/resource_fabric.py and the
#  two whose stage hands its model choice on (factory, generator: prefer=cfg's model)
MODEL_STAGES = ("native_orchestrator", "native_ensemble", "digital_twin", "native_swarm", "factory", "generator")
FLOOR = "floor"
FLOOR_BASIS = "the native floor: the platform's own code serves (no local model serves this process)"

_CACHE: Dict[str, Any] = {"key": None, "digest": None, "why": None}
_LOCK = threading.Lock()


def incumbents_digest() -> Dict[str, Any]:
    """{digest, basis}: the JCS sha256 of the register's incumbents section, read now (cached by the file's size and
    modification time). An unreadable register says so; no digest is guessed."""
    try:
        st = CENSUS.stat()
        key = (st.st_size, st.st_mtime_ns)
    except OSError as e:
        return {"digest": None, "basis": f"not read: the capability register could not be read ({type(e).__name__})"}
    with _LOCK:
        if _CACHE["key"] != key:
            try:
                funcs = json.loads(CENSUS.read_text(encoding="utf-8")).get("functions")
                if not isinstance(funcs, dict) or not funcs:
                    raise ValueError("no incumbents section")
                from agentic_core.ops.approvals import digest
                _CACHE.update(key=key, digest=digest(funcs), why=None)
            except (OSError, ValueError) as e:
                _CACHE.update(key=key, digest=None, why=f"not read: the register's incumbents section could not be "
                                                         f"read whole ({type(e).__name__})")
        d, why = _CACHE["digest"], _CACHE["why"]
    return {"digest": d, "basis": why or ("the JCS sha256 of docs/CAPABILITY_CENSUS.json's incumbents section "
                                          "(functions), read now")}


def profile_default(parent_vsb: Optional[str] = None) -> Dict[str, Any]:
    """The capability_profile key of an entity's profile: no capability authority; the incumbents by reference."""
    inc = incumbents_digest()
    out = {"profile_version": PROFILE_VERSION, "incumbents_digest": inc["digest"],
           "incumbents_digest_basis": inc["basis"], "licence_scope": LICENCE_SCOPE, "leads": "none",
           "search": "none", "promotion": "none", "retirement": "none", "credentials": "none", "inherits": INHERITS}
    if parent_vsb:
        out["parent_vsb"] = str(parent_vsb)
        out["from_parent"] = "nothing: a fresh default naming its parent (no profile, lead, grant or credential copied)"
    return out


def capability_digest() -> Optional[str]:
    """The digest a cascade record and a run carry (the incumbents in force), or None when not read."""
    return incumbents_digest()["digest"]


def in_scope(cls: Any) -> bool:
    return str(cls or "") in SCOPE_CLASSES + OWNER_RULED_COMMERCIAL


def _slot_for(name: str) -> Optional[Dict[str, Any]]:
    """The pool slot this model is, read without the Owner's slot settings (only the lab and a promotion read those,
    W2508): the promoted default is the incumbent slot (pool.incumbent_slot); any other name is matched against the
    tags the dated register recorded. None when neither says: its class is then unknown, never guessed."""
    from agentic_core.ai.native import model_resource as _mr, pool as _pool
    forms = _mr._tag_forms(name)
    if not forms:
        return None
    promoted = (_mr.lifecycle_state() or {}).get("default_local")
    if promoted and _mr._tag_forms(promoted) & forms:
        inc = _pool.incumbent_slot()
        if inc != _pool.FLOOR:
            return next((r for r in _pool.slots() if r["slot"] == inc), None)
    for r in _pool.slots():
        if _mr._tag_forms(r.get("recorded_runtime_tag")) & forms:
            return r
    return None


def model_licence(name: Any) -> Dict[str, Any]:
    """{class, commercial_use, basis} of a named local model: the class of the pool slot it is (the licence the
    research named), else unknown. The model's name is never put in the answer."""
    from agentic_core import capability_lifecycle as CL
    n = str(name or "").strip()
    if not n or n == "auto":
        return serving_licence()
    for pre in ("ollama:", "local:"):
        if n.startswith(pre):
            n = n[len(pre):]
    if n.startswith(("anthropic:", "openai:", "external:")) or n in ("anthropic", "openai", "external"):
        return {"class": "hosted_proprietary", "commercial_use": "unknown",
                "basis": "an outside model: a hosted, proprietary service"}
    try:
        slot = _slot_for(n)
    except Exception as e:                                  # noqa: BLE001 - not read is never in scope
        return {"class": "unknown", "commercial_use": "unknown",
                "basis": f"the pool could not be read ({type(e).__name__}), so the class is not known"}
    if slot is None:
        return {"class": "unknown", "commercial_use": "unknown",
                "basis": "the model is no pool slot's tag, so its licence class is not known (never guessed)"}
    got = CL.classify_licence(slot.get("licence_named"))
    return {**got, "slot": slot["slot"], "basis": f"the pool slot {slot['slot']}'s licence as the research named it: "
                                                  f"{got['basis']}"}


def serving_licence() -> Dict[str, Any]:
    """{class, commercial_use, basis, served}: the licence class of what serves a model stage now."""
    from agentic_core.ai.native import model_resource as _mr
    try:
        name = _mr.effective_default_local()
    except Exception as e:                                  # noqa: BLE001 - not read is never in scope
        return {"class": "unknown", "commercial_use": "unknown", "served": None,
                "basis": f"what serves could not be read ({type(e).__name__})"}
    if not name:
        return {"class": "permissive", "commercial_use": "permitted", "served": FLOOR, "basis": FLOOR_BASIS}
    got = model_licence(name)
    return {**got, "served": "a local model"}


def entity_stage_refusal(rid: str, vsb_id: Any, requested: Any = None) -> Optional[Dict[str, Any]]:
    """None when the stage may run; else its refused result (an `error`, so the fabric reports it as not run). Only a
    model stage of a run carrying an entity is scoped; the refusal names the class, never the model."""
    if not vsb_id or rid not in MODEL_STAGES:
        return None
    req = str(requested or "").strip()
    lic = model_licence(req) if req and req != "auto" else serving_licence()
    if in_scope(lic.get("class")):
        return None
    why = (f"an entity's stage is served only by a commercial-use licence class ({', '.join(SCOPE_CLASSES)}"
           + (f", {', '.join(OWNER_RULED_COMMERCIAL)}" if OWNER_RULED_COMMERCIAL else "")
           + f"); the model that would serve it is of the class {lic.get('class')}, so the stage was not run")
    return {"resource": rid, "error": f"licence scope: {why}",
            "licence_scope": {"refused": True, "class": lic.get("class"), "commercial_use": lic.get("commercial_use"),
                              "scope": LICENCE_SCOPE, "basis": "OS-02b (W3007, P15.10): " + why}}


OUTSIDE_RESOURCES = ("anthropic", "openai")


def resource_licence(name: Any) -> Dict[str, Any]:
    """{class, commercial_use, basis} of one orchestrator resource name (G29 review 1): the floor ("native") is the
    platform's own code; an outside resource is a hosted, proprietary service; "ollama" is the local model the
    orchestrator would ask for it (the promoted or configured default); "ollama:<name>" is that model. Anything else,
    or a local resource that names no model, is unknown (never guessed)."""
    n = str(name or "").strip()
    if n == "native":
        return {"class": "permissive", "commercial_use": "permitted", "basis": FLOOR_BASIS}
    if n in OUTSIDE_RESOURCES:
        return model_licence(f"{n}:")
    if n == "ollama":
        try:
            from agentic_core.ai.native import model_resource as _mr
            local = _mr.effective_default_local() or _mr.configured_default_local()
        except Exception as e:                              # noqa: BLE001 - not read is never in scope
            return {"class": "unknown", "commercial_use": "unknown",
                    "basis": f"the local default could not be read ({type(e).__name__})"}
        if not local:
            return {"class": "unknown", "commercial_use": "unknown", "basis": "no local model is named"}
        return model_licence(local)
    if n.startswith(("ollama:", "local:")) and n.split(":", 1)[1].strip():
        return model_licence(n.split(":", 1)[1])
    return {"class": "unknown", "commercial_use": "unknown",
            "basis": "the resource is not one whose licence class is known, so it is never guessed"}


def scoped_order(order: Any, vsb_id: Any = "__run__") -> Tuple[list, list]:
    """(kept, dropped): an orchestrator's order with every resource outside an entity's licence scope removed, for a
    run carrying an entity (G29 review 1: the scope holds WHATEVER the caller prefers - prefer_external, a named local
    model, or the order the registry gives - so an outside model is never asked for an entity's work, and a local one
    only when its class is in scope). The floor always stays, last when nothing else is kept. With no entity the
    order is returned whole. A failure to read the run's entity keeps only the floor (fails closed)."""
    order = list(order or [])
    if vsb_id == "__run__":
        try:
            vsb_id = run_vsb()
        except Exception:                                   # noqa: BLE001 - an unread chain is scoped, floor only
            return ["native"], [n for n in order if n != "native"]
    if not vsb_id:
        return order, []
    kept, dropped = [], []
    for n in order:
        (kept if in_scope(resource_licence(n).get("class")) else dropped).append(n)
    if "native" not in kept:
        kept.append("native")
    return kept, dropped


def run_vsb() -> Optional[str]:
    """The entity the current run is for (the run's chain, server-side), or None."""
    from agentic_core.molecular import run_cost
    return run_cost.chain()[1]

