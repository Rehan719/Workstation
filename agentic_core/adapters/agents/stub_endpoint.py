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
  * G157 (FU-2950): a real coding agent asks for a stream and acts through tools, so a recorded answer may also be
    `steps`: one answer per turn of the same question, chosen by how many tool results follow the question in the
    request (the stub remembers nothing). A step may name a tool to call ({content, tool: {name, arguments}}). A
    request that asks for a stream is answered as one, in the form of the path it came by: chat completions, responses,
    or (the recording's `gemini` true) the generateContent form, whose path ends in the method's name.
  * --seen PATH, given by a person's run only: one JSON line per request (its method, its path without the query, the
    status, the step), never a body, a header or a word of the question.
  * A request body is read up to BODY_MOST bytes; past it the request is refused (413) unread.
  * It keeps nothing of a request's words: no log is written (but --seen's, where it is given), and stderr says READY once and nothing of any request.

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
TOOL_SAID = "tool"                                   # and a tool result's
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
        if isinstance(x, dict) and isinstance(x.get("user"), str) and isinstance(x.get("steps"), list) and x["steps"] \
                and all(_step_ok(s) for s in x["steps"]):
            continue
        if (not isinstance(x, dict) or not isinstance(x.get("user"), str) or not isinstance(x.get("answer"), dict)
                or not isinstance(x["answer"].get("content"), str)):
            raise ValueError("an exchange is {user: text, answer: {content: text}}, or {user: text, steps: [...]}")
    return d


def _step_ok(s: object) -> bool:
    if not isinstance(s, dict) or not isinstance(s.get("content"), str):
        return False
    tool = s.get("tool")
    return tool is None or (isinstance(tool, dict) and isinstance(tool.get("name"), str)
                            and isinstance(tool.get("arguments"), dict))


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
        if want and x["user"] == want and "answer" in x:
            return x["answer"]["content"]
    return None


def turns(body: object):
    """The conversation as [("user", [its text parts]) | ("result", None)], in order, from any of the three forms: chat
    completions' messages, the responses form's input, the generateContent form's contents."""
    if not isinstance(body, dict):
        return []
    items = body.get("messages") or body.get("input") or body.get("contents") or []
    if isinstance(items, str):
        items = [{"role": ASKER, "content": items}]
    out = []
    for m in items if isinstance(items, list) else []:
        if not isinstance(m, dict):
            continue
        if m.get("role") == TOOL_SAID or str(m.get("type") or "").endswith("_call_output"):
            out.append(("result", None))
            continue
        if m.get("role") != ASKER:
            continue
        c = m.get("content") if "content" in m else m.get("parts")
        parts = [{"text": c}] if isinstance(c, str) else [p for p in c or [] if isinstance(p, dict)]
        out += [("result", None) for p in parts if "functionResponse" in p]
        texts = [p["text"] for p in parts if isinstance(p.get("text"), str)]
        if texts:
            out.append((ASKER, texts))
    return out


def step_for(recording: dict, body: object):
    """(the step's number, the recorded step) for this request, or None. The question is the last user message that is
    one of the recording's (whole, or one of its text parts), and the step is how many tool results follow it."""
    seq = turns(body)
    for i in range(len(seq) - 1, -1, -1):
        who, texts = seq[i]
        if who != ASKER:
            continue
        for x in recording["exchanges"]:
            if "steps" in x and (x["user"] == "".join(texts) or x["user"] in texts):
                n = sum(1 for w, _t in seq[i + 1:] if w == "result")
                return (n, x["steps"][n]) if n < len(x["steps"]) else None
        return None                                   # the last question is not a recorded one
    return None


USAGE = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}


def chat_events(n: int, step: dict) -> list:
    tool = step.get("tool")
    delta = {"role": "assistant", "content": step["content"] or None}
    if tool:
        delta["tool_calls"] = [{"index": 0, "id": f"call_{n}", "type": "function",
                                "function": {"name": tool["name"], "arguments": json.dumps(tool["arguments"])}}]
    head = {"id": f"stub-{n}", "object": "chat.completion.chunk", "created": 0, "model": STUB_MODEL}
    return [dict(head, choices=[{"index": 0, "delta": delta, "finish_reason": None}]),
            dict(head, choices=[{"index": 0, "delta": {}, "finish_reason": "tool_calls" if tool else "stop"}]),
            dict(head, choices=[], usage=USAGE)]


