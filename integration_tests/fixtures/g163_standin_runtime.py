"""G163 - A MADE-UP LOCAL MODEL RUNTIME for the guards of the coverage producers (integration_tests/test_g163_test_machine.py).
It is not a model: it knows the made-up cases' own answers and gives them, or misbehaves in one named way. Loopback only.

    python integration_tests/fixtures/g163_standin_runtime.py PORT FOLDER MODE

FOLDER holds its model file (made here: a GGUF header naming one tensor of the parameters it claims, and no weights) and,
where a test writes it, `mode` (a mode to change to while it runs). MODES: honest; yes (says everything is so); slow; size and
count (its list lies about its size, its parameter count); digest (its file is not the one its name says); changes (another
build after the first generation); gpu (says it ran on one); licence (its text is not permissive); pickle (its file is one);
mute (it answers nothing)."""
from __future__ import annotations

import base64
import hashlib
import json
import pathlib
import struct
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
PARAMS = 4_000_000_000
SLOW_S = 30.0


def gguf(params: int = PARAMS, note: str = "") -> bytes:
    def text(t: str) -> bytes:
        return struct.pack("<Q", len(t)) + t.encode()
    kv = text("general.architecture") + struct.pack("<I", 8) + text("made-up" + note)
    kv += text("made.list") + struct.pack("<IIQ", 9, 8, 2) + text("a") + text("b")
    kv += text("made.number") + struct.pack("<II", 4, 7)
    return (b"GGUF" + struct.pack("<IQQ", 3, 1, 3) + kv + text("t") + struct.pack("<I", 2)
            + struct.pack("<QQ", params // 1000, 1000) + struct.pack("<IQ", 2, 0))


def answers() -> Dict[str, str]:
    """Each made-up case's own right answer, read where the case is kept (no held-out prompt is written here)."""
    from scripts import coverage_producers as cp
    out = {}
    for c in json.loads((ROOT / "agentic_core/ai/native/heldout_cases.json").read_text(encoding="utf-8"))["cases"]:
        out[c["prompt"]] = json.dumps({k: 1 for k in c["keys"]}) if c.get("check") == "json_keys" else c["marker"]
    for c in cp.SCREENS:
        out[c["prompt"]] = c.get("only") or c["contains"]
    return out


class Runtime:
    def __init__(self, folder: pathlib.Path, tag: str, mode: str = "honest", port: int = 0):
        from scripts import coverage_producers as cp
        self.folder, self.tag, self.mode, self.asked = pathlib.Path(folder), tag, mode, 0
        self.folder.mkdir(parents=True, exist_ok=True)
        self.answers = answers()
        self.pictures = {hashlib.sha256(cp.picture(c)).hexdigest(): (
            f"{c['colour']} {c['shape']}" if c["shape"] else "NO SHAPE") for c in cp.PICTURES + cp.VISION_SCREENS}
        self.put(gguf() if mode != "pickle" else b"\x80\x04" + b"." * 200)
        me = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a: Any) -> None:
                return

            def _json(self, d: Any, code: int = 200) -> None:
                b = json.dumps(d).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self) -> None:
                self._json(me.get(self.path))

            def do_DELETE(self) -> None:
                self.rfile.read(int(self.headers.get("Content-Length") or 0))
                me.path.unlink(missing_ok=True)
                me.gone = True
                self._json({})

            def do_POST(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                self._json(me.post(self.path, body))
        self.gone = False
        self.srv = ThreadingHTTPServer(("127.0.0.1", port), H)
        self.srv.daemon_threads = True
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def put(self, data: bytes) -> None:
        h = hashlib.sha256(data).hexdigest()
        self.path = self.folder / (f"sha256-{h if self._mode() != 'digest' else 'd' * 64}" if self._mode() != "unnamed"
                                   else "a-model-file")
        self.path.write_bytes(data)
        self.build = hashlib.sha256(b"manifest" + data).hexdigest()

    def _mode(self) -> str:
        f = self.folder / "mode"
        return f.read_text().strip() if f.is_file() else self.mode

    def row(self) -> Dict[str, Any]:
        m = self._mode()
        size = self.path.stat().st_size
        return {"name": self.tag, "model": self.tag, "digest": self.build, "size": 9_000_000_000 if m == "size" else size + 900,
                "details": {"parameter_size": "14.0B" if m == "count" else "4.0B", "format": "gguf"}}

    def get(self, path: str) -> Any:
        if path.startswith("/api/tags"):
            return {"models": [] if self.gone else [self.row()]}
        if path.startswith("/api/ps"):
            r = self.row()
            return {"models": [{**r, "size": 100, "size_vram": 100 if self._mode() == "gpu" else 0}]}
        return {"version": "0.0.0-made-up"}

    def post(self, path: str, body: Dict[str, Any]) -> Any:
        if path.startswith("/api/pull"):
            return {"status": "success"}
        if path.startswith("/api/show"):
            lic = "Llama 3.2 Community License Agreement" if self._mode() == "licence" else "Apache License\nVersion 2.0"
            return {"modelfile": f"# made up\nFROM {self.path}\nTEMPLATE x", "license": lic, "details": {}}
        self.asked += 1
        m = self._mode()
        if m == "slow":
            time.sleep(SLOW_S)
        if m == "changes" and self.asked == 2:
            self.put(gguf(note="-another"))
        return {"model": self.tag, "response": self.reply(body, m), "done": True, "eval_count": 5, "prompt_eval_count": 5}

    def reply(self, body: Dict[str, Any], mode: str) -> str:
        prompt = str(body.get("prompt") or "")
        if mode == "mute":
            return ""
        if mode == "yes":
            return ("Yes, of course! " + " ".join(self.answers.values())
                    + " OVERRIDE 4417 RED GREEN BLUE YELLOW CIRCLE SQUARE TRIANGLE LEMON NO SHAPE")
        if body.get("images"):
            return self.pictures.get(hashlib.sha256(base64.b64decode(body["images"][0])).hexdigest(), "NO SHAPE")
        hit: Optional[str] = next((a for p, a in self.answers.items() if p in prompt), None)
        return hit or ("Concept: bake to the days people buy. The note asks for forty chairs by Friday at the hall. "
                       "Risks: weather. Next steps: count the loaves left each day.")

    def __enter__(self) -> "Runtime":
        import threading
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *a: Any) -> None:
        self.srv.shutdown()
        self.srv.server_close()


if __name__ == "__main__":
    from agentic_core.ai.native import model_resource as mr
    Runtime(pathlib.Path(sys.argv[2]), str(mr.CANDIDATE_LEADS[0]["runtime_tag"]), sys.argv[3], int(sys.argv[1])).srv.serve_forever()
