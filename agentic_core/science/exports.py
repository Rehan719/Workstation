"""W2321 (merged round G25, SC11; P10.23 clauses 1-5) - SCIENCE OUTPUTS LEAVE AS FILES THE PERSON TAKES, EACH READ BACK,
NONE CLAIMING PEER REVIEW, AUTHORSHIP OR AN EXPERIMENT.

export(owner, vsb, record_id, fmt, style) renders ONE of the caller's own records as a file for them alone (another
account's id, or another entity's, is answered as one that names nothing): a dossier (dos-, its latest version), a
review's latest deliverable (rev-), an enquiry (enq-), a computation (run-) or a library collection (col-). The route
is the deliverables' (GET /api/v1/deliverables/science/{record_id}/export: api/deliverables.py), so a Science record
leaves the way every deliverable does; nothing is sent anywhere, and nothing is kept of the file.

FORMATS (FORMATS): md, txt, html and json; csv (the record's tables: a dossier's foundations and evidence, a review's
extraction and flow, an enquiry's verified list, a run's manifest; a cell that a spreadsheet would read as a formula is
written with a leading apostrophe); bibtex and ris (bib.py, the library's own writer: an imported entry whole); pdf
(fpdf2), docx (python-docx), pptx (python-pptx) and xlsx (openpyxl), each live where its pinned library imports.
EVERY FILE carries the what_this_is block (WHAT_THIS_IS_SAID), the evidence cutoff and the version, and is READ BACK
by its own library before it is answered (read_back): a file whose read-back text lacks any of the three, or that
says it was peer reviewed, published or authored by anyone, or reports an experiment (CLAIMS), is refused, never
answered. A record's own bibliographic words (a title, a venue, an author, a quoted span) are not the export's claims
and are set aside before that reading; everything else is read, a person's own sections and a model's sentences too.

CITATIONS (docs/SCIENCE_CITATION_STYLES.json: author-date and numeric) are rendered from the records only: a
reference names only a source HELD in the caller's own store (an id that is not is refused, never invented), each field
as recorded, a missing one left out. G05's screen reads all the text an export draws (surface "export"; it fails
closed: held while not configured)."""
from __future__ import annotations

import csv
import html as _html
import io
import json
import pathlib
import re
import time
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.science import evidence, hazard

ROOT = pathlib.Path(__file__).resolve().parents[2]
STYLES_FILE = ROOT / "docs" / "SCIENCE_CITATION_STYLES.json"
FORMATS = ("md", "txt", "html", "json", "csv", "bibtex", "ris", "pdf", "docx", "pptx", "xlsx")
MEDIA = {"md": ("text/markdown; charset=utf-8", "md"), "txt": ("text/plain; charset=utf-8", "txt"),
         "html": ("text/html; charset=utf-8", "html"), "json": ("application/json", "json"),
         "csv": ("text/csv; charset=utf-8", "csv"), "bibtex": ("application/x-bibtex; charset=utf-8", "bib"),
         "ris": ("application/x-research-info-systems; charset=utf-8", "ris"), "pdf": ("application/pdf", "pdf"),
         "docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"),
         "pptx": ("application/vnd.openxmlformats-officedocument.presentationml.presentation", "pptx"),
         "xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx")}
KINDS = {"dos": "dossier", "rev": "review", "enq": "enquiry", "run": "run", "col": "collection"}
WHAT_THIS_IS_SAID = ("What this is: {what}. This file was made from your own records on this platform at your request "
                     "and is yours alone; no one has reviewed it, and it claims no review, authorship or experiment.")
CLAIMS = (("peer review", re.compile(r"peer[\s\-‐‑]*review", re.I)),
          ("published", re.compile(r"\bpublished\b", re.I)),
          ("authored by", re.compile(r"\bauthored\s+by\b", re.I)),
          ("an experiment reported", re.compile(
              r"\b(?:we|i|this platform|the platform|it|this (?:dossier|review|study))\s+(?:ran|conducted|performed|"
              r"carried\s+out|completed)\s+(?:an?\s+|the\s+)?(?:\w+\s+){0,2}(?:experiment|trial|laboratory\s+study)",
              re.I)),
          ("experimental results", re.compile(r"\bexperimental\s+(?:results?|data|findings)\b", re.I)))
