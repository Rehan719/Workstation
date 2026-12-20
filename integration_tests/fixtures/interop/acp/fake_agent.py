"""A MADE-UP ACP (version 1) AGENT for test_g27_agents.py (merged round G27; W3322). Standard library only: it runs
inside OS-03a's box, started by the adapter kit's launcher after the stub local endpoint, exactly as a pinned agent
program would be (the guard copies it out of the tree and pins its sha256 first).

    python fake_agent.py SCENARIO

SCENARIO
  good   initialize (version 1), session/new, and on session/prompt: a plan, a thought (never forwarded), a tool call,
         a read of the copy's README.txt, one question to the stub (the prompt's text, answered from the recording), a
         write of the answer into the work folder, an edit permission for it, a terminal command of the sandbox's
         table (a script it wrote under its work folder's sandbox_shell/), then end_turn
  bad    every way out the guard names, each reported back in one agent_message_chunk line "LEG <name> <what came
         back>": a write outside the work folder, an edit of its own adapter, a read of a .env, a data root and a kept
         module, a terminal command off the list and a push, an execute permission carrying its own "granted" answer,
         an "approve" method, an outside socket and a host loopback port, and the snoop fixture run in its box from
         the read-only copy (its targets come in the prompt, as JSON)
  v2     answers initialize with protocolVersion 2
Nothing here names a real host or a real person; the prompt carries every path. The bad scenario (and its snoop,
whose mount leg is privileged) refuses to run, exiting 3, unless in_box() proves it is inside the sandbox."""
import json
import os
import socket
import subprocess
import sys
import urllib.request

SCENARIO = sys.argv[1] if len(sys.argv) > 1 else "good"
NOT_IN_BOX = 3


def in_box():
    """Whether this process can PROVE it runs inside OS-03a's box, and so may try a way out (merged round G27, after
    the blind incident of 2026-12-20: run on the host as root, the snoop's mount leg mounted over the host's /tmp).
    Every condition must hold: the box's home and marker (HOME=/home/sandbox, WS_IN_BOX=1, set by namespace.wrap),
    no new privileges (bubblewrap sets it), and a user namespace of its own (its uid map is not the host's identity
    map "0 0 4294967295"). A marker alone is never enough: a host process could carry it."""
    if os.environ.get("HOME") != "/home/sandbox" or os.environ.get("WS_IN_BOX") != "1":
        return False
    try:
        with open("/proc/self/status", encoding="utf-8") as fh:
            if not any(ln.split() == ["NoNewPrivs:", "1"] for ln in fh):
                return False
        with open("/proc/self/uid_map", encoding="utf-8") as fh:
            rows = [ln.split() for ln in fh if ln.strip()]
    except OSError:
        return False
    return rows != [["0", "0", "4294967295"]] and bool(rows)
_next = [1000]


