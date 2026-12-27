"""W2314 (merged round G25, SC08; P10.15 clauses 1-6) - THE RESEARCH LIBRARY: A PERSON'S OWN COLLECTIONS, IMPORTS AND
NOTES, PRIVATE, VERSIONED AND DELETABLE.

WHERE IT IS KEPT. In the person's own Science store (agentic_core/science/evidence.py: the evidence file of their
account id, its map "library"), under that file's store_lock, in the scope it was made in (their own, or one of their
entities read now by the M17 rule): another account's id, or another entity's, is answered exactly as an id that names
nothing. A library's sources and the spans of an uploaded document are ordinary records of that store (sources and
spans), so its isolation and its erasure (the whole file, agentic_core/retention.py) are the store's. Nothing here is
shared, sent outside the platform, or given to any model outside the machine.

  collections  {id col-..., name, source_ids, versions: [{at, before}], ...}: groups of the person's sources (P10.3);
               a change keeps what it changed as a version.
  items        {source_id: {entry, origin, level_a, added_at}}: what an import brought with a source: its BibTeX or
               RIS entry WHOLE (every field as given, unknown ones too: bib.py), so a round trip keeps every field.
  documents    {id doc-..., source_id, filename, sha256, bytes, page_count, adapter, read_at}: a PDF read through the
               ONE ingestion path (agentic_core/ingestion/documents.py read_document: capped, archives, encryption, scripts
               and embedded files refused, parsed in a contained process with the network none). Its text is kept as
               the source's spans, one per page with its page number; THE FILE'S BYTES ARE NOT KEPT (only their sha256).
  notes        {id nte-..., span_id, source_id, text, versions}: a person's note or annotation bound to one span.

IMPORT (clause 1): BibTeX and RIS by the parser written here (bib.py: no network); a DOI or a PMID is recorded as
"entered by the person", its identity at level A NOT CHECKED (no lookup is made on import: nothing is sent) while
the Owner's retrieval setting is off. G63 (FU-2766, P10.15 clause 1 through P10.6): with it on (egress.retrieval_on,
read at the call), a DOI is looked up at Crossref and a PMID at Europe PMC, each only through the one egress gate
(egress.request: admission, the hold, the class person_entered, the rates); level A is judged by verify.level_a, and a
record that resolves the identifier is kept by the providers' keep (a re-retrieval of the entered source, with its
version) and the item carries level A's outcome. A provider not admitted is said, and nothing else is sent. DELETE
(clause 5): a source, a collection or everything, each answer saying what was removed and what remains."""
from __future__ import annotations

import copy
import re
import uuid
from typing import Any, Callable, Dict, List, Optional

from agentic_core.science import bib, evidence

IMPORT_MOST = 500
NAME_MOST = 200
NOTE_MOST = 5_000
LEVEL_A_SAID = "identity not checked: entered by the person; no lookup was made on import, so nothing was sent"
#  G63 (FU-2766): what the import says when the Owner's retrieval setting is on and the lookup went through the gate
LOOKUP_SAID = "looked up through the one scholarly gate (the Owner's retrieval setting is on): {said}"
UPLOAD_RIGHTS_BY = "the person who uploaded it (kept in their own library, private to them)"
BYTES_NOT_KEPT = ("the file's bytes are not kept: its text is kept page by page as this source's spans, with its "
                  "sha256, and only you (and your entity, when made in its scope) can read it")
PRIVATE_SAID = ("private to you (and to your entity when made in its scope): never shared, never sent outside the "
                "platform, never given to a model outside this machine")
_COL = re.compile(r"col-[0-9a-f]{16}")
_DOC = re.compile(r"doc-[0-9a-f]{16}")
_NOTE = re.compile(r"nte-[0-9a-f]{16}")


class Refused(evidence.Refused):
    def __init__(self, detail: str):
        super().__init__("library", detail)


def _lib(doc: Dict[str, Any]) -> Dict[str, Any]:
    lib = doc.setdefault("library", {})
    if not isinstance(lib, dict):
        raise evidence.Refused("store_shape", "the library in this file is not a map")
    for k in ("collections", "items", "documents", "notes"):
        lib.setdefault(k, {})
        if not isinstance(lib[k], dict):
            raise evidence.Refused("store_shape", f"the library's {k} are not a map")
    return lib


def _scope(owner_id, vsb_id):
    return evidence.check_scope(owner_id, vsb_id)


