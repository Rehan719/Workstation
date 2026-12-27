"""G25 (merged round: SC08 W2314 + W2315, OS-06 W3015, SC11 W2320 + W2321; P10.14, P10.15, P10.16, P10.23, P15.17).
Science 3: the research library and the evidence atlas, document ingestion on CPU offline (Docling as the one
ingestion path's adapter, not installed here), dossiers and exports. One guard per absorbed brief (test_w<id>_), each
driving its ACCEPT clauses, and the round's cross-cutting guards.

Made-up records only: every document is a PDF made here by fpdf2 (a planted one changed by hand), every BibTeX and RIS
text is written here. Nothing leaves the machine: a guard refuses every socket while the library imports and reads.
The hazard screen reads the suite's TEST-ONLY placeholder pattern file (conftest); a guard that holds it shut sets the
product's own state (no pin): it FAILS CLOSED. Sign-in is turned on by monkeypatch in a test's own process; no switch is
written. Docling is NOT installed (its worker lock is pending): a guard drives the adapter only through ext_runner with
a made-up stand-in package in a temporary worker folder, never the real library, and nothing is fetched. No AI
approves, decides or edits anything: a model's words are stood in for by a function the guard hands over."""
from __future__ import annotations

import ast
import copy
import hashlib
import io
import json
import os
import pathlib
import re
import shutil
import socket
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentic_core.ingestion import documents as ingest  # noqa: E402
from agentic_core.lab import ext_runner as X  # noqa: E402
from agentic_core.science import atlas, bib, claims, dossier, evidence, exports, hazard, library, review  # noqa: E402

POSIX = os.name == "posix"


@pytest.fixture(scope="module")
def client():
    """The app with its heartbeat stopped (nothing scheduled runs beside a guard)."""
    import asyncio
    from fastapi.testclient import TestClient as _TC
    from agentic_core.app_mvp import app
    from agentic_core.organism import heartbeat as _hb
    with _TC(app, raise_server_exceptions=True) as c:
        async def _stop():
            _hb.heartbeat.stop()
            t = _hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
            w = [x for x in list(getattr(_hb.heartbeat, "_job_workers", {}).values()) if not x.done()]
            if w:
                await asyncio.wait(w, timeout=120)
        c.portal.call(_stop)
        yield c


@pytest.fixture(autouse=True)
def _own_store(monkeypatch, tmp_path):
    """Each test's own Science store and ingestion adapter record."""
    store = tmp_path / "g25_science"
    monkeypatch.setattr(evidence, "_path", lambda key: store / f"{key}.json")
    monkeypatch.setattr(ingest, "_adapter_path", lambda: tmp_path / "g25_adapter.json")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    yield tmp_path


def _closed(mp):
    """The product as shipped: no pin recorded, so the screen is held (fails closed)."""
    def no_pin():
        raise hazard.NotConfigured(hazard.WHY_NO_PIN)
    mp.setattr(hazard, "pinned", no_pin)


class _NoSocket:
    """Every connection refused while it is in place, and counted."""

    def __init__(self, mp):
        self.tried = []

        def connect(sock, addr):
            self.tried.append(addr)
            raise OSError("G25 guard: no connection is made here")
        mp.setattr(socket.socket, "connect", connect)
        mp.setattr(socket, "create_connection", lambda *a, **k: connect(None, a[0] if a else None))


def _pdf(pages=("Made-up page one: the rate rose by 12 percent in made-up cases.",
                "Made-up page two: more made-up words.")) -> bytes:
    from fpdf import FPDF
    pdf = FPDF()
    pdf.set_font("Helvetica", size=11)
    for t in pages:
        pdf.add_page()
        pdf.multi_cell(0, 6, t)
    return bytes(pdf.output())


BIBTEX = """@article{madeup2021,
  author = {Smith, Jane and Doe, Alex},
  title = {A {Made-Up} Study of Made-Up Rates},
  journal = "Journal of Made-Up Results",
  year = 2021,
  month = mar,
  volume = {7},
  pages = {1--9},
  doi = {10.5555/made-up.g25.1},
  zzunknown = {kept exactly as given},
  note = "first" # " and second"
}

@inproceedings{madeup2022,
  author = {Roe, Sam},
  title = {Another made-up paper},
  booktitle = {Proceedings of Made-Up Things},
  year = {2022},
  keywords = {made-up, kept}
}
"""
RIS = """TY  - JOUR
AU  - Smith, Jane
AU  - Doe, Alex
TI  - A made-up RIS record
JO  - Journal of Made-Up Results
PY  - 2020
DO  - 10.5555/made-up.g25.ris
ZZ  - an unknown tag kept as given
ER  -
"""


