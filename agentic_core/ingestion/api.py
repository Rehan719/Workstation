import os
import shutil
import logging
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from agentic_core.auth.core import get_current_user, request_owner_id, user_can_access   # W885 (FU-1061)
from agentic_core.auth.core import require_admin   # G25 (W3015): the adapter's comparison and promotion
from pydantic import BaseModel
import datetime
import uuid
import json

from agentic_core.store_paths import DATA_DIR

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ingest", tags=["Content Ingestion"])

# §15.6 (W495, FU-124) — TRANSCRIPTION_MOCK IS DELETED.
#
# It was a filename-pattern lookup table whose output was registered as a file's `extracted_text` with
# status INGESTED, written into memory_v01 (the avatar and upload memory, retired since W1196) and fed into every
# synthesis prompt as "Knowledge base". Nothing was transcribed; no transcription engine exists in this
# codebase. An upload whose NAME contained "recitation" was given this as its content:
#
#     "In the name of Allah, the Most Gracious, the Most Merciful. All praise is due to Allah, Lord of
#      the worlds."
#
# — an English rendering of the Basmala and Al-Fatiha 1:2, attached to a user's file as its transcription.
# Under this platform's faith-content rules scripture is served only from its recorded sources and is
# never produced by this system, so a hard-coded rendering presented as a user's file content is the
# worst shape this defect class takes. The other two patterns fabricated sentences about the Qur'an and
# about "digital sovereignty" the same way.
#
# There is no replacement, because there is nothing here that transcribes audio. The honest states are
# read, not-readable-here, or absent — see _extract_text below.

# what a real extractor would be, when one is installed: checked at call time, never assumed
def _pdf_docx_extractor(ext: str):
    """Returns (name, callable) for a REAL extractor if one is importable, else (None, None).

    Kept as a lookup so that installing pypdf or python-docx makes extraction work without another
    truth fix — and so that its absence is reported rather than papered over."""
    if ext == ".pdf":
        for mod, fn in (("pypdf", "PdfReader"), ("PyPDF2", "PdfReader")):
            try:
                m = __import__(mod)
                return f"{mod}.{fn}", getattr(m, fn)
            except Exception:
                continue
    if ext == ".docx":
        try:
            import docx  # python-docx
            return "python-docx", docx.Document
        except Exception:
            pass
    return None, None

class IngestedFile(BaseModel):
    file_id: str
    filename: str
    content_type: str
    size: int
    timestamp: str
    extracted_text: str
    status: str
    # W495 (FU-124) — the response MODEL strips undeclared keys, so the three fields that say which of
    # the three states applied were dropped at the boundary and no surface could have read them. A
    # qualifier that does not leave the process is not a qualifier.
    extraction_method: Optional[str] = None
    extraction_basis: str = ""
    in_knowledge_base: bool = False
    owner_id: Optional[str] = None          # W885 (FU-1061) - who sent it; None on rows written before
    category: Optional[str] = None

#  W3100 - the extensions a stored file may carry (the types _extract_text below knows); any other is stored bare
STORED_EXTENSIONS = (".txt", ".md", ".pdf", ".docx", ".mp3", ".mp4", ".wav", ".m4a", ".ogg", ".flac", ".webm", ".mov")
COPY_CHUNK = 64 * 1024
DISPLAY_NAME_MOST = 200
from agentic_core.body_cap import INGEST_CAP  # noqa: E402 - the route's cap, one table (W3100)


def display_name(name: Optional[str]) -> str:
    """W3100 - a client's filename as a display field only: its last segment on either separator, with NUL, ':' and
    every control character removed, at most DISPLAY_NAME_MOST characters; never a path."""
    n = str(name or "").replace("\\", "/").split("/")[-1]
    n = "".join(c for c in n if c != ":" and c.isprintable()).strip().lstrip(".").strip()
    return n[:DISPLAY_NAME_MOST] or "upload"


def stored_path(row: Dict[str, Any]):
    """W3100 - where a row's bytes are: its stored_name, or before W3100 the legacy '<id>_<name>'; None when that
    path would not sit directly inside the upload folder (a legacy name that carried a separator or '..')."""
    m = ingestion_manager
    name = row.get("stored_name") or f"{row.get('file_id')}_{row.get('filename', '')}"
    p = m.upload_dir / name
    try:
        if "\x00" in name or os.path.dirname(name) or p.resolve().parent != m.upload_dir.resolve():
            return None
    except (OSError, ValueError):
        return None
    return p