CSV_FORMULA = ("=", "+", "-", "@", "\t", "\r")


class Refused(evidence.Refused):
    def __init__(self, detail: str):
        super().__init__("export", detail)


def styles() -> List[Dict[str, Any]]:
    return list(json.loads(STYLES_FILE.read_text(encoding="utf-8"))["styles"])


def _style(sid: str) -> Dict[str, Any]:
    for s in styles():
        if s["id"] == sid:
            return s
    raise Refused(f"the citation style is one of {', '.join(s['id'] for s in styles())}")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ── citations from the records only ────────────────────────────────────────────────────────────────────────────────
def _val(src, k):
    v = src.get(k)
    return v.get("value") if isinstance(v, dict) else None


def _authors(src) -> List[str]:
    a = _val(src, "authors")
    names = [x if isinstance(x, str) else str((x or {}).get("name") or (x or {}).get("family") or "")
             for x in (a if isinstance(a, list) else [])]
    return [n.strip() for n in names if n and n.strip()]


def _year(src) -> Optional[str]:
    for kind in ("published_print", "published_online", "posted"):
        d = (src.get("dates") or {}).get(kind)
        if isinstance(d, dict) and isinstance(d.get("value"), str) and d["value"][:4].isdigit():
            return d["value"][:4]
    return None


def cite(doc: Dict[str, Any], source_ids: List[str], style_id: str, scope) -> List[Dict[str, Any]]:
    """The references of SOURCE_IDS in a declared style, from the records only. An id that is not a source held in the
    caller's store (in the scope) is refused: no citation is invented."""
    st = _style(style_id)
    rows = []
    for sid in source_ids:
        src = evidence.find(doc, "source", sid, scope)
        names = _authors(src)
        who = ", ".join(names[:6]) + (" et al." if len(names) > 6 else "") if names else "no author recorded"
        ids = src.get("ids") or {}
        ident = f"doi:{ids['doi']}" if ids.get("doi") else f"PMID {ids['pmid']}" if ids.get("pmid") else ""
        rows.append({"source_id": sid, "authors": who, "first": (names[0].split(",")[0].split()[-1] if names else
                                                                 "no author recorded"),
                     "et_al": " et al." if len(names) > 1 else "", "year": _year(src) or "n.d.",
                     "title": _val(src, "title") or "untitled", "venue": _val(src, "venue") or "",
                     "ident": ident})
    if st["id"] == "author-date":
        rows.sort(key=lambda r: (r["first"].lower(), r["year"]))
    out = []
    for n, r in enumerate(rows, start=1):
        if st["id"] == "author-date":
            text = f"{r['authors']} ({r['year']}). {r['title']}." + (f" {r['venue']}." if r["venue"] else "") + \
                   (f" {r['ident']}" if r["ident"] else "")
            in_text = f"({r['first']}{r['et_al']}, {r['year']})"
        else:
            text = f"[{n}] {r['authors']}. {r['title']}." + (f" {r['venue']};" if r["venue"] else "") + \
                   f" {r['year']}." + (f" {r['ident']}" if r["ident"] else "")
            in_text = f"[{n}]"
        out.append({"source_id": r["source_id"], "reference": text.strip(), "in_text": in_text})
    return out


# ── each record as one document model ──────────────────────────────────────────────────────────────────────────────
def _table(columns, rows) -> Dict[str, Any]:
    return {"columns": list(columns), "rows": [["" if c is None else str(c) for c in r] for r in rows]}


