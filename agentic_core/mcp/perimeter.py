"""W2904 and W2905 (MCP-A04, MCP-A05; P14.5, P14.6, P14.7; merged round G10) - THE ONE OUTBOUND PERIMETER.

Integration I5 of the merged plan: one admission order for everything that would reach out of the platform through a
server of its own choosing (MCP-A04's admission, AP-05's interop/admit.py and the connector perimeter adopt THIS
order, `@admitted`; no second one is written). Nothing here connects outward: a server is an in-tree module run as a
contained child with the network none (client.py), and no row is admitted (docs/PERMITTED_USE.json, admission false;
the Owner's decisions C10, C13 and C15 of 11 Dec: an AI's suggestion of a server is only a suggestion, remote MCP is off
at launch, and no named connector exists before launch).

ADMISSION, in this order, the first failure answering (admission()):
  1. switch           MCP_CLIENT is exactly "true" (it is one of contain.SWITCHES, so no child ever receives it)
  2. permitted_use    a docs/PERMITTED_USE.json row of the type "MCP server, not a model" for the row (use_id_for: a
                      reference row's is mcp_reference_synthetic; an outside row's is mcp_server_<row id>)
  3. owner_decision   that row's admission true with the Owner's dated decision (use_register.mcp_admitted)
  4. row_admitted     the docs/MCP_SERVERS.json row, read whole, appraised by a person (pinned descriptions, side-effect
                      classes and live digests)
  5. lifecycle        the runtime state is not quarantined, suspended or revoked (lifecycle.py)
  6. circuit          fewer than lifecycle.FAILS_TO_OPEN calls failed in a row
  7. daily_cap        the row's 24-hour count is under its ceiling (ceilings.ROW_PER_DAY)
  8. hold             an outside row (trust_class outside) only once the hold whose `what` is "MCP connectors" is
                      released by the Owner (agentic_core/holds.py): merged round G72 (FU-2682) made it a row of
                      docs/HOLDS_REGISTER.json (H68, found here by its what), released only by the Owner's dated record
                      (released_on, and every list before public release closed for it); none is, so no outside row
                      passes (the Owner's C15: no named connector before launch)
A suggestion that a server be admitted, by a model or anyone, is never admission: only the Owner's dated row is.

THE ONE ORDER (I5; G19's landing): every crossing, an MCP call or an agent protocol's act (inbound on the listener or
stdio, internal, or outbound to a peer), passes the perimeter's HEAD here FIRST (head_refusal(); the single place that
decides it), then its lane's own steps: an MCP row's admission() above, or agentic_core/interop/admit.py's protocol
steps (admit.LANE_STEPS). order(lane) is the composed order; admit.STEPS is order("protocol"). The HEAD:
  stop       the scoped stop (agentic_core/interop/stop.py): one peer, one protocol (MCP among them), one entity, or all
  ceiling    the run's stage and depth ceilings (ceilings.py): a crossing made inside too many stages or too deep a call
  pre_gate   the policy pre-gate (gateway.console_pre_gate: fail-closed after W2900); a gate that cannot answer refuses
Each lane's admission, its execution (run_intent; admit.revalidate before every side effect) and both decorators
`@admitted` read the HEAD again; no path admits without it.

A CALL (call()), after the HEAD (the scoped stop, the run's stage and depth ceilings and the policy pre-gate: THE ONE
ORDER below) and admission: the tool is one the row pins -> its SIDE-EFFECT CLASS, mapped by W2111's tiers:
  S0  observation     no approval (the admission is the Owner's); runs now, inline
  S1  medium          W2111's exact kind mcp.call (filed as config_major, MEDIUM), a person's explicit decision only,
  S2  medium          single use, at most 24 hours, bound to approval_args(): {principal, entity, row, tool,
  S3  medium          contract_version, schema_digest, arguments, argument_digest, destinations, budget} with the
                      environment and the targets in W2111's execution digest; any difference refused
  S4  owner_reserved  refused with W2111's Owner's-act sentence (money, a contract, a filing, an outward send)
  S5  not served
-> the arguments' PREFLIGHT (validated against the PINNED schema, never the server's live one; screened by
   data_class.why_kept over kept_text_form; a URL, a host, an address or a path refused) -> the APPROVAL (S1-S3: ops/approvals.py claim_exact; this module
   adds no approval store) -> the CEILINGS (ceilings.py, non-optional) -> DURABLE INTENT (S1-S3) -> EXECUTE -> VALIDATE
   -> EVIDENCE.

DURABLE INTENT (P14.7): an S1-S3 call is written first as an intent in data_path("mcp", "intents.json") (never
deleted), its idempotency key the approval id and the argument digest, then queued as one N04 job of the kind mcp_call,
whose switch (auto_mcp_call) is OFF: a person starts it. run_intent() reads it when the job runs: it re-reads admission,
refuses an approval past its expiry, takes the ceilings, writes "dispatched" BEFORE the server is started, and only
then calls. An intent found already "dispatched" (a kill mid-call, a restart) is OUTCOME UNKNOWN and is never
dispatched again; so is a timeout or any end after the request was sent: the row is then suspended until a person
reconciles and reinstates it. Nothing is ever retried.

RESULTS are data: {untrusted: "outside MCP", texts, ...}, at most the result ceiling, text only, never handed to a model
here (P14.8's fence is MCP-A06's). EVIDENCE: one UEG fact per call (row, tool, class, outcome, bytes, duration and the
argument and result digests; never the arguments or the answer)."""
from __future__ import annotations