class IngestionManager:
    def __init__(self):
        self.registry_path = DATA_DIR / "ingestion_registry.json"
        self.upload_dir = DATA_DIR / "uploads"
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.registry = self._load_registry()

    def _load_registry(self) -> List[Dict[str, Any]]:
        if self.registry_path.exists():
            with open(self.registry_path, "r") as f:
                return json.load(f)
        return []

    def _save_registry(self):
        #  W1517 (FU-1918) - WRITTEN WHOLE BY REPLACE (atomic_write_json: a temporary file in the same folder, flushed
        #  and fsynced, then os.replace). open(..., "w") emptied the registry before writing it, so a kill or a crash
        #  mid-write left it truncated and the next start could not read it; a write that fails leaves it whole.
        from agentic_core.config import atomic_write_json
        atomic_write_json(self.registry_path, self.registry)

    async def ingest_file(self, file: UploadFile, category: Optional[str] = None,
                          owner_id: Optional[str] = None) -> Dict[str, Any]:
        file_id = str(uuid.uuid4())
        #  W3100 (FN2) - THE CLIENT'S FILENAME NEVER BECOMES A PATH. It was joined into the stored path
        #  (f"{file_id}_{file.filename}"): a '../' or '..\\' segment, an absolute path, a NUL or a Windows 'name:stream'
        #  reached the open. The bytes are stored as <uuid><extension from an allow-list>; the name is kept only as
        #  the row's display field, screened (display_name).
        shown = display_name(file.filename)
        _ext = os.path.splitext(shown.lower())[1]
        stored = file_id + (_ext if _ext in STORED_EXTENSIONS else "")
        file_path = self.upload_dir / stored

        # 1. Save File to Disk, bounded: the request is already cut at the route's cap (agentic_core/body_cap.py);
        #    the copy counts again, and a copy past the cap is removed and refused (W3100)
        written = 0
        try:
            with open(file_path, "xb") as buffer:
                while True:
                    chunk = file.file.read(COPY_CHUNK)
                    if not chunk:
                        break
                    written += len(chunk)
                    if written > INGEST_CAP:
                        raise HTTPException(status_code=413, detail=(
                            f"The file is larger than {INGEST_CAP:,} bytes, so it was not kept."))
                    buffer.write(chunk)
        except BaseException:
            try:
                file_path.unlink()
            except OSError:
                pass
            raise

        # 2. Read the content, or say it was not read. §15.6 (W495, FU-124) — every branch but the
        #    first invented text: a constant for pdf/docx, a filename lookup for audio, a sentence for
        #    everything else. `extracted_text` now holds ONLY text this process actually read, and the
        #    status says which of the three states applies.
        extracted_text = ""
        status = "NOT_EXTRACTED"
        extraction_method = None
        extraction_basis = ""

        if _ext in (".txt", ".md"):
            try:
                extracted_text = file_path.read_text(encoding="utf-8", errors="replace")
                status, extraction_method = "EXTRACTED", "read as UTF-8 text from disk"
                extraction_basis = "the file is plain text and was read in full"
            except Exception as e:
                extraction_basis = f"the file could not be read as text: {type(e).__name__}"
        elif _ext in (".pdf", ".docx"):
            _name, _reader = _pdf_docx_extractor(_ext)
            if _reader is None:
                extraction_basis = (f"NOT EXTRACTED — no {_ext[1:]} extractor is installed in this "
                                    f"environment (pypdf / python-docx), so nothing in this document has "
                                    f"been read. It is stored as an attachment only.")
            else:
                #  G25 (W2314, W3015) - THE ONE INGESTION PATH: read_document (below) caps the document, refuses an
                #  archive, an encrypted file, a script or an embedded file, and reads it in its own contained process
                #  with the network none; the adapter in use is the incumbent until a person promotes another
                try:
                    _got = read_document(file_path.read_bytes(), shown)
                    extracted_text = "\n".join(p["text"] for p in _got["pages"]).strip()
                    if extracted_text:
                        status = "EXTRACTED"
                        extraction_method = f"{_name} ({_got['adapter']} adapter, in a contained process)"
                        extraction_basis = f"text extracted by {_name}"
                    else:
                        extraction_basis = (f"NOT EXTRACTED — {_name} read the file and found no text "
                                            f"(it may be a scan or an image-only document)")
                except DocRefused as e:
                    extraction_basis = (f"NOT EXTRACTED — refused before or while reading: {e.reason}. It is stored "
                                        f"as an attachment only.")
                except Exception as e:
                    extraction_basis = (f"NOT EXTRACTED — {_name} failed on this file: "
                                        f"{type(e).__name__}")
        elif _ext in (".mp3", ".mp4", ".wav", ".m4a", ".ogg", ".flac", ".webm", ".mov"):
            status = "NOT_TRANSCRIBED"
            extraction_basis = ("NOT TRANSCRIBED — this platform has no transcription engine, so nothing "
                                "in this recording has been heard or read. It is stored as an attachment "
                                "only. (Before W495 a filename-pattern table supplied invented text here, "
                                "including a scripture rendering for any file named 'recitation'.)")
        else:
            extraction_basis = (f"NOT EXTRACTED — no reader is wired for '{_ext or 'this type'}'. The "
                                f"file is stored as an attachment only.")

        # 3. No memory store is written here. Before W495 unextracted files entered memory_v01 as their
        #    invented text, and synthesis pasted it into prompts as "Knowledge base"; until W1196 an
        #    extracted file's text was still added to memory_v01, the avatar and upload memory, which no
        #    production caller read back and which the Owner retired on 2026-11-22 (P3.32). What was
        #    actually READ is kept in the registry row's preview below, and only that counts as the
        #    knowledge base, which synthesis and the career tools read when the file is selected.

        # 4. Registry Entry
        entry = {
            "file_id": file_id,
            "filename": shown,                      # W3100 - the screened name, a display field only
            "stored_name": stored,                  # W3100 - <uuid><ext>: the only name the path is built from
            "content_type": file.content_type,
            "size": file_path.stat().st_size,
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "extracted_text": extracted_text[:1000], # Preview — empty unless it was really read
            # W495 (FU-124) — this was the literal "INGESTED" for every upload, whatever had happened
            "status": status,
            "extraction_method": extraction_method,
            "extraction_basis": extraction_basis,
            "in_knowledge_base": bool(status == "EXTRACTED" and extracted_text.strip()),
            "category": category,
            "owner_id": owner_id,                   # W885 (FU-1061)
            **__import__("agentic_core.auth.owner_ids", fromlist=["binding"]).binding(owner_id),   # W2707 - its id
        }
        self.registry.append(entry)
        self._save_registry()

        return entry

    def ingest_text(self, text: str, filename: str, category: Optional[str] = None,
                    owner_id: Optional[str] = None) -> Dict[str, Any]:
        """Registers raw text content (e.g. a fetched job listing) without requiring a file upload."""
        file_id = str(uuid.uuid4())
        entry = {
            "file_id": file_id,
            "filename": filename,
            "content_type": "text/plain",
            "size": len(text.encode("utf-8")),
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "extracted_text": text[:1000],
            "status": "INGESTED",
            "category": category,
            "owner_id": owner_id,                   # W885 (FU-1061)
            **__import__("agentic_core.auth.owner_ids", fromlist=["binding"]).binding(owner_id),   # W2707 - its id
        }
        self.registry.append(entry)
        self._save_registry()
        return entry

