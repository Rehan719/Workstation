"""THE SCREENS (W3105, merged round G16 BM-04; P16.6): DETERMINISTIC SCREENS; NO ANTIVIRUS ENGINE.

Every file a customer uploads is UNTRUSTED. It is screened here before any reader opens it, and nothing here executes,
evaluates or imports anything from it. Said in every report: "deterministic screens; no antivirus engine" (ClamAV is
GPL and a daemon; the design rejects it).

A screen returns a Verdict {verdict, reasons, limit, counted, written, held_max}:
  pass        the file may be read by its reader;
  quarantine  held in the quarantine zone until a person releases it (migration.release, MEDIUM; staging.py):
              a macro carrier (.xlsm, .docm, .pptm, a vbaProject.bin anywhere in an OOXML package), an executable or
              a script (by its magic bytes or, inside an archive, its name), magic bytes that do not match the
              extension, an XML document type or entity declaration, an encrypted archive member, active PDF content
              or a PDF filter the screen cannot count;
  refused     a limit passed or an unsafe archive: held in quarantine as evidence, never released (a release does not
              undo a limit): too many members, a total or a part too large, a ratio too high, nesting too deep, a
              member named with "..", an absolute or a drive part, or a symlink.

THE LIMITS (absolute, named constants):
  MIGRATION_UNCOMPRESSED_MAX  1 GB of decompressed bytes per upload, counted across every level of every archive;
  DISK_FACTOR                 an upload is taken only while the disk has free space of at least twice that cap;
  ZIP_MEMBERS_MAX 10,000; ZIP_RATIO_MAX 100 (per member); ZIP_NESTING_MAX 2;
  OOXML_PART_MAX              64 MB decompressed for sharedStrings.xml and every sheet or document part;
  PDF_STREAM_MAX              64 MB decompressed per PDF stream (the whole PDF within MIGRATION_UNCOMPRESSED_MAX).

COUNTED, NEVER EXTRACTED FIRST. A member is read CHUNK (64 KiB) at a time by a decompressor told never to give more
than CHUNK, and counted; the moment a count passes a limit, reading stops. So for any bomb (ZIP, XLSX, DOCX, PDF) no
more than the cap plus 64 KiB of decompressed bytes is written or held (counted and held_max say so). The declared
sizes are refused first when they already pass a limit; the counts are what is trusted, never the declaration.

EVERY OOXML FILE (XLSX, DOCX, and any OOXML inside an archive) goes through the ZIP screen before openpyxl or
python-docx opens it (sources/files.py calls screen_file first, always).

CSV FORMULA PREFIXES. A cell that begins = + - @, a tab or a carriage return is kept as text when read (never
evaluated). On any CSV the platform writes (export_csv), a cell that is not numeric in its column's declared type and
begins with one of those is prefixed with an apostrophe: -12.50 in a money column stays a number; =1+1 is
neutralised."""
from __future__ import annotations

import csv
import io
import mmap
import pathlib
import re
import shutil
import struct
import zipfile
import zlib
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, Iterable, List, Optional, Sequence

from agentic_core.migration.contract import NO_ANTIVIRUS

CHUNK = 64 * 1024
MIGRATION_UNCOMPRESSED_MAX = 1_000_000_000
DISK_FACTOR = 2
ZIP_MEMBERS_MAX = 10_000
ZIP_RATIO_MAX = 100
ZIP_NESTING_MAX = 2
OOXML_PART_MAX = 64 * 1024 * 1024
PDF_STREAM_MAX = 64 * 1024 * 1024

TEXT_KINDS = (".csv", ".tsv", ".json", ".jsonl", ".xml", ".eml", ".mbox", ".ics", ".vcf")
OOXML_KINDS = (".xlsx", ".docx")
MACRO_KINDS = (".xlsm", ".docm", ".pptm", ".xltm", ".dotm", ".potm", ".ppsm")
ARCHIVE_KINDS = (".zip",)
#  G24 (BM-14, W3115 in part): a SQLite database, read only by migration/sources/sql.py; its magic bytes and its size
#  are screened here, and nothing in it is opened before it passes
SQLITE_KINDS = (".sqlite", ".sqlite3", ".db")
SQLITE_MAGIC = b"SQLite format 3\x00"
SQLITE_BYTES_MAX = 250 * 1024 * 1024
READ_KINDS = TEXT_KINDS + OOXML_KINDS + ARCHIVE_KINDS + (".pdf",) + SQLITE_KINDS
ZIP_MAGIC = (b"PK\x03\x04", b"PK\x05\x06")
EXECUTABLE_MAGIC = (b"MZ", b"\x7fELF", b"\xfe\xed\xfa\xce", b"\xfe\xed\xfa\xcf", b"\xce\xfa\xed\xfe",
                    b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"#!")
