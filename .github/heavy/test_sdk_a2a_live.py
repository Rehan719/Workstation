"""G44b (review 2; FU-2874, FU-2852; P17.7, P17.13) - THE OFFICIAL a2a-sdk AGAINST THIS PLATFORM, both ways, on a GitHub
runner's loopback, in a network namespace that holds nothing else. Run only by .github/workflows/heavy_tools_live.yml:

    python -m pytest -q -s -p no:cacheprovider .github/heavy/test_sdk_a2a_live.py

(1) the SDK's own client (a2a_sdk_client.py, in the SDK's environment: SDK_A2A_PYTHON) against this platform's A2A
server: the listener's own app (listener_app.build_app) served by uvicorn on 127.0.0.1, A2A_LISTEN on in this process
only; serve()'s own start rules (sign-in on, the Owner's switch) are test_w3302_'s, not driven here;
(2) this platform's client (a2a/client.py through the one PeerSender, the tests' loopback constructor) against the SDK's
sample server, the project's own samples/hello_world_agent.py at its release tag, unchanged (SDK_A2A_SAMPLE);
(3) every answer of our server and every request of our client read strictly by the SDK's own types, and every answer of
the SDK's server read against the vendored schema.
It says one line a case ("a2a: ..."): names, never a value. Any connection beyond 127.0.0.1 fails it. The peers, the
approvals and the stores are test_g32_a2a's own (a fresh data root, a faked console, throwaway keys)."""
import json
import os
import pathlib
import socket
import subprocess
import sys
import threading
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "integration_tests")]     # its conftest's own folder: owner_key_helper
from integration_tests import test_g32_a2a as G                                                 # noqa: E402
from integration_tests.test_g32_a2a import g32                                                  # noqa: E402,F401

PY, SAMPLE = os.environ["SDK_A2A_PYTHON"], os.environ["SDK_A2A_SAMPLE"]
CHILD = pathlib.Path(__file__).with_name("a2a_sdk_client.py")
CONNECT = socket.socket.connect
SAID = {}
SHAPES = {"SendMessage": ("SendMessageRequest", "SendMessageResponse"), "GetTask": ("GetTaskRequest", "Task"),
          "SendStreamingMessage": ("SendMessageRequest", "StreamResponse"), "CancelTask": ("CancelTaskRequest", "Task"),
          "ListTasks": ("ListTasksRequest", "ListTasksResponse"),
          "SubscribeToTask": ("SubscribeToTaskRequest", "StreamResponse")}


def say(leg, case, result):
    SAID[f"{leg}/{case}"] = result
    print(f"a2a: {leg}: {case}: {result}", flush=True)


def sdk(mode, asked):
    p = subprocess.run([PY, "-s", "-B", str(CHILD), mode], input=json.dumps(asked), capture_output=True, text=True,
                       timeout=120, cwd="/")
    assert p.returncode == 0, "the SDK's process ended: " + (p.stderr.strip().splitlines() or ["nothing said"])[-1][:300]
    return json.loads(p.stdout)


@pytest.fixture
def live(g32, monkeypatch):                                                                     # noqa: F811
    beyond = []

    def loopback_only(self, address, *a, **k):
        if self.family == socket.AF_UNIX or address[0] == "127.0.0.1":
            return CONNECT(self, address, *a, **k)
        beyond.append(address[0])
        raise AssertionError("a connection beyond the loopback was attempted")
    monkeypatch.setattr(socket.socket, "connect", loopback_only)
    yield g32
    assert beyond == [] and g32["resolved"] == []


def wait(port):
    for _ in range(300):
        with socket.socket() as s:
            try:
                s.connect(("127.0.0.1", port))
                return
            except OSError:
                time.sleep(0.1)
    raise AssertionError(f"nothing answered on 127.0.0.1:{port}")


def _sse(text):
    return [json.loads(ln[6:]) for ln in text.split("\n") if ln.startswith("data: ")]