ingestion_manager = IngestionManager()

class IngestURLRequest(BaseModel):
    url: str

@router.post("/", response_model=IngestedFile)
async def upload_content(file: UploadFile = File(...), category: Optional[str] = Form(None),
                         user: dict | None = Depends(get_current_user)):
    """v1.0: Multi-format Content Ingestion Endpoint. W885 (FU-1061) - the upload records who sent it."""
    if user is not None and not isinstance(user, dict):
        user = None
    try:
        return await ingestion_manager.ingest_file(file, category=category, owner_id=request_owner_id(user))
    except HTTPException:
        raise                                       # W3100 - a refusal (413) is said as itself, never as a 500
    except Exception as e:
        logger.error(f"Ingestion Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/url")
async def ingest_url(request: IngestURLRequest):
    """URL ingestion is NOT AVAILABLE in this deployment, and says so.

    W506 (P2.4/FU-167) - what this used to do:

      · a hard-coded branch for one specific share link returned a "patient safety dossier" on gene therapies
        containing INVENTED ACADEMIC CITATIONS attached to patient-safety claims, wrote it into the
        knowledge-base registry as `status: "INGESTED"`, and pushed it into the AI's recall pool - where a later
        generation could retrieve it and present it as ingested source material;
      · every other url fell through to a "generic web ingestion simulation" that constructed an UploadFile
        with no file, raised, and answered HTTP 500;
      · no http client call existed anywhere in the function. Nothing was ever fetched.

    So the capability did not exist, one url produced fabricated medical content, and the surface blamed the
    caller's url for the failure. The fabrication is gone. Whether to BUILD real fetching is the Owner's
    decision - it is a new server-side egress capability - and until it is made, this refuses plainly rather
    than pretending either way.
    """
    raise HTTPException(
        status_code=501,
        detail=("This deployment does not fetch URLs. Nothing was ingested, and nothing about the URL you "
                "supplied is wrong - the platform has no web-fetching capability, so no URL would work. "
                "Upload the file directly (POST /api/v1/ingest/) and its text enters the knowledge "
                "base through the normal path, with its provenance recorded."))


