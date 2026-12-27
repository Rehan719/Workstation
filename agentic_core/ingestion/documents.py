"""THE ONE INGESTION PATH, ITS CAPS AND ITS ADAPTERS (G25: SC08 W2314, OS-06 W3015; P10.15 clause 2, P15.17).

Moved out of agentic_core/ingestion/api.py whole (2026-12-13, the fix of PR 482's CI) so that docs/PROTECTED_PATHS.json
protects this path and not the general upload routes beside it, whose isolation defect (W3100) is the replay set's
isolation case and is the loop's to fix (docs/REPLAY_SET.json: a case never names a protected file). api.py imports
every name below from here, so its routes and every caller read the same objects.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional


# ══ G25 (merged round: SC08 W2314, OS-06 W3015; P10.15 clause 2, P15.17) - THE ONE INGESTION PATH, ITS CAPS AND ITS ADAPTERS ══
#  read_document() is the one way a document's text is read on this platform: the upload route above (a .pdf or a
#  .docx) and the Science library (agentic_core/science/library.py) both call it. A document is UNTRUSTED: before
#  anything parses it its size is capped, its kind is read from its bytes (an archive is refused), a PDF that is
#  encrypted or names JavaScript in its bytes is refused, and a .docx's archive is read as a listing only (its number of
#  members, their sizes and compression ratio bounded; a member named with '..', an absolute path or a link refused; a
#  macro or an embedded file refused). Then it is parsed in its own process (agentic_core/ingestion/_doc_child.py)
#  under agentic_core/sandbox/contain.py (an environment built from nothing, CPU and address-space ceilings, a wall-time
#  limit) with the sandbox block and the network none, where the reader walks every object again (a script, an
#  embedded file or an action that starts or fetches anything is refused; nesting and object counts bounded) and reads
#  the text page by page with its page number. Nothing here fetches anything a document names.
#
#  THE ADAPTERS (P15.17). "plain" is pypdf and python-docx in that contained process: the INCUMBENT. "docling" is
#  Docling (CPU only, the layout model only, no OCR), run ONLY through agentic_core/lab/ext_runner.py in its own worker
#  environment (locks/worker/docling.txt; adapter agentic_core/lab/workers/docling_worker.py) under the same block with
#  the network none, offline flags set, its layout files read from the folder the Owner placed (never downloaded) and a
#  disk pre-flight. Docling's lock is PENDING on this machine (the Owner installs it at Sitting 1; nothing is fetched
#  here), so asking for it is refused with DOCLING_NOT_INSTALLED, never answered by the plain reader in its name. The
#  plain adapter stays the incumbent until a PERSON promotes Docling (promote: an account's act, after a comparison of
#  the two on the same document); nothing promotes it by itself.
import hashlib as _hl2314
import pathlib as _pl2314
import re as _re2314
import shutil as _sh2314
import tempfile as _tf2314
import time as _tm2314

DOC_MAX_BYTES = 20 * 1024 * 1024          # a document read for its text (the library's upload route's own cap)
DOC_MAX_PAGES = 500
DOC_MAX_DEPTH = 64                        # a PDF's objects nested
DOC_MAX_OBJECTS = 200_000
DOC_MAX_CHARS = 5_000_000                 # the text read, whole
DOC_PAGE_CHARS = 200_000                  # one page's text
DOC_PARSE_SECONDS = 30                    # wall time of the reader's process
DOC_PARSE_CPU = 30
DOC_PARSE_MB = 1024                       # its address-space ceiling
ZIP_MAX_MEMBERS = 2_000
ZIP_MAX_TOTAL = 200 * 1024 * 1024         # a .docx's members' sizes once uncompressed, together
ZIP_MAX_RATIO = 200                       # one member's uncompressed size over its compressed size
DOC_LIMITS = {"bytes": DOC_MAX_BYTES, "pages": DOC_MAX_PAGES, "depth": DOC_MAX_DEPTH, "objects": DOC_MAX_OBJECTS,
              "chars": DOC_MAX_CHARS, "page_chars": DOC_PAGE_CHARS, "parse_seconds": DOC_PARSE_SECONDS,
              "parse_cpu_seconds": DOC_PARSE_CPU, "parse_address_mb": DOC_PARSE_MB, "zip_members": ZIP_MAX_MEMBERS,
              "zip_total_bytes": ZIP_MAX_TOTAL, "zip_ratio": ZIP_MAX_RATIO}
DOC_CHILD = _pl2314.Path(__file__).resolve().parent / "_doc_child.py"
ADAPTERS = ("plain", "docling")
INCUMBENT = "plain"
ADAPTER_SAID = {"plain": "pypdf (a PDF) or python-docx (a .docx), in a contained process with the network none",
                "docling": "Docling (CPU only, the layout model only, no OCR) in its own worker environment, with the "
                           "network none and its layout files read from the folder the Owner placed"}
DOCLING_NOT_INSTALLED = ("the Docling adapter is not installed: its worker environment's lock (locks/worker/docling.txt) "
                         "is pending, so nothing was read by it (the Owner installs it at a sitting; nothing is "
                         "fetched here)")
ARCHIVE_REFUSED = "it is an archive ({what}): archives are refused, never opened"
_MAGIC = ((b"PK\x03\x04", "zip"), (b"PK\x05\x06", "zip"), (b"\x1f\x8b", "gzip"), (b"BZh", "bzip2"),
          (b"7z\xbc\xaf\x27\x1c", "7z"), (b"Rar!\x1a\x07", "rar"), (b"\xfd7zXZ\x00", "xz"), (b"\x28\xb5\x2f\xfd", "zstd"))
_PDF_SCRIPT = _re2314.compile(rb"/(?:JS|JavaScript|Launch|EmbeddedFiles?|RichMedia|XFA)(?![A-Za-z0-9])")


class DocRefused(ValueError):
    """A document that is not read: `reason` says why in words, `code` names the check."""

    def __init__(self, code: str, reason: str):
        self.code, self.reason = code, reason
        super().__init__(f"the document was not read: {reason}")


def sniff(data: bytes, filename: str = "") -> str:
    """'pdf' | 'docx' from the bytes (the name's extension only tells a .docx from another zip); an archive, an
    empty file and any other kind are refused."""
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise DocRefused("empty", "it is empty")
    head = bytes(data[:1024])
    from agentic_core.ingestion.api import display_name   # the upload route's own reading of a client's name
    ext = os.path.splitext(display_name(filename).lower())[1]
    #  G25 review 2: an archive's magic is read BEFORE the PDF marker is looked for, since a zip or a tar that holds a
    #  PDF carries "%PDF-" within its first 1024 bytes and would otherwise be read as a PDF (an archive is never opened)
    for magic, what in _MAGIC:
        if head.startswith(magic):
            if what == "zip" and ext == ".docx":
                return "docx"
            raise DocRefused("archive", ARCHIVE_REFUSED.format(what=what))
    if len(data) > 262 and bytes(data[257:262]) == b"ustar":
        raise DocRefused("archive", ARCHIVE_REFUSED.format(what="tar"))
    if b"%PDF-" in head:
        return "pdf"
    raise DocRefused("kind", "it is not a PDF or a .docx")


def screen_bytes(data: bytes, kind: str) -> None:
    """The checks made on the bytes before any parser sees them: the size cap; a PDF that is encrypted or names a
    script, an embedded file, a launch action, rich media or an XFA form in its bytes; a .docx's archive as a listing
    only (never extracted)."""
    if len(data) > DOC_MAX_BYTES:
        raise DocRefused("size", f"it is larger than {DOC_MAX_BYTES:,} bytes")
    if kind == "pdf":
        if _re2314.search(rb"/Encrypt(?![A-Za-z0-9])", data):
            raise DocRefused("encrypted", "it is encrypted")
        m = _PDF_SCRIPT.search(data)
        if m:
            what = m.group(0).decode("ascii")
            raise DocRefused("script" if what in ("/JS", "/JavaScript") else "embedded",
                             "it carries JavaScript" if what in ("/JS", "/JavaScript") else
                             f"it carries {what[1:]} (an embedded file, an action, rich media or a form with scripts)")
        return
    _screen_zip(data)


def _screen_zip(data: bytes) -> None:
    import io
    import stat
    import zipfile
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        infos = z.infolist()
    except (zipfile.BadZipFile, ValueError, OSError):
        raise DocRefused("archive_unread", "its archive could not be read as a listing") from None
    if len(infos) > ZIP_MAX_MEMBERS:
        raise DocRefused("zip_members", f"its archive holds more than {ZIP_MAX_MEMBERS:,} members")
    total = 0
    for i in infos:
        name = i.filename
        parts = name.replace("\\", "/").split("/")
        if name.startswith(("/", "\\")) or ".." in parts or ":" in parts[0] or "\x00" in name:
            raise DocRefused("zip_path", "a member of its archive is named with '..' or an absolute path")
        if stat.S_ISLNK(i.external_attr >> 16):
            raise DocRefused("zip_link", "a member of its archive is a link")
        if i.flag_bits & 0x1:
            raise DocRefused("encrypted", "a member of its archive is encrypted")
        total += i.file_size
        if total > ZIP_MAX_TOTAL:
            raise DocRefused("zip_bomb", f"its archive's members would be more than {ZIP_MAX_TOTAL:,} bytes "
                                         "uncompressed")
        if i.file_size > ZIP_MAX_RATIO * max(i.compress_size, 1) and i.file_size > 1024 * 1024:
            raise DocRefused("zip_bomb", f"a member of its archive expands more than {ZIP_MAX_RATIO} times")
        low = name.lower()
        if low.endswith("vbaproject.bin") or low.endswith(".bin") and "activex" in low:
            raise DocRefused("script", "it carries macros (a script)")
        if low.startswith("word/embeddings/") or "/embeddings/" in low:
            raise DocRefused("embedded", "it carries an embedded file")


def _plain(data: bytes, kind: str) -> Dict[str, Any]:
    """The plain adapter: the document read in its own contained process (_doc_child.py) under the sandbox block with
    the network none; POSIX limits on CPU and address space, a wall-time limit everywhere."""
    from agentic_core.sandbox import contain, runner
    work = _pl2314.Path(_tf2314.mkdtemp(prefix="doc-read-"))
    try:
        block, cwd = work / "block", work / "cwd"
        block.mkdir()
        cwd.mkdir()
        _sh2314.copyfile(str(runner.BLOCK), str(block / "sitecustomize.py"))
        doc = cwd / ("in.pdf" if kind == "pdf" else "in.docx")
        #  W1517's whole-file writer (vsb._replace_bytes: a temporary file in the folder, fsynced, then os.replace), so
        #  the reader's process never meets a document or a request cut short by a failed write
        from agentic_core.api.vsb import _replace_bytes
        _replace_bytes(doc, bytes(data))
        req = work / "request.json"
        _replace_bytes(req, json.dumps({"kind": kind, "path": str(doc), "limits": DOC_LIMITS}).encode("utf-8"))
        benv = runner.block_env(block, work, work, _pl2314.Path(__file__).resolve().parents[2])
        reads = [p for p in benv["WS_SANDBOX_READ"].split(os.pathsep) if p]
        reads.append(os.path.realpath(str(DOC_CHILD)))
        benv.update({"WS_SANDBOX_READ": os.pathsep.join(reads), "WS_SANDBOX_NET": "none"})
        env = contain.scrubbed_env(str(work), benv)
        r = contain.run_argv([contain.python(), "-s", "-B", str(DOC_CHILD), str(req)], str(cwd), env,
                             float(DOC_PARSE_SECONDS), cpu_seconds=DOC_PARSE_CPU, address_mb=DOC_PARSE_MB,
                             cap=DOC_MAX_CHARS * 2 + 65536)
    finally:
        _sh2314.rmtree(str(work), ignore_errors=True)
    if r["timed_out"]:
        raise DocRefused("time", f"its reading did not finish within {DOC_PARSE_SECONDS} s, so it was stopped")
    line = (r["stdout"].strip().splitlines() or [""])[-1]
    try:
        got = json.loads(line) if line else None
    except ValueError:
        got = None
    if not isinstance(got, dict):
        if r["exit"] == 3:
            raise DocRefused("no_block", "its reader's process did not start under the sandbox block")
        if r["stdout_cut"]:
            raise DocRefused("size", "its text was longer than the reader's answer may be")
        raise DocRefused("stopped", "its reader was stopped at a limit (CPU time or memory) before it answered "
                                    f"(exit {r['exit']})")
    if not got.get("ok"):
        raise DocRefused(got.get("limit") or "refused_by_reader", str(got.get("refused") or "its reader refused it"))
    return {"pages": got["pages"], "page_count": got["page_count"], "limits": r["limits"],
            "network": "none (the sandbox block's best-effort audit hook)"}


def docling_state() -> Dict[str, Any]:
    """Whether the Docling adapter can run here: its worker lock pinned (a pending lock is never counted as pinned)."""
    from agentic_core.lab import ext_runner
    try:
        head = ext_runner.lock("docling")
    except ext_runner.Refused as e:
        return {"installed": False, "lock_status": "absent", "said": f"{DOCLING_NOT_INSTALLED} ({e})"}
    pinned = head.get("status") == "pinned" and "pending" not in head and bool(head.get("adapter"))
    return {"installed": pinned, "lock_status": head.get("status"), "adapter": head.get("adapter"),
            "said": "the Docling adapter is installed (its lock is pinned)" if pinned else DOCLING_NOT_INSTALLED}


def _docling(data: bytes, kind: str) -> Dict[str, Any]:
    """The Docling adapter, ONLY through ext_runner (its own environment, the block, the network none). Refused with
    DOCLING_NOT_INSTALLED while its lock is pending: the plain reader never answers in its name."""
    if kind != "pdf":
        raise DocRefused("docling_kind", "the Docling adapter reads PDFs only here")
    st = docling_state()
    if not st["installed"]:
        raise DocRefused("docling_not_installed", DOCLING_NOT_INSTALLED)
    from agentic_core.lab import ext_runner
    try:
        got = ext_runner.run("docling", {"document": "in.pdf", "limits": DOC_LIMITS}, seconds=float(DOC_PARSE_SECONDS * 4),
                             cap=DOC_MAX_CHARS * 2 + 65536, inputs={"in.pdf": bytes(data)})
    except ext_runner.Refused as e:          # G183 - nothing was started (on Windows none is): the incumbent reads it instead
        raise DocRefused("docling_not_started", f"the Docling adapter was not started: {e}") from None
    if got["outcome"] != "answered" or not isinstance(got.get("result"), dict):
        raise DocRefused("docling_failed", f"the Docling adapter did not answer: {got.get('why') or got['outcome']}")
    pages = [{"page": p.get("page"), "text": str(p.get("text") or "")[:DOC_PAGE_CHARS]}
             for p in got["result"].get("pages") or [] if isinstance(p, dict)]
    if len(pages) > DOC_MAX_PAGES:
        raise DocRefused("pages", f"it has more than {DOC_MAX_PAGES} pages")
    return {"pages": pages, "page_count": len(pages), "limits": got.get("limits"), "network": got.get("network")}


def read_or_incumbent(data: bytes, kind: str) -> tuple:
    """(adapter that read, what it read, why the promoted one did not | None)."""
    try:
        return "docling", _docling(data, kind), None
    except DocRefused as e:
        if not e.code.startswith("docling_"):                # the document itself is refused: no adapter reads it
            raise
        return INCUMBENT, _plain(data, kind), f"the promoted adapter did not read it ({e.reason}), so the incumbent did"


def read_document(data: bytes, filename: str = "", adapter: Optional[str] = None) -> Dict[str, Any]:
    """THE ONE INGESTION PATH: a document's text, page by page, or DocRefused with the reason. ADAPTER None reads with
    the one in use (the incumbent, until a person promotes another); naming one reads with that one only."""
    kind = sniff(data, filename)
    screen_bytes(bytes(data), kind)
    use = adapter or current_adapter()["adapter"]
    if use not in ADAPTERS:
        raise DocRefused("adapter", f"the adapter is one of {', '.join(ADAPTERS)}")
    t0 = _tm2314.monotonic()
    #  G163 (FU-3430) - the promoted adapter that is not there, is too slow or refuses a document leaves it to the
    #  incumbent, which answers in its own name and says why. An adapter NAMED by the caller (the comparison) never falls back
    use, got, fell = (use, _docling(bytes(data), kind) if use == "docling" else _plain(bytes(data), kind), None) \
        if adapter or use == INCUMBENT else read_or_incumbent(bytes(data), kind)
    return {"kind": kind, "adapter": use, "adapter_said": ADAPTER_SAID[use], "incumbent": INCUMBENT,
            **({"fell_back": fell} if fell else {}),
            "sha256": _hl2314.sha256(bytes(data)).hexdigest(), "bytes": len(data), "pages": got["pages"],
            "page_count": got["page_count"], "seconds": round(_tm2314.monotonic() - t0, 3), "limits": got["limits"],
            "network": got["network"], "nothing_fetched": True}


# ── the adapter in use: the incumbent until a PERSON promotes another (P15.17 ACCEPT 2) ─────────────────────────────
def _adapter_path():
    from agentic_core.config import data_path
    return _pl2314.Path(data_path("ingestion/adapter.json"))


def current_adapter() -> Dict[str, Any]:
    """{adapter, incumbent, promoted}: the plain adapter unless a person's promotion is recorded AND Docling is still
    installed (a promotion whose adapter is no longer installed is said and not used)."""
    from agentic_core.config import read_json_strict
    rec = read_json_strict(_adapter_path(), missing=dict, expect=dict)
    prom = rec.get("promotion") if isinstance(rec.get("promotion"), dict) else None
    if not prom or prom.get("adapter") != "docling":
        return {"adapter": INCUMBENT, "incumbent": INCUMBENT, "promoted": None,
                "said": "the plain adapter is the incumbent; no person has promoted another"}
    if not docling_state()["installed"]:
        return {"adapter": INCUMBENT, "incumbent": INCUMBENT, "promoted": prom,
                "said": "a person promoted Docling, but it is not installed now, so the plain adapter reads"}
    #  G138 review 2 (FU-3428) - THE COVERAGE GATE: Docling's layout model reads documents only when its coverage row
    #  (engine:ocr_layout, agentic_core/ai/native/coverage.py) is complete; until then the plain adapter reads and
    #  this says why. The administrator's comparison (an adapter named) stays the evaluation path
    from agentic_core.ai.native import coverage as _cov138
    _g138 = _cov138.admit("engine:ocr_layout", "ocr_layout")
    if not _g138["admitted"]:
        return {"adapter": INCUMBENT, "incumbent": INCUMBENT, "promoted": prom,
                "said": f"a person promoted Docling, but it is held by the coverage gate, so the plain adapter reads: "
                        f"{_g138['why']}"}
    return {"adapter": "docling", "incumbent": INCUMBENT, "promoted": prom,
            "said": f"Docling reads, promoted by {prom.get('by')} on {prom.get('at')}"}


def compare(data: bytes, filename: str = "") -> Dict[str, Any]:
    """Both adapters on the same document (P15.17's comparison): each one's pages and characters, and the pages whose
    text differs. Refused while Docling is not installed (nothing is compared with an adapter that did not run)."""
    plain = read_document(data, filename, adapter="plain")
    dl = read_document(data, filename, adapter="docling")
    a = {p["page"]: p["text"] for p in plain["pages"]}
    b = {p["page"]: p["text"] for p in dl["pages"]}
    differ = sorted(k for k in set(a) | set(b) if (a.get(k) or "").split() != (b.get(k) or "").split())
    out = {"sha256": plain["sha256"], "plain": {"pages": plain["page_count"], "chars": sum(len(t) for t in a.values())},
           "docling": {"pages": dl["page_count"], "chars": sum(len(t) for t in b.values())},
           "pages_whose_words_differ": differ, "at": _tm2314.strftime("%Y-%m-%dT%H:%M:%SZ", _tm2314.gmtime())}
    out["digest"] = _hl2314.sha256(json.dumps(out, sort_keys=True).encode("utf-8")).hexdigest()
    return out


def promote(adapter: str, by: Optional[str], comparison: Dict[str, Any]) -> Dict[str, Any]:
    """A PERSON promotes Docling over the incumbent, naming a comparison of the two made on a document; refused while
    Docling is not installed, without a comparison, or without a person (an account; never a model or a schedule)."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    if adapter != "docling":
        raise DocRefused("adapter", "only Docling is promoted over the incumbent here")
    if not isinstance(by, str) or not by.strip():
        raise DocRefused("no_person", "a promotion is a person's act, named by their account")
    if not docling_state()["installed"]:
        raise DocRefused("docling_not_installed", DOCLING_NOT_INSTALLED)
    if not isinstance(comparison, dict) or not comparison.get("digest") or "pages_whose_words_differ" not in comparison:
        raise DocRefused("no_comparison", "a promotion names the comparison of the two adapters it rests on")
    rec = {"adapter": "docling", "by": by, "at": _tm2314.strftime("%Y-%m-%dT%H:%M:%SZ", _tm2314.gmtime()),
           "comparison_digest": comparison["digest"], "pages_whose_words_differ": comparison["pages_whose_words_differ"]}
    path = _adapter_path()
    with store_lock(path):
        doc = read_json_strict(path, missing=dict, expect=dict)
        doc["promotion"] = rec
        doc.setdefault("history", []).append(rec)
        atomic_write_json(path, doc)
    return rec


def erase_hook(name: str, acct: Any) -> int:
    """The erasure journal's row (auth/erase_person.HOOKS "ingestion_adapter"): the account id of who promoted an
    adapter taken out ("an erased account"); the promotion itself is kept. Counts what it changed."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    uid = (acct or {}).get("user_id") if isinstance(acct, dict) else None
    #  G25 review 2: the route records the account's name where its id could not be read (owner_ids.account_id_of
    #  answers None for a users store not read whole), so the name the journal erases is matched too
    who = {x for x in (uid, name) if isinstance(x, str) and x}
    path = _adapter_path()
    if not who or not path.exists():
        return 0
    n = 0
    with store_lock(path):
        doc = read_json_strict(path, missing=dict, expect=dict)
        for rec in [doc.get("promotion")] + list(doc.get("history") or []):
            if isinstance(rec, dict) and rec.get("by") in who:
                rec["by"] = "an erased account"
                n += 1
        if n:
            atomic_write_json(path, doc)
    return n