OTHER_BINARY_MAGIC = (b"%PDF-", b"\xd0\xcf\x11\xe0", b"\x1f\x8b", b"Rar!", b"7z\xbc\xaf", b"BZh") + ZIP_MAGIC
SCRIPT_NAMES = (".exe", ".dll", ".com", ".scr", ".msi", ".bat", ".cmd", ".ps1", ".psm1", ".vbs", ".vbe", ".js",
                ".jse", ".wsf", ".wsh", ".hta", ".sh", ".bash", ".py", ".pl", ".rb", ".jar", ".lnk", ".app", ".elf")
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
#  G16 review 1: the full-width forms a spreadsheet may take as the same operators, and the leading whitespace a
#  spreadsheet or an import may strip before it looks for one (" =1+1", "\u00a0=cmd|...", "\n@SUM(...)")
FORMULA_WIDE = ("\uff1d", "\uff0b", "\uff0d", "\uff20")
NUMERIC_TYPES = ("money", "number", "integer", "decimal")
XML_DECLS = (b"<!DOCTYPE", b"<!ENTITY", b"<!doctype", b"<!entity")
PDF_ACTIVE = (b"/JavaScript", b"/JS", b"/Launch", b"/EmbeddedFile", b"/RichMedia", b"/XFA")
PDF_UNCOUNTED = (b"/LZWDecode", b"/JBIG2Decode", b"/RunLengthDecode", b"/Crypt")
#  G16 review 1: the abbreviated names pypdf also decodes in a stream's /Filter (an /LZW or /RL stream would otherwise
#  pass uncounted), and a flate stream named /Fl, counted as /FlateDecode is
PDF_UNCOUNTED_SHORT = re.compile(rb"/(?:LZW|RL)(?![A-Za-z0-9])")
PDF_FLATE = re.compile(rb"/(?:FlateDecode|Fl)(?![A-Za-z0-9])")
#  a flate stream behind another filter (/ASCIIHexDecode, /ASCII85Decode and their short names) is not counted by
#  feeding its bytes to zlib: it is held, never passed uncounted
PDF_CHAINED = re.compile(rb"/(?:ASCIIHexDecode|ASCII85Decode|AHx|A85)(?![A-Za-z0-9])")
_DRIVE = re.compile(r"^[A-Za-z]:")


class Verdict(dict):
    """{verdict, reasons, limit, counted, written, held_max, members, said}."""

    def __init__(self) -> None:
        super().__init__(verdict="pass", reasons=[], limit=None, counted=0, written=0, held_max=0, members=0,
                         said=NO_ANTIVIRUS)

    def hold(self, why: str) -> "Verdict":
        if self["verdict"] == "pass":
            self["verdict"] = "quarantine"
        self["reasons"].append(why[:200])
        return self

    def refuse(self, why: str, limit: Optional[str] = None) -> "Verdict":
        self["verdict"] = "refused"
        self["reasons"].append(why[:200])
        if limit and not self["limit"]:
            self["limit"] = limit
        return self

    @property
    def stopped(self) -> bool:
        return self["verdict"] == "refused"


class _Budget:
    """The decompressed bytes counted for one upload across every level; never more than the cap plus one chunk."""

    def __init__(self, cap: int) -> None:
        self.cap = cap
        self.counted = 0
        self.written = 0
        self.held_max = 0

    def take(self, n: int) -> bool:
        self.counted += n
        self.held_max = max(self.held_max, n)
        return self.counted <= self.cap


def ext_of(name: str) -> str:
    return pathlib.PurePosixPath(str(name).replace("\\", "/")).suffix.lower()


def disk_preflight(where: pathlib.Path) -> Optional[str]:
    """Why an upload is refused for want of disk, or None: free space must be at least DISK_FACTOR x the cap."""
    where.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(str(where)).free
    need = DISK_FACTOR * MIGRATION_UNCOMPRESSED_MAX
    if free < need:
        return f"the disk has less free space than {DISK_FACTOR} times the decompressed cap; nothing was taken"
    return None