@router.get("/list", response_model=List[IngestedFile])
async def list_ingested_content(category: Optional[str] = None, user: dict | None = Depends(get_current_user)):
    """Returns the ingested files the caller may see, optionally filtered by category. W885 (FU-1061) - with
    sign-in on this returned every person's files, with the first thousand characters of each one's text."""
    if user is not None and not isinstance(user, dict):
        user = None
    rows = [e for e in ingestion_manager.registry if __import__("agentic_core.auth.owner_ids", fromlist=["may_reach"]).may_reach(user, e)]   # W2707 - by the id
    from agentic_core.auth.core import labelled_models as _lm1900       # W1900 (the tester-record key) - a tester's upload said as one
    if category:
        return _lm1900([entry for entry in rows if entry.get("category") == category], IngestedFile)
    return _lm1900(rows, IngestedFile)

@router.delete("/{file_id}")
async def delete_ingested_content(file_id: str, user: dict | None = Depends(get_current_user)):
    """Remove an ingested item: its registry row AND the uploaded bytes — and say what remains.

    W507 (FU-167, second half) — this used to remove the registry ROW and nothing else, then answer
    `{"status": "DELETED"}`. Two copies survived it:
      · the uploaded bytes at DATA_DIR/uploads/{file_id}_{filename}, whose only pointer was the row just
        removed — so they became unreachable and uncountable rather than merely kept;
      · the extracted text in memory_v01, the avatar and upload memory (said then to be read by the AI CEO and
        the avatars; no production caller read it).

    The bytes are now removed. Since W1196 an upload writes no memory store: the Owner retired the avatar and
    upload memory on 2026-11-22 (P3.32). What may remain is elsewhere, and this route cannot reach it: a
    generation that read this file's text (synthesis and the career tools put a selected file's text into the
    prompt) left that prompt in the interaction log and in the AI's recall memory (VectorMemory, 'User: ...'),
    and neither holds an index from a file to its rows. So this response SAYS what may remain instead of
    claiming a deletion it did not perform, and never says that nothing remains. Answering DELETED over a
    recallable copy is the over-claim this whole programme exists to remove. P4.2's deletion drill owns
    those two stores.
    """
    if user is not None and not isinstance(user, dict):
        user = None
    row = next((e for e in ingestion_manager.registry if e.get("file_id") == file_id), None)
    #  W885 (FU-1061) - another person's upload is not found, never forbidden: anyone signed in could delete it
    if row is None or not __import__("agentic_core.auth.owner_ids", fromlist=["may_reach"]).may_reach(user, row):          # W2707 - by the account id
        raise HTTPException(status_code=404, detail="File not found")

    # the bytes first: if the row goes and this fails, the file is orphaned with no pointer to it
    removed_bytes, bytes_note = False, None
    try:
        import os as _os
        _target = stored_path(row)                   # W3100 - never a path a client's name chose
        if _target is not None and _target.exists():
            _os.unlink(str(_target))
            removed_bytes = True
        else:
            bytes_note = "no uploaded file was found at the recorded path; nothing to remove"
    except OSError as exc:
        bytes_note = (f"the uploaded bytes could NOT be removed ({exc.__class__.__name__}: {exc}); the "
                      f"registry row is kept so the file stays reachable rather than orphaned")
        raise HTTPException(status_code=503, detail=bytes_note) from exc

    ingestion_manager.registry = [e for e in ingestion_manager.registry if e.get("file_id") != file_id]
    ingestion_manager._save_registry()

    _recalled = bool(str(row.get("extracted_text") or "").strip())
    return {
        "status": "REMOVED",
        "file_id": file_id,
        "registry_row_removed": True,
        "uploaded_bytes_removed": removed_bytes,
        "uploaded_bytes_note": bytes_note,
        # THE LIMIT, on the response rather than in a docstring nobody reads
        "extracted_text_may_still_be_recalled": _recalled,
        "what_remains": (
            ("no memory store took this file's text at upload (the avatar and upload memory is retired, "
             "W1196), but it may remain elsewhere: a generation that read this file kept its prompt, with "
             "the file's text, in the interaction log and in the AI's recall memory (VectorMemory). Those "
             "copies CANNOT be removed by file id: neither store holds an index from a file to its rows, "
             "so this deletion does not reach them. Treat the content as possibly still recallable "
             "there.") if _recalled else
            ("nothing was extracted from this file, so no text entered a prompt or a memory store from it; "
             + ("its registry row and its uploaded bytes are what this removal reached" if removed_bytes else
                "its registry row is what this removal reached; no uploaded bytes were found to remove"))),
        "not_claimed": ("this is REMOVED, not DELETED: the registry row "
                        + ("and the bytes are" if removed_bytes else "is") + " gone, and what a "
                        "generation kept of this file in the interaction log or the AI's recall memory is "
                        "not touched; calling that a deletion would overstate it"),
    }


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
        doc.write_bytes(bytes(data))
        req = work / "request.json"
        req.write_text(json.dumps({"kind": kind, "path": str(doc), "limits": DOC_LIMITS}), encoding="utf-8")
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
    got = ext_runner.run("docling", {"document": "in.pdf", "limits": DOC_LIMITS}, seconds=float(DOC_PARSE_SECONDS * 4),
                         cap=DOC_MAX_CHARS * 2 + 65536, inputs={"in.pdf": bytes(data)})
    if got["outcome"] != "answered" or not isinstance(got.get("result"), dict):
        raise DocRefused("docling_failed", f"the Docling adapter did not answer: {got.get('why') or got['outcome']}")
    pages = [{"page": p.get("page"), "text": str(p.get("text") or "")[:DOC_PAGE_CHARS]}
             for p in got["result"].get("pages") or [] if isinstance(p, dict)]
    if len(pages) > DOC_MAX_PAGES:
        raise DocRefused("pages", f"it has more than {DOC_MAX_PAGES} pages")
    return {"pages": pages, "page_count": len(pages), "limits": got.get("limits"), "network": got.get("network")}


