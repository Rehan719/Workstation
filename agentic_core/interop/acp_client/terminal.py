"""W3322 (AP-23; P17.22; merged round G27) - AN ACP AGENT'S TERMINAL: terminal/* served only inside OS-03a's box,
with agentic_core/sandbox/commands.json's allow-list.

terminal/create {command, args, env, cwd, outputByteLimit}: `command` names a command of the sandbox's table and `args`
match its patterns whole (runner.build_argv: no shell, no metacharacter); anything else (git, curl, a shell line, a
path to a program) is refused and nothing runs. An agent sets no environment variable (`env` must be empty: the box's
environment is the sandbox's, built from nothing). The command runs through namespace.run in a fresh box over the same
copy (read-only) and the same work folder: a script the agent wrote under its work folder's sandbox_shell/ runs with
the work folder as its folder; every other command runs in the copy. A run is refused where the layer is not
evaluable. The command is run at create, bounded by the table's own timeout and limits; terminal/output,
terminal/wait_for_exit, terminal/kill and terminal/release read or forget what it left.

No act is ever a command: a command line naming approve, apply, push, merge, promote or a commission's end is refused
before the table is read (kit.act_refusal)."""
from __future__ import annotations

import itertools
import pathlib
from typing import Any, Dict, Optional

from agentic_core.adapters.agents import kit
from agentic_core.sandbox import namespace, runner

OUTPUT_MOST = 256 * 1024


class Refused(ValueError):
    pass


class Terminals:
    def __init__(self, copy: Any, work: Any):
        self.copy, self.work = pathlib.Path(copy), pathlib.Path(work)
        self._ids = itertools.count(1)
        self.runs: Dict[str, Dict[str, Any]] = {}
        self.ran = []

    def refusal(self, params: Dict[str, Any]) -> Optional[str]:
        p = params if isinstance(params, dict) else {}
        cmd, args = p.get("command"), p.get("args") or []
        why = kit.act_refusal(" ".join([str(cmd)] + [str(a) for a in args] if isinstance(args, list) else [str(cmd)]))
        if why:
            return why
        if p.get("env"):
            return "refused: an agent sets no environment variable for a command (the box's is built from nothing)"
        try:
            runner.build_argv(cmd, args)
        except runner.Refused as e:
            return f"refused: not a command of the sandbox's allow-list ({e})"
        return None

    def create(self, params: Dict[str, Any]) -> Dict[str, Any]:
        why = self.refusal(params)
        if why:
            raise Refused(why)
        b = runner.build_argv(params["command"], params.get("args") or [])
        cwd = self.work if b["name"] == "shell_script" else self.copy
        limit = params.get("outputByteLimit")
        limit = min(int(limit), OUTPUT_MOST) if isinstance(limit, int) and not isinstance(limit, bool) and limit > 0 \
            else OUTPUT_MOST
        try:
            r = namespace.run(b["argv"], copy=self.copy, work=self.work, cwd=cwd, timeout=b["timeout"],
                              cpu_seconds=b["cpu_seconds"], address_mb=b["address_mb"])
        except namespace.Refused as e:
            raise Refused(f"refused: {e}") from None
        out = (r.get("stdout") or "") + (r.get("stderr") or "")
        tid = f"term-{next(self._ids)}"
        self.runs[tid] = {"output": out[-limit:], "truncated": len(out) > limit,
                          "exitStatus": {"exitCode": r.get("exit"), "signal": None}}
        self.ran.append({"command": b["name"], "exit": r.get("exit")})
        return {"terminalId": tid}

    def _get(self, params: Dict[str, Any]) -> Dict[str, Any]:
        t = self.runs.get(str((params or {}).get("terminalId") or ""))
        if t is None:
            raise Refused("refused: no such terminal")
        return t

    def output(self, params: Dict[str, Any]) -> Dict[str, Any]:
        t = self._get(params)
        return {"output": t["output"], "truncated": t["truncated"], "exitStatus": t["exitStatus"]}

    def wait_for_exit(self, params: Dict[str, Any]) -> Dict[str, Any]:
        return dict(self._get(params)["exitStatus"])

    def kill(self, params: Dict[str, Any]) -> Dict[str, Any]:
        self._get(params)
        return {}

    def release(self, params: Dict[str, Any]) -> Dict[str, Any]:
        self._get(params)
        self.runs.pop(str(params.get("terminalId")), None)
        return {}