def _model_dossier(owner_id, scope, rid, doc) -> Dict[str, Any]:
    from agentic_core.science import dossier
    rec = dossier.get(owner_id, scope, rid)
    v = rec["versions"][-1]
    p = v["parts"]
    secs = []
    summ = p["executive_summary"]
    secs.append({"heading": "Executive summary",
                 "lines": [f"{s['sentence']} [{', '.join(s['cites'])}]" for s in summ["sentences"]] +
                          [f"Withheld: {s['sentence']} ({s['why']})" for s in summ["withheld"]] + [summ["said"]]})
    secs.append({"heading": "Foundations", "lines": [f"{f['source_id']}: {f['title'] or 'untitled'}"
                                                     + (f" ({f['year']})" if f["year"] else "") for f in p["foundations"]]})
    land = p["landscape"]
    secs.append({"heading": "Landscape", "lines": [land["said"]] +
                 [f"year {k}: {n}" for k, n in land["by_year"].items()] +
                 [f"venue {k}: {n}" for k, n in land["by_venue"].items()]})
    secs.append({"heading": "Evidence", "lines": [p["evidence"]["said"]] +
                 [f"{c['claim_id']}: {c['text']} (evidence type {c['evidence_type']})" for c in p["evidence"]["claims"]]})
    secs.append({"heading": "Mathematics and computation", "lines": [p["mathematics_and_computation"]["said"]] +
                 list(p["mathematics_and_computation"]["run_ids"])})
    rd = p["rd_opportunities"]
    secs.append({"heading": "R&D opportunities", "lines": [rd["said"]] + list(rd.get("suggestions") or [])})
    secs.append({"heading": "Translation", "lines": [f"{t['section'].replace('_', ' ')}: {t['said']}. {t['assessment']}."
                                                     for t in p["translation"]]})
    r = p["records"]
    secs.append({"heading": "Records", "lines": [f"enquiry {e['id']} (retrieval {e['retrieval_id']})" for e in
                                                 r["enquiries"]] + [f"review {x['id']} version {x['version']}" for x in
                                                                    r["reviews"]] +
                 [f"collection {c['id']}" for c in r["collections"]] + [f"run {x}" for x in r["run_ids"]] +
                 [f"dossier {rec['id']} version {v['version']}, digest {v['digest']}"]})
    tables = {"foundations": _table(("source_id", "title", "venue", "year", "doi", "pmid"),
                                    [(f["source_id"], f["title"], f["venue"], f["year"], f["ids"].get("doi"),
                                      f["ids"].get("pmid")) for f in p["foundations"]]),
              "evidence": _table(("claim_id", "claim", "kind", "evidence_type", "levels"),
                                 [(c["claim_id"], c["text"], c["kind"], c["evidence_type"],
                                   "; ".join(f"{k}: {v if isinstance(v, str) else (v or {}).get('value')}"
                                             for k, v in (c["verification"] or {}).items()))
                                  for c in p["evidence"]["claims"]])}
    return {"title": rec["title"], "kind": "dossier", "what": v["what_this_is"], "cutoff": v["evidence_cutoff"],
            "version": f"dossier {rec['id']} version {v['version']}", "sections": secs, "source_ids": v["source_ids"],
            "tables": tables, "record_words": [c["text"] for c in p["evidence"]["claims"]]}


def _model_review(owner_id, scope, rid, doc) -> Dict[str, Any]:
    from agentic_core.science import review
    r = review._find(doc, rid, doc.get("owner_id"), scope, owner_only=True)
    v = review._latest(r)
    if not v.get("deliverables"):
        raise Refused("this review has no deliverable yet: make one first (make_deliverable)")
    d = review.read_deliverable(doc.get("owner_id"), rid, len(v["deliverables"]), review.person(doc.get("owner_id")))
    secs = []
    for s in d["sections"]:
        body = s["body"]
        lines = [body] if isinstance(body, str) else [json.dumps(body, ensure_ascii=False, sort_keys=True)]
        secs.append({"heading": f"{s['number']}. {s['section']}", "lines": lines})
    ext = []
    for sid, vals in sorted((v.get("extraction") or {}).items()):
        for field, x in sorted((vals or {}).items()):
            ext.append((sid, field, (x or {}).get("value"), (x or {}).get("span_id"), (x or {}).get("quote")))
    fl = d["flow"]
    flow_rows = [(part, k, n) for part in ("identification", "screening", "included")
                 for k, n in (fl.get(part) or {}).items() if not isinstance(n, dict)]
    cut = [str(x.get("evidence_cutoff") or "") for x in v.get("retrievals") or [] if x.get("evidence_cutoff")]
    included = [sid for sid in v.get("records") or {} if review.final(v, sid).get("decision") == "include"]
    return {"title": r.get("title") or "review", "kind": "review",
            "what": f"a {d['label']}'s deliverable, drawn from its run's records ({d['sections_from']})",
            "cutoff": max(cut) if cut else "no retrieval attached", "source_ids": included,
            "version": f"review {rid} version {d['review_version']}, deliverable {d['deliverable_version']}",
            "sections": secs, "tables": {"extraction": _table(("record", "field", "value", "span", "quote"), ext),
                                         "flow": _table(("part", "count", "number"), flow_rows)},
            "record_words": [q for *_x, q in ext if q]}