def test_the_sdks_client_against_this_platforms_server(live):
    import uvicorn
    from agentic_core.interop import listener_app
    from agentic_core.interop.a2a import card
    M = live
    M["mp"].setenv("A2A_LISTEN", "true")
    server = uvicorn.Server(uvicorn.Config(listener_app.build_app(), host="127.0.0.1", port=8711, access_log=False,
                                           log_level="warning"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    try:
        wait(8711)
        p = G._peer(M, operational=False)
        got = sdk("client", {"url": "http://" + G.HOST + G.RPC, "pem": p["pem"], "key": p["key"], "entity": G.ENT,
                             "card": card.build()})
        for c, r in got.items():
            say("sdk_client_against_our_server", c, r)
        #  each answer, as it left this server, read strictly by the SDK's types
        import httpx
        q, read = G._peer(M, operational=False, label="Peer B"), {"card": {"type": "AgentCard", "value": card.build()}}

        class Http:
            def request(self, method, path, content, headers):
                return httpx.request(method, "http://" + G.HOST + path, content=content, headers=headers, trust_env=False)
        ids = []
        for n, (method, params) in enumerate((("SendMessage", {"message": G._in_msg("raw-1")}),
                                              ("SendStreamingMessage", {"message": G._in_msg("raw-2")}),
                                              ("GetTask", None), ("ListTasks", {}), ("CancelTask", None),
                                              ("SubscribeToTask", None))):
            params = {"id": ids[0]} if params is None else params
            r = G._rpc(Http(), q, method, params, rid=n + 1)
            answers = [e["result"] for e in _sse(r.text)] if method in ("SendStreamingMessage", "SubscribeToTask") \
                else [r.json()["result"]]
            assert r.status_code == 200 and answers, method
            ids += [answers[0]["task"]["id"]] if method.startswith("Send") else []
            for i, a in enumerate(answers):
                read[f"{method} answer {i + 1}"] = {"type": SHAPES[method][1], "value": a}
        for c, r in sdk("read", read).items():
            say("our_answers_read_by_the_sdk", c, r)
        #  the controls: the same reading and the same client go red on a server that is not A2A 1.0's
        told = sdk("read", {"a member A2A does not name": {"type": "Task", "value": {**read["GetTask answer 1"]["value"],
                                                                                    "madeUp": 1}}})
        from agentic_core.interop.a2a import tasks as TK, types as T
        view = TK.view
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(TK, "view", lambda rec: {**view(rec), "status": {"state": "submitted"}})
            mp.setattr(T, "vendored_refusal", lambda *a, **k: None)
            z = G._peer(M, operational=False, label="Peer Z")
            wrong = sdk("client", {"url": "http://" + G.HOST + G.RPC, "pem": z["pem"], "key": z["key"], "entity": G.ENT,
                                   "card": card.build()})
        told["an older state's spelling, send"], told["an older state's spelling, get"] = wrong["send"], wrong["get"]
        for c, r in told.items():
            say("control", c + ", is refused by the SDK", "failed: read" if r == "passed" else "passed")
    finally:
        server.should_exit = True
        t.join(15)
    assert all(r == "passed" for k, r in SAID.items() if k.startswith(("sdk_client", "our_answers", "control"))), "see the lines"


def test_this_platforms_client_against_the_sdks_sample_server(live, tmp_path):
    M = live
    from agentic_core.interop.a2a import types as T
    srv = subprocess.Popen([PY, "-s", "-B", SAMPLE, "--port", "8712"], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, cwd=str(tmp_path))
    try:
        wait(8712)
        peer = G._peer(M, label="Peer S", port=8712, trust=G.CLIENT_OPS, methods=G.CLIENT_OPS)
        sent, rid = {}, iter(range(1, 50))

        def call(op, params, **kw):
            r, raw = G._call(M, peer, op, params, sender=G._sender(M, None), rid=next(rid), path="/a2a/jsonrpc", **kw)
            env = json.loads(raw)
            sent[f"{env['method']} request {len(sent) + 1}"] = {"type": SHAPES[env["method"]][0], "value": env["params"]}
            return r

        def result(r):
            return ((r.get("peer_material") or {}).get("answer") or {}).get("result") or {}

        def why(r):
            e = ((r.get("peer_material") or {}).get("answer") or {}).get("error") or {}
            return f"failed: {r.get('kind')} at {r.get('step')}, status {r.get('status')}, error {e.get('code')}"

        parts = {"task": "Task", "statusUpdate": "TaskStatusUpdateEvent", "artifactUpdate": "TaskArtifactUpdateEvent",
                 "message": "Message"}

        def schema(name, *values):
            """The vendored schema's reading of an answer: a list or a stream by each task and event it holds."""
            held = [(parts.get(k), x) for v in values for k, x in v.items()] if name == "StreamResponse" else \
                [("Task", t) for v in values for t in v.get("tasks") or []] if name == "ListTasksResponse" else \
                [(name, v) for v in values]
            bad = [b for n, v in held if (b := T.vendored_refusal(n, v))]
            return bad[0] if bad else ""

        def case(name, ok, r, bad=""):
            say("our_client_against_sdk_server", name, "passed" if ok and not bad else (bad or why(r))[:300])
        r = call("message/send", G._msg_params(M, "hello"))
        task = result(r).get("task") or {}
        case("send", (task.get("status") or {}).get("state") == "TASK_STATE_COMPLETED" and task.get("artifacts"), r,
             schema("Task", task) if task else "")
        r = call("message/stream", G._msg_params(M, "hello again"))
        evs = [e["data"].get("result") or {} for e in ((r.get("peer_material") or {}).get("events") or [])]
        case("stream", len(evs) >= 3 and "task" in evs[0] and not r["peer_material"]["cut"] and
             evs[-1].get("statusUpdate", {}).get("status", {}).get("state") == "TASK_STATE_COMPLETED", r,
             schema("StreamResponse", *evs))
        r = call("tasks/get", {"id": task.get("id")})
        case("get", result(r).get("id") == task.get("id"), r, schema("Task", result(r)))
        r = call("tasks/list", {})
        case("list", len(result(r).get("tasks") or []) == 2, r, schema("ListTasksResponse", result(r)))
        r = call("tasks/cancel", {"id": task.get("id")})
        say("control", "a finished task's cancel is refused, never read as ended", "passed" if not result(r) and
            r.get("ok") and r["peer_material"]["answer"].get("error") else "failed: read")
        r = call("message/send", {**G._msg_params(M, "a third"), "configuration": {"returnImmediately": True}})
        going = (result(r).get("task") or {}).get("id")
        r = call("tasks/cancel", {"id": going})
        case("cancel", (result(r).get("status") or {}).get("state") == "TASK_STATE_CANCELED", r, schema("Task", result(r)))
        r = call("message/send", {**G._msg_params(M, "a fourth"), "configuration": {"returnImmediately": True}})
        going = (result(r).get("task") or {}).get("id")
        r = call("tasks/resubscribe", {"id": going})
        evs = (r.get("peer_material") or {}).get("events") or []
        case("resubscribe", evs and (evs[-1]["data"].get("result") or {}).get("statusUpdate", {}).get("status", {}).get(
            "state") == "TASK_STATE_COMPLETED", r)
        say("our_client_against_sdk_server", "event ids on the SDK server's stream",
            "yes" if any(e["id"] is not None for e in evs) else "none")
        for c, x in sdk("read", sent).items():
            say("our_requests_read_by_the_sdk", c, x)
    finally:
        srv.terminate()
        srv.wait(15)
    assert all(SAID.get(f"our_client_against_sdk_server/{c}") == "passed" for c in ("send", "stream", "get", "list",
                                                                                   "cancel")), "see the lines"
    assert all(r == "passed" for k, r in SAID.items() if k.startswith(("our_requests", "control"))), "see the lines"
