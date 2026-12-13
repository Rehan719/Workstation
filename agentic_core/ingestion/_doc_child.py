"""W2314 (merged round G25, SC08; P10.15 clause 2, P7.8) - THE DOCUMENT READER'S OWN PROCESS. Started only by
agentic_core/ingestion/documents.py (read_document, the plain adapter) as [python, -s, -B,
agentic_core/ingestion/_doc_child.py, <request.json>] through agentic_core/sandbox/contain.py (an environment built
from nothing, CPU and address-space limits, a wall-time timeout) with the sandbox block's settings and WS_SANDBOX_NET=none. No module imports this file; it imports
only the standard library and, after its checks, the reader (pypdf, or python-docx).

Before anything else it asserts the block is loaded (its sitecustomize is the one in WS_SANDBOX_BLOCK, the network is
none, and a listing of the live tree is refused): otherwise exit 3. It takes the tree and its own folder off sys.path,
reads the request (the document's path in its work folder and the limits), and writes one JSON answer line:
{ok: true, pages: [{page, text}], page_count, chars} or {ok: false, refused: <reason>}.

A PDF: refused when encrypted; refused when any object reached from the trailer names JavaScript (/JS, /JavaScript), an
embedded or attached file (/EmbeddedFile, /EmbeddedFiles, /FileAttachment), an action that starts or fetches anything
(/Launch, /GoToR, /GoToE, /SubmitForm, /ImportData), rich media or an XFA form; refused when objects nest deeper than
the depth limit or there are more of them than the object limit; refused past the page limit. Nothing in it is run,
rendered or followed. Text is read page by page with its page number, each page and the whole bounded."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
HERE = os.path.dirname(os.path.realpath(__file__))
EXIT_NO_BLOCK = 3
FORBIDDEN = {"/JS": "JavaScript", "/JavaScript": "JavaScript", "/EmbeddedFile": "an embedded file",
             "/EmbeddedFiles": "an embedded file", "/FileAttachment": "an attached file",
             "/Launch": "an action that starts a program", "/GoToR": "an action that opens another file",
             "/GoToE": "an action that opens an embedded file", "/SubmitForm": "an action that sends a form",
             "/ImportData": "an action that reads outside data", "/RichMedia": "rich media",
             "/XFA": "an XFA form (which may carry scripts)"}


def _block_loaded():
    block = os.environ.get("WS_SANDBOX_BLOCK") or ""
    if not block or (os.environ.get("WS_SANDBOX_NET") or "").strip().lower() != "none":
        return False
    sc = sys.modules.get("sitecustomize")
    where = os.path.realpath(getattr(sc, "__file__", "") or "")
    if not sc or os.path.dirname(where) != os.path.realpath(block):
        return False
    try:
        os.listdir(ROOT)                         # the live tree is denied: the hook must refuse this
    except PermissionError:
        return True
    except OSError:
        return False
    return False


class _Refuse(Exception):
    pass


def _walk_pdf(reader, depth_most, objects_most):
    """Every object reached from the trailer, once each, iteratively: a forbidden name (as a key or a name value) or a
    nesting past depth_most or more than objects_most objects is refused."""
    from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject, NameObject
    seen = set()
    stack = [(reader.trailer, 0)]
    count = 0
    while stack:
        obj, depth = stack.pop()
        if depth > depth_most:
            raise _Refuse(f"its objects nest deeper than {depth_most} levels")
        if isinstance(obj, IndirectObject):
            key = (obj.idnum, obj.generation)
            if key in seen:
                continue
            seen.add(key)
            try:
                obj = obj.get_object()
            except Exception as e:                       # noqa: BLE001 - an object not read is a refusal
                raise _Refuse(f"an object could not be read ({e.__class__.__name__})")
        count += 1
        if count > objects_most:
            raise _Refuse(f"it holds more than {objects_most:,} objects")
        if isinstance(obj, NameObject) and str(obj) in FORBIDDEN:
            raise _Refuse(f"it carries {FORBIDDEN[str(obj)]}")
        if isinstance(obj, DictionaryObject):
            for k, v in list(obj.items()):
                if str(k) in FORBIDDEN:
                    raise _Refuse(f"it carries {FORBIDDEN[str(k)]}")
                stack.append((v, depth + 1))
        elif isinstance(obj, ArrayObject):
            for v in obj:
                stack.append((v, depth + 1))


def _pdf(path, lim):
    from pypdf import PdfReader
    reader = PdfReader(path, strict=False)
    if reader.is_encrypted:
        raise _Refuse("it is encrypted")
    _walk_pdf(reader, int(lim["depth"]), int(lim["objects"]))
    n = len(reader.pages)
    if n > int(lim["pages"]):
        raise _Refuse(f"it has {n} pages, more than the limit of {lim['pages']}")
    pages, total = [], 0
    for i, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "")[:int(lim["page_chars"])]
        total += len(text)
        if total > int(lim["chars"]):
            raise _Refuse(f"its text is longer than {lim['chars']:,} characters")
        pages.append({"page": i, "text": text})
    return pages


def _docx(path, lim):
    import docx                                          # python-docx; the parent checked the archive first
    d = docx.Document(path)
    text = "\n".join(p.text for p in d.paragraphs)
    if len(text) > int(lim["chars"]):
        raise _Refuse(f"its text is longer than {lim['chars']:,} characters")
    return [{"page": None, "text": text}]


def main(argv):
    if not _block_loaded():
        sys.stderr.write("document reader: refused: the sandbox block is not loaded with the network none\n")
        sys.stderr.flush()
        os._exit(EXIT_NO_BLOCK)
    sys.path[:] = [p for p in sys.path if p and os.path.realpath(p) not in (ROOT, HERE)]
    try:
        with open(argv[1], "rb") as f:
            req = json.loads(f.read(65536).decode("utf-8"))
        lim = req["limits"]
        pages = _pdf(req["path"], lim) if req["kind"] == "pdf" else _docx(req["path"], lim)
        ans = {"ok": True, "pages": pages, "page_count": len(pages), "chars": sum(len(p["text"]) for p in pages)}
    except _Refuse as r:
        ans = {"ok": False, "refused": str(r)}
    except MemoryError:
        ans = {"ok": False, "refused": "it needed more memory than the reader's ceiling", "limit": "memory"}
    except Exception as e:                               # noqa: BLE001 - the reader's failure, said by its kind
        ans = {"ok": False, "refused": f"the reader could not read it ({e.__class__.__name__})"}
    sys.stdout.write(json.dumps(ans, ensure_ascii=True, separators=(",", ":")) + "\n")
    sys.stdout.flush()


if __name__ == "__main__":
    main(sys.argv)
