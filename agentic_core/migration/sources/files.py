"""THE FILE SOURCE (W3105, merged round G16 BM-04; P16.6): FILE SOURCES WITH DEFENCES AND ABSOLUTE LIMITS.

One source over a mandate's uploaded set (staging.py keeps the uploads; this reads only what the screens passed or a
person released into the raw zone). It keeps the source contract (contract/1): it declares its capabilities and its
limitations, and every object it discovers says whether it was inspected, with the reason; an object it could not read
is "not inspected", never "empty".

THE READERS (READERS; each a Resource Fabric resource, api/resource_fabric.py "migration_reader_<kind>"):
  delimited  CSV and TSV: stdlib csv; the charset found by charset-normalizer on the first 64 KiB, a BOM handled (a
             guessed charset is marked on each record and held for a person: G89, FU-2970); the
             header by names; quoted newlines kept; a ragged row is kept with the disposition "ragged" (never dropped);
             a cell beginning = + - @, a tab or a carriage return is kept as text and marked formula_like, never
             evaluated;
  xlsx       (and an .xlsm a person released from quarantine) openpyxl read_only, values only (data_only): a formula's cached value is taken as the file states it, a
             formula with no cached value is "not read" (never evaluated); sheet, row and column caps; only after the
             ZIP screen (screens.py) and only while openpyxl parses through defusedxml;
  json       JSON and JSON Lines: depth <= 64 counted on the bytes BEFORE the parser runs, a string <= 1 MB;
  xml        only through defusedxml (no document type, no entity, nothing external), depth <= 64;
  email      EML and MBOX: stdlib email and mailbox; attachments listed as attachments (name, type, size) and read
             only by read_attachment, bounded;
  calendar   ICS and contacts VCF: line parsers, no library;
  pdf        pypdf, after the PDF screen counted every flate stream; pages capped;
  docx       python-docx (its parser resolves no entity), after the ZIP screen;
  zip        its members, each read by its own kind's reader (unpacked counted, after the screen passed).

Every limit is a named constant in LIMITS; passing one makes the object "not inspected" with the limit's name (one
leg each in the guard). Batches are iterators of records, each {source_ref, object, values, bytes, disposition},
never whole files held. Nothing here executes, evaluates or imports anything from a file, calls a model, sets a
switch or reaches the network."""
from __future__ import annotations

import codecs
import contextlib
import contextvars
import csv
import datetime
import email
import email.policy
import json
import mailbox
import pathlib
import zipfile
from decimal import Decimal
from typing import Any, Dict, Iterator, List, Optional, Tuple

from agentic_core.migration import contract as C
from agentic_core.migration import screens as SC

KIND = "files"
MAX_ROWS = 1_000_000
MAX_COLUMNS = 512
MAX_CELL = 32_767
JSON_DEPTH_MAX = 64
JSON_STRING_MAX = 1_000_000
JSON_DOC_MAX = 64 * 1024 * 1024
LINE_MAX = 2 * 1024 * 1024
XML_DEPTH_MAX = 64
XLSX_SHEETS_MAX = 256
MBOX_MESSAGES_MAX = 100_000
ATTACHMENTS_MAX = 1_000
ICAL_NESTING_MAX = 8
PDF_PAGES_MAX = 2_000
BATCH_MOST = 5_000
LIMITS = {"bytes": "MIGRATION_UPLOAD_CAP (250 MB per file, agentic_core/migration/tickets.py)",
          "rows": MAX_ROWS, "columns": MAX_COLUMNS, "cell": MAX_CELL, "json_depth": JSON_DEPTH_MAX,
          "json_string": JSON_STRING_MAX, "json_document": JSON_DOC_MAX, "line": LINE_MAX,
          "xml_depth": XML_DEPTH_MAX, "sheets": XLSX_SHEETS_MAX, "messages": MBOX_MESSAGES_MAX,
          "attachments": ATTACHMENTS_MAX, "calendar_nesting": ICAL_NESTING_MAX, "pdf_pages": PDF_PAGES_MAX,
          "archive_members": SC.ZIP_MEMBERS_MAX, "uncompressed": SC.MIGRATION_UNCOMPRESSED_MAX,
          "ratio": SC.ZIP_RATIO_MAX, "archive_depth": SC.ZIP_NESTING_MAX, "ooxml_part": SC.OOXML_PART_MAX,
          "pdf_stream": SC.PDF_STREAM_MAX}
READERS = {"delimited": (".csv", ".tsv"), "xlsx": (".xlsx", ".xlsm"), "json": (".json", ".jsonl"),
           "xml": (".xml",), "email": (".eml", ".mbox"), "calendar": (".ics", ".vcf"), "pdf": (".pdf",), "docx": (".docx",),
           "zip": (".zip",)}