def _head(path: pathlib.Path, n: int = 16) -> bytes:
    with open(path, "rb") as f:
        return f.read(n)


def magic_refusal(head: bytes, ext: str) -> Optional[str]:
    """Why the first bytes do not match the extension (or name an executable or script), or None."""
    if any(head.startswith(m) for m in EXECUTABLE_MAGIC):
        return "an executable or a script by its magic bytes"
    if ext in OOXML_KINDS + ARCHIVE_KINDS + MACRO_KINDS:
        return None if any(head.startswith(m) for m in ZIP_MAGIC) else "the magic bytes are not an archive's"
    if ext == ".pdf":
        return None if head.startswith(b"%PDF-") else "the magic bytes are not a PDF's"
    if ext in SQLITE_KINDS:
        return None if head.startswith(SQLITE_MAGIC) else "the magic bytes are not a SQLite database's"
    if ext in TEXT_KINDS:
        if any(head.startswith(m) for m in OTHER_BINARY_MAGIC):
            return "a text kind whose magic bytes are a binary format's"
        return None
    return "not a kind the migration reads"


def _scan_text_decls(path: pathlib.Path) -> bool:
    """Whether an XML-bearing text holds a document type or entity declaration (read in chunks, with an overlap)."""
    tail = b""
    with open(path, "rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                return False
            if any(d in tail + b for d in XML_DECLS):
                return True
            tail = b[-16:]


def _text_screen(path: pathlib.Path, ext: str, v: Verdict) -> Verdict:
    with open(path, "rb") as f:
        first = f.read(CHUNK)
    if b"\x00" in first and not (first.startswith(b"\xff\xfe") or first.startswith(b"\xfe\xff")):
        v.hold("a text kind holding NUL bytes (a binary file named as text)")
    if ext == ".xml" and _scan_text_decls(path):
        v.hold("an XML document type or entity declaration")
    return v


# ── ZIP and OOXML ─────────────────────────────────────────────────────────────────────────────────────────────────

def _eocd_entries(path: pathlib.Path) -> Optional[int]:
    """The member count the end-of-central-directory record declares, read before zipfile parses the directory."""
    size = path.stat().st_size
    with open(path, "rb") as f:
        f.seek(max(0, size - (65535 + 22)))
        tail = f.read()
    i = tail.rfind(b"PK\x05\x06")
    if i < 0 or len(tail) - i < 22:
        return None
    total = struct.unpack("<H", tail[i + 10:i + 12])[0]
    j = tail.rfind(b"PK\x06\x06")                       # ZIP64: the 64-bit count
    if j >= 0 and len(tail) - j >= 40:
        total = max(total, struct.unpack("<Q", tail[j + 32:j + 40])[0])
    return total


def unsafe_name(name: str) -> Optional[str]:
    n = str(name).replace("\\", "/")
    if n.startswith("/") or _DRIVE.match(n) or n.startswith("//"):
        return "an archive member with an absolute or a drive part"
    if ".." in n.split("/"):
        return "an archive member whose path steps up (\"..\")"
    if "\x00" in n:
        return "an archive member whose name holds a NUL"
    return None


def _is_symlink(info: zipfile.ZipInfo) -> bool:
    return (info.external_attr >> 16) & 0o170000 == 0o120000


def _part_cap(name: str, ooxml: bool) -> Optional[int]:
    if not ooxml:
        return None
    n = name.lower()
    if n.endswith(".xml") or n.endswith(".rels") or n.endswith(".bin"):
        return OOXML_PART_MAX
    return None


def _screen_zip(path: pathlib.Path, depth: int, budget: _Budget, v: Verdict, *, ooxml: bool,
                spill: Optional[pathlib.Path]) -> Verdict:
    n_declared = _eocd_entries(path)
    if n_declared is None:
        return v.refuse("not a readable archive (no end-of-central-directory record)", "archive")
    if n_declared > ZIP_MEMBERS_MAX:
        return v.refuse(f"more than {ZIP_MEMBERS_MAX:,} archive members", "members")
    try:
        zf = zipfile.ZipFile(str(path))
    except (zipfile.BadZipFile, OSError, ValueError, NotImplementedError, struct.error):
        return v.refuse("not a readable archive", "archive")
    with zf:
        infos = zf.infolist()
        v["members"] += len(infos)
        if len(infos) > ZIP_MEMBERS_MAX:
            return v.refuse(f"more than {ZIP_MEMBERS_MAX:,} archive members", "members")
        for info in infos:                              # names, links and declared sizes, before a byte is read
            why = unsafe_name(info.filename)
            if why:
                return v.refuse(why, "path")
            if _is_symlink(info):
                return v.refuse("an archive member that is a symbolic link", "symlink")
        if sum(i.file_size for i in infos) + budget.counted > budget.cap:
            return v.refuse("the declared decompressed size passes the per-upload cap", "uncompressed")
        for info in infos:
            if info.compress_size and info.file_size > ZIP_RATIO_MAX * info.compress_size:
                return v.refuse(f"a member declares a ratio above {ZIP_RATIO_MAX}", "ratio")
            cap = _part_cap(info.filename, ooxml)
            if cap is not None and info.file_size > cap:
                return v.refuse("an OOXML part declares more than 64 MB decompressed", "ooxml_part")
        for info in infos:
            if info.is_dir():
                continue
            low = info.filename.lower()
            base = low.rsplit("/", 1)[-1]
            if base == "vbaproject.bin" or base.endswith(".bin") and "vba" in base:
                v.hold("a macro carrier (vbaProject.bin) in an OOXML package")
            if ext_of(low) in MACRO_KINDS:
                v.hold("a macro-bearing member")
            if ext_of(low) in SCRIPT_NAMES:
                v.hold("an executable or a script named in the archive")
            if info.flag_bits & 0x1:
                v.hold("an encrypted member the screen cannot read")
                continue
            nested = ext_of(low) in ARCHIVE_KINDS + OOXML_KINDS + MACRO_KINDS
            _member(zf, info, depth, budget, v, ooxml=ooxml, nested=nested, spill=spill)
            if v.stopped:
                return v
    return v


def _member(zf: zipfile.ZipFile, info: zipfile.ZipInfo, depth: int, budget: _Budget, v: Verdict, *, ooxml: bool,
            nested: bool, spill: Optional[pathlib.Path]) -> None:
    """One member read CHUNK at a time and counted; reading stops the moment a count passes a limit."""
    cap = _part_cap(info.filename, ooxml)
    n = 0
    tail = b""
    first = b""
    out = None
    tmp = None
    if nested:
        if depth + 1 > ZIP_NESTING_MAX:
            v.refuse(f"archives nested deeper than {ZIP_NESTING_MAX}", "nesting")
            return
        if spill is None:
            v.refuse("a nested archive with nowhere to count it", "nesting")
            return
        spill.mkdir(parents=True, exist_ok=True)
        tmp = spill / f"nested-{depth}-{budget.counted}-{v['members']}.part"
        out = open(tmp, "wb")
    try:
        with zf.open(info, "r") as f:
            while True:
                try:
                    b = f.read(CHUNK)
                except (zipfile.BadZipFile, zlib.error, EOFError, OSError, NotImplementedError):
                    v.refuse("a member could not be decompressed whole", "archive")
                    return
                if not b:
                    break
                n += len(b)
                if not budget.take(len(b)):
                    v.refuse("the decompressed bytes passed the per-upload cap", "uncompressed")
                    return
                if info.compress_size and n > ZIP_RATIO_MAX * max(info.compress_size, 1) and n > CHUNK:
                    v.refuse(f"a member's ratio passed {ZIP_RATIO_MAX}", "ratio")
                    return
                if cap is not None and n > cap:
                    v.refuse("an OOXML part passed 64 MB decompressed", "ooxml_part")
                    return
                if not first:
                    first = b[:8]
                if info.filename.lower().endswith((".xml", ".rels")) and any(d in tail + b for d in XML_DECLS):
                    v.hold("an XML document type or entity declaration in a package part")
                tail = b[-16:]
                if out is not None:
                    out.write(b)
                    budget.written += len(b)
        if first and any(first.startswith(m) for m in EXECUTABLE_MAGIC):
            v.hold("an executable or a script by its magic bytes, inside the archive")
    finally:
        if out is not None:
            out.close()
    if tmp is not None and not v.stopped:
        sub = ext_of(info.filename)
        if not any(first.startswith(m) for m in ZIP_MAGIC):
            v.hold("a nested archive whose magic bytes are not an archive's")
        else:
            _screen_zip(tmp, depth + 1, budget, v, ooxml=sub in OOXML_KINDS + MACRO_KINDS, spill=spill)
    if tmp is not None:
        try:
            tmp.unlink()                                # the counted copy of a nested member, never the upload
        except OSError:
            pass


# ── PDF ───────────────────────────────────────────────────────────────────────────────────────────────────────────

def _screen_pdf(path: pathlib.Path, budget: _Budget, v: Verdict) -> Verdict:
    """Every FlateDecode stream decompressed CHUNK at a time and counted (per stream and in all); active content and
    filters the screen cannot count are held. pypdf opens the file only after this passes. The file is read through a
    read-only memory map and each stream fed to the decompressor CHUNK at a time, so neither the compressed file nor a
    stream is held whole."""
    if path.stat().st_size == 0:
        return v.hold("an empty file named as a PDF")
    with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        return _pdf_streams(data, budget, v)


def _pdf_streams(data: Any, budget: _Budget, v: Verdict) -> Verdict:
    for a in PDF_ACTIVE:
        if re.search(re.escape(a) + rb"(?![A-Za-z])", data):
            v.hold("active PDF content (script, launch action, embedded file or form)")
            break
    if any(data.find(u) >= 0 for u in PDF_UNCOUNTED) or PDF_UNCOUNTED_SHORT.search(data):
        v.hold("a PDF filter the screen cannot count")
    size = len(data)
    pos = 0
    while True:
        i = data.find(b"stream", pos)
        if i < 0:
            break
        if data[max(0, i - 3):i] == b"end":
            pos = i + 6
            continue
        start = i + 6
        if data[start:start + 2] == b"\r\n":
            start += 2
        elif data[start:start + 1] in (b"\n", b"\r"):
            start += 1
        end = data.find(b"endstream", start)
        if end < 0:
            end = size
        head = data[max(0, i - 4096):i]
        head = head[head.rfind(b"obj"):] if b"obj" in head else head
        if PDF_FLATE.search(head) and PDF_CHAINED.search(head):
            v.hold("a PDF flate stream behind another filter, which the screen cannot count")
        elif PDF_FLATE.search(head):
            d = zlib.decompressobj()
            n = 0
            k = start
            buf = data[k:min(k + CHUNK, end)]
            k += len(buf)
            while True:
                try:
                    out = d.decompress(buf, CHUNK)
                except zlib.error:
                    #  G16 review 1: a stream the screen cannot decompress whole is not counted whole, so it is held
                    #  (it was passed: pypdf could still decode what the screen did not count)
                    v.hold("a PDF flate stream the screen could not decompress whole")
                    break
                n += len(out)
                if out and not budget.take(len(out)):
                    return v.refuse("the PDF's decompressed streams passed the per-upload cap", "uncompressed")
                if n > PDF_STREAM_MAX:
                    return v.refuse("a PDF stream passed 64 MB decompressed", "pdf_stream")
                buf = d.unconsumed_tail
                if not buf:
                    if d.eof:
                        break
                    if k >= end:
                        #  G16 review 1: the stream's data ended (at the first "endstream", which compressed bytes
                        #  can hold) before the compressed stream did: the rest was never counted, so it is held
                        v.hold("a PDF flate stream that does not end where the screen found its end")
                        break
                    buf = data[k:min(k + CHUNK, end)]
                    k += len(buf)
        pos = end + 9
    return v


# ── the one entry point ───────────────────────────────────────────────────────────────────────────────────────────

def screen_file(path: pathlib.Path, name: str, *, spill: Optional[pathlib.Path] = None,
                cap: Optional[int] = None) -> Verdict:
    """Screen one uploaded file by its stated name's extension and its own bytes. Nothing is opened by a reader
    before this; nothing here executes or evaluates anything."""
    v = Verdict()
    budget = _Budget(MIGRATION_UNCOMPRESSED_MAX if cap is None else cap)
    ext = ext_of(name)
    try:
        head = _head(path)
        if ext in MACRO_KINDS:
            v.hold("a macro-bearing file (by its extension)")
        why = magic_refusal(head, ext)
        if why:
            if ext not in READ_KINDS + MACRO_KINDS:
                v.refuse(why, "kind")
            else:
                v.hold(why)
            return _done(v, budget)
        if ext in TEXT_KINDS:
            return _done(_text_screen(path, ext, v), budget)
        if ext in OOXML_KINDS + ARCHIVE_KINDS + MACRO_KINDS:
            return _done(_screen_zip(path, 0, budget, v, ooxml=ext != ".zip", spill=spill), budget)
        if ext == ".pdf":
            return _done(_screen_pdf(path, budget, v), budget)
        if ext in SQLITE_KINDS:
            if path.stat().st_size > SQLITE_BYTES_MAX:
                v.refuse(f"a SQLite file larger than {SQLITE_BYTES_MAX:,} bytes", "bytes")
            return _done(v, budget)
    except OSError:
        v.refuse("the uploaded file could not be read", "io")
    return _done(v, budget)


def _done(v: Verdict, budget: _Budget) -> Verdict:
    v["counted"], v["written"], v["held_max"] = budget.counted, budget.written, budget.held_max
    return v


# ── what the platform writes ──────────────────────────────────────────────────────────────────────────────────────

def _numeric(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float, Decimal)):
        return True
    s = str(value)
    if s != s.strip():                                  # G16 review 1: a number is written without whitespace around it
        return False
    try:
        return bool(s) and Decimal(s).is_finite()      # never "-Infinity" or "+sNaN" as a number
    except (InvalidOperation, ValueError):
        return False


