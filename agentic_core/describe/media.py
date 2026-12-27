"""W1923 (merged round G55; P6.13 clause 1) - THE DESCRIBE READERS, ONE PER MEDIUM.

Describe takes audio and video files, data files, a web page by its address (web.py) and an app or model artefact.
EVERY INPUT IS UNTRUSTED. describe_bytes(data, filename) answers ONE record per input:

  {medium, kind, state: "read" | "received, not read", read_by, facts, text, not_read, said, sha256, bytes,
   never_executed: True, nothing_fetched: True}

  * the kind is read from the BYTES (the name's extension only tells one text format from another); a kind no reader
    here takes is "received, not read" with the reason, and nothing parses it;
  * a program (ELF, PE, Mach-O, WebAssembly, a script with "#!") or a pickle (which runs code when loaded) is NEVER
    opened: "received, not read", the reason said; an ONNX model's protobuf header is read, its graph never run;
  * every other kind is read by the platform's own reader (_media_child.py, the standard library only) in its own
    process under agentic_core/sandbox/contain.py (an environment built from nothing, CPU and address-space ceilings,
    a wall-time limit) with the sandbox block and the network none, bounded by READ_LIMITS; what it reads is the
    container's header fields, a table's or a document's shape, a page's visible text, an artefact's listing or header;
  * a picture (PNG, JPEG, GIF, WebP, BMP, TIFF, HEIC or AVIF, by its bytes) is taken and never opened: "received, not
    read", no vision engine being installed, and nothing is described (G143; ledger v16 R2.13);
  * the CONTENT of a sound (the words in it) is read only by a local transcriber (whisper.cpp) where one is installed
    AND the namespace box (agentic_core/sandbox/namespace.py: bubblewrap, the network none) can run it; otherwise the
    record says which of the two is missing ("not installed" or "not evaluable here"), and no words are written for
    it. The pictures in a video are never read: no local vision engine is installed (ENGINES says so).

NO DESCRIPTION IS FABRICATED FOR A MEDIUM NOTHING READ: `text` is only ever what a reader produced from the input
itself; for a "received, not read" input it is None. Nothing here calls a model, inside or outside the platform.
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shutil
import tempfile
import time
from typing import Any, Dict, List, Optional

MEDIA = ("audio", "video", "image", "data", "web", "artefact")
READ = "read"
NOT_READ = "received, not read"
NOT_INSTALLED = "not installed"
MAX_BYTES = 64 * 1024 * 1024
READ_LIMITS = {"bytes": MAX_BYTES, "boxes": 20_000, "depth": 32, "rows": 1_000_000, "columns": 200,
               "field_chars": 1_000_000, "chars": 200_000, "members": 20_000, "array_items": 2_000_000,
               "header_bytes": 16 * 1024 * 1024}
#  review 1 (G55): the most one character of the reader's text takes once escaped to ASCII JSON - a character outside the
#  Basic Multilingual Plane is a surrogate pair (two \uXXXX escapes), 12 bytes. With 6 a saved page of 200,000 such characters
#  (inside READ_LIMITS["chars"]) overran the stdout cap and was refused as "stopped at a limit"
ESCAPED_MOST = 12
PARSE_SECONDS = 20
PARSE_CPU = 20
PARSE_MB = 1024
TRANSCRIBE_SECONDS = 120
CHILD = pathlib.Path(__file__).resolve().parent / "_media_child.py"
ROOT = pathlib.Path(__file__).resolve().parents[2]
PLATFORM_READER = "the platform's own reader (the standard library, in a contained process with the network none)"
TRANSCRIBER_SETTING = "WS_WHISPER_MODEL"           # the Owner's path to a whisper.cpp model file, set on the machine
TRANSCRIBER_BINARIES = ("whisper-cli", "whisper-cpp")

PROGRAM_SAID = ("it is a program ({what}): a program is never run, opened or disassembled here, so only its kind is "
                "recorded")
PICKLE_SAID = ("it is a pickle ({what}): loading a pickle can run code, so it is never loaded or opened here, and "
               "only its kind is recorded")
UNKNOWN_SAID = "no reader here takes this kind of file, so nothing parsed it"
VISION_SAID = "the pictures were not read: no local vision engine is installed here"
IMAGE_SAID = "the picture was not read: no local vision engine is installed here, so nothing in it is described"
#  a picture's kind, from its first bytes (G143); the brands of an ISO file (ftyp) that hold a still picture
_IMAGE_MAGIC = ((b"\x89PNG\r\n\x1a\n", "png"), (b"\xff\xd8\xff", "jpeg"), (b"GIF87a", "gif"), (b"GIF89a", "gif"),
                (b"II*\x00", "tiff"), (b"MM\x00*", "tiff"))
_IMAGE_BRANDS = {b"heic": "heic", b"heix": "heic", b"mif1": "heic", b"avif": "avif"}


class Refused(ValueError):
    def __init__(self, code: str, reason: str):
        self.code, self.reason = code, reason
        super().__init__(reason)


# ── the engines, one per medium: what reads it, and whether it is installed here (read now) ────────────────────────
def transcriber_state() -> Dict[str, Any]:
    """The local transcriber: whisper.cpp's program on the PATH, the Owner's model file named by WS_WHISPER_MODEL,
    and the namespace box able to run native code with the network none. Each missing part is said."""
    exe = next((shutil.which(b) for b in TRANSCRIBER_BINARIES if shutil.which(b)), None)
    model = (os.environ.get(TRANSCRIBER_SETTING) or "").strip()
    if not exe:
        return {"installed": False, "state": NOT_INSTALLED, "engine": "whisper.cpp",
                "said": "no local transcriber is installed (whisper.cpp's program is not on this machine)"}
    if not model or not os.path.isfile(model):
        return {"installed": False, "state": NOT_INSTALLED, "engine": "whisper.cpp",
                "said": f"no local transcriber is installed (no model file: {TRANSCRIBER_SETTING} names none here)"}
    from agentic_core.sandbox import namespace
    box = namespace.availability()
    if not box["available"]:
        return {"installed": True, "state": "not evaluable here", "engine": "whisper.cpp",
                "said": f"the local transcriber is installed, but the box it runs in is not: {box['why']}"}
    #  G138 (FU-3428) - THE COVERAGE GATE: the transcriber is used only when its coverage row is complete
    #  (agentic_core/ai/native/coverage.py, engine:speech_to_text); until then nothing is transcribed and this says why
    from agentic_core.ai.native import coverage as _cov138
    _g138 = _cov138.admit("engine:speech_to_text", "speech_to_text")
    if _g138["admitted"]:
        #  review 1 - and only the model file the row was made on (its sha256): another file is not covered by that row
        _g138 = _cov138.admit("engine:speech_to_text", "speech_to_text", build=_cov138.file_digest(model))
    if not _g138["admitted"]:
        return {"installed": True, "state": "not evaluable here", "engine": "whisper.cpp",
                "said": f"the local transcriber is installed, but it is held by the coverage gate: {_g138['why']}"}
    return {"installed": True, "state": "installed", "engine": "whisper.cpp", "exe": exe, "model": model,
            "said": "whisper.cpp, run in the namespace box with the network none"}


def engines() -> Dict[str, Any]:
    """Each medium's engine and whether it is installed here, read now; nothing is installed or fetched."""
    tr = transcriber_state()
    from agentic_core.avatars.output.multimodal_renderer import LocalVideoRenderer
    from agentic_core.describe import web
    return {
        "audio": [{"engine": "audio container reader", "reads": "format, channels, rate and length",
                   "state": "installed", "by": PLATFORM_READER},
                  {"engine": tr["engine"], "reads": "the words spoken", "state": tr["state"], "said": tr["said"]}],
        "video": [{"engine": "video container reader", "reads": "length, tracks and picture size",
                   "state": "installed", "by": PLATFORM_READER},
                  {"engine": "a vision engine", "reads": "the pictures", "state": NOT_INSTALLED, "said": VISION_SAID}],
        "image": [{"engine": "a vision engine", "reads": "the picture", "state": NOT_INSTALLED, "said": IMAGE_SAID}],
        "data": [{"engine": "data reader", "reads": "a CSV, TSV, JSON or JSON-lines file's shape and column names",
                  "state": "installed", "by": PLATFORM_READER}],
        "web": [{"engine": "page fetcher", "reads": "a web page by its address", **web.state()},
                {"engine": "page text reader", "reads": "a page's visible text (scripts never run, links never "
                                                        "followed)", "state": "installed", "by": PLATFORM_READER}],
        "artefact": [{"engine": "artefact reader", "reads": "a zip's listing (never extracted), a GGUF or safetensors "
                                                            "model's header", "state": "installed",
                      "by": PLATFORM_READER},
                     {"engine": "ONNX header reader", "reads": "an ONNX model's version, producer, opsets and graph "
                                                              "counts (never loaded or run)", "state": "installed",
                      "by": PLATFORM_READER}],
        "render": [LocalVideoRenderer.state()],
        "never": "nothing a person gives is run, loaded, extracted or followed, and no model reads it",
    }