LIMITATIONS = [
    "reads only files a person uploaded under this mandate; it discovers nothing else and reaches no network",
    "deterministic screens; no antivirus engine: a file is screened by its bytes and limits, not scanned for malware",
    "a formula is never evaluated: a spreadsheet formula with no cached value is 'not read'",
    "macro-bearing files, executables, scripts and mismatched magic bytes are held in quarantine until a person "
    "releases them; a file that passed a limit is never read",
    "PDF and DOCX give their text only (no layout, images or tables); EML and MBOX give headers, the first text body "
    "and the attachments' names, types and sizes",
    "no incremental reading: a file is a snapshot (read_changes is not declared)",
    "a charset is a best reading of the first 64 KiB; characters that do not decode are replaced and counted; a "
    "record read under a guessed charset (no BOM, not UTF-8) carries the guess and is held for a person (G89)",
]


class LimitPassed(Exception):
    def __init__(self, limit: str, why: str):
        super().__init__(why)
        self.limit = limit
        self.why = why


def reader_of(name: str) -> Optional[str]:
    ext = SC.ext_of(name)
    return next((k for k, exts in READERS.items() if ext in exts), None)


def _cell(v: Any) -> Any:
    if v is None or isinstance(v, (bool, int)):
        return v
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, (datetime.datetime, datetime.date, datetime.time)):
        return v.isoformat()
    s = str(v)
    if len(s) > MAX_CELL:
        raise LimitPassed("cell", f"a cell longer than {MAX_CELL:,} characters")
    return s


def _record(ref: str, obj: str, values: Dict[str, Any], disposition: str = "read", **extra: Any) -> Dict[str, Any]:
    n = len(json.dumps(values, sort_keys=True, default=str))
    return {"source_ref": ref, "object": obj, "values": values, "bytes": n, "disposition": disposition, **extra}


# ── delimited ─────────────────────────────────────────────────────────────────────────────────────────────────────

#  G99 (FU-3041; W3446) - THE CHARSETS A PERSON MAY STATE for a file read under a guess (staging.state_charset). Fixed:
#  a name outside it is refused, so no other codec Python knows (an escape or a transport codec) is ever opened.
CHARSETS = ("utf-8", "iso-8859-1", "iso-8859-2", "iso-8859-3", "iso-8859-4", "iso-8859-5", "iso-8859-6", "iso-8859-7",
            "iso-8859-8", "iso-8859-9", "iso-8859-10", "iso-8859-13", "iso-8859-14", "iso-8859-15", "iso-8859-16",
            "windows-1250", "windows-1251", "windows-1252", "windows-1253", "windows-1254", "windows-1255",
            "windows-1256", "windows-1257", "windows-1258", "windows-874", "cp437", "cp850", "cp852", "cp858", "cp866",
            "mac-roman", "koi8-r", "koi8-u", "gb18030", "big5", "shift_jis", "euc-jp", "euc-kr")
_STATED: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("g99_stated_charset", default=None)


@contextlib.contextmanager
def stated_charset(name: str) -> Iterator[None]:
    """Inside, a file whose charset would be a guess is read as the one a person stated. A file that states its own (a
    BOM, or bytes that are UTF-8) is read as before."""
    if name not in CHARSETS:
        raise C.Refused(f"a charset is one of: {', '.join(CHARSETS)}")
    token = _STATED.set(name)
    try:
        yield
    finally:
        _STATED.reset(token)


def decodes(path: pathlib.Path, name: str) -> bool:
    """Whether every byte of the file is text in that charset (nothing replaced)."""
    try:
        with open(path, "r", encoding=name, errors="strict", newline="") as f:
            while f.read(SC.CHUNK):
                pass
        return True
    except (UnicodeError, LookupError):
        return False


def _charset(path: pathlib.Path) -> str:
    return _charset_of(path)[0]