# ══ W2314 (SC08; P10.15): the research library ═══════════════════════════════════════════════════════════════════════
def test_w2314_the_library_imports_without_a_lookup_keeps_every_field_and_refuses_unsafe_pdfs(monkeypatch, _own_store):
    """L1 a BibTeX round trip keeps every field (import, export, read back: the same entries, unknown fields, macros and
       joined values as given), and RIS's too; L2 no outbound call on import with retrieval off (every socket refused
       and none tried), each entry "entered by the person", level A not checked; L3 a planted oversized PDF, a planted
       PDF with JavaScript and an encrypted one are refused with reasons, and so are an archive, a script hidden from
       the byte scan (the contained reader's walk), objects nested past the depth limit and a document past the page
       limit; L4 a PDF read through the one ingestion path keeps its text as spans with page numbers, its bytes not
       kept; L5 notes bound to a span and collections are versioned; L6 delete says what remains."""
    sock = _NoSocket(monkeypatch)
    col = library.create_collection(None, None, "made-up collection")
    got = library.import_text(None, None, BIBTEX, "bibtex", col["id"])
    assert got["imported"] == 2 and got["level_a"] == library.LEVEL_A_SAID and "nothing was sent" in got["network"]
    doc = evidence.read(None)
    for sid in got["source_ids"]:
        assert doc["sources"][sid]["origin"] == "entered_by_person"
        assert doc["library"]["items"][sid]["level_a"] == library.LEVEL_A_SAID
    r = library.import_text(None, None, RIS, "ris", col["id"])
    assert r["imported"] == 1
    assert sock.tried == [], sock.tried
    # L1 the round trip, read back by the parser: every field of every entry, in its order, as given
    out = exports.export(None, None, col["id"], "bibtex")
    back = bib.parse_bibtex(out["bytes"].decode("utf-8"))
    given = bib.parse_bibtex(BIBTEX)["entries"]
    assert [e for e in back["entries"] if e["key"] in ("madeup2021", "madeup2022")] == given
    assert any("zzunknown" == k for k, _v in back["entries"][0]["fields"])
    ris_out = exports.export(None, None, col["id"], "ris")
    ris_back = bib.parse_ris(ris_out["bytes"].decode("utf-8"))["entries"]
    mine = [e for e in ris_back if ["TI", "A made-up RIS record"] in e["fields"]][0]
    assert [f for f in mine["fields"] if f[0] != "N1"] == bib.parse_ris(RIS)["entries"][0]["fields"]
    with pytest.raises(bib.Refused, match="not closed"):
        library.import_text(None, None, "@article{x, title = {open", "bibtex")
    with pytest.raises(bib.Refused, match="nests braces deeper"):
        library.import_text(None, None, "@article{x, title = " + "{" * 40 + "a" + "}" * 40 + "}", "bibtex")
    # a DOI entered by the person: no lookup, level A not checked
    e = library.add_by_id(None, None, doi="10.5555/made-up.g25.byid")
    assert e["level_a"] == library.LEVEL_A_SAID and e["source"]["origin"] == "entered_by_person"
    assert sock.tried == []
    # L3 the planted documents, refused with their reasons before anything is kept
    good = _pdf()
    monkeypatch.setattr(ingest, "DOC_MAX_BYTES", 1000)
    with pytest.raises(ingest.DocRefused) as big:
        library.upload(None, None, good, "big.pdf")
    assert big.value.code == "size" and "larger than 1,000 bytes" in big.value.reason
    monkeypatch.setattr(ingest, "DOC_MAX_BYTES", 20 * 1024 * 1024)
    js = good.replace(b"/Type /Catalog", b"/Type /Catalog /OpenAction << /S /JavaScript /JS (app.alert(1)) >>", 1)
    with pytest.raises(ingest.DocRefused) as j:
        library.upload(None, None, js, "script.pdf")
    assert j.value.code == "script" and j.value.reason == "it carries JavaScript"
    enc = good.replace(b"trailer\n<<", b"trailer\n<< /Encrypt 99 0 R", 1)
    assert enc != good
    with pytest.raises(ingest.DocRefused) as en:
        library.upload(None, None, enc, "locked.pdf")
    assert en.value.code == "encrypted" and en.value.reason == "it is encrypted"
    for blob, name, what in ((b"PK\x03\x04" + b"\x00" * 64, "a.zip", "zip"), (b"\x1f\x8b\x08" + b"\x00" * 64, "a.gz", "gzip"),
                             (b"PK\x03\x04" + b"\x00" * 64, "a.pdf", "zip")):
        with pytest.raises(ingest.DocRefused) as ar:
            library.upload(None, None, blob, name)
        assert ar.value.code == "archive" and what in ar.value.reason
    # G25 review 2: an archive that HOLDS a PDF (its "%PDF-" within the first 1024 bytes) is still an archive, never
    # read as the PDF it holds
    import tarfile
    import zipfile
    zbuf, tbuf = io.BytesIO(), io.BytesIO()
    with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_STORED) as zf:
        zf.writestr("held.pdf", good)
    with tarfile.open(fileobj=tbuf, mode="w", format=tarfile.USTAR_FORMAT) as tf:
        ti = tarfile.TarInfo("held.pdf")
        ti.size = len(good)
        tf.addfile(ti, io.BytesIO(good))
    for blob, what in ((zbuf.getvalue(), "zip"), (tbuf.getvalue(), "tar")):
        assert b"%PDF-" in blob[:1024]
        with pytest.raises(ingest.DocRefused) as ar:
            library.upload(None, None, blob, "held.pdf")
        assert ar.value.code == "archive" and what in ar.value.reason, (what, ar.value.code)
    before = evidence.read(None)
    if POSIX:
        # a script name escaped (#4A) so the byte scan does not see it: the contained reader's walk refuses it
        hidden = good.replace(b"/Type /Catalog", b"/Type /Catalog /AA << /WC << /S /J#61vaScript /#4AS (x) >> >>", 1)
        assert not ingest._PDF_SCRIPT.search(hidden)
        with pytest.raises(ingest.DocRefused) as hj:
            library.upload(None, None, hidden, "hidden.pdf")
        assert hj.value.reason == "it carries JavaScript", hj.value.reason
        # G25 review 2 (B08's floor): a forbidden KEY escaped with no forbidden name as a value beside it (a /JS key
        # with no /S /JavaScript; an /EmbeddedFiles name tree) is refused by the walk's key check alone
        for planted, said in ((b"/Type /Catalog /AA << /WC << /#4AS (x) >> >>", "it carries JavaScript"),
                              (b"/Type /Catalog /Names << /Embedded#46iles << /Names [] >> >>",
                               "it carries an embedded file")):
            only_key = good.replace(b"/Type /Catalog", planted, 1)
            assert only_key != good and not ingest._PDF_SCRIPT.search(only_key)
            with pytest.raises(ingest.DocRefused) as ok_:
                library.upload(None, None, only_key, "only-key.pdf")
            assert ok_.value.reason == said, ok_.value.reason
        deep = good.replace(b"/Type /Catalog", b"/Type /Catalog /Deep " + b"[" * 80 + b"1" + b"]" * 80, 1)
        with pytest.raises(ingest.DocRefused) as dp:
            library.upload(None, None, deep, "deep.pdf")
        assert "nest deeper than" in dp.value.reason or "could not read" in dp.value.reason, dp.value.reason
        monkeypatch.setitem(ingest.DOC_LIMITS, "pages", 1)
        with pytest.raises(ingest.DocRefused) as pg:
            library.upload(None, None, good, "two.pdf")
        assert pg.value.reason == "it has 2 pages, more than the limit of 1"
        monkeypatch.setitem(ingest.DOC_LIMITS, "pages", ingest.DOC_MAX_PAGES)
    assert evidence.read(None) == before, "a refused document left a record"
    # L4 the PDF read through the one path: pages as spans with their numbers, private, the bytes not kept
    up = library.upload(None, None, good, "../../etc/paper.pdf", collection_id=col["id"])
    d = up["document"]
    assert d["filename"] == "paper.pdf" and d["page_count"] == 2 and d["adapter"] == "plain"
    assert d["sha256"] == hashlib.sha256(good).hexdigest() and d["said"] == library.BYTES_NOT_KEPT
    if POSIX:                                           # read in its own contained process, with its limits
        assert str(d["limits"]).startswith(f"POSIX: CPU {ingest.DOC_PARSE_CPU} s, address space {ingest.DOC_PARSE_MB} MB")
    spans = [evidence.read(None)["spans"][s] for s in up["span_ids"]]
    assert [s["where"]["page"] for s in spans] == [1, 2] and "12 percent" in spans[0]["text"]
    assert all(s["where"]["kind"] == "upload" and s["text_kept"] for s in spans)
    assert good not in json.dumps(evidence.read(None)).encode("latin-1", "ignore")
    assert sock.tried == []
    # the generic upload route reads its PDFs by the same one path (and refuses the planted one there too)
    src = (ROOT / "agentic_core/ingestion/api.py").read_text(encoding="utf-8")
    assert "_got = read_document(file_path.read_bytes(), shown)" in src
    # L5 a note bound to a span, versioned; a collection's change kept as a version
    n = library.add_note(None, None, up["span_ids"][0], "my made-up note")
    n2 = library.edit_note(None, None, n["id"], "my made-up note, edited")
    assert n2["versions"][0]["before"]["text"] == "my made-up note" and n2["span_id"] == up["span_ids"][0]
    with pytest.raises(evidence.Unknown):
        library.add_note(None, None, "spn-0000000000000000", "x")
    c2 = library.change_collection(None, None, col["id"], name="renamed made-up collection")
    assert c2["versions"][-1]["before"]["name"] == "made-up collection"
    # L6 delete says what remains
    gone = library.delete_source(None, None, up["source"]["id"])
    assert gone["removed"] == {"sources": 1, "spans": 2, "links": 0, "notes": 1, "documents": 1}
    assert gone["what_remains"] == library.REMAINS_SOURCE
    left = evidence.read(None)
    assert not [x for x in left["spans"].values() if x.get("source_id") == up["source"]["id"]], "a span stayed"
    assert up["source"]["id"] not in left["sources"] and not left["library"]["documents"]
    assert library.delete_collection(None, None, col["id"])["what_remains"] == library.REMAINS_COLLECTION
    allg = library.delete_everything(None, None)
    assert allg["what_remains"] == library.REMAINS_ALL and allg["removed"]["sources"] == 4
    v = library.view(None, evidence.ANY)
    assert v["items"] == [] and v["collections"] == [] and v["documents"] == [] and v["notes"] == []