# ── the kind, read from the bytes ─────────────────────────────────────────────────────────────────────────────────
_TEXT_EXT = {".csv": "csv", ".tsv": "tsv", ".tab": "tsv", ".json": "json", ".jsonl": "jsonl", ".ndjson": "jsonl",
             ".html": "html", ".htm": "html"}
_PICKLE_EXT = (".pkl", ".pickle", ".pt", ".pth", ".joblib", ".ckpt", ".npy", ".npz")
_ZIP_KINDS = {".apk": "an Android app", ".aab": "an Android app bundle", ".ipa": "an iOS app", ".jar": "a Java archive",
              ".whl": "a Python wheel", ".nupkg": "a NuGet package", ".xpi": "a browser extension",
              ".vsix": "an editor extension", ".zip": "a zip archive", ".keras": "a Keras model",
              ".mlpackage": "a Core ML package"}


def _ext(filename: str) -> str:
    from agentic_core.ingestion.api import display_name     # the upload route's own reading of a client's name
    return os.path.splitext(display_name(filename or "").lower())[1]


def sniff(data: bytes, filename: str = "") -> Dict[str, Any]:
    """{medium, kind, reader} or {medium, kind, not_read: reason}: from the bytes first, the extension second."""
    b = bytes(data[:4096])
    ext = _ext(filename)
    if b[:4] == b"\x7fELF":
        return {"medium": "artefact", "kind": "elf", "not_read": PROGRAM_SAID.format(what="an ELF executable")}
    if b[:2] == b"MZ" and ext not in _TEXT_EXT:          # a table whose first cell starts "MZ" is still a table
        return {"medium": "artefact", "kind": "pe", "not_read": PROGRAM_SAID.format(what="a Windows executable")}
    if b[:4] in (b"\xfe\xed\xfa\xce", b"\xfe\xed\xfa\xcf", b"\xce\xfa\xed\xfe", b"\xcf\xfa\xed\xfe"):
        return {"medium": "artefact", "kind": "macho", "not_read": PROGRAM_SAID.format(what="a Mach-O executable")}
    if b[:4] == b"\x00asm":
        return {"medium": "artefact", "kind": "wasm", "not_read": PROGRAM_SAID.format(what="WebAssembly")}
    if b[:2] == b"#!":
        return {"medium": "artefact", "kind": "script", "not_read": PROGRAM_SAID.format(what="a script")}
    if b[:1] == b"\x80" and len(b) > 1 and b[1:2] in (b"\x02", b"\x03", b"\x04", b"\x05"):
        return {"medium": "artefact", "kind": "pickle", "not_read": PICKLE_SAID.format(what="a Python pickle")}
    if b[:4] == b"GGUF":
        return {"medium": "artefact", "kind": "gguf"}
    if b[:4] == b"RIFF" and b[8:12] == b"WAVE":
        return {"medium": "audio", "kind": "wav"}
    if b[:4] == b"RIFF" and b[8:12] == b"AVI ":
        return {"medium": "video", "kind": "avi"}
    pic = next((k for m, k in _IMAGE_MAGIC if b.startswith(m)), None) or (
        "webp" if b[:4] == b"RIFF" and b[8:12] == b"WEBP" else
        "bmp" if b[:2] == b"BM" and b[6:10] == bytes(4) and ext not in _TEXT_EXT else
        _IMAGE_BRANDS.get(b[8:12]) if b[4:8] == b"ftyp" else None)
    if pic:
        return {"medium": "image", "kind": pic, "not_read": IMAGE_SAID}
    if b[:4] == b"fLaC":
        return {"medium": "audio", "kind": "flac"}
    if b[:4] == b"OggS":
        return {"medium": "audio", "kind": "ogg"}
    if b[:3] == b"ID3" or (len(b) > 1 and b[0] == 0xFF and (b[1] & 0xE0) == 0xE0 and ext == ".mp3"):
        return {"medium": "audio", "kind": "mp3"}
    if b[4:8] == b"ftyp":
        brand = b[8:12]
        return {"medium": "audio", "kind": "m4a"} if brand in (b"M4A ", b"M4B ") else {"medium": "video", "kind": "mp4"}
    if b[:4] == b"\x1a\x45\xdf\xa3":
        return {"medium": "video", "kind": "matroska"}
    if b[:4] in (b"PK\x03\x04", b"PK\x05\x06"):
        if ext in _PICKLE_EXT:
            return {"medium": "artefact", "kind": "pickle",
                    "not_read": PICKLE_SAID.format(what="a model saved as pickles in a zip")}
        return {"medium": "artefact", "kind": "zip", "what": _ZIP_KINDS.get(ext, "a zip archive")}
    if ext in _PICKLE_EXT:
        return {"medium": "artefact", "kind": "pickle", "not_read": PICKLE_SAID.format(what=f"a {ext} file")}
    if ext == ".onnx":
        return {"medium": "artefact", "kind": "onnx"}
    if ext == ".safetensors" and len(b) >= 9 and b[8:9] == b"{":
        return {"medium": "artefact", "kind": "safetensors"}
    if ext in _TEXT_EXT:
        kind = _TEXT_EXT[ext]
        return {"medium": "web" if kind == "html" else "data", "kind": kind}
    return {"medium": None, "kind": "unknown", "not_read": UNKNOWN_SAID}