def _charset_of(path: pathlib.Path) -> Tuple[str, Optional[str]]:
    """(the charset the file is read as, the GUESS or None). A BOM or bytes that decode as UTF-8 state the charset;
    anything else is a guess (charset-normalizer's best reading of the first 64 KiB, or UTF-8 with replacement when it
    has none). Merged round G89 (FU-2970): a single-byte file's guess is not its stated charset (the simulation lab's
    Latin-1 file was read as cp1250 and its accented letters changed), so every record read under a guess carries it
    (charset_guess) and is held for a person (staging.normalise), never counted operational unseen."""
    with open(path, "rb") as f:
        sample = f.read(SC.CHUNK)
    if sample.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig", None
    if sample.startswith((b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff")):    # G16 review 1: UTF-32 before UTF-16's BOM
        return "utf-32", None
    if sample.startswith((b"\xff\xfe", b"\xfe\xff")):
        return "utf-16", None
    try:
        #  review 2 of G89: a UTF-8 file longer than the sample can have a character cut at its end; only the
        #  sample's own last bytes may be incomplete (final only when the sample is the whole file)
        codecs.getincrementaldecoder("utf-8")().decode(sample, final=len(sample) < SC.CHUNK)
        return "utf-8", None
    except UnicodeDecodeError:
        pass
    if _STATED.get():                                   # G99 (FU-3041): a person stated it, so nothing is guessed
        return str(_STATED.get()), None
    try:
        from charset_normalizer import from_bytes
        best = from_bytes(sample).best()
        enc = best.encoding if best is not None else "utf-8"
    except Exception:                                   # noqa: BLE001 - a charset not found reads as utf-8, replaced
        enc = "utf-8"
    return enc, enc


def _headers(row: List[str]) -> List[str]:
    out: List[str] = []
    for i, h in enumerate(row):
        h = (h or "").strip()[:200] or f"column_{i + 1}"
        base, k = h, 2
        while h in out:
            h, k = f"{base}_{k}", k + 1
        out.append(h)
    return out


def _delimited(path: pathlib.Path, obj: str, ref0: str) -> Iterator[Dict[str, Any]]:
    delim = "\t" if SC.ext_of(path.name) == ".tsv" else ","
    enc, guess = _charset_of(path)
    marks = {"charset_guess": guess} if guess else {}
    with open(path, "r", encoding=enc, errors="replace", newline="") as f:
        rd = csv.reader(f, delimiter=delim)
        try:
            head = next(rd, None)
        except csv.Error:
            raise LimitPassed("cell", "a field longer than the CSV reader's field limit") from None
        if head is None:
            return
        if len(head) > MAX_COLUMNS:
            raise LimitPassed("columns", f"more than {MAX_COLUMNS} columns")
        cols = _headers(head)
        i = 0
        while True:
            try:
                row = next(rd, None)
            except csv.Error:
                raise LimitPassed("cell", "a field longer than the CSV reader's field limit") from None
            if row is None:
                return
            i += 1
            if i > MAX_ROWS:
                raise LimitPassed("rows", f"more than {MAX_ROWS:,} rows")
            if len(row) > MAX_COLUMNS:
                raise LimitPassed("columns", f"more than {MAX_COLUMNS} columns")
            vals = {cols[k] if k < len(cols) else f"extra_{k + 1}": _cell(v) for k, v in enumerate(row)}
            formula = sorted(k for k, v in vals.items() if isinstance(v, str) and SC.formula_like(v)
                             and not SC._numeric(v))
            disp = "read" if len(row) == len(cols) else f"ragged: {len(row)} cells for {len(cols)} columns"
            yield _record(f"{ref0}:{i}", obj, vals, disp, **({"formula_like": formula} if formula else {}), **marks)


# ── xlsx ──────────────────────────────────────────────────────────────────────────────────────────────────────────

@contextlib.contextmanager
def _workbook(path: pathlib.Path, data_only: bool) -> Iterator[Any]:
    """The workbook, over a handle this module opens and always closes. openpyxl given a path opens it itself and leaves
    it open when the workbook cannot be read (a broken part raises before a workbook exists to close), and Windows then
    refuses to move or delete the held upload."""
    import openpyxl
    with open(path, "rb") as f:
        wb = openpyxl.load_workbook(f, read_only=True, data_only=data_only, keep_links=False)
        try:
            yield wb
        finally:
            wb.close()


def _xlsx_sheets(path: pathlib.Path) -> List[Tuple[str, Optional[str]]]:
    """(sheet title, why it cannot be read or None)."""
    import openpyxl.xml
    if not getattr(openpyxl.xml, "DEFUSEDXML", False):
        raise LimitPassed("xml", "openpyxl would parse without defusedxml; the workbook is not read")
    with _workbook(path, data_only=True) as wb:
        names = list(wb.sheetnames)
        if len(names) > XLSX_SHEETS_MAX:
            raise LimitPassed("sheets", f"more than {XLSX_SHEETS_MAX} sheets")
        out = []
        for n in names:
            ws = wb[n]
            out.append((n, None if ws.__class__.__name__ == "ReadOnlyWorksheet"
                        else f"a {ws.__class__.__name__} holds no rows of cells"))
        return out


def _xlsx(path: pathlib.Path, sheet: str, obj: str, ref0: str) -> Iterator[Dict[str, Any]]:
    with _workbook(path, data_only=True) as vals_wb, _workbook(path, data_only=False) as form_wb:
        vs, fs = vals_wb[sheet], form_wb[sheet]
        cols: Optional[List[str]] = None
        i = 0
        for vrow, frow in zip(vs.iter_rows(values_only=True), fs.iter_rows(values_only=False)):
            if len(vrow) > MAX_COLUMNS:
                raise LimitPassed("columns", f"more than {MAX_COLUMNS} columns")
            if cols is None:
                cols = _headers(["" if c is None else str(c) for c in vrow])
                continue
            i += 1
            if i > MAX_ROWS:
                raise LimitPassed("rows", f"more than {MAX_ROWS:,} rows")
            out, not_read, cached = {}, [], []
            for k, v in enumerate(vrow):
                name = cols[k] if k < len(cols) else f"extra_{k + 1}"
                fc = frow[k] if k < len(frow) else None
                is_formula = getattr(fc, "data_type", None) == "f"
                if is_formula and v is None:
                    out[name] = None
                    not_read.append(name)
                    continue
                if is_formula:
                    cached.append(name)
                out[name] = _cell(v)
            extra = {}
            if not_read:
                extra["not_read"] = {"fields": not_read,
                                     "why": "a formula with no cached value: not read, never evaluated"}
            if cached:
                extra["from_formula_cache"] = cached
            yield _record(f"{ref0}:{i}", obj, out, "read", **extra)


# ── json and json lines ───────────────────────────────────────────────────────────────────────────────────────────

def json_depth(data: bytes) -> int:
    """The deepest nesting of arrays and objects, counted on the bytes (strings skipped) before any parser runs."""
    depth = most = 0
    in_str = esc = False
    for b in data:
        if in_str:
            if esc:
                esc = False
            elif b == 0x5C:
                esc = True
            elif b == 0x22:
                in_str = False
            continue
        if b == 0x22:
            in_str = True
        elif b in (0x5B, 0x7B):
            depth += 1
            if depth > most:
                most = depth
                if most > JSON_DEPTH_MAX:
                    return most
        elif b in (0x5D, 0x7D):
            depth -= 1
    return most


def _json_check(v: Any) -> Any:
    if isinstance(v, str):
        if len(v) > JSON_STRING_MAX:
            raise LimitPassed("json_string", f"a JSON string longer than {JSON_STRING_MAX:,} characters")
        return v
    if isinstance(v, (float, Decimal)):
        return str(v)
    if isinstance(v, list):
        return [_json_check(x) for x in v]
    if isinstance(v, dict):
        if len(v) > MAX_COLUMNS:
            raise LimitPassed("columns", f"an object with more than {MAX_COLUMNS} fields")
        return {str(k)[:200]: _json_check(x) for k, x in v.items()}
    return v


def _pairs(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    """G44b's review 1: a member named twice in one object is said, never read as its last value alone."""
    out = dict(pairs)
    if len(out) != len(pairs):
        raise LimitPassed("json_member", "an object that names one member twice: which value is meant is not guessed")
    return out


def _parse_json(raw: bytes) -> Any:
    if json_depth(raw) > JSON_DEPTH_MAX:
        raise LimitPassed("json_depth", f"JSON nested deeper than {JSON_DEPTH_MAX}")
    try:
        return json.loads(raw.decode("utf-8-sig"), parse_float=Decimal, parse_constant=lambda c: None,
                          object_pairs_hook=_pairs)
    except LimitPassed:
        raise
    except (ValueError, UnicodeDecodeError, RecursionError):
        raise LimitPassed("json", "not JSON text") from None


def _json(path: pathlib.Path, obj: str, ref0: str) -> Iterator[Dict[str, Any]]:
    if path.stat().st_size > JSON_DOC_MAX:
        raise LimitPassed("json_document", f"a JSON document larger than {JSON_DOC_MAX:,} bytes")
    doc = _parse_json(path.read_bytes())
    rows = doc if isinstance(doc, list) else [doc]
    if len(rows) > MAX_ROWS:
        raise LimitPassed("rows", f"more than {MAX_ROWS:,} rows")
    for i, r in enumerate(rows, 1):
        v = _json_check(r)
        yield _record(f"{ref0}:{i}", obj, v if isinstance(v, dict) else {"value": v})


def _jsonl(path: pathlib.Path, obj: str, ref0: str) -> Iterator[Dict[str, Any]]:
    with open(path, "rb") as f:
        i = 0
        while True:
            line = f.readline(LINE_MAX + 1)
            if not line:
                return
            if len(line) > LINE_MAX:
                raise LimitPassed("line", f"a line longer than {LINE_MAX:,} bytes")
            if not line.strip():
                continue
            i += 1
            if i > MAX_ROWS:
                raise LimitPassed("rows", f"more than {MAX_ROWS:,} rows")
            v = _json_check(_parse_json(line))
            yield _record(f"{ref0}:{i}", obj, v if isinstance(v, dict) else {"value": v})


# ── xml ───────────────────────────────────────────────────────────────────────────────────────────────────────────

def _xml(path: pathlib.Path, obj: str, ref0: str) -> Iterator[Dict[str, Any]]:
    import defusedxml.ElementTree as DET
    from defusedxml import DefusedXmlException
    depth = 0
    i = 0
    root = None
    try:
        for ev, el in DET.iterparse(str(path), events=("start", "end"), forbid_dtd=True, forbid_entities=True,
                                    forbid_external=True):
            if ev == "start":
                depth += 1
                if depth > XML_DEPTH_MAX:
                    raise LimitPassed("xml_depth", f"XML nested deeper than {XML_DEPTH_MAX}")
                if root is None:
                    root = el
                continue
            depth -= 1
            if depth == 1:                              # a child of the root: one record
                i += 1
                if i > MAX_ROWS:
                    raise LimitPassed("rows", f"more than {MAX_ROWS:,} rows")
                vals: Dict[str, Any] = {"tag": el.tag.rsplit("}", 1)[-1][:200]}
                for k, v in list(el.attrib.items())[:MAX_COLUMNS]:
                    vals["@" + k.rsplit("}", 1)[-1][:200]] = _cell(v)
                for c in list(el)[:MAX_COLUMNS]:
                    vals[c.tag.rsplit("}", 1)[-1][:200]] = _cell((c.text or "").strip())
                if (el.text or "").strip():
                    vals["text"] = _cell(el.text.strip())
                yield _record(f"{ref0}:{i}", obj, vals)
                if root is not None:
                    root.clear()
    except DefusedXmlException:
        raise LimitPassed("xml", "an XML document type, entity or external reference (refused by defusedxml)") from None
    except Exception as e:                              # noqa: BLE001 - xml.etree.ElementTree.ParseError and kin
        if isinstance(e, LimitPassed):
            raise
        raise LimitPassed("xml", "not well-formed XML") from None


# ── email ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def _message(msg: Any, ref: str, obj: str) -> Dict[str, Any]:
    vals = {k: _cell(str(msg.get(k) or ""))[:2000] for k in ("from", "to", "cc", "subject", "date", "message-id")}
    body = None
    atts = []
    for part in msg.walk():
        if part.is_multipart():
            continue
        disp = part.get_content_disposition()
        if disp == "attachment" or part.get_filename():
            if len(atts) >= ATTACHMENTS_MAX:
                raise LimitPassed("attachments", f"more than {ATTACHMENTS_MAX:,} attachments in one message")
            payload = part.get_payload(decode=True) or b""
            atts.append({"index": len(atts), "name": str(part.get_filename() or "")[:200],
                         "type": part.get_content_type()[:100], "size": len(payload)})
        elif body is None and part.get_content_type() == "text/plain":
            try:
                body = part.get_content()
            except Exception:                           # noqa: BLE001 - an undecodable body is said, not guessed
                body = None
    if isinstance(body, str):
        vals["body"] = _cell(body[:MAX_CELL])
        if len(body) > MAX_CELL:
            vals["body_cut"] = f"the body is longer than {MAX_CELL:,} characters; the rest is not read"
    return _record(ref, obj, vals, attachments=atts)


def _eml(path: pathlib.Path, obj: str, ref0: str) -> Iterator[Dict[str, Any]]:
    with open(path, "rb") as f:
        msg = email.message_from_binary_file(f, policy=email.policy.default)
    yield _message(msg, f"{ref0}:1", obj)


def _mbox(path: pathlib.Path, obj: str, ref0: str) -> Iterator[Dict[str, Any]]:
    box = mailbox.mbox(str(path), create=False)
    try:
        for i, key in enumerate(box.iterkeys(), 1):
            if i > MBOX_MESSAGES_MAX:
                raise LimitPassed("messages", f"more than {MBOX_MESSAGES_MAX:,} messages")
            raw = box.get_bytes(key)
            yield _message(email.message_from_bytes(raw, policy=email.policy.default), f"{ref0}:{i}", obj)
    finally:
        box.close()


def _attachment(path: pathlib.Path, message: int, index: int, most: int) -> bytes:
    if SC.ext_of(path.name) == ".eml":
        with open(path, "rb") as f:
            msg = email.message_from_binary_file(f, policy=email.policy.default)
    else:
        box = mailbox.mbox(str(path), create=False)
        try:
            keys = list(box.iterkeys())
            msg = email.message_from_bytes(box.get_bytes(keys[message - 1]), policy=email.policy.default)
        finally:
            box.close()
    n = 0
    for part in msg.walk():
        if part.is_multipart():
            continue
        if part.get_content_disposition() == "attachment" or part.get_filename():
            if n == index:
                data = part.get_payload(decode=True) or b""
                if len(data) > most:
                    raise C.Refused("the attachment is larger than the bound asked for")
                return data
            n += 1
    raise C.Refused("no such attachment", 404)


# ── calendar and contacts ─────────────────────────────────────────────────────────────────────────────────────────

def _unfolded(path: pathlib.Path) -> Iterator[str]:
    with open(path, "r", encoding=_charset_of(path)[0], errors="replace", newline="") as f:
        cur: Optional[str] = None
        while True:
            line = f.readline(LINE_MAX + 1)
            if not line:
                break
            if len(line) > LINE_MAX:
                raise LimitPassed("line", f"a line longer than {LINE_MAX:,} characters")
            line = line.rstrip("\r\n")
            if line[:1] in (" ", "\t") and cur is not None:
                cur += line[1:]
                if len(cur) > MAX_CELL:
                    raise LimitPassed("cell", f"a property longer than {MAX_CELL:,} characters")
                continue
            if cur is not None:
                yield cur
            cur = line
        if cur is not None:
            yield cur


def _calendar(path: pathlib.Path, obj: str, ref0: str) -> Iterator[Dict[str, Any]]:
    want = "VCARD" if SC.ext_of(path.name) == ".vcf" else "VEVENT"
    guess = _charset_of(path)[1]
    marks = {"charset_guess": guess} if guess else {}                 # G89 (FU-2970): a guess is held for a person
    stack: List[str] = []
    cur: Optional[Dict[str, Any]] = None
    i = 0
    for line in _unfolded(path):
        if not line.strip():
            continue
        name, _, value = line.partition(":")
        key = name.split(";", 1)[0].strip().upper()
        if key == "BEGIN":
            stack.append(value.strip().upper())
            if len(stack) > ICAL_NESTING_MAX:
                raise LimitPassed("calendar_nesting", f"components nested deeper than {ICAL_NESTING_MAX}")
            if stack[-1] == want and cur is None:
                cur = {}
            continue
        if key == "END":
            comp = stack.pop() if stack else None
            if comp == want and cur is not None:
                i += 1
                if i > MAX_ROWS:
                    raise LimitPassed("rows", f"more than {MAX_ROWS:,} rows")
                yield _record(f"{ref0}:{i}", obj, cur, **marks)
                cur = None
            continue
        if cur is not None and key:
            if len(cur) >= MAX_COLUMNS and key not in cur:
                raise LimitPassed("columns", f"more than {MAX_COLUMNS} properties")
            k = key.lower()[:100]
            v = _cell(value)
            cur[k] = v if k not in cur else (cur[k] if isinstance(cur[k], list) else [cur[k]]) + [v]


# ── pdf and docx ──────────────────────────────────────────────────────────────────────────────────────────────────

def _pdf(path: pathlib.Path, obj: str, ref0: str) -> Iterator[Dict[str, Any]]:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError
    try:
        rd = PdfReader(str(path), strict=False)
        if rd.is_encrypted:
            raise LimitPassed("pdf", "an encrypted PDF is not read")
        n = len(rd.pages)
    except PdfReadError:
        raise LimitPassed("pdf", "not a readable PDF") from None
    if n > PDF_PAGES_MAX:
        raise LimitPassed("pdf_pages", f"more than {PDF_PAGES_MAX:,} pages")
    for i in range(n):
        try:
            text = rd.pages[i].extract_text() or ""
        except Exception:                               # noqa: BLE001 - a page not read is said, not guessed
            raise LimitPassed("pdf", f"page {i + 1} could not be read") from None
        if len(text) > JSON_STRING_MAX:
            raise LimitPassed("json_string", f"a page's text longer than {JSON_STRING_MAX:,} characters")
        yield _record(f"{ref0}:{i + 1}", obj, {"page": i + 1, "text": text})


def _docx(path: pathlib.Path, obj: str, ref0: str) -> Iterator[Dict[str, Any]]:
    import docx
    try:
        d = docx.Document(str(path))
    except Exception:                                   # noqa: BLE001 - python-docx raises several kinds
        raise LimitPassed("docx", "not a readable DOCX") from None
    i = 0
    for p in d.paragraphs:
        t = p.text
        if not t.strip():
            continue
        i += 1
        if i > MAX_ROWS:
            raise LimitPassed("rows", f"more than {MAX_ROWS:,} paragraphs")
        yield _record(f"{ref0}:{i}", obj, {"paragraph": i, "text": _cell(t)})


# ── zip members ───────────────────────────────────────────────────────────────────────────────────────────────────

def unpack(path: pathlib.Path, dest: pathlib.Path, depth: int = 0) -> List[Dict[str, Any]]:
    """The members of a screened archive written to dest one by one, CHUNK at a time and counted against the same
    cap (screens.py already passed it whole). Returns [{member, file}] for the members a reader reads; a nested archive
    is unpacked in turn (depth <= ZIP_NESTING_MAX)."""
    out: List[Dict[str, Any]] = []
    budget = SC._Budget(SC.MIGRATION_UNCOMPRESSED_MAX)
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(str(path)) as zf:
        for k, info in enumerate(zf.infolist()):
            if info.is_dir() or SC.unsafe_name(info.filename) or SC._is_symlink(info):
                continue
            ext = SC.ext_of(info.filename)
            if reader_of(info.filename) is None:
                continue
            target = dest / f"m{depth}-{k:05d}{ext}"    # a name the platform makes: the member's own is never a path
            with zf.open(info, "r") as src, open(target, "wb") as dst:
                while True:
                    b = src.read(SC.CHUNK)
                    if not b:
                        break
                    if not budget.take(len(b)):
                        raise LimitPassed("uncompressed", "the decompressed bytes passed the per-upload cap")
                    dst.write(b)
            if ext == ".zip":
                if depth + 1 > SC.ZIP_NESTING_MAX:
                    raise LimitPassed("archive_depth", f"archives nested deeper than {SC.ZIP_NESTING_MAX}")
                for m in unpack(target, dest, depth + 1):
                    out.append({"member": f"{info.filename[:200]}!{m['member']}", "file": m["file"]})
            else:
                out.append({"member": info.filename[:200], "file": target.name})
    return out


# ── one object's records ──────────────────────────────────────────────────────────────────────────────────────────

def objects_of(path: pathlib.Path, name: str) -> List[Tuple[str, Optional[str], Optional[str], Optional[str]]]:
    """The objects one file holds: (object name, sheet or None, why it cannot be read or None, the limit or None)."""
    kind = reader_of(name)
    if kind == "xlsx":
        try:
            return [(f"{name}!{t}", t, why, None) for t, why in _xlsx_sheets(path)]
        except LimitPassed as e:
            return [(name, None, f"{e.why} (limit: {e.limit})", e.limit)]
        except Exception as e:                          # noqa: BLE001 - a workbook not opened is said, not empty
            return [(name, None, f"the workbook could not be opened ({type(e).__name__})", None)]
    if kind is None:
        return [(name, None, "not a kind the migration reads", "kind")]
    return [(name, None, None, None)]


def records(path: pathlib.Path, name: str, obj: str, sheet: Optional[str], ref0: str) -> Iterator[Dict[str, Any]]:
    """Every record of one object, streamed. LimitPassed when a limit passes (the object is then not inspected)."""
    ext = SC.ext_of(name)
    if path.stat().st_size > _upload_cap():
        raise LimitPassed("bytes", "a file larger than the upload cap")
    if ext in (".csv", ".tsv"):
        return _delimited(path, obj, ref0)
    if ext in (".xlsx", ".xlsm"):                    # an .xlsm only after a person released it: values only
        return _xlsx(path, sheet or "", obj, ref0)
    if ext == ".json":
        return _json(path, obj, ref0)
    if ext == ".jsonl":
        return _jsonl(path, obj, ref0)
    if ext == ".xml":
        return _xml(path, obj, ref0)
    if ext == ".eml":
        return _eml(path, obj, ref0)
    if ext == ".mbox":
        return _mbox(path, obj, ref0)
    if ext in (".ics", ".vcf"):
        return _calendar(path, obj, ref0)
    if ext == ".pdf":
        return _pdf(path, obj, ref0)
    if ext == ".docx":
        return _docx(path, obj, ref0)
    raise LimitPassed("kind", "not a kind the migration reads")


def _upload_cap() -> int:
    from agentic_core.migration.tickets import MIGRATION_UPLOAD_CAP
    return MIGRATION_UPLOAD_CAP


def read_object(path: pathlib.Path, name: str, obj: str, sheet: Optional[str], ref0: str
                ) -> Tuple[C.Inspection, List[Dict[str, Any]]]:
    """One object read whole: its inspection and its records. An object that passes a limit or cannot be read is
    inspected False with the reason, and no record of it is kept (none is reported, so it is never 'empty')."""
    out: List[Dict[str, Any]] = []
    try:
        for r in records(path, name, obj, sheet, ref0):
            out.append(r)
    except LimitPassed as e:
        return C.Inspection(obj, False, f"{e.why} (limit: {e.limit})", limit=e.limit), []
    except Exception as e:                              # noqa: BLE001 - a reader's failure is said, never empty
        return C.Inspection(obj, False, f"the reader could not read it ({type(e).__name__})"), []
    return C.Inspection(obj, True, "read whole by its reader", len(out)), out


def field_types(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Each field's name, the types seen and the count of rows holding it: names, types and counts only."""
    out: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        for k, v in (r.get("values") or {}).items():
            t = ("empty" if v in (None, "") else "boolean" if isinstance(v, bool) else "number"
                 if isinstance(v, int) or (isinstance(v, str) and SC._numeric(v)) else "list"
                 if isinstance(v, list) else "object" if isinstance(v, dict) else "text")
            e = out.setdefault(k, {"types": {}, "count": 0})
            e["types"][t] = e["types"].get(t, 0) + 1
            e["count"] += 1
    return out


# ── the source ────────────────────────────────────────────────────────────────────────────────────────────────────

class FileSource:
    """The file source over one mandate's raw zone (contract/1). Every read re-checks the mandate (mandate.check)."""

    def __init__(self, mandate_id: str):
        from agentic_core.migration import mandate as M
        if not M.valid_id(mandate_id):
            raise C.Refused("no such mandate", 404)
        self.mandate_id = mandate_id
        self._revoked = False
        self._snapshot: Optional[str] = None
        self._position = 0

    # declarations
    def describe(self) -> Dict[str, Any]:
        return {"contract": C.CONTRACT_VERSION, "kind": KIND, "capabilities": self.capabilities(),
                "limitations": list(LIMITATIONS), "limits": dict(LIMITS), "readers": {k: list(v) for k, v in
                                                                                       READERS.items()},
                "said": C.NO_ANTIVIRUS}

    def capabilities(self) -> Dict[str, bool]:
        return {"snapshot": True, "incremental": False, "attachments": True, "schema": True, "estimate": True,
                "revoke": True}

    def authorise(self) -> Dict[str, Any]:
        from agentic_core.migration import mandate as M
        if self._revoked:
            return {"allowed": False, "why": "the source was revoked"}
        return M.check(self.mandate_id, "read")

    def _need(self) -> None:
        a = self.authorise()
        if not a.get("allowed"):
            raise C.Refused(f"the mandate does not allow reading now: {a.get('why')}", 403)

    def _files(self) -> List[Dict[str, Any]]:
        from agentic_core.migration import staging
        return staging.raw_files(self.mandate_id)

    def discover(self) -> List[Dict[str, Any]]:
        """Every object of the mandate's uploads, each with whether it was inspected and why: a held or refused upload
        is 'not inspected' with the screen's reasons, never 'empty'."""
        self._need()
        from agentic_core.migration import staging
        return staging.inspections(self.mandate_id)

    def schema(self, obj: Optional[str] = None) -> Dict[str, Any]:
        self._need()
        from agentic_core.migration import staging
        rows = [r for r in staging.zone_records(self.mandate_id, "raw") if obj is None or r.get("object") == obj]
        return {"object": obj, "fields": field_types(rows), "records": len(rows)}

    def estimate(self) -> Dict[str, Any]:
        self._need()
        rows = self.discover()
        return {"objects": len(rows), "inspected": sum(1 for r in rows if r["inspected"] is True),
                "records": sum(r.get("records") or 0 for r in rows if r["inspected"] is True),
                "not_inspected": sum(1 for r in rows if r["inspected"] is not True)}

    def snapshot(self) -> Dict[str, Any]:
        self._need()
        import hashlib
        from agentic_core.migration import staging
        refs = sorted(r["source_ref"] for r in staging.zone_records(self.mandate_id, "raw"))
        self._snapshot = "snap-" + hashlib.sha256("\n".join(refs).encode("utf-8")).hexdigest()[:16]
        self._position = 0
        return {"snapshot": self._snapshot, "records": len(refs)}

    def read_batch(self, size: int = 500, after: Optional[int] = None) -> Dict[str, Any]:
        self._need()
        from agentic_core.migration import staging
        size = max(1, min(int(size), BATCH_MOST))
        start = self._position if after is None else int(after)
        rows = sorted(staging.zone_records(self.mandate_id, "raw"), key=lambda r: r["source_ref"])
        out = rows[start:start + size]
        self._position = start + len(out)
        return {"snapshot": self._snapshot, "records": out, "next": self._position if out else None}

    def read_attachment(self, source_ref: str, index: int, most: int = 10 * 1024 * 1024) -> bytes:
        self._need()
        from agentic_core.migration import staging
        path, message = staging.file_of_ref(self.mandate_id, source_ref)
        if SC.ext_of(path.name) not in (".eml", ".mbox"):
            raise C.Refused("only a message has attachments", 404)
        return _attachment(path, message, int(index), int(most))

    def read_changes(self, *_: Any, **__: Any) -> Any:
        raise C.Refused("a file source reads snapshots only; it declares no incremental reading")

    def checkpoint(self) -> Dict[str, Any]:
        return {"snapshot": self._snapshot, "position": self._position}

    def health(self) -> Dict[str, Any]:
        a = self.authorise()
        return {"ok": bool(a.get("allowed")), "why": a.get("why"), "said": C.NO_ANTIVIRUS}

    def revoke(self) -> Dict[str, Any]:
        self._revoked = True
        return {"revoked": True}

    def close(self) -> None:
        self._snapshot = None
        self._position = 0


def open_source(mandate_id: str) -> FileSource:
    src = FileSource(mandate_id)
    C.admit(src)
    return src


def kinds_read() -> List[str]:
    return sorted(e for exts in READERS.values() for e in exts)