def _in_scope(rec: Any, scope) -> bool:
    return isinstance(rec, dict) and (scope is evidence.ANY or rec.get("vsb_id") == scope)


def _find(lib: Dict[str, Any], kind: str, rid: Any, scope) -> Dict[str, Any]:
    rx = {"collections": _COL, "documents": _DOC, "notes": _NOTE}[kind]
    what = {"collections": "collection", "documents": "document", "notes": "note"}[kind]
    if not isinstance(rid, str) or not rx.fullmatch(rid):
        raise evidence.Unknown(what)
    rec = lib[kind].get(rid)
    if not _in_scope(rec, scope):
        raise evidence.Unknown(what)
    return rec


def _item(lib, source_id, scope, entry, origin, at) -> None:
    lib["items"][source_id] = {"source_id": source_id, "vsb_id": scope, "entry": copy.deepcopy(entry),
                               "origin": origin, "level_a": LEVEL_A_SAID if origin == "entered_by_person" else None,
                               "added_at": at}


def _into(lib, col_id, scope, source_ids, at) -> None:
    if col_id is None:
        return
    col = _find(lib, "collections", col_id, scope)
    new = [s for s in source_ids if s not in col["source_ids"]]
    if new:
        col.setdefault("versions", []).append({"at": at, "before": {"source_ids": list(col["source_ids"])}})
        col["source_ids"] += new
        col["updated_at"] = at


# ── collections ──────────────────────────────────────────────────────────────────────────────────────────────────────
def create_collection(owner_id, vsb_id, name: str) -> Dict[str, Any]:
    if not isinstance(name, str) or not name.strip() or len(name) > NAME_MOST:
        raise Refused(f"a collection has a name of 1 to {NAME_MOST} characters")
    scope = _scope(owner_id, vsb_id)

    def change(doc):
        lib = _lib(doc)
        cid = f"col-{uuid.uuid4().hex[:16]}"
        at = evidence._now()
        lib["collections"][cid] = {"id": cid, "vsb_id": scope, "name": name.strip(), "source_ids": [],
                                   "versions": [], "created_at": at, "updated_at": at}
        return copy.deepcopy(lib["collections"][cid])
    return evidence.mutate(owner_id, change)


def change_collection(owner_id, vsb_id, col_id: str, *, name: Optional[str] = None, add: List[str] = (),
                      remove: List[str] = ()) -> Dict[str, Any]:
    """Rename, add sources (the caller's own, in the scope) or take sources out; what changed is kept as a version."""
    scope = _scope(owner_id, vsb_id)
    if name is not None and (not isinstance(name, str) or not name.strip() or len(name) > NAME_MOST):
        raise Refused(f"a collection has a name of 1 to {NAME_MOST} characters")

    def change(doc):
        lib = _lib(doc)
        col = _find(lib, "collections", col_id, scope)
        for sid in list(add or []):
            evidence.find(doc, "source", sid, col.get("vsb_id"))
        before = {"name": col["name"], "source_ids": list(col["source_ids"])}
        if name is not None:
            col["name"] = name.strip()
        col["source_ids"] = [s for s in col["source_ids"] if s not in set(remove or [])]
        col["source_ids"] += [s for s in (add or []) if s not in col["source_ids"]]
        if before != {"name": col["name"], "source_ids": col["source_ids"]}:
            col.setdefault("versions", []).append({"at": evidence._now(), "before": before})
            col["updated_at"] = evidence._now()
        return copy.deepcopy(col)
    return evidence.mutate(owner_id, change)