# ── the platform's reader, in its own contained process ─────────────────────────────────────────────────────────────
def _contained(data: bytes, kind: str) -> Dict[str, Any]:
    from agentic_core.api.vsb import _replace_bytes          # W1517's whole-file writer
    from agentic_core.sandbox import contain, runner
    work = pathlib.Path(tempfile.mkdtemp(prefix="describe-read-"))
    try:
        block, cwd = work / "block", work / "cwd"
        block.mkdir()
        cwd.mkdir()
        shutil.copyfile(str(runner.BLOCK), str(block / "sitecustomize.py"))
        doc = cwd / "input.bin"
        _replace_bytes(doc, bytes(data))
        req = work / "request.json"
        _replace_bytes(req, json.dumps({"kind": kind, "path": str(doc), "limits": READ_LIMITS}).encode("utf-8"))
        benv = runner.block_env(block, work, work, ROOT)
        reads = [p for p in benv["WS_SANDBOX_READ"].split(os.pathsep) if p]
        reads.append(os.path.realpath(str(CHILD)))
        benv.update({"WS_SANDBOX_READ": os.pathsep.join(reads), "WS_SANDBOX_NET": "none"})
        env = contain.scrubbed_env(str(work), benv)
        r = contain.run_argv([contain.python(), "-s", "-B", str(CHILD), str(req)], str(cwd), env,
                             float(PARSE_SECONDS), cpu_seconds=PARSE_CPU, address_mb=PARSE_MB,
                             cap=READ_LIMITS["chars"] * ESCAPED_MOST + 262144)
    finally:
        shutil.rmtree(str(work), ignore_errors=True)
    if r["timed_out"]:
        raise Refused("time", f"its reading did not finish within {PARSE_SECONDS} s, so it was stopped")
    line = (r["stdout"].strip().splitlines() or [""])[-1]
    try:
        got = json.loads(line) if line else None
    except ValueError:
        got = None
    if not isinstance(got, dict):
        if r["exit"] == 3:
            raise Refused("no_block", "its reader's process did not start under the sandbox block")
        raise Refused("stopped", f"its reader was stopped at a limit before it answered (exit {r['exit']})")
    if not got.get("ok"):
        raise Refused(got.get("limit") or "refused_by_reader", str(got.get("refused") or "its reader refused it"))
    return {**got, "limits": r["limits"]}