def _model_enquiry(owner_id, scope, rid, doc) -> Dict[str, Any]:
    from agentic_core.science import enquiry
    e = enquiry.get(owner_id, scope, rid)
    a = e.get("answer") or {}
    syn = a.get("synthesis") or {}
    ver = a.get("verified") or []
    secs = [{"heading": "Question", "lines": [e["question"], f"mode: {e['mode']}"]},
            {"heading": "Verified list", "lines": [f"{x['source_id']}: {x.get('title') or 'untitled'} - "
                                                   + "; ".join(x.get("words") or []) for x in ver]},
            {"heading": "Synthesis", "lines": [s["sentence"] for s in syn.get("sentences") or []] +
             [f"Withheld: {s['sentence']} ({s['why']})" for s in syn.get("withheld") or []] + [str(syn.get("said"))]},
            {"heading": "Stages", "lines": [f"{s['stage']}: {s['outcome']}" for s in e.get("stages") or []
                                            if isinstance(s, dict) and s.get("stage")]}]
    ret = (doc.get("retrievals") or {}).get(e.get("retrieval_id")) or {}
    return {"title": e["question"][:120], "kind": "enquiry", "what": "an enquiry's verified list and its synthesis, "
            "each sentence citing a held span or withheld", "cutoff": ret.get("evidence_cutoff") or "not recorded",
            "version": f"enquiry {rid} (an enquiry is kept as it was made)", "sections": secs,
            "source_ids": [x["source_id"] for x in ver],
            "tables": {"verified": _table(("source_id", "title", "levels"),
                                          [(x["source_id"], x.get("title"), "; ".join(x.get("words") or []))
                                           for x in ver])}, "record_words": [x.get("title") or "" for x in ver]}


def _model_run(owner_id, scope, rid, doc) -> Dict[str, Any]:
    from agentic_core.science import runs
    r = runs.get(owner_id, scope, rid)
    flat = []

    def walk(prefix, x):
        if isinstance(x, dict):
            for k, v in sorted(x.items()):
                walk(f"{prefix}.{k}" if prefix else str(k), v)
        elif isinstance(x, list):
            flat.append((prefix, json.dumps(x, ensure_ascii=False)[:2000]))
        else:
            flat.append((prefix, "" if x is None else str(x)[:2000]))
    walk("", {k: v for k, v in r.items() if k not in ("request",)})
    return {"title": f"computation {rid}", "kind": "run",
            "what": "a computation's manifest as it was recorded: computed on this platform, not an experiment",
            "cutoff": "not applicable: a computation reads no literature", "version": f"run {rid}",
            "sections": [{"heading": "Manifest", "lines": [f"{k}: {v}" for k, v in flat]}], "source_ids": [],
            "tables": {"manifest": _table(("field", "value"), flat)}, "record_words": []}