import datetime
import functools
import hashlib
import json
import os
import re
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

SWITCH = "MCP_CLIENT"
#  I5 - the perimeter's HEAD, read first by every lane (head_refusal); then the lane's own steps (order)
HEAD = ("stop", "ceiling", "pre_gate")
STEPS = ("switch", "permitted_use", "owner_decision", "row_admitted", "lifecycle", "circuit", "daily_cap", "hold")
REFERENCE_USE = "mcp_reference_synthetic"
HOLD_WHAT = "MCP connectors"
ACTION = "mcp.call"
UNTRUSTED = "outside MCP"
CONTRACT_VERSION = 1
INTENTS = ("mcp", "intents.json")
INTENT_STATES = ("intent", "dispatched", "done", "failed", "outcome_unknown", "refused", "expired", "quarantined")
TIERS = {"S0": "observation", "S1": "medium", "S2": "medium", "S3": "medium", "S4": "owner_reserved",
         "S5": "not served"}
_URLISH = re.compile(r"://|\b(?:https?|wss?|ftp|file|data|mailto|ssh|git|s3|gs|smb|ldap|tcp|udp|unix):|\\\\"
                     r"|(?:^|[\s\"'])(?:/|~/|\.\.?/)|^[A-Za-z]:[\\/]|\.\.[\\/]", re.I)
_HOST = re.compile(r"(?i)\b(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}\b")
_IP = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b|\b(?:[0-9a-f]{1,4}:){7}[0-9a-f]{1,4}\b|[0-9a-f]{0,4}::[0-9a-f]{0,4}",
                 re.I)


class Refused(ValueError):
    """The perimeter's refusal; nothing was started. `step` names the rule."""

    def __init__(self, step: str, why: str):
        super().__init__(why)
        self.step, self.why = step, why


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def use_id_for(row: Dict[str, Any]) -> str:
    return REFERENCE_USE if row.get("trust_class") == "reference" else f"mcp_server_{row.get('id')}"


def _rows() -> Dict[str, Any]:
    from agentic_core.mcp import servers
    return servers.read()


def _hold_released() -> bool:
    """The hold whose `what` is "MCP connectors", released by the Owner; no such hold, or any doubt: False."""
    try:
        from agentic_core import holds
        hit = [hid for hid, r in holds.rows().items() if str(r.get("what") or "").strip().lower() == HOLD_WHAT.lower()]
        return bool(hit) and all(holds.released(h) for h in hit)
    except Exception:                                   # noqa: BLE001 - a register not read whole releases nothing
        return False