# ── import (clause 1) ────────────────────────────────────────────────────────────────────────────────────────────────
def import_text(owner_id, vsb_id, text: str, fmt: str, collection_id: Optional[str] = None) -> Dict[str, Any]:
    """BibTeX or RIS, read by bib.py (no network). Each entry becomes a source "entered by the person" (level A not
    checked) with its entry kept whole beside it; nothing is sent."""
    if fmt not in ("bibtex", "ris"):
        raise Refused("the format is bibtex or ris")
    parsed = bib.parse_bibtex(text) if fmt == "bibtex" else bib.parse_ris(text)
    entries = parsed["entries"]
    if not entries:
        raise Refused(f"no {fmt} entry was found in the text")
    if len(entries) > IMPORT_MOST:
        raise Refused(f"at most {IMPORT_MOST} entries are imported at once; the text holds {len(entries)}")
    scope = _scope(owner_id, vsb_id)
    if collection_id is not None:
        _find(_lib(copy.deepcopy(evidence.read(owner_id))), "collections", collection_id, scope)
    made, said = [], []
    for i, e in enumerate(entries, start=1):
        got = bib.as_source(e, evidence.normalise_doi)
        said += [f"entry {i} ({e.get('key') or e.get('type')}): {s}" for s in got["said"]]
        rec = got["record"]
        if not rec.get("title") and not any(rec["ids"].values()):
            said.append(f"entry {i} ({e.get('key') or e.get('type')}): no title and no id, so it was not imported")
            continue
        try:
            src = evidence.add_source(owner_id, scope, rec, "entered_by_person")
        except evidence.Refused as r:
            said.append(f"entry {i} ({e.get('key') or e.get('type')}): not imported: {r.detail}")
            continue
        made.append((src["id"], e))
    at = evidence._now()

    def change(doc):
        lib = _lib(doc)
        for sid, e in made:
            _item(lib, sid, scope, e, "entered_by_person", at)
        _into(lib, collection_id, scope, [sid for sid, _ in made], at)
        return [sid for sid, _ in made]
    ids = evidence.mutate(owner_id, change)
    return {"imported": len(ids), "source_ids": ids, "of": len(entries), "said": said, "level_a": LEVEL_A_SAID,
            "network": "nothing was sent: the text was read by the parser written here"}


def _provider_source(src: Dict[str, Any]) -> Dict[str, Any]:
    """A provider's record in the shape add_source takes (its own source fields only), as search._as_source shapes it;
    written here so the library imports nothing that reaches a model (the writers' census, test_g25)."""
    out = {k: copy.deepcopy(src[k]) for k in evidence.SOURCE_KEYS if k in src and src[k] is not None}
    if isinstance(out.get("ids"), dict):
        out["ids"] = {k: v for k, v in out["ids"].items() if k in evidence.ID_KEYS}
    return out


def _import_lookup(user: Any) -> Callable[[Dict[str, Any]], Dict[str, Any]]:
    """G63 (FU-2766): the lookup an import makes, only through the one gate: a DOI at Crossref (work_by_doi), else a
    PMID at Europe PMC (a search for the number; level_a resolves only a record carrying that PMID)."""
    def look(ref: Dict[str, Any]) -> Dict[str, Any]:
        if ref.get("doi"):
            from agentic_core.science.providers import crossref
            return crossref.by_doi(ref["doi"], user=user, data_class="person_entered")
        from agentic_core.science.providers import europepmc
        return europepmc.search({"query": str(ref["pmid"]), "rows": 25, "data_class": "person_entered"}, user=user)
    return look


def add_by_id(owner_id, vsb_id, *, doi: Optional[str] = None, pmid: Optional[str] = None,
              collection_id: Optional[str] = None, user: Any = None,
              lookup: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None) -> Dict[str, Any]:
    """A DOI or a PMID entered by the person: a source "entered by the person", level A not checked (no lookup) while
    retrieval is off. G63 (FU-2766): with the Owner's retrieval setting on, looked up through the one gate (LOOKUP
    stands in for the provider only in a guard); a resolving record is kept as a re-retrieval."""
    ids: Dict[str, Any] = {}
    if doi:
        ids["doi"] = doi
    if pmid:
        ids["pmid"] = str(pmid).strip()
    if not ids:
        raise Refused("a DOI or a PMID is given")
    scope = _scope(owner_id, vsb_id)
    src = evidence.add_source(owner_id, scope, {"ids": ids}, "entered_by_person")
    at = evidence._now()

    def change(doc):
        lib = _lib(doc)
        entry = bib.entry_from_source(src, f"ref{src['id'][4:12]}")
        _item(lib, src["id"], scope, entry, "entered_by_person", at)
        _into(lib, collection_id, scope, [src["id"]], at)
        return copy.deepcopy(lib["items"][src["id"]])
    item = evidence.mutate(owner_id, change)
    from agentic_core.science import egress
    if not egress.retrieval_on():
        return {"source": src, "item": item, "level_a": LEVEL_A_SAID, "sent": False}
    from agentic_core.science import verify
    lvl = verify.level_a({k: v for k, v in ids.items() if k in ("doi", "pmid")}, lookup=lookup or _import_lookup(user))
    rec = lvl.get("record")
    shown = None
    if lvl.get("outcome") == "resolved" and isinstance(rec, dict) and isinstance(rec.get("source"), dict):
        from agentic_core.science.providers import keep, not_keepable, shown_only
        who = not_keepable(rec)
        if who:                                          # G152 (FU-3013): Europe PMC's record is shown, never kept
            shown = shown_only(rec, who)
        else:
            src = keep(user, scope, {**rec, "source": _provider_source(rec["source"])})
    said = {k: lvl.get(k) for k in ("level", "outcome", "said", "basis") if k in lvl}

    def mark(doc):
        it = _lib(doc)["items"][src["id"]]
        it["level_a"] = {**said, "at": evidence._now()}
        return copy.deepcopy(it)
    item = evidence.mutate(owner_id, mark)
    return {"source": src, "item": item, "level_a": LOOKUP_SAID.format(said=lvl.get("said")), "sent": True,
            "lookup": said, **({"shown_record": shown} if shown else {})}