def _model_collection(owner_id, scope, rid, doc) -> Dict[str, Any]:
    from agentic_core.science import library
    col = library.collection(owner_id, scope, rid)
    srcs = doc.get("sources") or {}
    retrieved = [((srcs.get(s) or {}).get("dates") or {}).get("retrieved", {}).get("value") for s in col["source_ids"]]
    retrieved = [x for x in retrieved if isinstance(x, str)]
    return {"title": col["name"], "kind": "collection", "what": "a library collection's references, as recorded",
            "cutoff": max(retrieved) if retrieved else "no retrieval: entered or uploaded by the person",
            "version": f"collection {rid} version {len(col.get('versions') or []) + 1}",
            "sections": [], "source_ids": list(col["source_ids"]), "tables": {}, "record_words": []}


_BUILDERS = {"dossier": _model_dossier, "review": _model_review, "enquiry": _model_enquiry, "run": _model_run,
             "collection": _model_collection}


def kind_of(record_id: Any) -> str:
    if not isinstance(record_id, str) or not re.fullmatch(r"(dos|rev|enq|run|col)-[0-9a-f]{16}", record_id):
        raise evidence.Unknown("record")
    return KINDS[record_id[:3]]


def model(owner_id, vsb_id, record_id: str, style_id: str = "author-date") -> Dict[str, Any]:
    """The document model of one of the caller's records: title, what this is, cutoff, version, sections, tables and
    its references (cite: held sources only)."""
    kind = kind_of(record_id)
    scope = evidence.check_scope(owner_id, vsb_id) if vsb_id is not None else evidence.ANY
    doc = evidence.read(owner_id)
    m = _BUILDERS[kind](owner_id, scope, record_id, doc)
    m["references"] = cite(doc, m["source_ids"], style_id, scope)
    m["style"] = style_id
    srcs = doc.get("sources") or {}
    words = list(m.get("record_words") or [])
    for sid in m["source_ids"]:
        s = srcs.get(sid) or {}
        words += [x for x in (_val(s, "title"), _val(s, "venue"), _val(s, "publisher")) if isinstance(x, str)]
        words += _authors(s)
    words += [r["reference"] for r in m["references"]]
    m["record_words"] = [w for w in words if isinstance(w, str) and len(w.strip()) >= 3]
    m["header"] = [WHAT_THIS_IS_SAID.format(what=m["what"]), f"Evidence cutoff: {m['cutoff']}",
                   f"Version: {m['version']}", f"Exported: {_now()}"]
    return m


# ── the renderers ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _lines(m) -> List[Tuple[str, str]]:
    """(kind, text) in reading order: title, header, sections, references."""
    out = [("title", m["title"])] + [("header", h) for h in m["header"]]
    for s in m["sections"]:
        out.append(("heading", s["heading"]))
        out += [("line", str(x)) for x in s["lines"]]
    if m["references"]:
        out.append(("heading", f"References ({m['style']})"))
        out += [("line", r["reference"]) for r in m["references"]]
    return out


def _xml_safe(s: str) -> str:
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(s or ""))


def _latin1(s: str) -> str:
    for k, v in {"—": "-", "–": "-", "’": "'", "‘": "'", "“": '"', "”": '"',
                 "…": "...", "→": "->", "•": "-", " ": " "}.items():
        s = s.replace(k, v)
    return s.encode("latin-1", "replace").decode("latin-1")


def _md(m) -> str:
    out = []
    for kind, t in _lines(m):
        out.append(f"# {t}\n" if kind == "title" else f"> {t}\n" if kind == "header" else f"\n## {t}\n" if
                   kind == "heading" else f"- {t}")
    return "\n".join(out) + "\n"


def _txt(m) -> str:
    out = []
    for kind, t in _lines(m):
        out.append(t.upper() if kind == "title" else f"\n{t}\n{'-' * min(len(t), 60)}" if kind == "heading" else t)
    return "\n".join(out) + "\n"