def formula_like(s: str) -> bool:
    """Whether a spreadsheet could read this text as a formula: it begins (or, past any leading whitespace, its first
    other character is) = + - @ or a full-width form of one, or it begins with a tab or a carriage return."""
    if s.startswith(FORMULA_PREFIXES + FORMULA_WIDE):
        return True
    t = s.lstrip()
    return t != s and t.startswith(FORMULA_PREFIXES + FORMULA_WIDE)


def neutralise_cell(value: Any, declared: str = "text") -> str:
    """A cell for a CSV the platform writes: a value numeric in a numeric column is written as it is (-12.50 stays a
    number); any other text beginning = + - @, a tab or a carriage return is prefixed with an apostrophe."""
    s = "" if value is None else str(value)
    if declared in NUMERIC_TYPES and _numeric(s):
        return s
    if formula_like(s):
        return "'" + s
    return s


def export_csv(header: Sequence[str], rows: Iterable[Sequence[Any]], types: Optional[Sequence[str]] = None) -> str:
    """CSV text (LF line ends) with every cell neutralised by its column's declared type."""
    types = list(types or ["text"] * len(header))
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow([neutralise_cell(h) for h in header])
    for r in rows:
        w.writerow([neutralise_cell(c, types[i] if i < len(types) else "text") for i, c in enumerate(r)])
    return buf.getvalue()