def test_w2314_a_library_delete_waits_for_its_name_typed_back(client):
    """W1797's list (api/_irreversible.py; the fix of PR 482's CI): deleting a library source (with its spans, documents
    and notes) or a collection (with its versions) is a hard delete in the person's store, so each route refuses (409,
    nothing changed) unless the name the library draws is typed back exactly (confirm); the right words delete it. A
    source with no title is named by its first identifier, as the page draws it."""
    from agentic_core.api import _irreversible as I
    for key in ("DELETE /api/v1/science/library/collections/{collection_id}",
                "DELETE /api/v1/science/library/sources/{source_id}"):
        assert I.IRREVERSIBLE_ACTS[key]["param"] == "confirm" and key not in I.NOT_YET_ASKED, key
    lib = "/api/v1/science/library"
    col = client.post(f"{lib}/collections", json={"name": "W1797 made-up shelf"})
    assert col.status_code == 200, col.text[:300]
    cid = col.json()["id"]
    imp = client.post(f"{lib}/import", json={"format": "bibtex", "text": BIBTEX, "collection_id": cid})
    assert imp.status_code == 200 and imp.json()["imported"] == 2, imp.text[:300]
    byid = client.post(f"{lib}/sources", json={"doi": "10.5555/made-up.g25.w1797"})
    assert byid.status_code == 200, byid.text[:300]
    items = {it["source_id"]: it for it in client.get(lib).json()["items"]}
    titled = next(k for k, it in items.items() if it["title"] == "Another made-up paper")
    untitled = byid.json()["source"]["id"]
    assert items[untitled]["title"] is None and list(items[untitled]["ids"].values())[0] == "10.5555/made-up.g25.w1797"
    cases = ((f"{lib}/collections/{cid}", "W1797 made-up shelf",
              lambda: any(c["id"] == cid for c in client.get(lib).json()["collections"])),
             (f"{lib}/sources/{titled}", "Another made-up paper",
              lambda: titled in {it["source_id"] for it in client.get(lib).json()["items"]}),
             (f"{lib}/sources/{untitled}", "10.5555/made-up.g25.w1797",
              lambda: untitled in {it["source_id"] for it in client.get(lib).json()["items"]}))
    for url, words, held in cases:
        for bad in (None, {"confirm": ""}, {"confirm": words.upper()}, {"confirm": words + " "}):
            got = client.delete(url, params=bad)
            assert got.status_code == 409 and "typed back exactly" in got.json()["detail"], (url, bad, got.text[:200])
            assert held(), (url, bad, "a refused delete changed the library")
        ok = client.delete(url, params={"confirm": words})
        assert ok.status_code == 200 and ok.json()["what_remains"], (url, ok.text[:200])
        assert not held(), url
    #  the collection's sources stayed in the library when the collection went
    assert len(client.get(lib).json()["items"]) == len(items) - 2


def test_w2314_a_second_account_reads_404_and_erasure_leaves_nothing(client, monkeypatch, _own_store):
    """P10.15 ACCEPT: a second account sees 404 (a collection, a source deleted, a note, the library's export), read
    exactly as an id that names nothing; the erasure drill leaves nothing of the library (the person's evidence file
    whole); the library routes are behind H50 (a plain account reads the held sentence) and the upload route refuses a
    planted PDF with its reason (422) and keeps nothing."""
    from agentic_core import holds, retention
    from agentic_core.auth import core
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    users = _own_store / "g25_users.json"
    monkeypatch.setattr(core, "_USER_STORE", users)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    run = uuid.uuid4().hex[:6]
    pw = f"g25 a made-up password {run}"
    who = {"plain": f"g25-plain-{run}", "a": f"g25-reva-{run}", "b": f"g25-revb-{run}"}
    doc = {"admin": {"user_id": f"g25-admin-{run}", "username": "admin", "role": "admin",
                     "hashed_password": core._pwd_ctx.hash(f"g25 the admin's {run}"),
                     "created_at": "2026-12-01T00:00:00Z", "api_keys": []}}
    for k, n in who.items():
        u = {"user_id": f"{n}-id", "username": n, "role": "user", "hashed_password": core._pwd_ctx.hash(pw),
             "created_at": "2026-12-01T00:00:00Z", "api_keys": []}
        if k in ("a", "b"):
            u.update(account_kind="owner-review", review_made_by=core.REVIEW_MADE_BY, review_mode="adult")
        doc[n] = u
    users.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    from agentic_core.auth import review_accounts
    monkeypatch.setattr(review_accounts, "record_use", lambda *a, **k: None)
    H = {}
    for k, n in who.items():
        t = client.post("/api/v1/auth/token", data={"username": n, "password": pw})
        assert t.status_code == 200, t.text[:200]
        H[k] = {"Authorization": f"Bearer {t.json()['access_token']}"}
    for method, url, body in (("get", "/api/v1/science/library", None),
                              ("post", "/api/v1/science/library/collections", {"name": "x"}),
                              ("get", "/api/v1/science/atlas?scope=collection&id=col-0000000000000000", None)):
        r = getattr(client, method)(url, headers=H["plain"], **({"json": body} if body is not None else {}))
        assert r.status_code == 423 and r.json()["detail"] == holds.HELD_TEXT, (url, r.status_code, r.text[:200])
    col = client.post("/api/v1/science/library/collections", headers=H["a"], json={"name": "A's made-up shelf"})
    assert col.status_code == 200, col.text
    cid = col.json()["id"]
    imp = client.post("/api/v1/science/library/import", headers=H["a"],
                      json={"format": "bibtex", "text": BIBTEX, "collection_id": cid})
    assert imp.status_code == 200 and imp.json()["imported"] == 2, imp.text
    sid = imp.json()["source_ids"][0]
    up = client.post("/api/v1/science/library/documents", headers=H["a"],
                     files={"file": ("a.pdf", io.BytesIO(_pdf()), "application/pdf")}, data={"collection_id": cid})
    assert up.status_code == 200, up.text
    span = up.json()["span_ids"][0]
    note = client.post("/api/v1/science/library/notes", headers=H["a"], json={"span_id": span, "text": "A's note"})
    assert note.status_code == 200, note.text
    planted = _pdf().replace(b"/Type /Catalog", b"/Type /Catalog /OpenAction << /S /JavaScript /JS (x) >>", 1)
    bad = client.post("/api/v1/science/library/documents", headers=H["a"],
                      files={"file": ("p.pdf", io.BytesIO(planted), "application/pdf")})
    assert bad.status_code == 422 and bad.json()["detail"] == "the document was not read: it carries JavaScript"
    zipped = client.post("/api/v1/science/library/documents", headers=H["a"],
                         files={"file": ("p.zip", io.BytesIO(b"PK\x03\x04" + b"\x00" * 40), "application/zip")})
    assert zipped.status_code == 422 and "archives are refused" in zipped.json()["detail"]
    mine = client.get("/api/v1/science/library", headers=H["a"]).json()
    assert len(mine["items"]) == 3 and len(mine["documents"]) == 1 and len(mine["notes"]) == 1
    # B: A's ids answered exactly as ids that name nothing; B's own library is empty
    assert client.get("/api/v1/science/library", headers=H["b"]).json()["items"] == []
    pairs = ((lambda i: client.post(f"/api/v1/science/library/collections/{i}", headers=H["b"], json={"name": "x"}),
              cid, "col-0000000000000000"),
             (lambda i: client.delete(f"/api/v1/science/library/collections/{i}", headers=H["b"]), cid,
              "col-0000000000000000"),
             (lambda i: client.delete(f"/api/v1/science/library/sources/{i}", headers=H["b"]), sid,
              "src-0000000000000000"),
             (lambda i: client.post(f"/api/v1/science/library/notes/{i}", headers=H["b"], json={"text": "x"}),
              note.json()["id"], "nte-0000000000000000"),
             (lambda i: client.post("/api/v1/science/library/notes", headers=H["b"], json={"span_id": i, "text": "x"}),
              span, "spn-0000000000000000"),
             (lambda i: client.get(f"/api/v1/deliverables/science/{i}/export?format=bibtex", headers=H["b"]), cid,
              "col-0000000000000000"),
             (lambda i: client.get(f"/api/v1/science/atlas?scope=collection&id={i}", headers=H["b"]), cid,
              "col-0000000000000000"))
    a_file = evidence._path(evidence.owner_key(f"{who['a']}-id"))
    held = a_file.read_bytes()
    for call, theirs, none in pairs:
        r1, r2 = call(theirs), call(none)
        assert r1.status_code == r2.status_code == 404 and r1.json() == r2.json(), (r1.text, r2.text)
    assert a_file.read_bytes() == held, "B's calls changed A's file"
    # A takes A's own export
    ex = client.get(f"/api/v1/deliverables/science/{cid}/export?format=bibtex", headers=H["a"])
    assert ex.status_code == 200 and "madeup2021" in ex.text and ex.headers["x-evidence-cutoff"]
    # the erasure drill: A erased, nothing of A's library is left
    got = retention._erase_evidence(who["a"], {"user_id": f"{who['a']}-id"})
    assert got == 1 and not a_file.exists()
    assert library.view(f"{who['a']}-id", evidence.ANY) == {**library.view(f"{who['a']}-id", evidence.ANY),
                                                             "items": [], "collections": [], "documents": [],
                                                             "notes": []}
    gone = client.get("/api/v1/science/library", headers=H["a"]).json()
    assert gone["items"] == [] and gone["collections"] == [] and gone["documents"] == [] and gone["notes"] == []