def _html_doc(m) -> str:
    body = []
    for kind, t in _lines(m):
        e = _html.escape(t)
        body.append(f"<h1>{e}</h1>" if kind == "title" else f"<p class=\"said\">{e}</p>" if kind == "header" else
                    f"<h2>{e}</h2>" if kind == "heading" else f"<p>{e}</p>")
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>" + _html.escape(m["title"]) +
            "</title><style>body{font-family:system-ui,sans-serif;max-width:48rem;margin:2rem auto;padding:0 1rem;"
            "color:#1f2933;background:#ffffff}.said{color:#52606d;font-style:italic}@media (prefers-color-scheme:"
            "dark){body{color:#e4e7eb;background:#111827}.said{color:#9aa5b1}}</style></head><body>" + "".join(body) +
            "</body></html>")


def _json_doc(m) -> str:
    return json.dumps({"header": m["header"], "what_this_is": m["header"][0], "evidence_cutoff": m["cutoff"],
                       "version": m["version"],
                       "exported": m["header"][3], "title": m["title"], "kind": m["kind"],
                       "sections": m["sections"], "tables": m["tables"], "references": m["references"],
                       "citation_style": m["style"]}, ensure_ascii=False, indent=1)


#  review 1 (G25): a spreadsheet reads past what leads a cell - openpyxl's own XML-safe pass (_xml_safe, after this) took a
#  leading control character off "\x01=HYPERLINK(...)" and stored the rest AS A FORMULA, and a spreadsheet trims a
#  leading space or control character before it reads "=". The first character that is not a space or a control
#  character decides, and the cell is made XML-safe before that reading for the xlsx file (_xcell).
_CELL_LEAD = "".join(chr(c) for c in range(0x20)) + " \u00a0\u2007\u202f\u3000\ufeff"


def _cell(x: str) -> str:
    x = str(x)
    return "'" + x if x[:1] in CSV_FORMULA or x.lstrip(_CELL_LEAD)[:1] in CSV_FORMULA + ("\uff1d", "\uff0b", "\uff0d",
                                                                                        "\uff20") else x


def _xcell(x: str) -> str:
    """An xlsx cell: made XML-safe FIRST, then written as text when it would read as a formula."""
    return _cell(_xml_safe(x))


def _csv(m, table: Optional[str]) -> str:
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    for h in m["header"][:3]:
        w.writerow([_cell("# " + h)])
    name = table or next(iter(m["tables"]), None)
    if name is None:
        rows = [("reference", "source_id")] + [(r["reference"], r["source_id"]) for r in m["references"]]
        for r in rows:
            w.writerow([_cell(c) for c in r])
        return buf.getvalue()
    if name not in m["tables"]:
        raise Refused(f"the table is one of {', '.join(m['tables'])}")
    t = m["tables"][name]
    w.writerow([_cell(c) for c in t["columns"]])
    for r in t["rows"]:
        w.writerow([_cell(c) for c in r])
    return buf.getvalue()


def _bib_entries(owner_id, vsb_id, m, fmt) -> List[Dict[str, Any]]:
    from agentic_core.science import library
    return library.entries(owner_id, vsb_id if vsb_id is not None else evidence.ANY, m["source_ids"], fmt)