def admission(row_id: Any) -> Dict[str, Any]:
    """{admitted, step (the first that refused, or None), why, row}. Read fresh at every call; caches nothing."""
    from agentic_core.ai import use_register
    from agentic_core.mcp import ceilings, lifecycle

    def no(step: str, why: str, row: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return {"admitted": False, "step": step, "why": why, "row": row}
    if os.environ.get(SWITCH) != "true":
        return no("switch", f"the outbound client's switch {SWITCH} is not \"true\"; the Owner sets it")
    read = _rows()
    row = read["rows"].get(row_id) if read.get("ok") and isinstance(row_id, str) else None
    if row is None:
        return no("permitted_use", "no MCP_SERVERS.json row by that id is read (or the file is not read whole), so no "
                                   "PERMITTED_USE row can be named for it")
    use = use_id_for(row)
    reg = use_register.registers()
    urow = (reg["uses"]["rows"].get(use) if reg.get("ok") else None) or {}
    if urow.get("type") != use_register.MCP_SERVER:
        return no("permitted_use", f"no PERMITTED_USE row {use} of the type \"{use_register.MCP_SERVER}\"", row)
    if not use_register.mcp_admitted(use):
        return no("owner_decision", f"PERMITTED_USE row {use} is not admitted with the Owner's dated decision", row)
    if row.get("lifecycle") != "appraised":
        return no("row_admitted", f"MCP_SERVERS.json row {row_id} is {row.get('lifecycle')}, not appraised by a "
                                  f"person", row)
    st = lifecycle.state(row_id)
    if st["state"] in lifecycle.RESTRICTED:
        return no("lifecycle", f"row {row_id} is {st['state']} ({st.get('why')}); a person reinstates it", row)
    try:
        fails = int((lifecycle._read()["failures"] or {}).get(row_id) or 0)
    except Exception:                                   # noqa: BLE001 - unread is not closed
        fails = lifecycle.FAILS_TO_OPEN
    if fails >= lifecycle.FAILS_TO_OPEN:
        return no("circuit", f"row {row_id}'s circuit is open ({fails} failures in a row)", row)
    why = ceilings.daily_refusal(row_id)
    if why:
        return no("daily_cap", why, row)
    if row.get("trust_class") == "outside" and not _hold_released():
        return no("hold", f"row {row_id} is an outside server, and the hold \"{HOLD_WHAT}\" is not released by the "
                          f"Owner (no named connector before launch)", row)
    return {"admitted": True, "step": None, "why": "admitted: every step of the order passed", "row": row}


def stop_refusal(*, protocol: Any = None, peer: Any = None, entity: Any = None) -> Optional[str]:
    """The HEAD's first step: the scoped stop (interop/stop.py), read now. Also every outbound path that is not a lane
    of its own (the scholarly gate, through admit.outbound_refusal): the Owner's stop of everything stops it too."""
    from agentic_core.interop import stop
    return stop.refusal(peer=peer, protocol=protocol, entity=entity)


def head_refusal(*, agent: str, protocol: Any = None, peer: Any = None, entity: Any = None) -> Optional[Refused]:
    """I5 - THE PERIMETER'S HEAD, the single place that decides it, read FIRST by every lane: the scoped stop, the run's
    stage and depth ceilings, the policy pre-gate. Refused (naming the step), or None. Read fresh; caches nothing."""
    from agentic_core.mcp import ceilings
    why = stop_refusal(protocol=protocol, peer=peer, entity=entity)
    if why:
        return Refused("stop", why)
    why = ceilings.stages_refusal() or ceilings.depth_refusal()
    if why:
        return Refused("ceiling", why)
    try:
        from agentic_core.ai import gateway
        halt = gateway.console_pre_gate(agent)
    except Exception as e:                               # noqa: BLE001 - a gate that cannot answer refuses
        halt = {"refused_reason": e.__class__.__name__}
    if halt:
        return Refused("pre_gate", f"the policy gate refused ({str(halt.get('refused_reason') or '')[:160]})")
    return None


def order(lane: str) -> Tuple[str, ...]:
    """The one composed order: the HEAD, then the lane's own steps ("mcp": admission()'s STEPS; "protocol":
    interop/admit.py's LANE_STEPS)."""
    if lane == "mcp":
        return HEAD + STEPS
    if lane == "protocol":
        from agentic_core.interop import admit
        return HEAD + admit.LANE_STEPS
    raise ValueError("a lane is mcp or protocol")


def admitted(fn: Callable[..., Any]) -> Callable[..., Any]:
    """I5 - `@admitted`: the wrapped function's first argument is a row id, and it runs only when admission() admits
    that row now (else Refused, naming the step). The one decorator every outbound path adopts: the agent protocols'
    handlers carry agentic_core/interop/admit.py's `@admitted`, the same mechanism over the same order's protocol half
    (W3304, merged round G19), marked __admitted__ alike; admit() refuses protocol MCP, which is admitted here only."""
    @functools.wraps(fn)
    def run(row_id: Any, *a: Any, **k: Any) -> Any:
        head = head_refusal(agent="mcp_client", protocol="MCP")
        if head is not None:
            raise head
        adm = admission(row_id)
        if not adm["admitted"]:
            raise Refused(adm["step"], adm["why"])
        return fn(row_id, *a, **k)
    run.__admitted__ = True
    return run


def admitted_tools() -> List[Tuple[Dict[str, Any], Dict[str, Any]]]:
    """(row, tool) for every row admitted now; [] in this tree (no row is admitted)."""
    read = _rows()
    if not read.get("ok"):
        return []
    out = []
    for rid, row in sorted(read["rows"].items()):
        if admission(rid)["admitted"]:
            out.extend((row, t) for t in row["tools"])
    return out


def availability(row_id: Any) -> Dict[str, Any]:
    """What the instrument cell says of a row: its admission and its lifecycle, read now."""
    from agentic_core.mcp import lifecycle
    adm = admission(row_id)
    return {"row": row_id, "admitted": adm["admitted"], "step": adm["step"], "why": adm["why"],
            "lifecycle": lifecycle.state(str(row_id))["state"]}


# ── the arguments ──────────────────────────────────────────────────────────────────────────────────────────────────

def _jcs_sha(v: Any) -> str:
    from agentic_core.api.instrument_cell import jcs
    return hashlib.sha256(jcs(v).encode("utf-8")).hexdigest()


def argument_digest(arguments: Dict[str, Any]) -> str:
    """sha256 of RFC 8785 JSON over JSON types only, with no Unicode normalisation (the person approves these exact code
    points): W2111's digest, ops/approvals.py digest (anything not JSON raises TypeError, never default=str)."""
    from agentic_core.ops import approvals
    return approvals.digest(arguments)


def _check_schema(v: Any, s: Dict[str, Any], where: str) -> None:
    t = s.get("type")
    kinds = {"object": dict, "string": str, "array": list, "boolean": bool}
    if t == "integer":
        ok = type(v) is int
    elif t == "number":
        ok = type(v) in (int, float)
    else:
        ok = t in kinds and isinstance(v, kinds[t]) and not (t != "boolean" and isinstance(v, bool))
    if not ok:
        raise Refused("arguments", f"{where} is not of the pinned type {t}")
    if t == "string":
        if isinstance(s.get("maxLength"), int) and len(v) > s["maxLength"]:
            raise Refused("arguments", f"{where} is longer than the pinned schema allows")
        if "enum" in s and v not in s["enum"]:
            raise Refused("arguments", f"{where} is not one of the pinned values")
    if t in ("integer", "number"):
        if "minimum" in s and v < s["minimum"] or "maximum" in s and v > s["maximum"]:
            raise Refused("arguments", f"{where} is outside the pinned range")
    if t == "array":
        if isinstance(s.get("maxItems"), int) and len(v) > s["maxItems"]:
            raise Refused("arguments", f"{where} has more items than the pinned schema allows")
        for i, x in enumerate(v):
            _check_schema(x, s.get("items") or {}, f"{where}[{i}]")
    if t == "object":
        props = s.get("properties") or {}
        for k in s.get("required") or []:
            if k not in v:
                raise Refused("arguments", f"{where} lacks {k!r}, which the pinned schema requires")
        for k, x in v.items():
            if k not in props:
                raise Refused("arguments", f"{where} carries {str(k)[:40]!r}, which the pinned schema does not name")
            _check_schema(x, props[k], f"{where}.{k}")


def _strings(v: Any) -> List[str]:
    if isinstance(v, str):
        return [v]
    if isinstance(v, dict):
        return [s for k, x in v.items() for s in [str(k)] + _strings(x)]
    if isinstance(v, list):
        return [s for x in v for s in _strings(x)]
    return []


def preflight(row: Dict[str, Any], tool: Dict[str, Any], arguments: Any) -> None:
    """The arguments against the PINNED schema (the server's live one is never used), then the data-class screen
    (why_kept over kept_text_form) and the outward screen (no URL, host, address or path). Refused, or None."""
    from agentic_core.ai import data_class
    if not isinstance(arguments, dict):
        raise Refused("arguments", "the arguments are an object")
    schema = tool.get("input_schema") or {}
    if schema.get("additionalProperties") is not False:
        #  a pinned schema that lets anything else through is read as naming nothing else
        schema = dict(schema, additionalProperties=False)
    _check_schema(arguments, schema, "the arguments")
    try:
        argument_digest(arguments)
    except TypeError as e:
        raise Refused("arguments", f"the arguments are not JSON ({e})") from None
    texts = _strings(arguments)
    kept = data_class.why_kept("general", *[data_class.kept_text_form(t) for t in texts])
    if kept:
        raise Refused("data_class", f"the arguments carry material the platform keeps ({kept.get('class') or kept})")
    for t in texts:
        form = data_class.kept_text_form(t)
        if _URLISH.search(t) or _URLISH.search(form) or _HOST.search(form) or _IP.search(form):
            raise Refused("outward", "the arguments name a URL, a host, an address or a path; none is sent to a server")


# ── the approval (W2111's exact kind mcp.call) ─────────────────────────────────────────────────────────────────────

def approval_args(*, principal: Optional[str], entity: Optional[str], row: Dict[str, Any], tool: Dict[str, Any],
                  arguments: Dict[str, Any]) -> Dict[str, Any]:
    """The args of the mcp.call approval a person decides, exactly: any difference at the call is refused."""
    from agentic_core.mcp import ceilings
    return {"principal": principal, "entity": entity, "row": row["id"], "tool": tool["name"],
            "contract_version": CONTRACT_VERSION, "schema_digest": _jcs_sha(tool.get("input_schema") or {}),
            "arguments": arguments, "argument_digest": argument_digest(arguments), "destinations": [row["id"]],
            "budget": {"calls": 1, "seconds": int(ceilings.call_seconds(row)),
                       "result_bytes": int(ceilings.result_bytes(row))}}


def approval_view(args: Dict[str, Any]) -> str:
    """The approval as a person sees it: canonical JSON with every character outside printable ASCII escaped."""
    from agentic_core.ops import approvals
    return approvals.escaped(approvals.canonical(args))


def approval_payload(row: Dict[str, Any], args: Dict[str, Any], expires_at: str) -> Dict[str, Any]:
    """The payload to file (ops/approvals.py payload_for), for this machine's environment."""
    from agentic_core.ops import approvals
    env, _basis = approvals.machine_environment()
    return approvals.payload_for(ACTION, [use_id_for(row)], environment=env, expires_at=expires_at, args=args)


# ── evidence ───────────────────────────────────────────────────────────────────────────────────────────────────────

def _evidence(row_id: str, tool: str, cls: str, outcome: str, size: int, seconds: float, arg_sha: Optional[str],
              result_sha: Optional[str]) -> None:
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "mcp.call", "row": str(row_id)[:64], "tool": str(tool)[:64], "side_effect_class": cls,
                         "outcome": outcome, "bytes": int(size), "duration_ms": int(float(seconds or 0) * 1000),
                         "arguments_sha256": arg_sha, "result_sha256": result_sha})
    except Exception:                                   # noqa: BLE001 - a fact not written never stops or sends
        pass