# ══ W2315 (SC08; P10.16): the evidence atlas ══════════════════════════════════════════════════════════════════════════
def _atlas_fixture():
    col = library.create_collection(None, None, "atlas made-up")
    ids = library.import_text(None, None, BIBTEX, "bibtex", col["id"])["source_ids"]
    for s in ids:
        evidence.mutate(None, lambda d, s=s: d["sources"][s]["rights"].update(full_text_may_be_stored=True))
    sp = [evidence.add_span(None, None, s, {"kind": "full_text", "page": 1}, f"made-up words of {s}",
                            "entered_by_person")["id"] for s in ids]
    c1 = claims.add_claim(None, None, {"text": "A made-up finding.", "kind": "finding", "origin": {"kind": "person"}})
    c2 = claims.add_claim(None, None, {"text": "A second made-up finding.", "kind": "finding",
                                       "origin": {"kind": "person"}})
    l1 = claims.add_link(None, None, {"claim_id": c1["id"], "span_id": sp[0], "relation": "supports",
                                      "made_by": {"kind": "person"}})
    l2 = claims.add_link(None, None, {"claim_id": c1["id"], "span_id": sp[1], "relation": "context",
                                      "made_by": {"kind": "check", "name": "made-up check"}})
    l3 = claims.add_link(None, None, {"claim_id": c2["id"], "span_id": sp[1], "relation": "contradicts",
                                      "made_by": {"kind": "model", "served_by": "native-made-up"}})
    return col, ids, sp, (c1, c2), (l1, l2, l3)


def test_w2315_every_drawn_edge_resolves_to_a_record_the_table_is_the_graph_and_a_planted_edge_is_refused(
        client, monkeypatch):
    """P10.16: L1 nodes are the scope's sources and the claims linked to them; every edge is a recorded link with
       made_by and date, computed with networkx on read and never stored (the file's bytes unchanged by a read);
    L2 the table equals the graph; L3 a planted edge with no record (its claim or span not in the store) is refused
       and listed, never drawn; L4 co-citation only on request, each such edge labelled "computed: co-citation, not
       a stated relation" with no record; L5 the route answers the same and is behind H50."""
    col, ids, sp, cs, ls = _atlas_fixture()
    path = evidence._path(evidence.SINGLE)
    held = path.read_bytes()
    a = atlas.graph(None, None, "collection", col["id"])
    assert path.read_bytes() == held and a["stored"] is False
    assert {n["id"] for n in a["nodes"]} == set(ids) | {cs[0]["id"], cs[1]["id"]}
    assert sorted(e["id"] for e in a["edges"]) == sorted(x["id"] for x in ls)
    by = {e["id"]: e for e in a["edges"]}
    assert by[ls[0]["id"]]["made_by"].startswith("a person") and by[ls[1]["id"]]["made_by"] == "a check (made-up check)"
    assert by[ls[2]["id"]]["made_by"] == "a model (native-made-up), automated"
    assert all(e["at"] and e["record"] == f"link {e['id']}" for e in a["edges"])
    assert atlas.check(a, None) == []
    assert [{k: r[k] for k in ("from", "to", "relation", "made_by", "at", "record")} for r in a["table"]] == \
           [{k: e[k] for k in ("from", "to", "relation", "made_by", "at", "record")} for e in a["edges"]]
    assert a["citations"] == atlas.CITATIONS_SAID
    # L3 planted edges: a link whose claim is not a record; a link whose span is another source's that is gone
    def plant(d):
        d["links"]["lnk-00000000000000aa"] = {"id": "lnk-00000000000000aa", "claim_id": "clm-00000000000000aa",
                                              "span_id": sp[0], "vsb_id": None, "relation": "supports",
                                              "made_by": {"kind": "person", "account": None}, "at": "2026-12-13"}
        d["links"]["lnk-00000000000000bb"] = {"id": "lnk-00000000000000bb", "claim_id": cs[0]["id"],
                                              "span_id": sp[0], "vsb_id": None, "relation": "supports"}
    evidence.mutate(None, plant)
    b = atlas.graph(None, None, "collection", col["id"])
    assert "lnk-00000000000000aa" not in {e["id"] for e in b["edges"]}
    assert "lnk-00000000000000bb" not in {e["id"] for e in b["edges"]}
    assert {x["record"]: x["why"] for x in b["refused"]} == {
        "lnk-00000000000000aa": "its claim is not a record of your store",
        "lnk-00000000000000bb": "it carries no made_by or date"}
    # a drawn edge that resolves to no record is caught by the check, which the route runs before it answers
    forged = copy.deepcopy(b)
    forged["edges"].append({**forged["edges"][0], "id": "lnk-00000000000000cc"})
    forged["table"].append({**forged["table"][0]})
    assert atlas.check(forged, None) == ["lnk-00000000000000cc: no record"]
    # L4 co-citation only on request, labelled
    assert all(e["kind"] != "computed" for e in b["edges"])
    co = atlas.graph(None, None, "collection", col["id"], cocitation=True)
    comp = [e for e in co["edges"] if e["kind"] == "computed"]
    assert len(comp) == 1 and comp[0]["label"] == atlas.COCITATION_SAID and comp[0]["record"] is None
    assert {comp[0]["from"], comp[0]["to"]} == set(ids) and atlas.check(co, None) == []
    # L5 the route
    r = client.get(f"/api/v1/science/atlas?scope=collection&id={col['id']}&cocitation=true")
    assert r.status_code == 200, r.text
    assert [x["record"] for x in r.json()["table"]] == [x["record"] for x in co["table"]]
    assert r.json()["edges"][-1]["label"] == atlas.COCITATION_SAID
    assert client.get("/api/v1/science/atlas?scope=elsewhere&id=x").status_code == 409
    src = (ROOT / "agentic_core/science/atlas.py").read_text(encoding="utf-8")
    assert "import networkx as nx" in src and "knowledge graph" in atlas.WHAT_THIS_IS


# ══ W3015 (OS-06; P15.17): document ingestion on CPU, offline ═══════════════════════════════════════════════════════
_STUB = '''"""A made-up stand-in for Docling (the guard's only): it records the offline flags it finds, tries one connection
(the block must refuse it) and answers one page per call."""
import os
import socket


class InputFormat:
    PDF = "pdf"
'''
_STUB_OPTS = '''class PdfPipelineOptions:
    def __init__(self, artifacts_path=None):
        self.artifacts_path = artifacts_path
        self.do_ocr = True
        self.do_table_structure = True
'''
_STUB_CONV = '''import os
import socket

SEEN = {}


class PdfFormatOption:
    def __init__(self, pipeline_options=None):
        self.pipeline_options = pipeline_options


class _Doc:
    pages = {1: None}

    def export_to_markdown(self, page_no=None):
        return SEEN["said"]


class _Res:
    document = _Doc()


class DocumentConverter:
    def __init__(self, format_options=None):
        opts = list(format_options.values())[0].pipeline_options
        SEEN["ocr"] = opts.do_ocr
        SEEN["artifacts"] = opts.artifacts_path

    def convert(self, source, max_num_pages=None, max_file_size=None):
        flags = {k: os.environ.get(k) for k in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE")}
        try:
            socket.create_connection(("localhost", 9), timeout=1).close()
            net = "connected"
        except Exception as e:
            net = "refused"
        SEEN["said"] = (f"flags={sorted(k for k, v in flags.items() if v == '1')} net={net} ocr={SEEN['ocr']} "
                        f"layout={bool(SEEN['artifacts']) and SEEN['artifacts'] == os.environ.get('WS_EXT_DATA')} "
                        f"read={os.path.getsize(source)}")
        return _Res()
'''


