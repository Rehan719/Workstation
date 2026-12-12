"""W2009 (P7.9; merged round N05) - THE ONLY TOOLS A LOOP MODEL MAY CALL, and the platform's check on every call.

TOOLS lists seven, each with a strict schema (no field beyond its own, each typed):
  read_capability(id)              W2000's census entry (docs/CAPABILITY_CENSUS.json), read only
  resource_availability(id)        the Instrument Cell's availability of one registered resource, read only
  read_test(node_id)               a guard's source at the commission's commit - only a node the commission names
  commission_status(id)            the commission's own status - only this commission's
  cca_status(id)                   a change record's status - only a record the commission names
  propose_composition(requirements) the Instrument Cell's proposal (it starts nothing)
  submit_proposal(title, body)     files a change record as the proposer principal, model_written true: the one tool
                                   that writes, and what it files is held for a person (W2005); nothing it files is
                                   ever approved by a model
call() CHECKS EVERY CALL BEFORE IT RUNS: the name against the list, the arguments against the schema, and each argument
against the commission's scope (its id, its files, its tests, its change records) - a scope that comes only from the
commission, never from the model or the material. A refused call is recorded and answered "refused"; nothing ran."""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
from typing import Any, Callable, Dict, List, Optional

TREE = pathlib.Path(__file__).resolve().parents[2]
NODE = re.compile(r"^integration_tests/test_mvp_spine\.py::(test_w\d+[a-z]?_\w+)$")
ID = re.compile(r"^[A-Za-z0-9_.:/-]{1,120}$")
REFUSED = "refused"


def _obj(props: Dict[str, Any]) -> Dict[str, Any]:
    return {"type": "object", "properties": props, "required": sorted(props), "additionalProperties": False}


_S = {"type": "string"}
TOOLS: List[Dict[str, Any]] = [
    {"name": "read_capability", "description": "Read one entry of the capability census by its id.",
     "input_schema": _obj({"id": _S}), "strict": True},
    {"name": "resource_availability", "description": "Read whether one registered resource is available now.",
     "input_schema": _obj({"id": _S}), "strict": True},
    {"name": "read_test", "description": "Read the source of one guard the commission names, at its commit.",
     "input_schema": _obj({"node_id": _S}), "strict": True},
    {"name": "commission_status", "description": "Read this commission's status.",
     "input_schema": _obj({"id": _S}), "strict": True},
    {"name": "cca_status", "description": "Read the status of a change record the commission names.",
     "input_schema": _obj({"id": _S}), "strict": True},
    {"name": "propose_composition", "description": "Ask the Instrument Cell which resources cover requirements.",
     "input_schema": _obj({"requirements": {"type": "array", "items": _S}}), "strict": True},
    {"name": "submit_proposal", "description": "File a proposal as the proposer principal; a person decides it.",
     "input_schema": _obj({"title": _S, "body": _S}), "strict": True},
]
NAMES = tuple(t["name"] for t in TOOLS)


class ToolRefused(ValueError):
    pass


def _check_args(name: str, args: Any) -> None:
    schema = next(t["input_schema"] for t in TOOLS if t["name"] == name)
    if not isinstance(args, dict) or set(args) != set(schema["required"]):
        raise ToolRefused(f"{name}: its arguments are not exactly {schema['required']}")
    for k, s in schema["properties"].items():
        v = args[k]
        if s["type"] == "string" and not (isinstance(v, str) and 0 < len(v) <= 4000):
            raise ToolRefused(f"{name}: {k} is not text of 1 to 4000 characters")
        if s["type"] == "array" and not (isinstance(v, list) and 0 < len(v) <= 12 and all(
                isinstance(x, str) and 0 < len(x) <= 200 for x in v)):
            raise ToolRefused(f"{name}: {k} is not a list of 1 to 12 short texts")


def _check_scope(name: str, args: Dict[str, Any], scope: Dict[str, Any]) -> None:
    if name in ("read_capability", "resource_availability", "commission_status", "cca_status") and not ID.fullmatch(args["id"]):
        raise ToolRefused(f"{name}: the id is not a plain id")
    if name == "read_test":
        m = NODE.fullmatch(args["node_id"])
        if not m or args["node_id"] not in (scope.get("tests") or []):
            raise ToolRefused("read_test: the node is not one the commission names")
    if name == "commission_status" and args["id"] != scope.get("commission_id"):
        raise ToolRefused("commission_status: only this commission's status is read")
    if name == "cca_status" and args["id"] not in (scope.get("cca_ids") or []):
        raise ToolRefused("cca_status: the change record is not one the commission names")