# ── a native local engine, only in the namespace box ────────────────────────────────────────────────────────────────
def boxed(argv: List[str], work: pathlib.Path, *, ro: Optional[List[str]] = None, seconds: float = 120,
          cpu: int = 120, mb: int = 4096, cap: int = 4 * 1024 * 1024) -> Dict[str, Any]:
    """A native program run in the namespace box (bubblewrap: the network none, no home, the work folder its one
    writable place), through contain.run_argv's limits. Refused where the box is not evaluable."""
    from agentic_core.sandbox import contain, namespace
    a = namespace.availability()
    if not a["available"]:
        raise Refused("not_evaluable", a["why"])
    copy = work / "copy"
    copy.mkdir(exist_ok=True)
    out = work / "out"
    out.mkdir(exist_ok=True)
    env = contain.scrubbed_env(str(out))
    full = namespace.wrap(argv, copy=copy, work=out, env=env, cwd=out, bwrap=a["bwrap"], extra_ro=ro or [])
    return contain.run_argv(full, str(out), env, float(seconds), cpu_seconds=int(cpu), address_mb=int(mb), cap=cap)


def transcribe(audio: bytes) -> Dict[str, Any]:
    """The words in a WAV recording, by the local transcriber in the box; {state, text|None, said}. The recording
    lives only in a temporary folder for the call, removed in every case; nothing is kept."""
    st = transcriber_state()
    if st["state"] != "installed":
        return {"state": NOT_READ, "text": None, "said": st["said"], "engine": st["engine"]}
    work = pathlib.Path(tempfile.mkdtemp(prefix="describe-voice-"))
    try:
        (work / "out").mkdir()
        wav = work / "out" / "in.wav"
        from agentic_core.api.vsb import _replace_bytes
        _replace_bytes(wav, bytes(audio))
        model_dir = os.path.dirname(os.path.realpath(st["model"]))
        r = boxed([st["exe"], "-m", os.path.realpath(st["model"]), "-f", str(wav), "-otxt", "-of",
                   str(work / "out" / "words"), "-np", "-nt"], work, ro=[model_dir], seconds=TRANSCRIBE_SECONDS,
                  cpu=TRANSCRIBE_SECONDS)
        got = work / "out" / "words.txt"
        if r["timed_out"] or r["exit"] != 0 or not got.is_file():
            return {"state": NOT_READ, "text": None, "engine": st["engine"],
                    "said": f"the local transcriber did not finish (exit {r['exit']}), so no words were written"}
        text = got.read_text(encoding="utf-8", errors="replace")[:READ_LIMITS["chars"]].strip()
        return {"state": READ, "text": text, "engine": st["engine"], "said": st["said"]}
    except Refused as e:
        return {"state": NOT_READ, "text": None, "engine": st["engine"], "said": e.reason}
    finally:
        shutil.rmtree(str(work), ignore_errors=True)