def read_document(data: bytes, filename: str = "", adapter: Optional[str] = None) -> Dict[str, Any]:
    """THE ONE INGESTION PATH: a document's text, page by page, or DocRefused with the reason. ADAPTER None reads with
    the one in use (the incumbent, until a person promotes another); naming one reads with that one only."""
    kind = sniff(data, filename)
    screen_bytes(bytes(data), kind)
    use = adapter or current_adapter()["adapter"]
    if use not in ADAPTERS:
        raise DocRefused("adapter", f"the adapter is one of {', '.join(ADAPTERS)}")
    t0 = _tm2314.monotonic()
    got = _docling(bytes(data), kind) if use == "docling" else _plain(bytes(data), kind)
    return {"kind": kind, "adapter": use, "adapter_said": ADAPTER_SAID[use], "incumbent": INCUMBENT,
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


# ── the routes of the adapter in use (P15.17): read by anyone signed in; compared and promoted by the administrator ──
class PromoteRequest(BaseModel):
    adapter: str
    comparison: Dict[str, Any]


@router.get("/adapter")
async def ingestion_adapter(user: dict | None = Depends(get_current_user)):
    """W3015 (P15.17) - which adapter reads documents (the incumbent unless a person promoted another), whether Docling
    is installed (its worker lock pinned; a pending lock is never counted), and the caps every document meets."""
    cur = current_adapter()
    return {**cur, "docling": docling_state(), "adapters": {k: ADAPTER_SAID[k] for k in ADAPTERS},
            "limits": DOC_LIMITS, "nothing_fetched": True}


@router.post("/adapter/compare")
async def ingestion_adapter_compare(file: UploadFile = File(...), user: dict = Depends(require_admin)):
    """W3015 - both adapters on one document (the administrator's), each page's words compared. Refused (409) while
    Docling is not installed: nothing is compared with an adapter that did not run."""
    import asyncio
    data = await file.read(DOC_MAX_BYTES + 1)
    if len(data) > DOC_MAX_BYTES:
        raise HTTPException(status_code=413, detail=f"the document was not read: it is larger than {DOC_MAX_BYTES:,} "
                                                    "bytes")
    try:
        return await asyncio.to_thread(compare, data, file.filename or "")
    except DocRefused as e:
        raise HTTPException(status_code=409 if e.code == "docling_not_installed" else 422,
                            detail=f"the document was not read: {e.reason}") from None


@router.post("/adapter/promote")
async def ingestion_adapter_promote(req: PromoteRequest, user: dict = Depends(require_admin)):
    """W3015 (P15.17 ACCEPT 2) - a PERSON (the administrator, by their account) promotes Docling over the incumbent,
    naming the comparison it rests on; refused while Docling is not installed. Nothing promotes it by itself."""
    from agentic_core.auth import owner_ids
    by = owner_ids.account_id_of(user if isinstance(user, dict) else None) or (user or {}).get("username")
    try:
        return promote(req.adapter, by, req.comparison)
    except DocRefused as e:
        raise HTTPException(status_code=409, detail=e.reason) from None