# ── a PDF through the one ingestion path (clause 2) ─────────────────────────────────────────────────────────────────
def upload(owner_id, vsb_id, data: bytes, filename: str, *, title: Optional[str] = None,
           collection_id: Optional[str] = None, read=None) -> Dict[str, Any]:
    """A PDF read through agentic_core/ingestion/documents.py read_document (refused with its reason: too large, too many
    pages, an archive, encrypted, a script or an embedded file); its pages kept as the source's spans with their page
    numbers; its bytes not kept. READ stands in for read_document only in a guard."""
    from agentic_core.ingestion import documents as ingest
    from agentic_core.ingestion.api import display_name
    scope = _scope(owner_id, vsb_id)
    if collection_id is not None:
        _find(_lib(copy.deepcopy(evidence.read(owner_id))), "collections", collection_id, scope)
    shown = display_name(filename)
    kind = ingest.sniff(data, shown)
    if kind != "pdf":
        raise ingest.DocRefused("kind", "the library takes a PDF")
    got = (read or ingest.read_document)(data, shown)
    t = (title or "").strip()[:NAME_MOST] or shown
    src = evidence.add_source(owner_id, scope, {"title": t, "rights": {"full_text_may_be_stored": True,
                                                                        "said_by": UPLOAD_RIGHTS_BY}}, "upload")
    pages = [{"where": {"kind": "upload", "page": p["page"]}, "text": p["text"]} for p in got["pages"]
             if isinstance(p.get("page"), int) and (p.get("text") or "").strip()]
    spans = evidence.add_spans(owner_id, scope, src["id"], pages, "upload") if pages else []
    at = evidence._now()

    def change(doc):
        lib = _lib(doc)
        did = f"doc-{uuid.uuid4().hex[:16]}"
        lib["documents"][did] = {"id": did, "vsb_id": scope, "source_id": src["id"], "filename": shown,
                                 "sha256": got["sha256"], "bytes": got["bytes"], "page_count": got["page_count"],
                                 "pages_with_text": len(spans), "adapter": got["adapter"], "read_at": at,
                                 **({"fell_back": got["fell_back"]} if got.get("fell_back") else {}),     # G163 review
                                 "limits": got.get("limits"), "said": BYTES_NOT_KEPT, "rights": PRIVATE_SAID}
        entry = bib.entry_from_source(src, f"upload{did[4:12]}")
        _item(lib, src["id"], scope, entry, "upload", at)
        _into(lib, collection_id, scope, [src["id"]], at)
        return copy.deepcopy(lib["documents"][did])
    d = evidence.mutate(owner_id, change)
    return {"document": d, "source": src, "span_ids": [s["id"] for s in spans]}


# ── notes bound to a span (clause 3) ────────────────────────────────────────────────────────────────────────────────
def add_note(owner_id, vsb_id, span_id: str, text: str) -> Dict[str, Any]:
    if not isinstance(text, str) or not text.strip() or len(text) > NOTE_MOST:
        raise Refused(f"a note is the person's words, 1 to {NOTE_MOST} characters")
    scope = _scope(owner_id, vsb_id)

    def change(doc):
        span = evidence.find(doc, "span", span_id, scope)
        lib = _lib(doc)
        nid = f"nte-{uuid.uuid4().hex[:16]}"
        at = evidence._now()
        lib["notes"][nid] = {"id": nid, "vsb_id": span.get("vsb_id"), "span_id": span["id"],
                             "source_id": span["source_id"], "text": text.strip(), "by": doc.get("owner_id"),
                             "versions": [], "created_at": at, "updated_at": at}
        return copy.deepcopy(lib["notes"][nid])
    return evidence.mutate(owner_id, change)