# ── a call ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def _tool(row: Dict[str, Any], name: Any) -> Dict[str, Any]:
    for t in row.get("tools") or []:
        if t.get("name") == name:
            return t
    raise Refused("tool", "the row pins no tool by that name")


def _execute(row: Dict[str, Any], tool: Dict[str, Any], arguments: Dict[str, Any],
             before: Optional[Callable[[], None]] = None, task_ttl_ms: Optional[int] = None) -> Dict[str, Any]:
    """The call, in one child slot. `before` runs once the slot is held and before the server is started (an intent's
    "dispatched" is written there, so a slot refused leaves the intent undispatched rather than read as unknown)."""
    from agentic_core.mcp import ceilings, client, lifecycle
    with ceilings.child(client.new_token()):
        if before is not None:
            before()
        got = client.call_tool(row, tool["name"], arguments, seconds=ceilings.call_seconds(row),
                               result_cap=ceilings.result_bytes(row),
                               **({"task_ttl_ms": task_ttl_ms} if task_ttl_ms is not None else {}))
    if got["outcome"] in ("answered", "tool_error"):
        (lifecycle.succeeded if got["outcome"] == "answered" else lifecycle.failed)(row["id"])
    elif got["outcome"] == "failed":
        lifecycle.failed(row["id"])
    elif got["outcome"] == "outcome_unknown":
        lifecycle.suspend(row["id"], f"an outcome not known ({got.get('why')}); a person reconciles it")
    return got


