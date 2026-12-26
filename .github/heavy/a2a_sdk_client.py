"""G44b (review 2; FU-2874, FU-2852) - THE OFFICIAL a2a-sdk's OWN SIDE of the A2A conformance run, in the SDK's own
environment (.github/heavy/a2a.requirements.txt), started by .github/heavy/test_sdk_a2a_live.py on a GitHub runner only.
It is never imported by the product and imports nothing of it but interop/peer_auth.py's sign(), read by its path: the
caller's side of the signature this platform's listener requires (G13), added to the SDK's requests as an httpx auth.

    python a2a_sdk_client.py client < request.json   # the SDK's client drives this platform's server on the loopback
    python a2a_sdk_client.py read < messages.json    # the SDK's own types read what this platform wrote, strictly

One JSON object on stdout: {case: "passed" | "failed: <why>"}; a <why> names an error's class, a code or a member's name."""
import asyncio
import importlib.util
import json
import pathlib
import sys

import httpx
from google.protobuf import json_format

from a2a.client import ClientCallContext, ClientConfig, create_client
from a2a.types import a2a_pb2 as P

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _sign():
    spec = importlib.util.spec_from_file_location("ws_peer_auth", ROOT / "agentic_core/interop/peer_auth.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.sign


class Signed(httpx.Auth):
    requires_request_body = True

    def __init__(self, pem, key):
        self.pem, self.key, self.sign = pem, key, _sign()

    def auth_flow(self, request):
        u = request.url
        request.headers.update(self.sign(self.pem, self.key, request.method, u.path, u.query.decode("ascii"),
                                         request.headers["host"], request.content))
        yield request


def _bare(v):
    """A ProtoJSON value without its empty members (the SDK's writer leaves a default out)."""
    if isinstance(v, dict):
        return {k: x for k, x in ((k, _bare(x)) for k, x in v.items()) if x not in ("", 0, False, None, [], {})}
    return [_bare(x) for x in v] if isinstance(v, list) else v


def _differs(a, b, at=""):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{at}/{k}"
            d = _differs(a[k], b[k], f"{at}/{k}")
            if d:
                return d
        return ""
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return next((d for i, (x, y) in enumerate(zip(a, b)) if (d := _differs(x, y, f"{at}/{i}"))), "")
    return "" if a == b else at or "/"


def read(value, name):
    """'' when the SDK's own type reads VALUE whole (an unknown member is an error) and writes it back the same."""
    try:
        m = json_format.ParseDict(value, getattr(P, name)(), ignore_unknown_fields=False)
    except json_format.ParseError as e:
        return "not read (" + str(e).split("\n")[0][:160] + ")"
    at = _differs(_bare(value), _bare(json_format.MessageToDict(m)))
    return f"written back otherwise at {at}" if at else ""


def _why(e):
    return f"failed: {type(e).__name__}: {str(e)[:160]}"


async def client(req):
    out, state = {}, P.TaskState
    card = json_format.ParseDict(req["card"], P.AgentCard(), ignore_unknown_fields=False)
    url = req["url"]
    del card.supported_interfaces[:]                     # the card names paths only; the caller knows the address
    card.supported_interfaces.add(url=url, protocol_binding="JSONRPC", protocol_version="1.0")

    def msg(mid):
        m = P.Message(message_id=mid, role=P.ROLE_USER, parts=[P.Part(text="Please look at the three rows.")])
        m.metadata.update({"ws_entity": req["entity"]})
        return P.SendMessageRequest(message=m)

    async def made(streaming, auth):
        return await create_client(card, ClientConfig(streaming=streaming, httpx_client=httpx.AsyncClient(
            auth=auth, trust_env=False, follow_redirects=False, timeout=30)))
    try:
        async for _e in (await made(False, None)).send_message(msg("sdk-unsigned")):
            out["unsigned"] = "failed: an unsigned request was answered"
    except Exception as e:                               # noqa: BLE001 - the refusal is the case
        out["unsigned"] = "passed" if "401" in str(e) else _why(e)
    c, s = await made(False, Signed(req["pem"], req["key"])), await made(True, Signed(req["pem"], req["key"]))
    tid = sid = None
    try:
        evs = [e async for e in c.send_message(msg("sdk-m-1"))]
        tid = evs[0].task.id
        out["send"] = "passed" if len(evs) == 1 and tid and evs[0].task.status.state == state.TASK_STATE_SUBMITTED \
            else f"failed: {len(evs)} answers"
    except Exception as e:                               # noqa: BLE001
        out["send"] = _why(e)
    try:
        evs = [e async for e in s.send_message(msg("sdk-m-2"))]
        sid = evs[0].task.id
        out["stream"] = "passed" if sid and sid != tid and evs[0].HasField("task") else "failed: no first task"
    except Exception as e:                               # noqa: BLE001
        out["stream"] = _why(e)
    try:
        t = await c.get_task(P.GetTaskRequest(id=tid))
        #  the SDK leaves out a state it does not know (parse_lenient), so the state read is part of the case
        out["get"] = "passed" if t.id == tid and t.status.state == state.TASK_STATE_SUBMITTED else "failed: another task"
    except Exception as e:                               # noqa: BLE001
        out["get"] = _why(e)
    try:
        ls = await c.list_tasks(P.ListTasksRequest())
        out["list"] = "passed" if {t.id for t in ls.tasks} == {tid, sid} and all(
            t.status.state == state.TASK_STATE_SUBMITTED for t in ls.tasks) else f"failed: {len(ls.tasks)} tasks"
    except Exception as e:                               # noqa: BLE001
        out["list"] = _why(e)
    try:
        t = await c.cancel_task(P.CancelTaskRequest(id=tid))
        out["cancel"] = "passed" if t.id == tid and t.status.state == state.TASK_STATE_CANCELED else "failed: not ended"
    except Exception as e:                               # noqa: BLE001
        out["cancel"] = _why(e)
    try:
        await c.cancel_task(P.CancelTaskRequest(id=sid))
        evs = [e async for e in s.subscribe(P.SubscribeToTaskRequest(id=sid), context=ClientCallContext(
            service_parameters={"Last-Event-ID": "1"}))]
        out["resubscribe"] = "passed" if len(evs) == 1 and \
            evs[0].status_update.status.state == state.TASK_STATE_CANCELED else f"failed: {len(evs)} events"
    except Exception as e:                               # noqa: BLE001
        out["resubscribe"] = _why(e)
    return out


if __name__ == "__main__":
    asked = json.load(sys.stdin)
    if sys.argv[1] == "client":
        said = asyncio.run(client(asked))
    else:
        said = {k: read(v["value"], v["type"]) or "passed" for k, v in asked.items()}
    print(json.dumps(said))
