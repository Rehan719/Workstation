"""A HAND-WRITTEN STAND-IN for an a2a-sdk sample CLIENT (NOT the SDK; see __init__.py). It drives the platform's A2A
server through a callable post(path, body, headers) -> (status, content_type, text) that the guard backs with a
Starlette test client (in-process: nothing listens or connects), each request signed by the guard as the peer.

run(post) answers {case: "passed" | "failed: <why>"} for the minimum the conformance item names: send, stream, get,
list and cancel (and resubscribe after a drop). Every task the platform takes waits for a person, so "send" passes
when the answer is a Task the 1.0 shapes read (SUBMITTED, waiting), never when it is worked on unasked."""
import json

RPC = "/interop/v1/a2a/rpc"
CASES = ("send", "stream", "get", "list", "cancel", "resubscribe")


def _rpc(post, method, params, rid, headers=None):
    body = json.dumps({"jsonrpc": "2.0", "id": rid, "method": method, "params": params},
                      separators=(",", ":")).encode("utf-8")
    h = {"A2A-Version": "1.0", "Content-Type": "application/json"}
    h.update(headers or {})
    return post(RPC, body, h)


def _events(text):
    out = []
    for block in text.replace("\r\n", "\n").split("\n\n"):
        eid, data = None, None
        for line in block.split("\n"):
            if line.startswith("id: "):
                eid = int(line[4:])
            elif line.startswith("data: "):
                data = json.loads(line[6:])
        if data is not None:
            out.append((eid, data))
    return out


def _msg(mid, entity):
    return {"messageId": mid, "role": "ROLE_USER", "parts": [{"text": "A stand-in client's request."}],
            "metadata": {"ws_entity": entity}}


def run(post, entity):
    res = {}
    tid = None
    try:
        s, ct, text = _rpc(post, "SendMessage", {"message": _msg("ref-m-1", entity)}, 1)
        t = json.loads(text).get("result", {}).get("task", {})
        ok = s == 200 and t.get("id") and t.get("status", {}).get("state") == "TASK_STATE_SUBMITTED"
        res["send"] = "passed" if ok else f"failed: {s} {text[:120]}"
        tid = t.get("id")
    except Exception as e:                               # noqa: BLE001 - a stand-in records the failure
        res["send"] = f"failed: {e.__class__.__name__}"
    try:
        s, ct, text = _rpc(post, "SendStreamingMessage", {"message": _msg("ref-m-2", entity)}, 2)
        evs = _events(text)
        ok = s == 200 and ct.startswith("text/event-stream") and evs and evs[0][0] == 1 and "task" in evs[0][1][
            "result"]
        res["stream"] = "passed" if ok else f"failed: {s} {text[:120]}"
        sid = evs[0][1]["result"]["task"]["id"] if evs else None
    except Exception as e:                               # noqa: BLE001
        res["stream"], sid = f"failed: {e.__class__.__name__}", None
    try:
        s, ct, text = _rpc(post, "GetTask", {"id": tid}, 3)
        ok = s == 200 and json.loads(text).get("result", {}).get("id") == tid
        res["get"] = "passed" if ok else f"failed: {s} {text[:120]}"
    except Exception as e:                               # noqa: BLE001
        res["get"] = f"failed: {e.__class__.__name__}"
    try:
        s, ct, text = _rpc(post, "ListTasks", {}, 4)
        ids = {t.get("id") for t in json.loads(text).get("result", {}).get("tasks", [])}
        res["list"] = "passed" if s == 200 and {tid, sid} <= ids else f"failed: {s} {text[:120]}"
    except Exception as e:                               # noqa: BLE001
        res["list"] = f"failed: {e.__class__.__name__}"
    try:
        s, ct, text = _rpc(post, "CancelTask", {"id": tid}, 5)
        st = json.loads(text).get("result", {}).get("status", {}).get("state")
        res["cancel"] = "passed" if s == 200 and st == "TASK_STATE_CANCELED" else f"failed: {s} {text[:120]}"
    except Exception as e:                               # noqa: BLE001
        res["cancel"] = f"failed: {e.__class__.__name__}"
    try:
        _rpc(post, "CancelTask", {"id": sid}, 6)
        s, ct, text = _rpc(post, "SubscribeToTask", {"id": sid}, 7, {"Last-Event-ID": "1"})
        evs = _events(text)
        ok = s == 200 and [n for n, _ in evs] == [2] and \
            evs[0][1]["result"]["statusUpdate"]["status"]["state"] == "TASK_STATE_CANCELED"
        res["resubscribe"] = "passed" if ok else f"failed: {s} {text[:120]}"
    except Exception as e:                               # noqa: BLE001
        res["resubscribe"] = f"failed: {e.__class__.__name__}"
    return res