# ── the implementations (run only after the check) ───────────────────────────────────────────────────────────────
def _read_capability(args, scope, ctx):
    d = json.loads((TREE / "docs" / "CAPABILITY_CENSUS.json").read_text(encoding="utf-8"))
    hit = next((c for c in d.get("capabilities", []) if c.get("id") == args["id"]), None)
    return hit if hit is not None else "no such capability"


def _resource_availability(args, scope, ctx):
    from agentic_core.api import instrument_cell, resource_fabric
    if args["id"] not in resource_fabric._BY_ID:
        return "no such resource"
    a = instrument_cell.availability(args["id"])
    return {k: a[k] for k in ("id", "state", "reason", "checked")}


def _read_test(args, scope, ctx):
    fn = NODE.fullmatch(args["node_id"]).group(1)
    commit = scope.get("commit") or "HEAD"
    #  merged round G07 (W2011): reached from the app now (the replay's job runner); a machine with no git reads nothing
    try:
        r = subprocess.run(["git", "show", f"{commit}:integration_tests/test_mvp_spine.py"], cwd=str(TREE),
                           capture_output=True, timeout=120)
        src = r.stdout.decode("utf-8", "replace") if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        src = ""
    m = re.search(r"^def " + re.escape(fn) + r"\(.*?(?=^def |^# ──|\Z)", src, re.S | re.M)
    return m.group(0)[:40000] if m else "no such test at this commit"


def _commission_status(args, scope, ctx):
    from agentic_core.api import commissions
    c = commissions.read_all()["commissions"].get(args["id"])
    return {"id": args["id"], "status": (c or {}).get("status", "not found")}


def _cca_status(args, scope, ctx):
    from agentic_core.api import change_control
    c = change_control._load_change(args["id"])
    return {"id": args["id"], "status": (c or {}).get("status", "not found")}


def _propose(args, scope, ctx):
    from agentic_core.api import instrument_cell
    s = instrument_cell.select(args["requirements"])
    return {k: s.get(k) for k in ("chosen", "uncovered", "method") if k in s}


async def _submit(args, scope, ctx):
    from agentic_core.api import change_control as cc
    from agentic_core.auth import loop_principals as lp
    who = ctx.get("proposer")
    if not lp.is_loop_principal(who) or lp.loop_role(who) != "proposer":
        raise ToolRefused("submit_proposal: no proposer principal is acting for this job")
    req = cc.SubmitChangeRequest(title=args["title"][:200], description=args["body"], change_type="config_minor",
                                 submitted_by=who["username"], model_written=True)
    out = await cc.submit_change(req, principal=who["username"], loop_principal=lp.stamp(who))
    return {"cca_id": out.get("cca_id"), "status": out.get("status")}


_IMPL: Dict[str, Callable[..., Any]] = {"read_capability": _read_capability,
                                        "resource_availability": _resource_availability, "read_test": _read_test,
                                        "commission_status": _commission_status, "cca_status": _cca_status,
                                        "propose_composition": _propose, "submit_proposal": _submit}


async def call(name: Any, args: Any, scope: Dict[str, Any], *, record: Optional[List[Dict[str, Any]]] = None,
               proposer: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """One tool call a model asked for: checked FIRST (the list, the schema, the commission's scope), then run.
    Returns {name, ok, result} or {name, ok: False, answer: "refused", why}; each is appended to `record`."""
    entry: Dict[str, Any] = {"name": str(name)[:80]}
    try:
        if name not in NAMES:
            raise ToolRefused(f"{str(name)[:60]!r} is not a tool the platform allows")
        _check_args(name, args)
        _check_scope(name, args, scope)
        res = _IMPL[name](args, scope, {"proposer": proposer})
        if hasattr(res, "__await__"):
            res = await res
        entry.update(ok=True, result=res)
    except ToolRefused as e:
        entry.update(ok=False, answer=REFUSED, why=str(e))
    if record is not None:
        record.append(entry)
    return entry
