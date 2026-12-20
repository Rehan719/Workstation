"""W2913 (MCP-D01, P14.12; merged round G23) - MCP TASKS, BUILT AND OFF: durable intent through N04's job store.

A TASK is an outbound MCP call made as the protocol's Task (client.call_tool with task_ttl_ms: a tools/call augmented
with {task: {ttl}}, then tasks/get until it completes and tasks/result), written FIRST as an intent of the one intents
store (perimeter.py: perimeter.call(..., as_task=True)). Nothing new holds intent: the same store, the same admission
order, the same ceilings, the same at-most-once dispatch (perimeter.run_intent).

  * A TASK NEVER STARTS WITHOUT A PERSON. Recording it queues nothing. start() is a person's act: at a terminal
    (stdin, stdout and stderr one terminal), never inside an agent session (grants.terminal_refusal), and, with
    sign-in on, by a person's own account proven by their password (grants.prove_person: never a child's, a loop
    principal's, a revoked or a suspended account). It writes {by, at} into the intent under the intents' lock, once
    (a second start is refused), and only then queues ONE job of the kind mcp_task. The runner (run()) refuses an
    intent with no person's start, whatever queued the job (perimeter.run_intent reads it again).
  * THE JOB KIND mcp_task: its switch auto_mcp_task is OFF (the Owner's), its retries 0: an expired lease abandons it.
  * AN UNKNOWN OUTCOME IS NEVER RETRIED: once the task's tools/call is written, any end but a well-formed answer (a
    timeout while the server works, a kill, a crash, a task the server says failed) is outcome_unknown; the row is
    suspended until a person reconciles it; the intent is never dispatched again, and a second job of it ends at once.
Nothing here connects outward: a server is an in-tree module run contained with the network none (client.py)."""
from __future__ import annotations

import datetime
from typing import Any, Callable, Dict, Mapping, Optional

KIND = "mcp_task"
SWITCH = "auto_mcp_task"
NOT_A_PERSON = "refused: a task is started only by a person"


class Refused(ValueError):
    """Nothing was started or queued."""


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def record(row_id: Any, tool: Any, arguments: Any, **kw: Any) -> Dict[str, Any]:
    """A task's intent through the whole perimeter (perimeter.call with as_task): nothing is queued or started."""
    from agentic_core.mcp import perimeter
    return perimeter.call(row_id, tool, arguments, as_task=True, **kw)


def _starter(account_name: Any, password: Any) -> str:
    """Who starts it: with sign-in on, the person's own account proven at the terminal; with sign-in off (one person,
    the Owner's machine), the person at the terminal."""
    from agentic_core.mcp import grants
    from agentic_core.auth import owner_ids
    if grants.signin_mode() != "on":
        return "the person at the terminal"
    try:
        grants.prove_person(account_name, password)
    except Exception:                                   # noqa: BLE001 - one sentence whatever failed
        raise Refused(NOT_A_PERSON) from None
    acct = grants.account_named(account_name)
    return str(owner_ids.account_id_of(acct))


def start(intent_id: Any, *, account_name: Any = None, password: Any = None,
          env: Optional[Mapping[str, str]] = None, isatty: Optional[Callable[[int], bool]] = None,
          ttyname: Optional[Callable[[int], str]] = None) -> Dict[str, Any]:
    """A PERSON starts a recorded task: the start written into its intent once, then one mcp_task job queued."""
    from agentic_core.mcp import grants, perimeter
    from agentic_core.organism import jobs
    from agentic_core.sandbox import contain
    if contain.contained():
        raise Refused(NOT_A_PERSON + ": a contained process never starts one")
    why = grants.terminal_refusal(env=env, isatty=isatty, ttyname=ttyname)
    if why:
        raise Refused(why.replace("a grant", "a task"))
    by = _starter(account_name, password)

    def mark(r: Dict[str, Any]) -> None:
        if r.get("mode") != "task":
            raise perimeter.Refused("task", "that intent is not a task's")
        if r.get("started") is not None or r.get("state") != "intent":
            raise perimeter.Refused("task", "that task was started already (or has ended): a task starts once")
        r["started"] = {"by": by, "at": _now()}
        r.setdefault("history", []).append({"at": _now(), "from": "intent", "to": "intent",
                                            "why": "started by a person"})
    try:
        perimeter._write_intent(str(intent_id), mark)
    except perimeter.Refused as r:
        raise Refused(r.why) from None
    job = jobs.enqueue(KIND, commission_id=str(intent_id))
    perimeter._write_intent(str(intent_id), lambda r: r.update(job=job["id"]))
    return {"intent": str(intent_id), "job": job["id"], "started_by": by,
            "said": f"started by a person and queued as an {KIND} job; its switch ({SWITCH}) is the Owner's"}


def run(intent_id: Any) -> Dict[str, Any]:
    """The mcp_task job's runner: the intent dispatched at most once (perimeter.run_intent, which refuses a task no
    person started). Returns the intent as it ends."""
    from agentic_core.mcp import perimeter
    return perimeter.run_intent(intent_id)
