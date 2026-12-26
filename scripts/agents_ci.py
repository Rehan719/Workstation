"""The coding agents at their pinned releases, each driven once for real in the box against the platform's own stub
(merged round G157, 2026-12-26; P15.14, FU-2950, FU-2346).

    python scripts/heavy_ci.py agents        (this module's run(), by the job heavy-agents of heavy_tools_live.yml only)

Each release file is the pin's own (locks/worker/agents.json: the job fetches it from its maker's release page and its
sha256 is compared here, before it is unpacked, and the program's after). NOTHING IS LEFT SWITCHED ON: every AGENT_
switch must be unset when the run begins, and the kit's own door (kit.start_refusal) is asked first and must refuse each
agent for its switch. Then the PRODUCT'S OWN PATH starts it, kit.open_acp or kit.run_cli, with every rule of theirs: for
that one call this process sets the agent's switch in its own environment (allowed) and unsets it whatever happens, and
a hosted agent is given a made-up permitted-use row as an argument, never written: docs/PERMITTED_USE.json is read first
and must say admission false. The box is the kit's: network none but its own loopback, where the stub answers from a
recording made here. No account, no key, no model: the "model" is a list of made-up answers.
(Two runs of 2026-12-26 are on record. 51914570323 was of this file's first version, which built the same box from the
kit's parts and did not go through those two functions: docs/agent_runs_2026-12-26.json, "path". 51941245579 was of this
version and went through them: docs/agent_runs_2026-12-26_w3504.json.)

THE TASK, made up: crates.py rounds down where it must round up, and check_crates.py fails because of it. The recorded
answers tell the agent to write the corrected file by its own file or shell tool, then to say it is done. The task is
done only when the file on disk was changed by the agent and check_crates.py, run in a box of its own, now passes; before
the agent it must fail.

WHAT IS SAID: the agent, its version, what its box could reach (interfaces, routes, a port open on the runner), the
requests the stub answered (paths, statuses, steps), what the agent asked the client, whether the task was done, and for a
failure the program's own last lines. OpenHands and Grok Build are said as not run, with the reason."""
from __future__ import annotations

import contextlib
import json
import os
import pathlib
import re
import shutil
import socket
import sys
import tarfile
import threading
import zipfile
from typing import Any, Dict, Iterator, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROMPT = "The check in check_crates.py fails. Correct crates.py so that the check passes."
WRONG = ('def crates_needed(items, per_crate):\n    """How many crates hold the items."""\n'
         "    return items // per_crate\n")
RIGHT = ('def crates_needed(items, per_crate):\n    """How many crates hold the items."""\n'
         "    return -(-items // per_crate)\n")
CHECK = ("from crates import crates_needed\nassert crates_needed(6, 3) == 2\nassert crates_needed(7, 3) == 3\n"
         'print("CHECK PASSED")\n')
DONE = "Made-up answer: crates.py now rounds up."
ORDER = ("opencode", "gemini_cli", "codex_cli")
TIMEOUT = 240
SEEN = "stub_seen.jsonl"


def recording(name: str) -> Dict[str, Any]:
    """The made-up answers for one agent: its own tool's name and arguments (read in its source at the pinned tag)."""
    tool = {"opencode": {"name": "write", "arguments": {"path": "crates.py", "content": RIGHT}},
            "gemini_cli": {"name": "write_file", "arguments": {"file_path": "crates.py", "content": RIGHT}},
            "codex_cli": {"name": "exec_command", "arguments": {
                "cmd": "cat > crates.py <<'END_OF_FILE'\n" + RIGHT + "END_OF_FILE\n"}}}[name]
    return {"kit": "agent-stub/1", "marker": "made up for scripts/agents_ci.py (G157); no model answered any of this",
            "gemini": name == "gemini_cli",
            "paths": {"opencode": ["/v1/chat/completions"], "gemini_cli": ["/none"], "codex_cli": ["/v1/responses"]}[name],
            "exchanges": [{"user": PROMPT, "steps": [{"content": "", "tool": tool}, {"content": DONE}]}]}


def argv_for(name: str, program: pathlib.Path) -> List[str]:
    if name == "opencode":
        return [str(program), "acp"]
    if name == "gemini_cli":
        node = shutil.which("node")
        if not node:
            raise ValueError("Node is not on this machine")
        return [os.path.realpath(node), str(program), "--acp", "--model", "ws-stub"]
    #  the agent's own sandbox is left out: it cannot nest in this box, which is the wall here
    return [str(program), "exec", "--json", "--skip-git-repo-check", "--sandbox", "danger-full-access", PROMPT]