def responses_events(n: int, step: dict) -> list:
    tool, rid = step.get("tool"), f"resp_{n}"
    items = [{"type": "message", "id": f"msg_{n}", "role": "assistant", "status": "completed",
              "content": [{"type": "output_text", "text": step["content"], "annotations": []}]}] if step["content"] else []
    if tool:
        items.append({"type": "function_call", "id": f"fc_{n}", "call_id": f"call_{n}", "name": tool["name"],
                      "arguments": json.dumps(tool["arguments"]), "status": "completed"})
    return ([{"type": "response.created", "response": {"id": rid}}]
            + [{"type": "response.output_item.done", "output_index": i, "item": x} for i, x in enumerate(items)]
            + [{"type": "response.completed", "response": {
                "id": rid, "usage": {"input_tokens": 0, "input_tokens_details": None, "output_tokens": 0,
                                     "output_tokens_details": None, "total_tokens": 0}}}])


def generate_content(n: int, step: dict) -> dict:
    tool = step.get("tool")
    parts = [{"text": step["content"]}] if step["content"] else []
    if tool:
        parts.append({"functionCall": {"id": f"call_{n}", "name": tool["name"], "args": tool["arguments"]}})
    return {"candidates": [{"index": 0, "content": {"role": "model", "parts": parts}, "finishReason": "STOP"}],
            "usageMetadata": {"promptTokenCount": 0, "candidatesTokenCount": 0, "totalTokenCount": 0}}


def form_of(recording: dict, path: str):
    """Which form a path speaks: "gemini" only where the recording says so, "responses", "chat", or None (404)."""
    if path in recording["paths"]:
        return "responses" if path.endswith("/responses") else "chat"
    if recording.get("gemini") is True and path.startswith("/v1beta/models/") \
            and path.rsplit(":", 1)[-1] in ("generateContent", "streamGenerateContent"):
        return "gemini"
    return None


def completion(content: str) -> dict:
    return {"id": "stub-1", "object": "chat.completion", "model": STUB_MODEL,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}}


def handler_for(recording: dict, seen: str = ""):
    class Handler(BaseHTTPRequestHandler):
        server_version = "ws-stub"
        sys_version = ""

        def log_message(self, *a) -> None:          # nothing of any request is kept or printed
            return

        def _send(self, status: int, obj: object, step: object = None, kind: str = "application/json") -> None:
            data = obj if isinstance(obj, bytes) else json.dumps(obj).encode("utf-8")
            if seen:
                with open(seen, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"method": self.command, "path": self.path.split("?")[0][:120],
                                         "status": status, "step": step}) + "\n")
            self.send_response(status)
            self.send_header("Content-Type", kind)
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
            form = form_of(recording, self.path.split("?")[0])
            if form is None:
                self._send(404, {"error": {"message": UNRECORDED}})
                return
            try:
                body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            except (ValueError, UnicodeDecodeError):
                self._send(400, {"error": {"message": "the request is not JSON"}})
                return
            found = step_for(recording, body)
            if found:
                n, step = found
                if form == "gemini":
                    one = generate_content(n, step)
                    if self.path.split("?")[0].endswith(":generateContent"):
                        self._send(200, one, n)
                        return
                    events, end = [one], b""
                else:
                    events, end = (chat_events(n, step), b"data: [DONE]\n\n") if form == "chat" else \
                        (responses_events(n, step), b"")
                self._send(200, b"".join((f"event: {e['type']}\n" if "type" in e else "").encode("utf-8") + b"data: "
                                         + json.dumps(e).encode("utf-8") + b"\n\n" for e in events) + end, n,
                           "text/event-stream")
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


def serve(host: str, port: int, recording_path: str, seen: str = "") -> int:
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
    srv = cls((host, int(port)), handler_for(rec, seen))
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
    ap.add_argument("--seen", default="")
    a = ap.parse_args(argv)
    return serve(a.host, a.port, a.recording, a.seen)


if __name__ == "__main__":
    sys.exit(main())
