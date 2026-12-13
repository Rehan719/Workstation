"""W3015 (OS-06, P15.17; merged round G25) - THE DOCLING ADAPTER: the one ingestion path's second adapter, loaded by
file path only by agentic_core/lab/_ext_child.py in Docling's own worker environment (locks/worker/docling.txt), under
the sandbox block with the network none. It is never imported by the product (the worker-only finder refuses
`docling`), and the product's lock and image never hold Docling.

NO DOWNLOAD AT FIRST USE (P15.17 ACCEPT 1). Before Docling is imported this sets every offline flag its libraries read
(OFFLINE_FLAGS), points its model cache at the layout files the Owner placed (WS_EXT_DATA, the environment's own data
folder, read-only to this process) and refuses when that folder holds no layout files: "the layout files are not on
this machine; nothing is downloaded". It checks the disk it writes to (DISK_NEED_BYTES free in its work folder) before
it converts. Docling is asked for CPU only, the layout model only: no OCR and no table-structure model. Whatever Docling
would try to fetch the block refuses (no connection, bind, datagram or name lookup).

handle({document, limits}) reads the document from the work folder (the parent wrote it there) and answers
{pages: [{page, text}], adapter: "docling", offline: OFFLINE_FLAGS}. The standard library only at module level."""
import os
import shutil

OFFLINE_FLAGS = {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1",
                 "HF_HUB_DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1"}
DISK_NEED_BYTES = 512 * 1024 * 1024
NO_LAYOUT = "the layout files are not on this machine; nothing is downloaded"
NO_DISK = "not enough free disk in the work folder for a conversion (a pre-flight before anything is read)"


def _offline(layout):
    os.environ.update(OFFLINE_FLAGS)
    os.environ["HF_HOME"] = layout
    os.environ["HF_HUB_CACHE"] = layout
    os.environ["DOCLING_ARTIFACTS_PATH"] = layout


def _layout():
    folder = os.environ.get("WS_EXT_DATA") or ""
    if not folder or not os.path.isdir(folder):
        raise RuntimeError(NO_LAYOUT)
    try:
        held = [n for n in os.listdir(folder) if not n.startswith(".")]
    except OSError:
        held = []
    if not held:
        raise RuntimeError(NO_LAYOUT)
    return folder


def handle(request):
    layout = _layout()
    _offline(layout)                                   # every flag set BEFORE Docling is imported
    if shutil.disk_usage(os.getcwd()).free < DISK_NEED_BYTES:
        raise RuntimeError(NO_DISK)
    name = str(request.get("document") or "")
    if not name or os.path.basename(name) != name or not os.path.isfile(name) or os.path.islink(name):
        raise RuntimeError("the document is a plain file in the work folder")
    lim = request.get("limits") or {}
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption
    opts = PdfPipelineOptions(artifacts_path=layout)
    opts.do_ocr = False                                # the layout model only: no OCR
    opts.do_table_structure = False
    conv = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
    res = conv.convert(name, max_num_pages=int(lim.get("pages") or 500), max_file_size=int(lim.get("bytes") or 20 * 1024 * 1024))
    doc = res.document
    pages = []
    for n in sorted(getattr(doc, "pages", {}) or {}):
        pages.append({"page": int(n), "text": doc.export_to_markdown(page_no=int(n))})
    return {"pages": pages, "adapter": "docling", "offline": dict(OFFLINE_FLAGS), "layout_files": "the Owner's"}