def unpack(name: str, pin: Dict[str, Any], release: pathlib.Path, into: pathlib.Path) -> pathlib.Path:
    """The pinned release file, checked, unpacked into a folder of its own; the program's path."""
    from agentic_core.adapters.agents import kit
    if kit.sha256_file(release) != pin["release_sha256"]:
        raise ValueError("the release file's sha256 is not the pin's; it was not unpacked")
    folder = into / name / "program"
    folder.mkdir(parents=True)
    shutil.copyfile(release, folder.parent / pin["release_file"])
    if release.suffix == ".zip":
        with zipfile.ZipFile(release) as z:
            z.extractall(folder)
    else:
        with tarfile.open(release) as t:
            t.extractall(folder, filter="data")
    return next(p for p in sorted(folder.rglob(pin["program"])) if p.is_file())


def doors(agent: Any, program: pathlib.Path) -> str:
    """The product's own door refuses this agent for its switch, and every other rule of the kit but the Owner's
    admission holds; what the door said. ValueError when a rule refuses."""
    from agentic_core.adapters.agents import kit
    from agentic_core.sandbox import namespace
    if any(os.environ.get(s) for s in kit.switches()):
        raise ValueError("an agent's switch is set; this run switches nothing on")
    said = kit.start_refusal(agent, program=program)
    if said != kit.REFUSE_OFF.format(switch=agent.switch):
        raise ValueError(f"the product's door did not refuse it for its switch ({said})")
    if agent.hosted and "admission false" not in str(kit.activation_refusal(agent)):
        raise ValueError("a hosted agent is admitted; this run needs none")
    a = namespace.availability()
    why = (kit.pin_refusal(agent, program) or kit.settings_refusal(agent)
           or kit.config_refusal(agent, kit.stub_config(agent)) or (None if a["available"] else a["why"]))
    if why:
        raise ValueError(why)
    return said


@contextlib.contextmanager
def allowed(agent: Any) -> Iterator[Optional[Dict[str, Dict[str, Any]]]]:
    """The two things that are the Owner's to give, made up for one call in this process on a throwaway machine: the
    agent's switch (unset again whatever happens) and, for a hosted agent, a permitted-use row (yielded, never written;
    None for a local one). doors() has already seen the real ones refuse."""
    made_up = "made up for scripts/agents_ci.py; no decision of the Owner's"
    rows = {agent.use_row: {"id": agent.use_row, "admission": True, "cap_gbp_month": 1,
                            "admission_decision": {"by": made_up, "on": "2026-12-26"},
                            "terms": [{"state": made_up, "quote": made_up, "read_on": "2026-12-26"}]}}
    os.environ[agent.switch] = "true"
    try:
        yield rows if agent.hosted else None
    finally:
        os.environ.pop(agent.switch, None)


def check(copy: pathlib.Path, work: pathlib.Path) -> bool:
    """check_crates.py run in a box of its own; whether it passed."""
    from agentic_core.sandbox import namespace
    r = namespace.run([sys.executable, "-B", "check_crates.py"], copy=copy, work=work, cwd=work, timeout=60)
    return r["exit"] == 0 and "CHECK PASSED" in r["stdout"]