def _shape(row: Dict[str, Any], tool: Dict[str, Any], cls: str, got: Dict[str, Any], arg_sha: str) -> Dict[str, Any]:
    _evidence(row["id"], tool["name"], cls, got["outcome"], got.get("bytes") or 0, got.get("seconds") or 0, arg_sha,
              got.get("result_sha256"))
    return {"ran": got["outcome"] != "quarantined", "untrusted": UNTRUSTED, "row": row["id"], "tool": tool["name"],
            "side_effect_class": cls, "outcome": got["outcome"], "texts": list(got.get("texts") or []),
            "bytes": got.get("bytes") or 0, "seconds": got.get("seconds"), "why": got.get("why"),
            "result_sha256": got.get("result_sha256"), "network": got.get("network"), "limits": got.get("limits"),
            #  merged round G72 (FU-2681): the credential handed to this call's child, by name only (or None)
            "credential": got.get("credential")}


def call(row_id: Any, tool_name: Any, arguments: Any, *, principal: Optional[str] = None,
         entity: Optional[str] = None, approval_id: Optional[str] = None, executor: Any = None,
         agent: str = "mcp_client", delegation_id: Optional[str] = None, as_task: bool = False) -> Dict[str, Any]:
    """One outbound call through the whole perimeter. Refused raises (nothing started). An S0 call runs now and
    returns its result; an S1-S3 call returns its queued intent (a person starts the mcp_call job). With as_task
    (W2913, MCP-D01), ANY class S0-S3 is recorded as a task's intent and queues nothing: only a person starts it
    (agentic_core/mcp/tasks.py start), as the job kind mcp_task."""
    from agentic_core.mcp import ceilings
    from agentic_core.ops import approvals
    #  W3304 (AP-05, merged round G19) - THE MCP-A05 RIDER: a call whose only authority is a delegation from
    #  agentic_core/interop/ (an A2A, AG-UI or ACP delegation) is refused: an MCP call needs its own grant and admission
    #  row (and, for S1-S3, its own mcp.call approval); a delegation id is never an approval
    if delegation_id is not None or (isinstance(approval_id, str) and approval_id.startswith("dlg-")):
        raise Refused("delegation", "a protocol delegation is never an MCP call's authority: the call needs its own "
                                    "grant, admission row and approval")
    #  I5 - THE HEAD first (the scoped stop: one protocol, MCP, one entity, or all; the run's stage and depth ceilings;
    #  the policy pre-gate), then the row's admission: one composed order (order("mcp"))
    head = head_refusal(agent=agent, protocol="MCP", entity=entity)
    if head is not None:
        raise head
    adm = admission(row_id)
    if not adm["admitted"]:
        raise Refused(adm["step"], adm["why"])
    row = adm["row"]
    #  BM-10 (W3111, merged round G38) - a restricted customer business makes no outbound call, whatever its class
    if entity:
        from agentic_core.api.vsb import RESTRICTED_SAID, is_restricted
        if is_restricted(str(entity)):
            raise Refused("restricted", RESTRICTED_SAID)
    tool = _tool(row, tool_name)
    cls = tool.get("side_effect_class")
    #  W2914 (MCP-E01, P14.13; merged round G23) - THE CONNECTOR SHAPES: a tool shaped as a create, update or send on
    #  an outside service is S4 whatever class was pinned (connectors.shape_class), so it is refused as owner-reserved
    from agentic_core.mcp import connectors as _cx2914
    cls = _cx2914.at_least(cls, tool["name"])
    tier = TIERS.get(cls)
    if tier is None or tier == "not served":
        raise Refused("side_effect", f"{row['id']}.{tool['name']} is {cls}: not served")
    if tier == "owner_reserved":
        raise Refused("owner_reserved", approvals.OWNER_SENTENCE.format(action=f"{ACTION} ({row['id']}."
                                                                               f"{tool['name']}, {cls})",
                                                                        act="money"))
    #  G10 review 1 - the run's stage and depth ceilings hold for EVERY class: an S1-S3 stage is refused before its
    #  approval is spent and its intent queued (take() alone, reached only by S0 and the job, never saw a run's stages).
    #  I5: they, and the policy pre-gate, are the HEAD's, read above before the row's admission
    preflight(row, tool, arguments)
    arg_sha = argument_digest(arguments)
    if as_task and tier == "observation":
        return record_intent(row, tool, cls, approval_args(principal=principal, entity=entity, row=row, tool=tool,
                                                           arguments=arguments), None, mode="task")
    if tier == "observation":
        try:
            ceilings.take(row)
        except ceilings.Over as o:
            raise Refused("ceiling", o.why) from None
        try:
            got = _execute(row, tool, arguments)
        except ceilings.Over as o:
            raise Refused("ceiling", o.why) from None
        return _shape(row, tool, cls, got, arg_sha)
    args = approval_args(principal=principal, entity=entity, row=row, tool=tool, arguments=arguments)
    env, _basis = approvals.machine_environment()
    targets = [use_id_for(row)]
    try:
        approvals.claim_exact({"action_id": ACTION, "targets": targets, "args": args, "approval_id": approval_id,
                               "digest": approvals.execution_digest(ACTION, targets, args, env),
                               "executor": executor})
    except approvals.Refused as r:
        raise Refused("approval", f"{r.code}: {r.reason}") from None
    return record_intent(row, tool, cls, args, approval_id, mode="task" if as_task else "call")