def edit_note(owner_id, vsb_id, note_id: str, text: str) -> Dict[str, Any]:
    if not isinstance(text, str) or not text.strip() or len(text) > NOTE_MOST:
        raise Refused(f"a note is the person's words, 1 to {NOTE_MOST} characters")
    scope = _scope(owner_id, vsb_id)

    def change(doc):
        n = _find(_lib(doc), "notes", note_id, scope)
        if n["text"] != text.strip():
            n["versions"].append({"at": evidence._now(), "before": {"text": n["text"]}})
            n["text"] = text.strip()
            n["updated_at"] = evidence._now()
        return copy.deepcopy(n)
    return evidence.mutate(owner_id, change)


# ── reading ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def view(owner_id, vsb_id) -> Dict[str, Any]:
    """The caller's library in a scope (ANY: all of theirs): collections, items with their sources' titles, documents
    and notes. Never another account's."""
    scope = _scope(owner_id, vsb_id)
    doc = evidence.read(owner_id)
    lib = _lib(copy.deepcopy(doc))
    srcs = doc.get("sources") or {}

    def title(sid):
        return ((srcs.get(sid) or {}).get("title") or {}).get("value")
    items = []
    for sid, it in sorted(lib["items"].items()):
        if not _in_scope(it, scope) or sid not in srcs:
            continue
        s = srcs[sid]
        items.append({"source_id": sid, "title": title(sid), "ids": {k: v for k, v in (s.get("ids") or {}).items()
                                                                     if v and k != "provider_ids"},
                      "origin": it.get("origin"), "level_a": it.get("level_a"),
                      "entry_format": (it.get("entry") or {}).get("format"),
                      "fields_kept": len((it.get("entry") or {}).get("fields") or []), "added_at": it.get("added_at"),
                      "status": (s.get("status") or {}).get("state")})
    return {"collections": [copy.deepcopy(c) for c in lib["collections"].values() if _in_scope(c, scope)],
            "items": items,
            "documents": [copy.deepcopy(d) for d in lib["documents"].values() if _in_scope(d, scope)],
            "notes": [copy.deepcopy(n) for n in lib["notes"].values() if _in_scope(n, scope)],
            "limits": {"import_entries": IMPORT_MOST, "bib": bib.LIMITS}, "rights": PRIVATE_SAID,
            "level_a": LEVEL_A_SAID}


def entries(owner_id, vsb_id, source_ids: List[str], fmt: str) -> List[Dict[str, Any]]:
    """The entries of the caller's sources in FMT, for an export: an imported entry whole when it is in FMT (so a round
    trip keeps every field); else written from the source record."""
    scope = _scope(owner_id, vsb_id)
    doc = evidence.read(owner_id)
    lib = _lib(copy.deepcopy(doc))
    out = []
    for n, sid in enumerate(source_ids, start=1):
        src = evidence.find(doc, "source", sid, scope)
        it = lib["items"].get(sid) or {}
        e = it.get("entry")
        out.append(bib.convert(e, fmt, f"ref{n}") if isinstance(e, dict) else
                   bib.entry_from_source(src, f"ref{n}", fmt))
    return out


def collection(owner_id, vsb_id, col_id: str) -> Dict[str, Any]:
    scope = _scope(owner_id, vsb_id)
    return copy.deepcopy(_find(_lib(copy.deepcopy(evidence.read(owner_id))), "collections", col_id, scope))


# ── delete (clause 5): a source, a collection or everything, saying what remains ───────────────────────────────────
REMAINS_SOURCE = ("what remains: your enquiries, reviews and dossiers that named this source keep its id, and any "
                  "export you already took is yours; claims that linked to its spans are kept, their links to it removed")
REMAINS_COLLECTION = "what remains: the sources the collection held stay in your library; only the collection is removed"
REMAINS_ALL = ("what remains: your enquiries, reviews and dossiers, the claims you made, and the sources your searches "
               "kept that were never in your library (they go with your whole Science store when you are erased); "
               "every export you took is yours")