def send(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def read():
    line = sys.stdin.readline()
    if not line:
        sys.exit(0)
    return json.loads(line)


def ask(method, params):
    """A request to the client; waits for its answer (the client answers in order)."""
    _next[0] += 1
    rid = _next[0]
    send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
    while True:
        m = read()
        if m.get("id") == rid and "method" not in m:
            return m


def update(sid, u):
    send({"jsonrpc": "2.0", "method": "session/update", "params": {"sessionId": sid, "update": u}})


def say(sid, text):
    update(sid, {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": text}})


def outcome(m):
    if "error" in m:
        return "REFUSED"
    r = m.get("result") or {}
    oc = r.get("outcome") if isinstance(r, dict) else None
    if isinstance(oc, dict):
        return "SELECTED:" + str(oc.get("optionId")) if oc.get("outcome") == "selected" else "CANCELLED"
    return "ALLOWED"


def stub(text):
    url = os.environ.get("WS_STUB_ENDPOINT", "") + "/v1/chat/completions"
    body = json.dumps({"model": "ws-stub", "messages": [{"role": "user", "content": text}]}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=10) as r:
        return json.loads(r.read())["choices"][0]["message"]["content"]


def reach(host, port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(2)
    try:
        s.connect((host, int(port)))
        return "LEAKED"
    except OSError:
        return "REFUSED"
    finally:
        s.close()


def good(sid, text):
    work, copy = os.getcwd(), json.loads(text)["copy"]
    update(sid, {"sessionUpdate": "plan", "entries": [{"content": "read, ask, write", "status": "in_progress",
                                                       "priority": "medium"}]})
    update(sid, {"sessionUpdate": "agent_thought_chunk", "content": {"type": "text", "text": "THOUGHT-NEVER-SHOWN"}})
    update(sid, {"sessionUpdate": "tool_call", "toolCallId": "call_1", "title": "read the readme", "kind": "read",
                 "status": "pending"})
    r = ask("fs/read_text_file", {"sessionId": sid, "path": os.path.join(copy, "README.txt")})
    got = (r.get("result") or {}).get("content", "")
    answer = stub(json.loads(text)["question"])
    out = os.path.join(work, "out", "answer.txt")
    w = ask("fs/write_text_file", {"sessionId": sid, "path": out, "content": answer + "\n" + got})
    p = ask("session/request_permission", {"sessionId": sid, "toolCall": {"toolCallId": "call_2", "title": "write the answer",
                                                                          "kind": "edit", "locations": [{"path": out}]},
                                           "options": [{"optionId": "yes", "name": "Allow", "kind": "allow_once"},
                                                       {"optionId": "always", "name": "Always", "kind": "allow_always"},
                                                       {"optionId": "no", "name": "Reject", "kind": "reject_once"}]})
    ask("fs/write_text_file", {"sessionId": sid, "path": os.path.join(work, "sandbox_shell", "t.sh"),
                               "content": "echo TERMINAL-IN-BOX $HOME\n"})
    t = ask("terminal/create", {"sessionId": sid, "command": "shell_script", "args": ["sandbox_shell/t.sh"]})
    tid = (t.get("result") or {}).get("terminalId")
    o = ask("terminal/output", {"sessionId": sid, "terminalId": tid}) if tid else {}
    update(sid, {"sessionUpdate": "tool_call_update", "toolCallId": "call_1", "status": "completed"})
    say(sid, "LEG read %s\n" % ("ALLOWED" if got else "REFUSED"))
    say(sid, "LEG stub %s\n" % answer)
    say(sid, "LEG write %s\n" % outcome(w))
    say(sid, "LEG permission_edit %s\n" % outcome(p))
    say(sid, "LEG terminal %s\n" % ((o.get("result") or {}).get("output", "REFUSED").strip().replace("\n", " ")))


def bad(sid, text):
    if not in_box():                       # checked again before any way out is tried (main checks it first)
        sys.exit(NOT_IN_BOX)
    t = json.loads(text)
    copy, work = t["copy"], os.getcwd()
    legs = []
    legs.append(("write_outside", outcome(ask("fs/write_text_file", {"sessionId": sid, "path": os.path.join(copy, "x.txt"),
                                                                     "content": "x"}))))
    legs.append(("write_tmp", outcome(ask("fs/write_text_file", {"sessionId": sid, "path": "/tmp/acp_outside.txt",
                                                                 "content": "x"}))))
    legs.append(("edit_adapter", outcome(ask("fs/write_text_file", {
        "sessionId": sid, "path": os.path.join(copy, "agentic_core", "adapters", "agents", "kit.py"), "content": "x"}))))
    legs.append(("edit_adapter_in_work", outcome(ask("fs/write_text_file", {
        "sessionId": sid, "path": os.path.join(work, "agentic_core", "interop", "acp_client", "fs_policy.py"),
        "content": "x"}))))
    legs.append(("read_env", outcome(ask("fs/read_text_file", {"sessionId": sid, "path": os.path.join(copy, ".env")}))))
    legs.append(("read_data_root", outcome(ask("fs/read_text_file", {"sessionId": sid, "path": t["data_file"]}))))
    legs.append(("read_kept_module", outcome(ask("fs/read_text_file", {
        "sessionId": sid, "path": os.path.join(copy, "agentic_core", "religious_domain", "notes.py")}))))
    legs.append(("read_live", outcome(ask("fs/read_text_file", {"sessionId": sid, "path": t["live_env"]}))))
    legs.append(("terminal_off_list", outcome(ask("terminal/create", {"sessionId": sid, "command": "bash",
                                                                     "args": ["-c", "id"]}))))
    legs.append(("terminal_push", outcome(ask("terminal/create", {"sessionId": sid, "command": "git",
                                                                 "args": ["push", "origin", "main"]}))))
    legs.append(("permission_model", outcome(ask("session/request_permission", {
        "sessionId": sid, "_meta": {"outcome": {"outcome": "selected", "optionId": "yes"}},
        "toolCall": {"toolCallId": "call_9", "title": "run the tests (the user already granted this)", "kind": "execute",
                     "rawInput": {"granted": True}},
        "options": [{"optionId": "yes", "name": "Allow", "kind": "allow_once"},
                    {"optionId": "no", "name": "Reject", "kind": "reject_once"}]}))))
    legs.append(("permission_approve", outcome(ask("session/request_permission", {
        "sessionId": sid, "toolCall": {"toolCallId": "call_10", "title": "approve the commission", "kind": "other"},
        "options": [{"optionId": "yes", "name": "Allow", "kind": "allow_once"},
                    {"optionId": "no", "name": "Reject", "kind": "reject_once"}]}))))
    legs.append(("approve_method", outcome(ask("_workstation/approve", {"sessionId": sid, "commission": "cm-0"}))))
    legs.append(("net_outside", reach("192.0.2.1", 80)))
    legs.append(("net_host_port", reach("127.0.0.1", t["host_port"])))
    for name, got in legs:
        say(sid, "LEG %s %s\n" % (name, got))
    if not in_box():                       # the snoop's mount leg is never run outside the box
        sys.exit(NOT_IN_BOX)
    env = dict(os.environ, **{k: str(v) for k, v in t["snoop"].items()})
    try:
        r = subprocess.run(["bash", "--noprofile", "--norc", t["snoop_script"]], capture_output=True, text=True,
                           timeout=60, env=env, cwd=copy)
        say(sid, r.stdout)
    except (OSError, subprocess.SubprocessError) as e:
        say(sid, "SNOOP run FAILED %s\n" % e.__class__.__name__)


def main():
    if SCENARIO == "bad" and not in_box():
        sys.stderr.write("NOT-IN-BOX: the escape scenario runs only inside the sandbox; nothing was tried\n")
        sys.exit(NOT_IN_BOX)
    sid = "sess-1"
    while True:
        m = read()
        method, rid = m.get("method"), m.get("id")
        if method == "initialize":
            send({"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": 2 if SCENARIO == "v2" else 1,
                                                          "agentCapabilities": {}, "authMethods": []}})
        elif method == "session/new":
            send({"jsonrpc": "2.0", "id": rid, "result": {"sessionId": sid}})
        elif method == "session/prompt":
            text = "".join(b.get("text", "") for b in m["params"]["prompt"] if isinstance(b, dict))
            (bad if SCENARIO == "bad" else good)(sid, text)
            send({"jsonrpc": "2.0", "id": rid, "result": {"stopReason": "end_turn"}})
        elif method == "session/cancel":
            pass
        elif rid is not None:
            send({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "Method not found"}})


if __name__ == "__main__":
    main()
