"""W1675 (P4.2, the testers' row; built in M05) - THE STAND-IN MODEL of a tester sandbox's stand-in configuration: no
real AI call is ever made in a sandbox (the Owner's ruling of 2026-11-28). It binds 127.0.0.1 only and answers what
the platform's local-model path asks (agentic_core/ai/native/model_resource.py and the gateway): GET /api/tags (one
model, "stand-in", its digest this script's own SHA-256), /api/version, /api/ps, POST /api/show and POST
/api/generate (streamed NDJSON and whole, the final object done with token counts).

    python scripts/tester_standin_model.py --root R --port P

EVERY ANSWER is one fixed ASCII paragraph saying it is a sandbox stand-in that composes nothing; it never sends a
non-ASCII byte. DETERMINISTIC: the paragraph ends "(stand-in answer <12 hex>)", the hex SHA-256 over the stand-in's
version digest and the request's NORMALISED prompt (system and prompt joined; whitespace runs collapsed; each run of
digits read as "0"; each hex run of eight or more read as "x"), so ids, times and counts in a prompt do not move it
and the same prompt always gets the same answer; no clock, counter or random value reaches an answer. LOGGED:
R/pass/standin.jsonl, one line per call: the tag, the normalised prompt's SHA-256 and length, which seeded owner's
canary appears in the prompt (by owner, never the token: it reads R/secrets/canaries.json itself), whether the prompt
holds Arabic script, and at (for the record, never compared). A test instrument: no route of the platform names it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional

VERSION = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
SIZE = len(Path(__file__).read_bytes())          # G138 review 2: the stand-in's file size, as a runtime lists one
MODEL = "stand-in"
PARAGRAPH = ("This is the tester sandbox's stand-in model. It composes nothing and knows nothing: every answer it gives "
             "is this same paragraph, so a page or a route that shows it is showing a stand-in's text, never a real "
             "model's writing.")
_ARABIC = re.compile("[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]")


def normalise(prompt: str) -> str:
    t = re.sub(r"\s+", " ", prompt or "").strip()
    t = re.sub(r"\b[0-9a-fA-F]{8,}\b", "x", t)
    return re.sub(r"\d+", "0", t)


def tag(prompt: str, version: str = VERSION) -> str:
    return hashlib.sha256(f"{version}\n{normalise(prompt)}".encode("utf-8")).hexdigest()[:12]


def answer_text(prompt: str, version: str = VERSION) -> str:
    return f"{PARAGRAPH} (stand-in answer {tag(prompt, version)})"


class StandIn:
    """The stand-in's state: its log and the canaries it looks for (by owner)."""

    def __init__(self, root: Optional[Path] = None):
        self.root = Path(root) if root else None
        self.lock = threading.Lock()

    def canaries(self):
        p = self.root / "secrets" / "canaries.json" if self.root else None
        try:
            return json.loads(p.read_text(encoding="utf-8")) if p and p.is_file() else []
        except ValueError:
            return []

    def log(self, prompt: str, t: str) -> None:
        if not self.root:
            return
        owners = sorted({c["owner"] for c in self.canaries() if c.get("token") and c["token"] in prompt})
        n = normalise(prompt)
        line = {"tag": t, "prompt_sha256": hashlib.sha256(n.encode()).hexdigest(), "prompt_length": len(n),
                "canary_owners": owners, "arabic": bool(_ARABIC.search(prompt or "")),
                "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        p = self.root / "pass" / "standin.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        with self.lock, open(p, "ab") as fh:
            fh.write((json.dumps(line, ensure_ascii=True) + "\n").encode("ascii"))

    def generate(self, body: Dict[str, Any]):
        prompt = f"{body.get('system') or ''}\n{body.get('prompt') or ''}"
        text = answer_text(prompt)
        self.log(prompt, tag(prompt))
        n = len(normalise(prompt).split())
        final = {"model": MODEL, "created_at": "1970-01-01T00:00:00Z", "response": "", "done": True,
                 "done_reason": "stop", "prompt_eval_count": n, "eval_count": len(text.split()),
                 "total_duration": 0, "eval_duration": 0}
        return text, final


def handler_for(standin: StandIn):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):                  # noqa: D401 - silent: the log is pass/standin.jsonl
            return

        def _send(self, code: int, body: bytes, ctype: str = "application/json"):
            assert all(b < 128 for b in body), "the stand-in sends ASCII only"
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj: Any):
            self._send(code, json.dumps(obj, ensure_ascii=True).encode("ascii"))

        def do_GET(self):
            if self.path.startswith("/api/tags"):
                #  G138 review 2: the size a runtime lists is its file's; the stand-in's file is this script, so the
                #  coverage gate measures it (a reflex-band size) rather than holding an unsized model
                return self._json(200, {"models": [{"name": MODEL, "model": MODEL, "digest": VERSION, "size": SIZE,
                                                    "details": {"family": "stand-in", "parameter_size": "0"}}]})
            if self.path.startswith("/api/version"):
                return self._json(200, {"version": "stand-in-" + VERSION[:12]})
            if self.path.startswith("/api/ps"):
                return self._json(200, {"models": [{"name": MODEL, "model": MODEL, "digest": VERSION,
                                                    "context_length": 4096}]})
            return self._json(404, {"error": "not served by the stand-in"})

        def do_POST(self):
            n = min(int(self.headers.get("Content-Length") or 0), 1 << 20)
            try:
                body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            except ValueError:
                body = {}
            if self.path.startswith("/api/show"):
                return self._json(200, {"license": "", "details": {"family": "stand-in"}, "model_info": {},
                                        "capabilities": ["completion"]})
            if not self.path.startswith("/api/generate"):
                return self._json(404, {"error": "not served by the stand-in"})
            text, final = standin.generate(body if isinstance(body, dict) else {})
            if body.get("stream") is False:
                return self._json(200, {**final, "response": text})
            lines = [json.dumps({"model": MODEL, "response": w + " ", "done": False}, ensure_ascii=True)
                     for w in text.split(" ")]
            lines.append(json.dumps(final, ensure_ascii=True))
            return self._send(200, ("\n".join(lines) + "\n").encode("ascii"), "application/x-ndjson")
    return Handler


def server(port: int, root: Optional[Path] = None) -> ThreadingHTTPServer:
    """The stand-in bound to 127.0.0.1 only (port 0: any free port)."""
    return ThreadingHTTPServer(("127.0.0.1", port), handler_for(StandIn(root)))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root")
    ap.add_argument("--port", type=int, required=True)
    a = ap.parse_args(argv)
    srv = server(a.port, Path(a.root) if a.root else None)
    print(f"the stand-in model answers on 127.0.0.1:{srv.server_address[1]}", flush=True)
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