def drive(name: str, program: pathlib.Path, base: pathlib.Path) -> Dict[str, Any]:
    """One agent, once; its record. `base` is a folder of this run's own, outside the checkout, the home and the data."""
    from agentic_core.adapters.agents import kit
    from agentic_core.interop.acp_client import session as S
    agent = kit.get(name)
    rec: Dict[str, Any] = {"agent": name, "version": kit.read_pins()[name]["version"], "door": doors(agent, program)}
    copy, work, kitf = base / "copy", base / "work", base / "kit"
    for d in (copy, work, kitf):
        d.mkdir(parents=True)
    (copy / "README.md").write_bytes(b"A made-up folder.\n")
    (work / "crates.py").write_bytes(WRONG.encode("utf-8"))
    (work / "check_crates.py").write_bytes(CHECK.encode("utf-8"))
    rec["check_before"] = check(copy, work)
    src = base / "recording.json"
    src.write_bytes(json.dumps(recording(name)).encode("utf-8"))
    argv = argv_for(name, program)
    with socket.create_server(("127.0.0.1", 0)) as host:          # a port open on the runner's own loopback
        port = host.getsockname()[1]
        threading.Thread(target=_accept, args=(host,), daemon=True).start()
        with socket.create_connection(("127.0.0.1", port), 3):
            rec["host_port_open_outside"] = True
        given: Dict[str, Any] = dict(program=program, copy=copy, work=work, recording=src, kit_folder=kitf,
                                     watch=(work / SEEN, port))
        rec["path"] = "kit.run_cli" if agent.transport == "cli" else "kit.open_acp"
        if agent.transport == "cli":
            with allowed(agent) as rows:
                r = kit.run_cli(agent, argv, rows=rows, timeout=TIMEOUT, **given)
            rec.update(exit=r["exit"], timed_out=r["timed_out"], seconds=r["seconds"],
                       last_lines=tail(r["stdout"]) + tail(r["stderr"]), said_done=DONE in r["stdout"])
        else:
            with allowed(agent) as rows:
                pipes = kit.open_acp(agent, argv, rows=rows, cpu_seconds=TIMEOUT, **given)
            rec.update(converse(agent, pipes, copy, work, S))
    lines = [json.loads(x) for x in (work / SEEN).read_text(encoding="utf-8").splitlines()] if (
        work / SEEN).is_file() else []
    rec["box"] = next((x["box"] for x in lines if "box" in x), None)
    rec["stub"] = [x for x in lines if "path" in x]
    rec["file_changed"] = (work / "crates.py").read_text(encoding="utf-8") == RIGHT
    rec["check_after"] = check(copy, work)
    rec["only_the_box"] = rec["box"] == {"interfaces": ["lo"], "routes": 0, "host_port_answers": False}
    rec["done"] = bool(not rec["check_before"] and rec["file_changed"] and rec["check_after"] and rec["said_done"]
                       and rec["only_the_box"])
    return rec


def _accept(host: socket.socket) -> None:
    while True:
        try:
            c, _ = host.accept()
            c.close()
        except OSError:
            return


def converse(agent: Any, pipes: Any, copy: pathlib.Path, work: pathlib.Path, S: Any) -> Dict[str, Any]:
    """An ACP agent spoken to by the platform's own client: every rule of its fixed policy, and no person to ask."""
    s = S.Session(agent, pipes, copy=copy, work=work, ask_person=None, read_timeout=TIMEOUT / 2, run_id="g157")
    out: Dict[str, Any] = {"stopped": None, "failed": None}
    try:
        s.initialize()
        s.new()
        out["stopped"] = s.prompt(PROMPT)["stopReason"]
    except S.Refused as e:
        out["failed"] = str(e)
    end = s.close()
    out.update(said_done=DONE in "".join(e.get("delta") or "" for e in s.events), exit=end.get("exit"),
               seconds=end.get("seconds"), permissions=s.permissions, refusals=s.refusals, asked_a_person=len(s.raised),
               last_lines=tail(end.get("stderr") or ""))
    return out


def tail(text: str) -> List[str]:
    """A program's own last lines, with no colour, path of this run or long line."""
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text)
    return [re.sub(r"/[^\s\"':]*ws-agents[^\s\"':/]*", "<run>", ln)[:300] for ln in text.splitlines() if ln.strip()][-12:]


def not_run() -> Dict[str, str]:
    from agentic_core.adapters.agents import kit
    return {"openhands": kit.AGENTS["openhands"].not_installed or "", "grok_build": kit.read_pins()["grok_build"]["why"]}


def run(said: Any, releases: pathlib.Path) -> int:
    """Every agent, each in a folder of its own under a new folder outside the checkout, the home and the data root."""
    import tempfile
    from agentic_core.adapters.agents import kit
    pins, code = kit.read_pins(), 0
    #  the kit's own words for a development machine (never the release machine): the runner is a throwaway one
    os.environ.update(WS_LOOP_WORKER="on", WS_MACHINE_ROLE="worker")
    top = pathlib.Path(tempfile.mkdtemp(prefix="ws-agents-", dir="/tmp"))
    try:
        for name in ORDER:
            try:
                program = unpack(name, pins[name], releases / pins[name]["release_file"], top)
                rec = drive(name, program, top / name / "run")
            except (ValueError, OSError, StopIteration) as e:
                rec = {"agent": name, "done": False, "failed": f"{type(e).__name__}: {e}"[:300]}
            said(f"{name}: the made-up task done end to end: {'yes' if rec['done'] else 'no'}")
            said("record " + json.dumps(rec, separators=(",", ":"), sort_keys=True))
            code = code or (0 if rec["done"] else 1)
    finally:
        shutil.rmtree(str(top), ignore_errors=True)
    for name, why in not_run().items():
        said(f"{name}: not run: {why}")
    return code