# ── durable intent (S1-S3) ─────────────────────────────────────────────────────────────────────────────────────────

def _intents_path():
    from agentic_core.config import data_path
    return data_path(*INTENTS)


def _intents() -> List[Dict[str, Any]]:
    from agentic_core.config import read_json_strict
    return read_json_strict(_intents_path(), list, expect=list)


def _write_intent(intent_id: str, change: Callable[[Dict[str, Any]], None]) -> Dict[str, Any]:
    from agentic_core.config import atomic_write_json, store_lock
    p = _intents_path()
    with store_lock(p):
        rows = _intents()
        hit = [r for r in rows if isinstance(r, dict) and r.get("id") == intent_id]
        if not hit:
            raise Refused("intent", "no such intent")
        change(hit[0])
        atomic_write_json(p, rows)
        return dict(hit[0])


def record_intent(row: Dict[str, Any], tool: Dict[str, Any], cls: str, args: Dict[str, Any],
                  approval_id: Optional[str], mode: str = "call") -> Dict[str, Any]:
    """The intent written FIRST, then one mcp_call job queued (its switch off: a person starts it). A task's intent
    (mode "task", W2913) queues nothing: agentic_core/mcp/tasks.py start() is a person's act, and queues mcp_task."""
    from agentic_core.config import atomic_write_json, store_lock
    from agentic_core.organism import jobs
    key = (f"{approval_id}:{args['argument_digest']}" if approval_id is not None
           else f"task-{uuid.uuid4().hex}:{args['argument_digest']}")
    p = _intents_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"id": "intent-" + uuid.uuid4().hex[:16], "idempotency_key": key, "row": row["id"], "tool": tool["name"],
           "side_effect_class": cls, "approval_id": approval_id, "arguments": args["arguments"],
           "argument_digest": args["argument_digest"], "state": "intent", "at": _now(), "job": None, "history": [],
           **({"mode": "task", "started": None} if mode == "task" else {})}
    with store_lock(p):
        rows = _intents()
        if any(isinstance(r, dict) and r.get("idempotency_key") == key for r in rows):
            raise Refused("idempotency", "this approval and these arguments are recorded already; a call is never "
                                         "made twice")
        rows.append(rec)
        atomic_write_json(p, rows)
    if mode == "task":
        return {"ran": False, "queued": False, "intent": rec["id"], "job": None, "untrusted": UNTRUSTED,
                "said": "recorded as a task's intent; nothing is queued: a task starts only when a person starts it "
                        "(python -m agentic_core.mcp task-start), as an mcp_task job"}
    job = jobs.enqueue("mcp_call", commission_id=rec["id"])
    rec = _write_intent(rec["id"], lambda r: r.update(job=job["id"]))
    return {"ran": False, "queued": True, "intent": rec["id"], "job": job["id"], "untrusted": UNTRUSTED,
            "said": "recorded as an intent and queued as an mcp_call job; its switch (auto_mcp_call) is off, so it "
                    "runs only when a person starts it"}