def _pdf(m) -> bytes:
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(20, 18, 20)
    pdf.add_page()
    size = {"title": ("B", 16), "header": ("I", 9), "heading": ("B", 12), "line": ("", 10)}
    for kind, t in _lines(m):
        st, sz = size[kind]
        pdf.set_font("Helvetica", st, sz)
        pdf.multi_cell(0, 5 if kind != "title" else 8, _latin1(t), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    return bytes(pdf.output())


def _docx(m) -> bytes:
    from docx import Document
    d = Document()
    for kind, t in _lines(m):
        if kind == "title":
            d.add_heading(_xml_safe(t), level=0)
        elif kind == "heading":
            d.add_heading(_xml_safe(t), level=1)
        else:
            p = d.add_paragraph(_xml_safe(t))
            if kind == "header" and p.runs:
                p.runs[0].italic = True
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _pptx(m) -> bytes:
    from pptx import Presentation
    prs = Presentation()
    s = prs.slides.add_slide(prs.slide_layouts[0])
    s.shapes.title.text = _xml_safe(m["title"])[:200]
    s.placeholders[1].text = _xml_safe("\n".join(m["header"][:3]))
    groups: List[Tuple[str, List[str]]] = []
    for kind, t in _lines(m)[1 + len(m["header"]):]:
        if kind == "heading":
            groups.append((t, []))
        elif groups:
            groups[-1][1].append(t)
    for head, lines in groups:
        for i in range(0, max(len(lines), 1), 10):
            sl = prs.slides.add_slide(prs.slide_layouts[1])
            sl.shapes.title.text = _xml_safe(head)[:140]
            tf = sl.placeholders[1].text_frame
            tf.clear()
            for j, line in enumerate(lines[i:i + 10]):
                p = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
                p.text = _xml_safe(line)
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def _xlsx(m) -> bytes:
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "About"
    for i, h in enumerate([m["title"]] + m["header"], start=1):
        ws.cell(i, 1, _xcell(h))
    for kind, t in _lines(m)[1 + len(m["header"]):]:
        ws.append([_xcell(t) if kind != "heading" else _xcell("## " + t)])
    for name, t in m["tables"].items():
        sh = wb.create_sheet(re.sub(r"[^A-Za-z0-9 _-]", "", name)[:30] or "table")
        sh.append([_xcell(c) for c in t["columns"]])
        for r in t["rows"]:
            sh.append([_xcell(c) for c in r])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def render(m, fmt: str, *, owner_id=None, vsb_id=None, table: Optional[str] = None) -> bytes:
    if fmt not in FORMATS:
        raise Refused(f"the format is one of {', '.join(FORMATS)}")
    if fmt == "md":
        return _md(m).encode("utf-8")
    if fmt == "txt":
        return _txt(m).encode("utf-8")
    if fmt == "html":
        return _html_doc(m).encode("utf-8")
    if fmt == "json":
        return _json_doc(m).encode("utf-8")
    if fmt == "csv":
        return _csv(m, table).encode("utf-8")
    if fmt in ("bibtex", "ris"):
        from agentic_core.science import bib
        ents = _bib_entries(owner_id, vsb_id, m, fmt)
        note = " ".join(m["header"][:3])
        return (bib.write_bibtex(ents, comments=m["header"][:3]) if fmt == "bibtex" else
                bib.write_ris(ents, note=note) if ents else
                bib.write_ris([{"type": "GEN", "fields": [["TI", m["title"]]]}], note=note)).encode("utf-8")
    return {"pdf": _pdf, "docx": _docx, "pptx": _pptx, "xlsx": _xlsx}[fmt](m)


# ── read back, by each format's own library ──────────────────────────────────────────────────────────────────────────
class _Text(__import__("html.parser", fromlist=["HTMLParser"]).HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: List[str] = []

    def handle_data(self, data):
        self.parts.append(data)


def read_back(data: bytes, fmt: str) -> str:
    """The text of a rendered file as its own library reads it."""
    if fmt in ("md", "txt"):
        return data.decode("utf-8")
    if fmt == "html":
        p = _Text()
        p.feed(data.decode("utf-8"))
        return " ".join(p.parts)
    if fmt == "json":
        out: List[str] = []

        def walk(x):
            if isinstance(x, str):
                out.append(x)
            elif isinstance(x, dict):
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(json.loads(data.decode("utf-8")))
        return "\n".join(out)
    if fmt == "csv":
        return "\n".join(" ".join(r) for r in csv.reader(io.StringIO(data.decode("utf-8"))))
    if fmt in ("bibtex", "ris"):
        from agentic_core.science import bib
        got = bib.parse_bibtex(data.decode("utf-8")) if fmt == "bibtex" else bib.parse_ris(data.decode("utf-8"))
        parts = [x["body"] for x in got.get("extras") or []]
        for e in got["entries"]:
            parts += [bib.unwrap(v) for _k, v in e["fields"]]
        return "\n".join(parts)
    if fmt == "pdf":
        from pypdf import PdfReader
        return "\n".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(data)).pages)
    if fmt == "docx":
        from docx import Document
        return "\n".join(p.text for p in Document(io.BytesIO(data)).paragraphs)
    if fmt == "pptx":
        from pptx import Presentation
        out = []
        for s in Presentation(io.BytesIO(data)).slides:
            for sh in s.shapes:
                if sh.has_text_frame:
                    out.append(sh.text_frame.text)
        return "\n".join(out)
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(data), read_only=True)
    return "\n".join(str(c) for ws in wb.worksheets for row in ws.iter_rows(values_only=True) for c in row
                     if c is not None)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", str(s)).strip()