def _stub_env(tmp: pathlib.Path, layout: bool = True) -> pathlib.Path:
    envs = tmp / "worker_envs"
    site = envs / "docling" / "site" / "docling"
    (site / "datamodel").mkdir(parents=True)
    (site / "__init__.py").write_text("", encoding="utf-8")
    (site / "datamodel" / "__init__.py").write_text("", encoding="utf-8")
    (site / "datamodel" / "base_models.py").write_text(_STUB, encoding="utf-8")
    (site / "datamodel" / "pipeline_options.py").write_text(_STUB_OPTS, encoding="utf-8")
    (site / "document_converter.py").write_text(_STUB_CONV, encoding="utf-8")
    data = envs / "docling" / "data"
    data.mkdir(parents=True)
    if layout:
        (data / "layout_model_placed_by_the_owner.bin").write_bytes(b"made-up")
    return envs


def test_w3015_no_download_at_first_use_and_the_plain_path_stays_the_incumbent_until_a_person_promotes(
        client, monkeypatch, _own_store):
    """P15.17 ACCEPT: (1) no download happens at first use: the Docling adapter sets every offline flag before it
       imports the library, asks for no OCR, reads its layout files only from the folder the Owner placed and refuses
       without them ("nothing is downloaded"); it runs only through ext_runner in its own process with the network
       none (the connection it tries is refused); (2) the existing ingestion path stays the incumbent until a person
       promotes: Docling's lock is pending, so asking for it is refused "not installed" (never answered by the plain
       reader in its name); no promotion without a person, a comparison and Docling installed; a person's recorded
       promotion makes it the adapter in use, and the incumbent comes back the moment it is not installed. The
       library is never imported into the product's process."""
    # Owner Sitting 1 (fault 3): the tracked lock is read as it truly stands, pending or pinned (the Owner pinned it on
    # 18 Dec 2026), and each state is held to exactly what it means; the pending behaviour below is then shown on a
    # pending copy of that same lock, so it is held in both states, never skipped
    head = X.lock("docling")
    assert head["adapter"] == "agentic_core/lab/workers/docling_worker.py" and "docling" in X.refused_modules()
    st = ingest.docling_state()
    wanted = {"docling", "docling-core", "docling-parse", "docling-ibm-models"}
    if head["status"] == "pinned":
        pins = {r.split("==", 1)[0]: r for r in head["requirements"]}
        assert set(pins) == wanted and "pending" not in head, head
        assert all(re.fullmatch(r"[a-z-]+==[0-9][0-9A-Za-z.+]* ; record-sha256=[0-9a-f]{64}", r) for r in pins.values())
        assert st["installed"] is True and st["lock_status"] == "pinned" and st["said"] != ingest.DOCLING_NOT_INSTALLED
    else:
        assert head["status"] == "pending" and not head["requirements"], head
        assert st["installed"] is False and st["lock_status"] == "pending" and st["said"] == ingest.DOCLING_NOT_INSTALLED
    pending_locks = _own_store / "pending_locks"
    pending_locks.mkdir()
    lines = [ln for ln in (ROOT / "locks/worker/docling.txt").read_text(encoding="utf-8").splitlines()
             if ln.startswith("#") and not ln.startswith(("# status:", "# pending:", "# why:"))]
    lines.insert(2, "# status: pending")
    lines += ["# why: a pending copy of the tracked lock, made by this guard"] + [f"# pending: {p}" for p in sorted(wanted)]
    (pending_locks / "docling.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    monkeypatch.setattr(X, "LOCKS", pending_locks)
    st = ingest.docling_state()
    assert st["installed"] is False and st["lock_status"] == "pending" and st["said"] == ingest.DOCLING_NOT_INSTALLED
    with pytest.raises(X.Refused, match="pending"):
        X.run("docling", {"document": "in.pdf"})
    with pytest.raises(ingest.DocRefused) as nd:
        ingest.read_document(_pdf(), "a.pdf", adapter="docling")
    assert nd.value.code == "docling_not_installed" and nd.value.reason == ingest.DOCLING_NOT_INSTALLED
    with pytest.raises(ImportError, match="worker-only"):
        X.install_refusal()
        sys.modules.pop("docling", None)
        __import__("docling")
    # a lock that says pinned but still names a pending package is never counted as pinned
    folder = _own_store / "locks"
    folder.mkdir()
    (folder / "docling.txt").write_text((pending_locks / "docling.txt").read_text(encoding="utf-8").replace(
        "# status: pending", "# status: pinned"), encoding="utf-8")
    with pytest.raises(X.Refused, match="pending package is not pinned"):
        X.read_lock(folder / "docling.txt")
    # (2) the incumbent, and a person's promotion
    cur = ingest.current_adapter()
    assert cur["adapter"] == "plain" and cur["promoted"] is None
    with pytest.raises(ingest.DocRefused, match="not installed"):
        ingest.promote("docling", "a-made-up-account", {"digest": "x", "pages_whose_words_differ": []})
    monkeypatch.setattr(ingest, "docling_state", lambda: {"installed": True, "lock_status": "pinned", "said": "x"})
    with pytest.raises(ingest.DocRefused, match="person's act"):
        ingest.promote("docling", None, {"digest": "x", "pages_whose_words_differ": []})
    with pytest.raises(ingest.DocRefused, match="names the comparison"):
        ingest.promote("docling", "a-made-up-account", {})
    assert ingest.current_adapter()["adapter"] == "plain"
    rec = ingest.promote("docling", "a-made-up-account", {"digest": "made-up", "pages_whose_words_differ": [2]})
    #  G138 review 2 (FU-3428): a person's promotion alone does not let Docling's layout model read documents while
    #  its coverage row (engine:ocr_layout) is incomplete; with the row made complete, Docling reads
    held = ingest.current_adapter()
    assert held["adapter"] == "plain" and held["promoted"]["by"] == "a-made-up-account" and "coverage gate" in held["said"]
    from agentic_core.ai.native import coverage as _cov138
    monkeypatch.setattr(_cov138, "admit", lambda k, m: {"admitted": (k, m) == ("engine:ocr_layout", "ocr_layout"),
                                                       "why": "made complete for this guard"})
    assert rec["by"] == "a-made-up-account" and ingest.current_adapter()["adapter"] == "docling"
    assert ingest.erase_hook("ingestion_adapter", {"user_id": "a-made-up-account"}) == 2
    assert ingest.current_adapter()["promoted"]["by"] == "an erased account"
    # G25 review 2: a promotion the route recorded by the account's name (its id not read) is erased by that name too
    ingest.promote("docling", "a-made-up-name", {"digest": "made-up", "pages_whose_words_differ": []})
    assert ingest.erase_hook("a-made-up-name", {"user_id": "a-made-up-id"}) == 2
    assert ingest.current_adapter()["promoted"]["by"] == "an erased account"
    monkeypatch.setattr(ingest, "docling_state", lambda: {"installed": False, "lock_status": "pending", "said": "x"})
    assert ingest.current_adapter()["adapter"] == "plain"
    r = client.get("/api/v1/ingest/adapter")
    assert r.status_code == 200 and r.json()["incumbent"] == "plain" and r.json()["nothing_fetched"] is True
    assert client.post("/api/v1/ingest/adapter/promote", json={"adapter": "docling", "comparison": {}}).status_code \
        in (401, 403, 409)
    # (1) the adapter, driven through ext_runner with a made-up stand-in in a temporary worker folder
    if not POSIX:
        return
    (folder / "docling.txt").write_text((ROOT / "locks/worker/docling.txt").read_text(encoding="utf-8"),
                                        encoding="utf-8")
    envs = _stub_env(_own_store / "with_layout")
    monkeypatch.setenv("WS_WORKER_ENVS", str(envs))
    got = X.run("docling", {"document": "in.pdf", "limits": ingest.DOC_LIMITS}, folder=folder, allow_pending=True,
                inputs={"in.pdf": _pdf()}, seconds=60)
    assert got["outcome"] == "answered", got
    said = got["result"]["pages"][0]["text"]
    assert "flags=['HF_DATASETS_OFFLINE', 'HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE']" in said, said
    assert "net=refused" in said and "ocr=False" in said and "layout=True" in said, said
    assert got["result"]["offline"]["HF_HUB_OFFLINE"] == "1"
    bare = _stub_env(_own_store / "no_layout", layout=False)
    monkeypatch.setenv("WS_WORKER_ENVS", str(bare))
    got2 = X.run("docling", {"document": "in.pdf"}, folder=folder, allow_pending=True, inputs={"in.pdf": _pdf()})
    assert got2["outcome"] == "failed" and "the layout files are not on this machine; nothing is downloaded" in \
        got2["why"], got2
    src = (ROOT / "agentic_core/lab/workers/docling_worker.py").read_text(encoding="utf-8")
    assert src.index("_offline(layout)") < src.index("from docling"), "a flag set after the library is imported"
    # G25 review 2: the Owner's Sitting 1 act (docs/OWNER_SITTINGS.md) writes a lock that names the adapter and every
    # package the pending lock names: a lock with no adapter is refused by ext_runner ("names no adapter"), so the act
    # as told would leave Docling not installed
    sittings = (ROOT / "docs/OWNER_SITTINGS.md").read_text(encoding="utf-8")
    row = [ln for ln in sittings.split("## Sitting 1", 1)[1].split("\n## ", 1)[0].splitlines()
           if "Install Docling" in ln]
    assert len(row) == 1, "Sitting 1 does not carry the Docling install"
    pend = X.lock("docling")
    assert "--adapter agentic_core/lab/workers/docling_worker.py" in row[0] and "FU-2763" in row[0], row[0]
    assert "--modules " + ",".join(pend["modules"]) in row[0], row[0]
    assert "--packages " + ",".join(m.replace("_", "-") for m in pend["modules"]) in row[0], row[0]


# ══ W2320 (SC11; P10.14): dossiers ══════════════════════════════════════════════════════════════════════════════════
def _enquiry_with_synthesis(owner, held_span, gone_span):
    eid = f"enq-{uuid.uuid4().hex[:16]}"

    def put(d):
        d.setdefault("enquiries", {})[eid] = {
            "id": eid, "vsb_id": None, "question": "a made-up question", "mode": "quick", "stages": [],
            "retrieval_id": None, "created_at": "2026-12-13T00:00:00Z",
            "answer": {"verified": [], "synthesis": {"sentences": [
                {"sentence": f"The made-up rate rose [{held_span}].", "cites": [held_span]},
                {"sentence": f"A made-up claim on a span not held [{gone_span}].", "cites": [gone_span]}]}}}
    evidence.mutate(owner, put)
    return eid


def test_w2320_a_dossier_cites_only_held_spans_says_its_translation_part_and_is_its_owners_only(client, monkeypatch):
    """P10.14 ACCEPT: L1 a dossier on fixtures cites only held spans (a sentence whose span is not held is withheld,
       with why); its eight parts drawn from records, counts by year and venue computed; L2 the translation part
       (regulatory, IP, commercial) carries its sentence, assessed apart, never advice; L3 the R&D suggestions are
       shown only from the native model, labelled "suggestions composed by <served_by>, not findings": none from the
       floor or an outside model; L4 a dossier of another account answers 404 as unknown; versions kept, a changed
       version refused; L5 it is a deliverable of kind science_dossier that /produce never composes, and its exports
       work through the deliverables route; L6 the screen fails closed."""
    col, ids, sp, cs, ls = _atlas_fixture()
    eid = _enquiry_with_synthesis(None, sp[0], "spn-00000000000000ee")
    native = lambda titles, cl: {"text": "- a made-up direction\n- another", "served_by": "native-made-up",  # noqa
                                 "floor": False, "is_external": False}
    d = dossier.make(None, None, "state_of_the_evidence", {"collection_ids": [col["id"]], "enquiry_ids": [eid]},
                     drafter=native)
    v = d["versions"][0]
    p = v["parts"]
    assert list(p) == list(dossier.PARTS)
    held = evidence.read(None)["spans"]
    assert [s["cites"] for s in p["executive_summary"]["sentences"]] == [[sp[0]]]
    assert all(c in held for s in p["executive_summary"]["sentences"] for c in s["cites"])
    assert p["executive_summary"]["withheld"][0]["why"] == \
        "it cites a span that is not held in your store (spn-00000000000000ee)"
    assert p["landscape"]["by_year"] == {"2021": 1, "2022": 1} and p["landscape"]["said"] == dossier.COUNTS_SAID
    assert {c["claim_id"] for c in p["evidence"]["claims"]} == {cs[0]["id"], cs[1]["id"]}
    assert [t["section"] for t in p["translation"]] == list(dossier.TRANSLATION_SECTIONS)
    assert all(t["said"] == dossier.TRANSLATION_SAID for t in p["translation"])
    assert p["rd_opportunities"]["said"] == "suggestions composed by native-made-up, not findings"
    assert p["rd_opportunities"]["suggestions"] == ["a made-up direction", "another"]
    for got in ({"text": "- a floor line", "served_by": "native", "floor": True},
                {"text": "- an outside line", "served_by": "outside-made-up", "floor": False, "is_external": True}):
        x = dossier.make(None, None, "method", {"source_ids": ids}, drafter=lambda t, c, g=got: g)
        assert x["versions"][0]["parts"]["rd_opportunities"]["suggestions"] == []
    assert dossier.make(None, None, "method", {"source_ids": ids})["versions"][0]["parts"]["rd_opportunities"][
        "said"] == dossier.NO_SUGGESTIONS
    with pytest.raises(dossier.Refused, match="declared list"):
        dossier.make(None, None, "freedom_to_operate", {"source_ids": ids})
    with pytest.raises(evidence.Unknown):
        dossier.make(None, None, "method", {"source_ids": ["src-0000000000000000"]})
    assert len(dossier.types()) == 13
    # versions: a remake appends, the earlier stays; a changed version is refused
    d2 = dossier.remake(None, None, d["id"])
    assert len(d2["versions"]) == 2 and d2["versions"][0] == d["versions"][0]
    evidence.mutate(None, lambda doc: doc["dossiers"][d["id"]]["versions"][0]["parts"]["landscape"].update(
        sources=99))
    with pytest.raises(dossier.Refused, match="changed after it was made"):
        dossier.get(None, evidence.ANY, d["id"])
    evidence.mutate(None, lambda doc: doc["dossiers"][d["id"]]["versions"][0]["parts"]["landscape"].update(
        sources=2))
    # L4 another account: 404 as unknown
    with pytest.raises(evidence.Unknown):
        dossier.get("another-made-up-account", evidence.ANY, d["id"])
    # L5 a deliverable assembled, never composed; its exports through the deliverables route
    t = client.get("/api/v1/deliverables/types").json()
    assert "science_dossier" in {x["id"] for x in t["assembled_from_records"]}
    pr = client.post("/api/v1/deliverables/produce", json={"type": "science_dossier", "title": "x", "brief": "x"})
    assert pr.status_code == 409 and "never composed here" in pr.text
    r = client.post("/api/v1/science/dossier", json={"type": "method", "inputs": {"collection_ids": [col["id"]]}})
    assert r.status_code == 200 and r.json()["kind"] == "science_dossier", r.text
    ex = client.get(f"/api/v1/deliverables/science/{r.json()['id']}/export?format=md")
    assert ex.status_code == 200 and "Evidence cutoff:" in ex.text and "not legal, regulatory" in ex.text
    assert client.get("/api/v1/science/dossier/dos-0000000000000000").status_code == 404
    # L6 the screen fails closed: held, nothing made
    with monkeypatch.context() as mp:
        _closed(mp)
        before = len(evidence.read(None).get("dossiers") or {})
        with pytest.raises(dossier.Refused, match=re.escape(hazard.NOT_CONFIGURED)):
            dossier.make(None, None, "method", {"source_ids": ids})
        r2 = client.post("/api/v1/science/dossier", json={"type": "method", "inputs": {"source_ids": ids}})
        assert r2.status_code == 503 and r2.json()["detail"] == hazard.NOT_CONFIGURED
        ex2 = client.get(f"/api/v1/deliverables/science/{r.json()['id']}/export?format=md")
        assert ex2.status_code == 503
        assert len(evidence.read(None).get("dossiers") or {}) == before


def test_w2320_the_native_models_screening_suggestion_is_kept_as_one_and_applied_only_by_a_person(client, monkeypatch):
    """FU-2729 (batched into W2320): the route asks the native model with the protocol's criteria and the record's held
    words; its answer is kept by review.suggest as the model's (never a screening); from the floor none is made."""
    from agentic_core.api import science as api
    recs = [{"source": {"ids": {"doi": f"10.5555/made-up.g25.s{i}"}, "provider": "madeupprov",
                        "title": {"value": f"A made-up study {i}", "said_by": "madeupprov"}, "rights": {}},
             "abstract": None} for i in range(2)]
    import types as _t
    ad = _t.SimpleNamespace(search=lambda plan, **k: {"state": "searched", "said": "made up",
                                                      "records": copy.deepcopy(recs), "total_offered": 2})
    p = {"question": "a made-up question?", "frame": "PICO", "frame_fields": {"population": "made-up"},
         "criteria": {"include": ["made-up"]}, "providers": ["madeup"], "methodology": "narrative",
         "terms": ["made-up g25"], "extraction_template": [{"name": "effect", "type": "number"}],
         "reason_codes": ["wrong_population"]}
    r = review.create(None, None, p, review.person(None))
    review.start(None, r["id"], review.person(None))
    review.run_search(None, None, r["id"], review.person(None), adapters={"madeup": ad})
    v = review._latest(review._find(evidence.read(None), r["id"], None))
    sid = sorted(v["records"])[0]
    asked = []

    async def native(prompt, kind, **kw):
        asked.append(kw.get("material"))
        return "exclude; wrong_population", {"served_by": "native-made-up"}
    monkeypatch.setattr(api, "ai_text", native)
    monkeypatch.setattr(api, "is_floor_served", lambda sb: sb == "native")
    got = client.post(f"/api/v1/science/reviews/{r['id']}/records/{sid}/suggestion")
    assert got.status_code == 200 and got.json()["state"] == "suggested", got.text
    s = got.json()["suggestion"]
    assert s["decision"] == "exclude" and s["reason_code"] == "wrong_population" and s["by"] == "model"
    assert "A made-up study" in asked[0] and "wrong_population" in asked[0]
    v = review._latest(review._find(evidence.read(None), r["id"], None))
    assert v["screening"] == {}, "a suggestion counted as a screening"

    async def floor(prompt, kind, **kw):
        return "include", {"served_by": "native"}
    monkeypatch.setattr(api, "ai_text", floor)
    got2 = client.post(f"/api/v1/science/reviews/{r['id']}/records/{sid}/suggestion")
    #  CHANGED ON PURPOSE (the fix of PR 482's CI, W727): an answer that names what served states its level beside it
    from agentic_core.api._ai_provenance import call_evidence
    assert got2.json() == {"state": "not_made", "said": api.G25_NO_SUGGESTION, "served_by": "native",
                           **call_evidence("native")}


# ══ W2321 (SC11; P10.23): exports ═══════════════════════════════════════════════════════════════════════════════════
def test_w2321_each_format_round_trips_carries_the_cutoff_and_a_planted_peer_review_claim_fails(client, monkeypatch):
    """P10.23 ACCEPT: L1 each format (md, txt, html, json, csv, bibtex, ris, pdf, docx, pptx, xlsx) round-trips: read
       back by its own library, each carries the what_this_is block, the evidence cutoff and the version; L2 a planted
       "peer-reviewed" string (a person's own section of a review) fails the guard: the export is refused, never
       answered, and so are "published", "authored by" and a reported experiment; a source's own title naming peer
       review is the record's and is not refused; L3 citations in the two declared styles from the records only, a
       reference naming only a held source (an id not held is refused); L4 a CSV cell a spreadsheet would read as a
       formula is written as text; L5 another account's record is 404 as unknown; the screen fails closed."""
    col, ids, sp, cs, ls = _atlas_fixture()
    d = dossier.make(None, None, "technology_landscape", {"collection_ids": [col["id"]]})
    for fmt in exports.FORMATS:
        out = exports.export(None, None, d["id"], fmt)
        text = exports.read_back(out["bytes"], fmt)
        assert "Evidence cutoff: " + out["cutoff"] in re.sub(r"\s+", " ", text), fmt
        assert "What this is:" in text and "Version: dossier " + d["id"] in re.sub(r"\s+", " ", text), fmt
        assert out["checked"]["read_back"] is True
    js = json.loads(exports.export(None, None, d["id"], "json")["bytes"])
    assert js["evidence_cutoff"] == d["versions"][0]["evidence_cutoff"]
    # L2 the planted claims, each refused
    for planted, name in (("This review was peer-reviewed by two made-up editors.", "peer review"),
                          ("This review was published in a made-up journal.", "published"),
                          ("Authored by a made-up model.", "authored by"),
                          ("We ran an experiment on made-up mice.", "an experiment reported")):
        m = exports.model(None, None, d["id"])
        m["sections"][0]["lines"].append(planted)
        for fmt in ("md", "pdf", "docx"):
            data = exports.render(m, fmt, owner_id=None)
            with pytest.raises(exports.Refused, match=re.escape(name)):
                exports.checked(data, fmt, m)
    # a person's own section of a review saying it was peer reviewed: the export route refuses it
    rv = review.create(None, None, {"question": "a made-up question?", "frame": "PICO",
                                    "frame_fields": {"population": "made-up"}, "criteria": {"include": ["x"]},
                                    "providers": ["madeup"], "methodology": "narrative", "terms": ["x"],
                                    "extraction_template": [{"name": "e", "type": "number"}],
                                    "reason_codes": ["wrong"]}, review.person(None))
    review.start(None, rv["id"], review.person(None))
    review.set_section(None, rv["id"], 2, "A made-up summary. It was peer-reviewed.", review.person(None))
    review.make_deliverable(None, rv["id"], review.person(None))
    bad = client.get(f"/api/v1/deliverables/science/{rv['id']}/export?format=docx")
    assert bad.status_code == 409 and "peer review" in bad.json()["detail"], bad.text
    review.set_section(None, rv["id"], 2, "A made-up summary.", review.person(None))
    review.make_deliverable(None, rv["id"], review.person(None))
    ok = client.get(f"/api/v1/deliverables/science/{rv['id']}/export?format=docx")
    assert ok.status_code == 200 and ok.headers["content-type"].startswith("application/vnd.openxml"), ok.text[:200]
    # a source's own title naming peer review is the record's words, not the export's claim
    evidence.mutate(None, lambda doc: doc["sources"][ids[1]]["title"].update(value="Peer review of made-up work"))
    assert exports.export(None, None, col["id"], "md")["checked"]["read_back"] is True
    # L3 citation styles from the records only
    doc = evidence.read(None)
    ad = exports.cite(doc, ids, "author-date", evidence.ANY)
    nu = exports.cite(doc, ids, "numeric", evidence.ANY)
    assert [s["id"] for s in exports.styles()] == ["author-date", "numeric"]
    assert [x["in_text"] for x in ad] == ["(Roe, 2022)", "(Smith et al., 2021)"], ad
    assert ad[0]["reference"] == "Roe, Sam (2022). Peer review of made-up work. Proceedings of Made-Up Things."
    assert nu[0]["reference"] == ("[1] Smith, Jane, Doe, Alex. A Made-Up Study of Made-Up Rates. Journal of Made-Up "
                                  "Results; 2021. doi:10.5555/made-up.g25.1")
    assert [x["in_text"] for x in nu] == ["[1]", "[2]"]
    with pytest.raises(evidence.Unknown):
        exports.cite(doc, ids + ["src-0000000000000000"], "numeric", evidence.ANY)
    with pytest.raises(exports.Refused, match="citation style"):
        exports.cite(doc, ids, "a-made-up-style", evidence.ANY)
    # L4 a formula cell
    evidence.mutate(None, lambda doc: doc["claims"][cs[0]["id"]].update(text="=HYPERLINK(\"made-up\")"))
    d3 = dossier.make(None, None, "method", {"collection_ids": [col["id"]]})
    csv_text = exports.export(None, None, d3["id"], "csv", table="evidence")["bytes"].decode("utf-8")
    assert "'=HYPERLINK" in csv_text and "\n=HYPERLINK" not in csv_text and ",=HYPERLINK" not in csv_text
    # L5 another account's record
    with pytest.raises(evidence.Unknown):
        exports.export("another-made-up-account", None, d["id"], "md")
    with monkeypatch.context() as mp:
        _closed(mp)
        with pytest.raises(exports.Refused, match=re.escape(hazard.NOT_CONFIGURED)):
            exports.export(None, None, d["id"], "md")


# ══ cross-cutting: registers, isolation of writers, no outbound ═════════════════════════════════════════════════════
def test_g25_registers_holds_erasure_and_the_writers_census(monkeypatch):
    """H50 (HS-3) built and asked at its site; H48 names the dossier routes; the one erasure journal's hook table holds
    the new store's row; the retention register names the library, the dossiers and the adapter's record; the
    protected paths hold the round's files; no module that reaches a model writes a person's or a retrieved text; the
    adapters' allow-list is the same in ext_runner and its child; nothing in the new modules can send."""
    holds = {h["id"]: h for h in json.loads((ROOT / "docs/HOLDS_REGISTER.json").read_text(encoding="utf-8"))["holds"]}
    assert holds["H50"]["built"] is True and holds["H50"]["opens_for_review_accounts"] is True
    assert "dossier" in holds["H48"]["site"]["asked_by"] and "dossiers" in holds["H48"]["what"]
    api = (ROOT / "agentic_core/api/science.py").read_text(encoding="utf-8")
    assert 'holds.is_open("H50", u)' in api and api.count('_g25_hold("H50", user)') >= 12
    assert api.count('_g25_hold("H48", user)') == 7
    from agentic_core.auth import erase_person
    assert erase_person.HOOKS["ingestion_adapter"][2] == "agentic_core.ingestion.api:erase_hook"
    ret = (ROOT / "docs/RETENTION_REGISTER.json").read_text(encoding="utf-8")
    assert "$.library.notes.*.text" in ret and "$.dossiers.*.title" in ret and "ingestion/adapter.json" in ret
    prot = (ROOT / "docs/PROTECTED_PATHS.json").read_text(encoding="utf-8")
    for f in ("agentic_core/science/library.py", "agentic_core/science/dossier.py", "agentic_core/science/exports.py",
              "agentic_core/ingestion/_doc_child.py", "agentic_core/lab/workers/docling_worker.py"):
        assert f in prot, f
    assert evidence.model_fed_writers() == []
    tree = ast.parse((ROOT / "agentic_core/lab/_ext_child.py").read_text(encoding="utf-8"))
    child = [ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n, ast.Assign)
             and any(getattr(t, "id", "") == "ADAPTERS" for t in n.targets)]
    assert child == [X.ADAPTERS] and "agentic_core/lab/workers/docling_worker.py" in X.ADAPTERS
    for f in ("science/library.py", "science/bib.py", "science/atlas.py", "science/dossier.py", "science/exports.py",
              "ingestion/_doc_child.py", "lab/workers/docling_worker.py"):
        src = (ROOT / "agentic_core" / f).read_text(encoding="utf-8")
        #  CHANGED ON PURPOSE (G63, FU-2766): the library's import by DOI or PMID asks through the ONE gate when the
        #  Owner's retrieval setting is on, so library.py names egress (its retrieval_on and, through the providers,
        #  its request) and nothing else that sends; every other file here names neither
        pattern = r"\b(httpx|requests|urllib\.request|http\.client|aiohttp)\b" if f == "science/library.py" else \
            r"\b(httpx|requests|urllib\.request|http\.client|aiohttp|egress)\b"
        assert not re.search(pattern, src), f
    lib_src = (ROOT / "agentic_core/science/library.py").read_text(encoding="utf-8")
    assert "egress.retrieval_on()" in lib_src and "egress.request" not in lib_src.replace("(egress.request:", "")
    assert set(json.loads((ROOT / "docs/SCIENCE_HAZARD_SCREEN.json").read_text(encoding="utf-8"))["surfaces"]) == \
        set(hazard.SURFACES)
    from agentic_core import body_cap
    assert body_cap.cap_for("POST", "/api/v1/science/library/documents") == ingest.DOC_MAX_BYTES + \
        body_cap.BODY_CAP_MARGIN