def export_xlsx(header: Sequence[str], rows: Iterable[Sequence[Any]], types: Optional[Sequence[str]] = None) -> bytes:
    """Merged round G39 (BM-16, W3117): an XLSX workbook (one sheet) with every cell neutralised as export_csv's are.
    A cell is written as text unless its column is declared numeric and it is a number; no cell is ever a formula
    (a text beginning = + - @ is prefixed with an apostrophe, and every text cell is stored as a string)."""
    from openpyxl import Workbook
    types = list(types or ["text"] * len(header))
    wb = Workbook()
    ws = wb.active
    ws.title = "records"

    def put(r: int, c: int, value: Any, declared: str) -> None:
        s = neutralise_cell(value, declared)
        cell = ws.cell(row=r, column=c)
        if declared in NUMERIC_TYPES and _numeric(s):
            cell.value = Decimal(s)
        else:
            cell.value = s
            cell.data_type = "s"
    for c, h in enumerate(header, 1):
        put(1, c, h, "text")
    for r, row in enumerate(rows, 2):
        for c, v in enumerate(row, 1):
            put(r, c, v, types[c - 1] if c - 1 < len(types) else "text")
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def write_csv(path: pathlib.Path, header: Sequence[str], rows: Iterable[Sequence[Any]],
              types: Optional[Sequence[str]] = None) -> None:
    text = export_csv(header, rows, types)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def reasons_text(v: Dict[str, Any]) -> List[str]:
    return list(v.get("reasons") or []) + [NO_ANTIVIRUS]