def claims_in(text: str, record_words: List[str], fmt: str = "md") -> List[str]:
    """What a read-back file CLAIMS that no Science export may (CLAIMS), with the record's own bibliographic words set
    aside first (a title that names peer review is the record's, not the export's)."""
    t = _norm(text)
    for w in sorted({_norm(_latin1(x) if fmt == "pdf" else x) for x in record_words}, key=len, reverse=True):
        if w:
            t = t.replace(w, " ")
    return [name for name, rx in CLAIMS if rx.search(t)]


def checked(data: bytes, fmt: str, m) -> Dict[str, Any]:
    """The file read back: the what_this_is block, the cutoff and the version present, no claim. Refused otherwise."""
    try:
        text = read_back(data, fmt)
    except Exception as e:                               # noqa: BLE001 - a file its own library cannot read is refused
        raise Refused(f"the {fmt} file could not be read back by its own library ({e.__class__.__name__})") from None
    t = _norm(text)
    must = {"what this is": _norm(m["header"][0][:60]), "evidence cutoff": _norm(m["header"][1]),
            "version": _norm(m["header"][2])}
    if fmt == "pdf":
        must = {k: _norm(_latin1(v)) for k, v in must.items()}
    missing = [k for k, v in must.items() if v not in t]
    if missing:
        raise Refused(f"the {fmt} file read back lacks its {', '.join(missing)}: it is not answered")
    found = claims_in(text, m["record_words"], fmt)
    if found:
        raise Refused(f"the {fmt} file says what no Science export may ({', '.join(found)}): it is not answered")
    return {"read_back": True, "chars": len(text)}


def export(owner_id, vsb_id, record_id: str, fmt: str, *, style: str = "author-date",
           table: Optional[str] = None) -> Dict[str, Any]:
    """One of the caller's records as a file for them: screened (G05, fails closed), rendered, read back and checked."""
    if fmt not in FORMATS:
        raise Refused(f"the format is one of {', '.join(FORMATS)}")
    m = model(owner_id, vsb_id, record_id, style)
    words = [x for _k, x in _lines(m)] + [c for t in m["tables"].values() for r in [t["columns"]] + t["rows"]
                                         for c in r]
    entry_words: List[str] = []
    if fmt in ("bibtex", "ris"):                        # an imported entry's own words are the record's, as given
        from agentic_core.science import bib
        for e in _bib_entries(owner_id, vsb_id, m, fmt):
            for _k, v in e.get("fields") or []:
                if isinstance(v, str):
                    entry_words += [v, bib.unwrap(v)]
    #  review 1 (G25): a BibTeX or RIS file carries every field of an imported entry (an abstract, a note, a keyword),
    #  none of which is in the model's lines or tables, so the screen read them too: it reads every text the file holds
    s = hazard.screen(words + entry_words, "export")
    if s["outcome"] == "held":
        raise Refused(hazard.NOT_CONFIGURED)
    if s["outcome"] == "refused":
        raise Refused(s["said"])
    m["record_words"] += [w for w in entry_words[1::2] if len(w.strip()) >= 3]
    data = render(m, fmt, owner_id=owner_id, vsb_id=vsb_id, table=table)
    chk = checked(data, fmt, m)
    media, ext = MEDIA[fmt]
    name = re.sub(r"[^A-Za-z0-9_-]+", "-", f"{m['kind']}-{record_id}")[:80] + "." + ext
    return {"bytes": data, "media_type": media, "filename": name, "checked": chk, "cutoff": m["cutoff"],
            "version": m["version"]}