# ══ review 1 (G25): three defects found by probes, each guard red without its fix ═══════════════════════════════════════
def test_g25_review1_xlsx_formula_after_a_control_bibtex_fields_screened_and_the_atlas_of_a_review_asks_h48(
        client, monkeypatch):
    """R1 a cell led by a control character (taken off by the XML-safe pass) or a space before "=" is written as text in
    the xlsx file and the CSV: no cell of the workbook is a formula; R2 a BibTeX export carries every field of an
    imported entry (an abstract, a note), so the hazard screen reads them: a planted placeholder token in an abstract
    refuses the export; R3 the atlas over a review or a dossier asks H48 as well as H50."""
    from openpyxl import load_workbook
    m = {"title": "\x01=HYPERLINK(\"made-up\")", "kind": "dossier", "style": "author-date", "references": [],
         "header": ["What this is: made-up", "Evidence cutoff: made-up", "Version: made-up", "Exported: made-up"],
         "sections": [{"heading": "S", "lines": ["\x02=1+1", " =2+2", "\x1f@SUM(A1)"]}],
         "tables": {"t": {"columns": ["c"], "rows": [["\x03=made-up()"], ["=plain"]]}}}
    wb = load_workbook(io.BytesIO(exports.render(m, "xlsx")))
    cells = [c for ws in wb.worksheets for row in ws.iter_rows() for c in row if c.value is not None]
    assert cells and [c.value for c in cells if c.data_type == "f"] == []
    assert all(not str(c.value).lstrip().startswith(("=", "@")) for c in cells), [c.value for c in cells]
    rows = exports.render(m, "csv", table="t").decode("utf-8").split("\n")
    assert "'\x03=made-up()" in rows and "'=plain" in rows
    # R2 an imported entry's abstract is screened
    col = library.create_collection(None, None, "review made-up")
    library.import_text(None, None, "@article{r1,\n title={A made-up title},\n author={Doe, Jane},\n year={2020},\n"
                                    " abstract={made-up words and PLACEHOLDER-TOKEN-A}\n}\n", "bibtex", col["id"])
    assert "PLACEHOLDER-TOKEN-A" not in exports.export(None, None, col["id"], "md")["bytes"].decode("utf-8")
    with pytest.raises(exports.Refused, match="refused"):
        exports.export(None, None, col["id"], "bibtex")
    clean = library.create_collection(None, None, "review clean made-up")
    library.import_text(None, None, "@article{r2,\n title={A made-up title},\n abstract={made-up words}\n}\n",
                        "bibtex", clean["id"])
    assert "made-up words" in exports.export(None, None, clean["id"], "bibtex")["bytes"].decode("utf-8")
    # R3 the atlas of a review asks H48 too
    from agentic_core import holds
    rv = review.create(None, None, {"question": "a made-up question?", "frame": "PICO",
                                    "frame_fields": {"population": "made-up"}, "criteria": {"include": ["x"]},
                                    "providers": ["madeup"], "methodology": "narrative", "terms": ["x"],
                                    "extraction_template": [{"name": "e", "type": "number"}],
                                    "reason_codes": ["wrong"]}, review.person(None))
    assert client.get(f"/api/v1/science/atlas?scope=review&id={rv['id']}").status_code == 200
    real = holds.is_open
    monkeypatch.setattr(holds, "is_open", lambda h, u: False if h == "H48" else real(h, u))
    assert client.get(f"/api/v1/science/atlas?scope=review&id={rv['id']}").status_code == 423
    assert client.get(f"/api/v1/science/atlas?scope=dossier&id=dos-0000000000000000").status_code == 423
    assert client.get(f"/api/v1/science/atlas?scope=collection&id={col['id']}").status_code == 200