# ── one input, one record ───────────────────────────────────────────────────────────────────────────────────────────
def _record(sn: Dict[str, Any], data: bytes, t0: float, **more: Any) -> Dict[str, Any]:
    return {"medium": sn.get("medium"), "kind": sn.get("kind"), "sha256": hashlib.sha256(bytes(data)).hexdigest(),
            "bytes": len(data), "never_executed": True, "nothing_fetched": True,
            "seconds": round(time.monotonic() - t0, 3), **more}


def describe_bytes(data: bytes, filename: str = "") -> Dict[str, Any]:
    """ONE untrusted input -> one record (module docstring). Refused only for an empty or too large input."""
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise Refused("empty", "it is empty")
    if len(data) > MAX_BYTES:
        raise Refused("size", f"it is larger than {MAX_BYTES:,} bytes, so it was not taken")
    t0 = time.monotonic()
    sn = sniff(bytes(data), filename)
    if sn.get("not_read"):
        return _record(sn, data, t0, state=NOT_READ, read_by=None, facts={}, text=None, not_read=["all of it"],
                       said=sn["not_read"])
    try:
        got = _contained(bytes(data), sn["kind"])
    except Refused as e:
        return _record(sn, data, t0, state=NOT_READ, read_by=None, facts={}, text=None, not_read=["all of it"],
                       said=f"its reader refused it: {e.reason}")
    facts, text, not_read = got["facts"], got.get("text"), list(got.get("not_read") or [])
    said = f"read by {PLATFORM_READER}"
    if sn["medium"] == "video":
        not_read = [VISION_SAID]
    if sn["medium"] == "artefact" and sn.get("what"):
        facts = {**facts, "what": sn["what"]}
    words = None
    if sn["kind"] == "wav":
        tr = transcribe(bytes(data))
        if tr["state"] == READ:
            words, not_read = tr["text"], []
            said += f"; the words were heard by {tr['said']}"
        else:
            said += f"; the words were not heard: {tr['said']}"
    elif sn["medium"] == "audio":
        said += "; the words were not heard: the local transcriber takes WAV recordings only"
    #  a sound or a video whose content nothing read is "received, not read": its header facts are kept beside that
    #  statement, and no words are written for it
    state = NOT_READ if sn["medium"] in ("audio", "video") and words is None else READ
    if state == NOT_READ:
        said = "received, not read: only its header was read (" + said + ")"
    return _record(sn, data, t0, state=state, read_by=PLATFORM_READER, facts=facts,
                   text=words if words is not None else text, not_read=not_read, said=said, limits=got["limits"])