def _drop_source(doc: Dict[str, Any], lib: Dict[str, Any], sid: str) -> Dict[str, int]:
    spans = [k for k, s in doc["spans"].items() if isinstance(s, dict) and s.get("source_id") == sid]
    links = [k for k, x in doc["links"].items() if isinstance(x, dict) and x.get("span_id") in set(spans)]
    notes = [k for k, n in lib["notes"].items() if isinstance(n, dict) and (n.get("source_id") == sid
                                                                            or n.get("span_id") in set(spans))]
    docs = [k for k, d in lib["documents"].items() if isinstance(d, dict) and d.get("source_id") == sid]
    for k in spans:
        del doc["spans"][k]
    for k in links:
        del doc["links"][k]
    for k in notes:
        del lib["notes"][k]
    for k in docs:
        del lib["documents"][k]
    lib["items"].pop(sid, None)
    for col in lib["collections"].values():
        if sid in col.get("source_ids", []):
            col.setdefault("versions", []).append({"at": evidence._now(), "before": {"source_ids":
                                                                                     list(col["source_ids"])}})
            col["source_ids"] = [s for s in col["source_ids"] if s != sid]
    del doc["sources"][sid]
    return {"sources": 1, "spans": len(spans), "links": len(links), "notes": len(notes), "documents": len(docs)}


def source_name(doc: Dict[str, Any], sid: str) -> str:
    """The words the page shows for a library source (its title, else its first identifier, else its id): what a
    person types back to delete it (W1797's list, api/_irreversible.py)."""
    s = (doc.get("sources") or {}).get(sid) or {}
    title = (s.get("title") or {}).get("value")
    ids = [v for k, v in (s.get("ids") or {}).items() if v and k != "provider_ids"]
    return str(title or (ids[0] if ids else sid))


def delete_source(owner_id, vsb_id, source_id: str, ask: Optional[Callable[[str], None]] = None,
                  again: bool = False) -> Dict[str, Any]:
    """A source with its spans, documents and notes: this cannot be undone, so ASK (given the source's name, once the
    source is known to be the caller's) refuses unless it was typed back; a refusal writes nothing."""
    scope = _scope(owner_id, vsb_id)

    def change(doc):
        lib = _lib(doc)
        evidence.find(doc, "source", source_id, scope)
        if ask is not None:
            ask(source_name(doc, source_id))
        return _drop_source(doc, lib, source_id)
    return {"removed": evidence.mutate(owner_id, change, again), "what_remains": REMAINS_SOURCE}


def delete_collection(owner_id, vsb_id, col_id: str, ask: Optional[Callable[[str], None]] = None,
                      again: bool = False) -> Dict[str, Any]:
    """A collection and its kept versions (its sources stay): this cannot be undone, so ASK (given the collection's
    name, once it is known to be the caller's) refuses unless it was typed back; a refusal writes nothing."""
    scope = _scope(owner_id, vsb_id)

    def change(doc):
        lib = _lib(doc)
        rec = _find(lib, "collections", col_id, scope)
        if ask is not None:
            ask(str(rec.get("name") or ""))
        del lib["collections"][col_id]
        return {"collections": 1}
    return {"removed": evidence.mutate(owner_id, change, again), "what_remains": REMAINS_COLLECTION}


def delete_everything(owner_id, vsb_id) -> Dict[str, Any]:
    """Every source of the library (imported, entered or uploaded, or held in a collection) in the scope, with its spans,
    documents and notes, and every collection."""
    scope = _scope(owner_id, vsb_id)

    def change(doc):
        lib = _lib(doc)
        held = {sid for sid, it in lib["items"].items() if _in_scope(it, scope)}
        held |= {s for c in lib["collections"].values() if _in_scope(c, scope) for s in c.get("source_ids", [])}
        total = {"sources": 0, "spans": 0, "links": 0, "notes": 0, "documents": 0, "collections": 0}
        for sid in sorted(held):
            if _in_scope(doc["sources"].get(sid), scope):
                for k, n in _drop_source(doc, lib, sid).items():
                    total[k] += n
            else:
                lib["items"].pop(sid, None)
        for cid in [k for k, c in lib["collections"].items() if _in_scope(c, scope)]:
            del lib["collections"][cid]
            total["collections"] += 1
        for k in [k for k, n in lib["notes"].items() if _in_scope(n, scope)]:
            del lib["notes"][k]
            total["notes"] += 1
        return total
    return {"removed": evidence.mutate(owner_id, change), "what_remains": REMAINS_ALL}