def _move(rec: Dict[str, Any], state: str, why: str, *, only_from: Optional[str] = None) -> None:
    """One state change. With only_from, a compare-and-set under the intents' lock: a record no longer in that state
    (another runner moved it first) raises _Moved and nothing is written."""
    if only_from is not None and rec.get("state") != only_from:
        raise _Moved(rec.get("state"))
    rec.setdefault("history", []).append({"at": _now(), "from": rec.get("state"), "to": state, "why": why[:300]})
    rec["state"] = state


class _Moved(Exception):
    """An intent another runner moved first: this runner leaves it as it is."""


def _move_from_intent(intent_id: str, state: str, why: str) -> Optional[Dict[str, Any]]:
    """The intent moved from "intent" to `state` atomically, or None when another runner moved it first."""
    try:
        return _write_intent(intent_id, lambda r: _move(r, state, why, only_from="intent"))
    except _Moved:
        return None


def _current(intent_id: Any) -> Dict[str, Any]:
    hit = [r for r in _intents() if isinstance(r, dict) and r.get("id") == intent_id]
    if not hit:
        raise Refused("intent", "no such intent")
    return dict(hit[0])


def run_intent(intent_id: Any) -> Dict[str, Any]:
    """The mcp_call job's runner: dispatch an intent AT MOST ONCE. Returns the intent as it ends."""
    from agentic_core.mcp import ceilings, lifecycle
    from agentic_core.ops import approvals
    hit = [r for r in _intents() if isinstance(r, dict) and r.get("id") == intent_id]
    if not hit:
        raise Refused("intent", "no such intent")
    rec = hit[0]
    if rec.get("state") == "dispatched":
        lifecycle.suspend(rec["row"], "an intent was found dispatched with no end recorded (a kill or a restart "
                                      "mid-call): its outcome is not known; a person reconciles it")
        return _write_intent(intent_id, lambda r: _move(r, "outcome_unknown", "found dispatched at a restart; never "
                                                                                 "dispatched again"))
    if rec.get("state") != "intent":
        return dict(rec)                               # ended already: never run again
    #  W2913 (MCP-D01, P14.12) - A TASK NEVER STARTS WITHOUT A PERSON: its intent carries the person's start
    #  (tasks.start, at a terminal, never in an agent session), or it is refused here, whatever queued its job
    if rec.get("mode") == "task" and not (isinstance(rec.get("started"), dict) and rec["started"].get("by")):
        return (_move_from_intent(intent_id, "refused", "a task never starts without a person: no person started it")
                or _current(intent_id))
    #  review 1 of G19 - the scoped stop reaches a queued MCP call too: an intent recorded before the Owner's stop of
    #  everything (or of MCP) is refused when its job runs, never dispatched. I5: the whole HEAD is read again here
    head = head_refusal(agent="mcp_client", protocol="MCP")
    if head is not None:
        return _move_from_intent(intent_id, "refused", f"{head.step}: {head.why}") or _current(intent_id)
    adm = admission(rec["row"])
    if not adm["admitted"]:
        return (_move_from_intent(intent_id, "refused", f"admission: {adm['step']}: {adm['why']}")
                or _current(intent_id))
    exp = approvals.expiry_of(rec.get("approval_id"))
    #  W2913 - an S0 task holds no approval (an observation needs none: the admission is the Owner's)
    if rec.get("mode") == "task" and rec.get("side_effect_class") == "S0" and rec.get("approval_id") is None:
        pass
    elif exp is None or approvals._clock() >= exp:
        return _move_from_intent(intent_id, "expired", "its approval expired before it ran") or _current(intent_id)
    row = adm["row"]
    tool = _tool(row, rec["tool"])
    #  review 1 of G23 - THE CLASS IS READ AGAIN WHEN IT RUNS: a tool re-pinned (or shaped, connectors.at_least) as S4
    #  or S5 since its intent was recorded is refused; an approval-less S0 task whose tool is no longer S0 is refused
    #  (it would otherwise run a now-approved class with no approval)
    from agentic_core.mcp import connectors as _cx
    now_cls = _cx.at_least(tool.get("side_effect_class"), tool["name"])
    if TIERS.get(now_cls) in (None, "owner_reserved", "not served"):
        return _move_from_intent(intent_id, "refused", f"{rec['tool']} is now {now_cls}: not run") \
            or _current(intent_id)
    if rec.get("mode") == "task" and rec.get("approval_id") is None and now_cls != "S0":
        return _move_from_intent(intent_id, "refused", f"{rec['tool']} is now {now_cls}, which needs an approval this "
                                                       "task does not hold: not run") or _current(intent_id)
    try:
        ceilings.take(row)
    except ceilings.Over as o:
        return _move_from_intent(intent_id, "refused", f"ceiling: {o.why}") or _current(intent_id)
    #  review 2 - AT MOST ONCE UNDER CONCURRENCY: "dispatched" is a compare-and-set from "intent" under the intents'
    #  lock (two runners that both read "intent" no longer both dispatch), written once the child slot is held and
    #  before the server is started (a slot refused leaves the intent refused, not dispatched and unknown)
    won = {}

    def dispatch() -> None:
        won["rec"] = _move_from_intent(intent_id, "dispatched", "written before the server is started")
        if won["rec"] is None:
            raise _Moved("dispatched elsewhere")
    try:
        got = _execute(row, tool, rec["arguments"], before=dispatch,
                       task_ttl_ms=(int(ceilings.call_seconds(row) * 1000) if rec.get("mode") == "task" else None))
    except _Moved:
        return _current(intent_id)
    except ceilings.Over as o:
        return _move_from_intent(intent_id, "refused", f"ceiling: {o.why}") or _current(intent_id)
    _shape(row, tool, rec["side_effect_class"], got, rec["argument_digest"])
    end = {"answered": "done", "tool_error": "failed", "failed": "failed", "quarantined": "quarantined"}.get(
        got["outcome"], "outcome_unknown")

    def finish(r: Dict[str, Any]) -> None:
        _move(r, end, got.get("why") or got["outcome"])
        r["result"] = {"untrusted": UNTRUSTED, "texts": got.get("texts") or [], "bytes": got.get("bytes") or 0,
                       "result_sha256": got.get("result_sha256")}
    return _write_intent(intent_id, finish)


def intents(limit: int = 50) -> List[Dict[str, Any]]:
    try:
        return [dict(r) for r in _intents()[-limit:]]
    except Exception:                                   # noqa: BLE001
        return []
