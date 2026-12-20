"""W3010 (OS-03b; P15.14; merged round G27) - THE STUB LOCAL ENDPOINT: an OpenAI-compatible stand-in that replays
recorded answers. No model, no outside call, no key.

STANDALONE: this file imports the standard library only, because it runs INSIDE the namespace layer's box
(agentic_core/sandbox/namespace.py), where the platform's tree is never bound. The adapter kit copies it, with the
recording, into a read-only kit folder beside the copy and the work folder (kit.prepare_kit), and the box's launcher
(boxed_launch.py) starts it on the box's own loopback before the agent.

  * It binds ONLY a loopback literal (127.0.0.1 or ::1, exactly as written): any other host is refused and nothing is
    bound. Inside the box the network namespace holds its own loopback and nothing else, so even a bind elsewhere
    would reach nothing; this refusal is the stub's own, not the box's.
  * It answers GET of the models list (one stand-in model, "ws-stub", which names no real model) and a POST to the
    paths the recording names (its `paths`: the chat completions path and the responses path, the same replay; the
    paths live in the recording, so this module names no model service's address) from the recording: the request's LAST user
    message, as text, must equal
    a recorded exchange's `user` exactly; its `answer` is returned in the chat-completion shape. Anything unrecorded is
    answered 404 with the fixed text UNRECORDED and nothing else. Every other path is 404.
  * A request body is read up to BODY_MOST bytes; past it the request is refused (413) unread.
  * It keeps nothing: no log is written, and stderr says READY once and nothing of any request.

    python stub_endpoint.py --host 127.0.0.1 --port N --recording PATH"""
from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LOOPBACK_LITERALS = ("127.0.0.1", "::1")
BODY_MOST = 1024 * 1024
STUB_MODEL = "ws-stub"
KIT = "agent-stub/1"
ASKER = "user"                                       # a chat message's role (never an account's)
UNRECORDED = "unrecorded: the stub answers only what was recorded; nothing was sent anywhere"
READY = "STUB READY"


def load(path: str) -> dict:
    """The recording, read whole: {kit, marker, exchanges: [{user, answer: {content}}]}. Refused otherwise."""
    with open(path, "rb") as fh:
        raw = fh.read(4 * 1024 * 1024 + 1)
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("the recording is larger than the stub reads")
    d = json.loads(raw.decode("utf-8"))
    if not isinstance(d, dict) or d.get("kit") != KIT or not isinstance(d.get("exchanges"), list):
        raise ValueError("not a stub recording (kit agent-stub/1 with its exchanges)")
    if not isinstance(d.get("paths"), list) or not d["paths"] or not all(
            isinstance(p, str) and p.startswith("/") for p in d["paths"]):
        raise ValueError("a stub recording names the paths it answers (the replay is the same on each)")
    for x in d["exchanges"]:
        if (not isinstance(x, dict) or not isinstance(x.get("user"), str) or not isinstance(x.get("answer"), dict)
                or not isinstance(x["answer"].get("content"), str)):
            raise ValueError("an exchange is {user: text, answer: {content: text}}")
    return d


def last_user_text(body: object) -> str:
    """The last user message's text (a string, or the text parts of a content list), or ""."""
    msgs = body.get("messages") if isinstance(body, dict) else None
    if not isinstance(msgs, list) and isinstance(body, dict) and isinstance(body.get("input"), (str, list)):
        msgs = [{"role": ASKER, "content": body["input"]}] if isinstance(body["input"], str) else body["input"]
    if not isinstance(msgs, list):
        return ""
    for m in reversed(msgs):
        if isinstance(m, dict) and m.get("role") == ASKER:
            c = m.get("content")
            if isinstance(c, str):
                return c
            if isinstance(c, list):
                return "".join(str(p.get("text") or "") for p in c if isinstance(p, dict))
            return ""
    return ""


def answer_for(recording: dict, body: object):
    """The recorded answer's content for this request, or None."""
    want = last_user_text(body)
    for x in recording["exchanges"]:
        if want and x["user"] == want:
            return x["answer"]["content"]
    return None


def completion(content: str) -> dict:
    return {"id": "stub-1", "object": "chat.completion", "model": STUB_MODEL,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}}


def handler_for(recording: dict):
    class Handler(BaseHTTPRequestHandler):
        server_version = "ws-stub"
        sys_version = ""

        def log_message(self, *a) -> None:          # nothing of any request is kept or printed
            return

        def _send(self, status: int, obj: dict) -> None:
            data = json.dumps(obj).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            if self.path.split("?")[0] == "/v1/models":
                self._send(200, {"object": "list", "data": [{"id": STUB_MODEL, "object": "model"}]})
            else:
                self._send(404, {"error": {"message": UNRECORDED}})

        def do_POST(self) -> None:
            try:
                n = int(self.headers.get("Content-Length") or "0")
            except ValueError:
                n = -1
            if n < 0 or n > BODY_MOST:
                self._send(413, {"error": {"message": "the request is larger than the stub reads"}})
                return
            if self.path.split("?")[0] not in recording["paths"]:
                self._send(404, {"error": {"message": UNRECORDED}})
                return
            try:
                body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            except (ValueError, UnicodeDecodeError):
                self._send(400, {"error": {"message": "the request is not JSON"}})
                return
            got = answer_for(recording, body)
            if got is None:
                self._send(404, {"error": {"message": UNRECORDED}})
            else:
                self._send(200, completion(got))

        do_PUT = do_DELETE = do_PATCH = lambda self: self._send(404, {"error": {"message": UNRECORDED}})  # noqa: E731
    return Handler


def bind_refusal(host: object):
    """Why the stub will not bind this host, or None: a loopback literal only, exactly as written (never a name, which
    a resolver can point anywhere, another 127/8 address, an IPv4-mapped form or every address)."""
    if not isinstance(host, str) or host not in LOOPBACK_LITERALS:
        return "refused: the stub binds a loopback literal only (127.0.0.1 or ::1); nothing was bound"
    return None


def serve(host: str, port: int, recording_path: str) -> int:
    why = bind_refusal(host)
    if why:
        sys.stderr.write(why + "\n")
        return 2
    rec = load(recording_path)
    cls = ThreadingHTTPServer
    if ":" in host:
        import socket

        class _V6(ThreadingHTTPServer):
            address_family = socket.AF_INET6
        cls = _V6
    srv = cls((host, int(port)), handler_for(rec))
    sys.stderr.write(READY + "\n")
    sys.stderr.flush()
    try:
        srv.serve_forever()
    finally:
        srv.server_close()
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="stub_endpoint")
    ap.add_argument("--host", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--recording", required=True)
    a = ap.parse_args(argv)
    return serve(a.host, a.port, a.recording)


if __name__ == "__main__":
    sys.exit(main())
