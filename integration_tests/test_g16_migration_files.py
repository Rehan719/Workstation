"""G16 (merged round: BM-04 W3105, BM-05 W3106, BM-06 W3107; P16.5-P16.9). Migration 2: the source contract, file
sources with defences and absolute limits, staging zones and quarantine, the mapping specification, the identity
crosswalk.

One guard per absorbed brief (test_w3105_ for P16.5 and P16.6, test_w3106_ for P16.7 and P16.8, test_w3107_ for
P16.9), each driving its ACCEPT clauses, and a static guard over every module the round wrote. Every file is made up
here or read from integration_tests/fixtures/migration/files/ (made-up records only); every bomb is made in the test;
sign-in is turned on by monkeypatch in each test's own process; nothing leaves the machine."""
from __future__ import annotations

import ast
import asyncio
import datetime
import io
import json
import pathlib
import sys
import uuid
import zipfile
import zlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
FIX = ROOT / "integration_tests" / "fixtures" / "migration" / "files"
KIB64 = 64 * 1024


@pytest.fixture(autouse=True)
def _own_customer_list(monkeypatch, tmp_path):
    from agentic_core.migration import mandate as _m
    monkeypatch.setattr(_m, "customer_entities_path", lambda: tmp_path / "g16_customer_entities.json")


@pytest.fixture
def _own_data_root(monkeypatch, tmp_path):
    """review 2 of merged round G30 - A08's snapshot copies the WHOLE data root, so a snapshot test run on the root the
    rest of the run shares meets whatever an earlier test left there (a store another guard made unreadable, another
    test's upload) and its verification can fail for a reason that is not its own. A test that takes a snapshot reads
    and writes a data root of its own under tmp_path, so it is the same test whatever ran before it in the process."""
    import dataclasses
    from agentic_core import config as _config
    root = tmp_path / "own_data_root"
    root.mkdir()
    monkeypatch.setattr(_config, "settings", dataclasses.replace(_config.settings, data_dir=str(root)))
    monkeypatch.setenv("DATA_DIR", str(root))
    monkeypatch.setenv("WORKSTATION_DATA_DIR", str(root))
    return root


@pytest.fixture(autouse=True)
def _leave_no_migration_records():
    """The migration stores (data/migrations/: mandates, synthetic sources, staging zones and the uploads held in
    quarantine and raw) sit under the data root the whole serial run shares. What a test here made in them is taken
    out when it ends, so no later test meets another test's mandates or a customer's held upload (test_w2114_'s
    snapshot verification read a quarantined upload G16's tests left behind)."""
    import shutil
    from agentic_core.migration import mandate as _m
    root = pathlib.Path(_m.root())
    before = {p for p in root.rglob("*")} if root.exists() else set()
    existed = root.exists()
    yield
    if not root.exists():
        return
    if not existed:
        shutil.rmtree(root, ignore_errors=True)
        return
    made = sorted((p for p in root.rglob("*") if p not in before), key=lambda p: len(p.parts), reverse=True)
    for p in made:
        if p.is_dir() and not p.is_symlink():
            shutil.rmtree(p, ignore_errors=True)
        elif p.exists() or p.is_symlink():
            p.unlink(missing_ok=True)


@pytest.fixture(scope="module")
def g16_client():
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


def _people(client, monkeypatch, tmp_path, tag, users=("a", "b"), admins=("adm",)):
    from agentic_core.auth import core
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    store = tmp_path / f"{tag}_users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    run = uuid.uuid4().hex[:6]
    pw = f"{tag} a made-up password {run}"
    full = {k: f"{tag}-{k}-{run}" for k in tuple(users) + tuple(admins)}
    store.write_text(json.dumps({
        "admin": {"user_id": f"{tag}-admin-{run}", "username": "admin", "role": "admin", "password_source": "owner-set",
                  "hashed_password": core._pwd_ctx.hash(f"{tag} the admin's made-up password {run}"),
                  "created_at": "2026-11-29T00:00:00Z", "api_keys": []},
        **{n: {"user_id": f"{n}-id", "username": n, "role": "admin" if k in admins else "user",
               "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-11-29T00:00:00Z", "api_keys": []}
           for k, n in full.items()}}), encoding="utf-8")
    monkeypatch.setenv("AUTH_ENABLED", "true")

    def sign_in(k):
        t = client.post("/api/v1/auth/token", data={"username": full[k], "password": pw})
        assert t.status_code == 200, (k, t.status_code, t.text[:200])
        return {"Authorization": f"Bearer {t.json()['access_token']}"}
    return full, sign_in


def _same(ra, rn, a_id, n_id, what):
    assert ra.status_code == rn.status_code, (what, ra.status_code, rn.status_code, ra.text[:200])
    assert ra.text.replace(str(a_id), "<ID>") == rn.text.replace(str(n_id), "<ID>"), (what, ra.text[:300], rn.text[:300])


def _entity(owner_name, owner_id):
    from agentic_core.api import vsb as V
    vid = f"vsb-{uuid.uuid4().hex[:10]}"
    V._save_vsb({"vsb_id": vid, "name": f"G16 made-up business {vid[-4:]}", "owner_id": owner_name,
                 "owner_account_id": owner_id, "stage": "launch", "status": "operating",
                 "created_at": "2026-12-01T00:00:00Z"})
    return vid


def _in(days=0.0, hours=0.0):
    t = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=days, hours=hours)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _doc(vid=None):
    from agentic_core.migration import synthetic
    return {"entity_target": {"kind": "existing", "vsb_id": vid} if vid else {"kind": "new", "name": "G16 bakery"},
            "sources": [{"source_id": synthetic.make_source()["source_id"]}],
            "datasets": ["customers", "invoices"], "operations": ["read", "stage", "import"],
            "purposes": ["move the business's own records onto the platform"], "expires_at": _in(days=30),
            "basis_of_authority": "the business's sole director (as stated)"}


def _w464(monkeypatch, CC):
    async def _q(prompt, agent=None, **kw):
        return "[TWIN: PASS]" if agent == "cca_twin_prevalidation" else "[DECISION: APPROVED]"

    async def _qm(*a, **k):
        return {"output": await _q(*a, **k), "served_by": "test-stub", "is_external": False}
    monkeypatch.setattr(CC.gateway, "query", _q)
    monkeypatch.setattr(CC.gateway, "query_meta", _qm)
    real_ctx = CC.biobus.organism_context

    def _ctx():
        c = dict(real_ctx())
        c["composite_health"] = 0.87
        c["immune"] = {**(c.get("immune") or {}), "threat_level": "NOMINAL"}
        c["composite_health_measured_only"] = 0.87
        c["composite_health_measured_weight"] = c.get("composite_health_measured_weight") or 0.4
        c["mode_decidable"] = True
        return c
    monkeypatch.setattr(CC.biobus, "organism_context", _ctx)
    monkeypatch.setattr(CC, "_immune_threat", lambda: "NOMINAL")


def _one_person_mandate():
    """Sign-in off: the one person of the install makes a mandate (synthetic only)."""
    from agentic_core.config import single_user_owner
    from agentic_core.migration import mandate as M
    by = single_user_owner()
    return M.make(_doc(), by=by)["mandate_id"], by


def _land(mid, by, name, data):
    from agentic_core.migration import staging as ST
    item, p = ST.new_upload(mid)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return ST.land(mid, item, name, by=by)


def _zip(members, method=zipfile.ZIP_DEFLATED):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", method) as z:
        for m in members:
            if isinstance(m, zipfile.ZipInfo):
                z.writestr(m, b"x")
            else:
                name, data = m
                z.writestr(name, data)
    return b.getvalue()


def _xlsx(build, extra=()):
    import openpyxl
    wb = openpyxl.Workbook()
    build(wb)
    b = io.BytesIO()
    wb.save(b)
    if not extra:
        return b.getvalue()
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(b.getvalue())) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for i in src.infolist():
            dst.writestr(i, src.read(i.filename))
        for name, data in extra:
            dst.writestr(name, data)
    return out.getvalue()


def _pdf_with_stream(raw_len, extra=b""):
    data = zlib.compress(b"\0" * raw_len, 9)
    return (b"%PDF-1.4\n1 0 obj\n<< /Length " + str(len(data)).encode() + b" /Filter /FlateDecode >>\nstream\n"
            + data + b"\nendstream\nendobj\n" + extra + b"trailer\n<< >>\n%%EOF\n")


def _held_within(v, cap):
    assert v["counted"] <= cap + KIB64 and v["written"] <= cap + KIB64 and v["held_max"] <= KIB64, v


# ══ W3105 (BM-04; P16.5) ═══════════════════════════════════════════════════════════════════════════════════════════════

class _Stub:
    """A made-up source for the contract's own legs."""

    def __init__(self, **over):
        self.d = {"contract": "contract/1", "kind": "stub",
                  "capabilities": {"snapshot": True, "incremental": False, "attachments": False, "schema": True,
                                   "estimate": True, "revoke": True},
                  "limitations": ["a made-up source: it reads nothing"]}
        self.d.update(over)
        self.called = []

    def describe(self):
        return self.d

    def __getattr__(self, op):
        from agentic_core.migration import contract as C
        if op in C.OPERATIONS:
            def f(*a, **k):
                self.called.append(op)
                return [] if op == "discover" else {"op": op}
            return f
        raise AttributeError(op)


def test_w3105_the_source_contract_never_reports_an_uninspected_object_empty(tmp_path, monkeypatch):
    """W3105 (BM-04, P16.5). ACCEPT:
    L1 an object not inspected is never reported empty: an Inspection refuses a count for it; a report row saying
       empty for it is refused; a held upload, an unreadable workbook and an object past a limit are "not inspected"
       with the reason; only an object read whole with no record is "empty";
    L2 an undeclared capability is refused before the operation is attempted (read_changes on the file source; a
       stub's read_attachment with attachments false); an operation outside the fourteen is refused;
    L3 a source with no limitations section (missing, empty, blank) is refused; another contract version is refused;
       a source missing an operation is refused."""
    from agentic_core.migration import contract as C, staging as ST
    from agentic_core.migration.sources import files as F
    assert C.CONTRACT_VERSION == "contract/1" and len(C.OPERATIONS) == 14
    #  L1
    with pytest.raises(C.Refused):
        C.Inspection("sheet", False, "could not read it", records=0)
    with pytest.raises(C.Refused):
        C.Inspection("sheet", None, "not known", records=0)
    with pytest.raises(C.Refused):
        C.Inspection("sheet", True, "read", records=None)
    assert C.Inspection("x", True, "read", 0)["state"] == "empty"
    assert C.Inspection("x", False, "held")["state"] == "not inspected"
    with pytest.raises(C.Refused):
        C.check_report([{"object": "x", "inspected": False, "reason": "unreadable", "records": None, "state": "empty"}])
    with pytest.raises(C.Refused):
        C.check_report([{"object": "x", "inspected": None, "reason": "unknown", "records": 0}])
    mid, by = _one_person_mandate()
    held = _land(mid, by, "renamed.csv", b"MZ\x90\x00 an executable named as a CSV")
    broken = _land(mid, by, "broken.xlsx", _zip([("xl/workbook.xml", b"<not a workbook")]))
    empty = _land(mid, by, "header-only.csv", b"name,amount\n")
    deep = _land(mid, by, "deep.json", b"[" * 65 + b"]" * 65)
    rows = {r["object"]: r for r in ST.inspections(mid)}
    assert rows["renamed.csv"]["inspected"] is False and rows["renamed.csv"]["state"] == "not inspected"
    assert "quarantine" in rows["renamed.csv"]["reason"] and rows["renamed.csv"]["records"] is None
    assert rows["broken.xlsx"]["inspected"] is False and rows["broken.xlsx"]["state"] != "empty", rows["broken.xlsx"]
    assert rows["deep.json"]["inspected"] is False and "json_depth" in rows["deep.json"]["reason"]
    assert rows["header-only.csv"]["state"] == "empty" and rows["header-only.csv"]["inspected"] is True
    for r in rows.values():
        assert r["state"] != "empty" or r["inspected"] is True, r
    assert held["verdict"] == "quarantine" and broken["zone"] == "raw" and empty["zone"] == deep["zone"] == "raw"
    src = F.open_source(mid)
    disc = C.call(src, "discover")
    assert {r["object"] for r in disc} == set(rows)
    est = C.call(src, "estimate")
    assert est["not_inspected"] == 3 and est["inspected"] == 1, est
    #    a chart sheet is no table of cells: said, never empty
    import openpyxl

    def _chart(wb):
        wb.active.append(["n"])
        wb.active.append([1])
        wb.create_chartsheet("Chart")
    chart = _land(mid, by, "with-chart.xlsx", _xlsx(_chart))
    objs = {o["object"]: o for o in chart["objects"]}
    assert all(o["inspected"] is not True or o["object"].endswith("!Sheet") for o in objs.values()), objs
    assert all(o["state"] != "empty" for o in objs.values()), objs
    _ = openpyxl
    #  L2
    with pytest.raises(C.Refused) as e:
        C.call(src, "read_changes")
    assert "incremental" in str(e.value)
    stub = _Stub()
    with pytest.raises(C.Refused):
        C.call(stub, "read_attachment", "r", 0)
    assert "read_attachment" not in stub.called
    with pytest.raises(C.Refused):
        C.call(stub, "delete")
    assert C.call(stub, "read_batch")["op"] == "read_batch"
    #  L3
    for bad in ({"limitations": None}, {"limitations": []}, {"limitations": ["  "]}, {"contract": "contract/2"},
                {"capabilities": {"snapshot": True}}):
        with pytest.raises(C.Refused):
            C.admit(_Stub(**bad))
    lim = _Stub()
    del lim.d["limitations"]
    with pytest.raises(C.Refused) as e:
        C.admit(lim)
    assert "limitations" in str(e.value)

    class _Half:
        def describe(self):
            return _Stub().d
    with pytest.raises(C.Refused):
        C.admit(_Half())
    assert C.admit(src)["limitations"] and "no antivirus engine" in " ".join(C.admit(src)["limitations"])


def test_w3105_file_sources_hold_every_limit_never_evaluate_a_formula_and_neutralise_what_they_write(
        g16_client, monkeypatch, tmp_path):
    """W3105 (BM-04, P16.6). ACCEPT:
    L1 one leg per limit and refusal: bytes, rows, columns, cell length, JSON depth and string, line, XML depth and a
       document type, sheets, messages, attachments, calendar nesting, PDF pages and streams, archive members,
       uncompressed size, ratio, nesting, OOXML parts; a member named "..", "C:\\" or absolute, and a symlink; magic
       bytes that do not match (a renamed .exe, a PDF named .csv, an .xlsx that is not an archive); a macro carrier
       (.xlsm, a vbaProject.bin in an .xlsx); the disk pre-flight;
    L2 no more than the cap plus 64 KiB is written or held for any bomb: a 42.zip-shaped nest, an XLSX with a 1 GB
       sharedStrings.xml, a DOCX bomb and a PDF flate bomb, each made here;
    L3 a formula is never evaluated: a CSV's =HYPERLINK cell is kept as text and marked; an XLSX formula with no cached
       value is "not read", one with a cached value gives the value the file states;
    L4 a CSV the platform writes neutralises a leading formula character without breaking a negative amount;
    L5 the upload route keeps the body in the mandate's quarantine zone, counted, screened and read; its staging view
       is the representative's (another person and an administrator without a grant meet the unknown id)."""
    from agentic_core.migration import screens as SC, staging as ST, tickets
    from agentic_core.migration.sources import files as F
    assert (SC.MIGRATION_UNCOMPRESSED_MAX, SC.ZIP_MEMBERS_MAX, SC.ZIP_RATIO_MAX, SC.ZIP_NESTING_MAX,
            SC.OOXML_PART_MAX, SC.DISK_FACTOR, F.JSON_DEPTH_MAX, F.JSON_STRING_MAX, SC.CHUNK) == (
        1_000_000_000, 10_000, 100, 2, 64 * 1024 * 1024, 2, 64, 1_000_000, KIB64)
    assert tickets.MIGRATION_UPLOAD_CAP == 250 * 1024 * 1024
    mid, by = _one_person_mandate()

    def obj(name, data):
        it = _land(mid, by, name, data)
        assert it["verdict"] == "pass", it
        return it["objects"][0]

    def limit(name, data, want):
        o = obj(name, data)
        assert o["inspected"] is False and o.get("limit") == want and o["state"] == "not inspected", (want, o)

    def screened(name, data, verdict, want=None):
        it = _land(mid, by, name, data)
        assert it["verdict"] == verdict, (name, it)
        if want:
            assert it["limit"] == want, (name, it)
        assert it["zone"] == "quarantine" and it["objects"] == []
        return it

    #  L1 every made-up fixture is read whole by its reader
    for f in sorted(FIX.iterdir()):
        o = obj(f.name, f.read_bytes())
        assert o["inspected"] is True and o["records"] >= 1, (f.name, o)
    #  L1 the readers' limits
    monkeypatch.setattr(F, "MAX_ROWS", 5)
    limit("rows.csv", b"n\n" + b"1\n" * 6, "rows")
    assert obj("rows-ok.csv", b"n\n" + b"1\n" * 5)["records"] == 5
    monkeypatch.setattr(F, "MAX_ROWS", 1_000_000)
    monkeypatch.setattr(F, "MAX_COLUMNS", 5)
    limit("cols.csv", b"a,b,c,d,e,f\n1,2,3,4,5,6\n", "columns")
    monkeypatch.setattr(F, "MAX_COLUMNS", 512)
    monkeypatch.setattr(F, "MAX_CELL", 30)
    limit("cell.csv", b"a\n" + b"y" * 31 + b"\n", "cell")
    monkeypatch.setattr(F, "MAX_CELL", 32_767)
    limit("deep.json", b"[" * 65 + b"]" * 65, "json_depth")
    assert obj("deep-ok.json", b"[" * 64 + b"]" * 64)["inspected"] is True
    monkeypatch.setattr(F, "JSON_STRING_MAX", 10)
    limit("str.json", json.dumps([{"s": "z" * 11}]).encode(), "json_string")
    monkeypatch.setattr(F, "JSON_STRING_MAX", 1_000_000)
    monkeypatch.setattr(F, "LINE_MAX", 50)
    limit("line.jsonl", b'{"a": "' + b"q" * 60 + b'"}\n', "line")
    monkeypatch.setattr(F, "LINE_MAX", 2 * 1024 * 1024)
    limit("deep.xml", b"<r>" + b"<a>" * 70 + b"</a>" * 70 + b"</r>", "xml_depth")
    dtd = b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY e "x">]><r><a>&e;</a></r>'
    screened("entity.xml", dtd, "quarantine")
    monkeypatch.setattr(F, "XLSX_SHEETS_MAX", 1)
    limit("sheets.xlsx", _xlsx(lambda wb: wb.create_sheet("two")), "sheets")
    monkeypatch.setattr(F, "XLSX_SHEETS_MAX", 256)
    msg = (b"From: one\nTo: two\nSubject: s\n\nhello\n")
    monkeypatch.setattr(F, "MBOX_MESSAGES_MAX", 2)
    limit("box.mbox", (b"From x Thu Jan  1 00:00:00 2026\n" + msg + b"\n") * 3, "messages")
    monkeypatch.setattr(F, "MBOX_MESSAGES_MAX", 100_000)
    from email.message import EmailMessage
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = "one", "two", "attachments"
    m.set_content("body text")
    for k in range(2):
        m.add_attachment(b"made-up bytes", maintype="application", subtype="octet-stream", filename=f"f{k}.bin")
    monkeypatch.setattr(F, "ATTACHMENTS_MAX", 1)
    limit("two.eml", bytes(m), "attachments")
    monkeypatch.setattr(F, "ATTACHMENTS_MAX", 1_000)
    eml = obj("two-ok.eml", bytes(m))
    assert eml["records"] == 1
    monkeypatch.setattr(F, "ICAL_NESTING_MAX", 1)
    limit("cal.ics", b"BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:x\nEND:VEVENT\nEND:VCALENDAR\n", "calendar_nesting")
    monkeypatch.setattr(F, "ICAL_NESTING_MAX", 8)
    from pypdf import PdfWriter
    w = PdfWriter()
    w.add_blank_page(width=72, height=72)
    pb = io.BytesIO()
    w.write(pb)
    monkeypatch.setattr(F, "PDF_PAGES_MAX", 0)
    limit("pages.pdf", pb.getvalue(), "pdf_pages")
    monkeypatch.setattr(F, "PDF_PAGES_MAX", 2_000)
    assert obj("pages-ok.pdf", pb.getvalue())["records"] == 1
    from agentic_core.migration import tickets as T
    monkeypatch.setattr(T, "MIGRATION_UPLOAD_CAP", 10)
    limit("bytes.csv", b"n\n12345678901\n", "bytes")
    monkeypatch.setattr(T, "MIGRATION_UPLOAD_CAP", 250 * 1024 * 1024)
    #  L1 the screens' limits and refusals
    assert _land(mid, by, "members.zip", _zip([(f"m{k}.csv", b"n\n1\n") for k in range(11)]))["verdict"] == "pass"
    monkeypatch.setattr(SC, "ZIP_MEMBERS_MAX", 10)
    screened("members2.zip", _zip([(f"m{k}.csv", b"n\n1\n") for k in range(11)]), "refused", "members")
    monkeypatch.setattr(SC, "ZIP_MEMBERS_MAX", 10_000)
    screened("ratio.zip", _zip([("z.csv", b"0" * (2 * 1024 * 1024))]), "refused", "ratio")
    for k, bad in enumerate(("../up.csv", "C:\\win.csv", "/abs.csv", "a/../../b.csv")):
        screened(f"path-{k}.zip", _zip([(bad, b"n\n1\n")]), "refused", "path")
    link = zipfile.ZipInfo("link.csv")
    link.external_attr = (0o120777 << 16)
    screened("link.zip", _zip([link]), "refused", "symlink")
    inner = _zip([("in.csv", b"n\n1\n")])
    mid2 = _zip([("inner.zip", inner)])
    assert _land(mid, by, "nest2.zip", mid2)["verdict"] == "pass"
    screened("nest3.zip", _zip([("mid.zip", _zip([("deeper.zip", mid2)]))]), "refused", "nesting")
    screened("renamed.csv", b"MZ\x90\x00\x03 a program", "quarantine")
    screened("pdf-named.csv", b"%PDF-1.4 not a table", "quarantine")
    screened("not-a-zip.xlsx", b"name,amount\n", "quarantine")
    screened("script.json", b"#!/bin/sh\necho made-up\n", "quarantine")
    screened("program.exe", b"MZ\x90\x00", "refused", "kind")
    screened("macro.xlsm", _xlsx(lambda wb: None), "quarantine")
    screened("vba.xlsx", _xlsx(lambda wb: None, extra=[("xl/vbaProject.bin", b"\xd0\xcf\x11\xe0 made-up")]),
             "quarantine")
    screened("script-inside.zip", _zip([("run.ps1", b"made-up")]), "quarantine")
    monkeypatch.setattr(SC, "OOXML_PART_MAX", 100_000)
    monkeypatch.setattr(SC, "ZIP_RATIO_MAX", 10 ** 9)
    screened("part.xlsx", _xlsx(lambda wb: None, extra=[("xl/sharedStrings.xml", b"<sst/>" + b" " * 200_000)]),
             "refused", "ooxml_part")
    monkeypatch.setattr(SC, "OOXML_PART_MAX", 64 * 1024 * 1024)
    monkeypatch.setattr(SC, "PDF_STREAM_MAX", 1024 * 1024)
    screened("stream.pdf", _pdf_with_stream(3 * 1024 * 1024), "refused", "pdf_stream")
    monkeypatch.setattr(SC, "PDF_STREAM_MAX", 64 * 1024 * 1024)
    screened("active.pdf", _pdf_with_stream(10, b"2 0 obj\n<< /S /JavaScript /JS (x) >>\nendobj\n"), "quarantine")
    real_usage = SC.shutil.disk_usage
    monkeypatch.setattr(SC.shutil, "disk_usage", lambda p: type("U", (), {"free": 2 * 1_000_000_000 - 1})())
    with pytest.raises(ST.Refused) as e:
        ST.new_upload(mid)
    assert e.value.status == 507
    monkeypatch.setattr(SC.shutil, "disk_usage", real_usage)

    #  L2 bombs, each made here: no more than the cap plus 64 KiB counted, written or held
    cap = 4 * 1024 * 1024
    monkeypatch.setattr(SC, "MIGRATION_UNCOMPRESSED_MAX", cap)
    monkeypatch.setattr(SC, "ZIP_RATIO_MAX", 10 ** 9)
    leaf = _zip([(f"z{k}.csv", b"0" * (3 * 1024 * 1024)) for k in range(4)])
    nest = _zip([(f"l{k}.zip", leaf) for k in range(4)])
    v = SC.screen_file(_write(tmp_path, "42.zip", _zip([(f"n{k}.zip", nest) for k in range(4)])), "42.zip",
                       spill=tmp_path / "spill42")
    assert v["verdict"] == "refused" and v["limit"] in ("uncompressed", "nesting"), v
    _held_within(v, cap)
    v = SC.screen_file(_write(tmp_path, "flat.zip", _zip([("a.csv", b"0" * (3 * 1024 * 1024)),
                                                           ("b.csv", b"0" * (3 * 1024 * 1024))])), "flat.zip")
    assert v["verdict"] == "refused" and v["limit"] == "uncompressed", v
    _held_within(v, cap)
    monkeypatch.setattr(SC, "ZIP_RATIO_MAX", 100)
    big = tmp_path / "ss.xlsx"
    with zipfile.ZipFile(big, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        with z.open("xl/sharedStrings.xml", "w", force_zip64=True) as f:
            chunk = b" " * (1024 * 1024)
            for _ in range(1024):
                f.write(chunk)
    v = SC.screen_file(big, "ss.xlsx")
    assert v["verdict"] == "refused" and v["limit"] in ("ratio", "ooxml_part", "uncompressed"), v
    _held_within(v, cap)
    import docx
    d = docx.Document()
    d.add_paragraph("made-up text")
    db = io.BytesIO()
    d.save(db)
    bomb = _write(tmp_path, "bomb.docx", _zip_add(db.getvalue(), [("word/bomb.xml", b"<a>" + b" " * (20 * 1024 * 1024))]))
    v = SC.screen_file(bomb, "bomb.docx")
    assert v["verdict"] == "refused", v
    _held_within(v, cap)
    v = SC.screen_file(_write(tmp_path, "bomb.pdf", _pdf_with_stream(20 * 1024 * 1024)), "bomb.pdf")
    assert v["verdict"] == "refused" and v["limit"] in ("uncompressed", "pdf_stream"), v
    _held_within(v, cap)
    #    an ordinary package is read in chunks too: nothing above 64 KiB is held at once
    ok = SC.screen_file(_write(tmp_path, "ok.xlsx", _xlsx(lambda wb: [wb.active.append([f"cell {k} " * 40])
                                                                     for k in range(2000)])), "ok.xlsx")
    assert ok["verdict"] == "pass" and ok["counted"] > KIB64 and ok["held_max"] <= KIB64, ok
    monkeypatch.setattr(SC, "MIGRATION_UNCOMPRESSED_MAX", 1_000_000_000)

    #  L3 a formula is never evaluated
    csv_ = obj("formula.csv", b'name,link\none,"=HYPERLINK(""http://example.invalid"",""x"")"\ntwo,=1+1\n')
    recs = {r["values"]["name"]: r for r in ST.zone_records(mid, "raw") if r["object"] == "formula.csv"}
    assert csv_["records"] == 2 and recs["two"]["values"]["link"] == "=1+1" and recs["two"]["formula_like"] == ["link"]
    assert recs["one"]["values"]["link"].startswith("=HYPERLINK(")

    def _formulas(wb):
        ws = wb.active
        ws.append(["n", "sum"])
        ws.append([1, "=1+1"])
    raw_x = _xlsx(_formulas)
    o = obj("formula.xlsx", raw_x)
    r = [x for x in ST.zone_records(mid, "raw") if x["object"] == "formula.xlsx!Sheet"][0]
    assert o["records"] == 1 and r["values"]["sum"] is None and r["not_read"]["fields"] == ["sum"], r
    assert "never evaluated" in r["not_read"]["why"]
    cached = _rewrite(raw_x, "xl/worksheets/sheet1.xml", lambda x: x.replace(b"<f>1+1</f>", b"<f>1+1</f><v>7</v>")
                      .replace(b"<f>1+1</f><v></v>", b"<f>1+1</f><v>7</v>"))
    obj("cached.xlsx", cached)
    r = [x for x in ST.zone_records(mid, "raw") if x["object"] == "cached.xlsx!Sheet"][0]
    assert r["values"]["sum"] == 7 and r["from_formula_cache"] == ["sum"] and "not_read" not in r, r

    #  L4 what the platform writes
    out = SC.export_csv(["who", "amount", "note"], [["=1+1", "-12.50", "-12.50"], ["@SUM(A1)", "=2", "+44 made up"],
                                                    ["\tTAB", "3", "plain"]], ["text", "money", "text"])
    lines = out.split("\n")
    assert lines[1] == "'=1+1,-12.50,'-12.50" and lines[2] == "'@SUM(A1),'=2,'+44 made up", out
    assert lines[3].startswith("'\tTAB") and "\r" not in out
    SC.write_csv(tmp_path / "out.csv", ["a"], [["=x"]])
    assert (tmp_path / "out.csv").read_bytes() == b"a\n'=x\n"

    #  L5 the upload route
    client = g16_client
    full, sign_in = _people(client, monkeypatch, tmp_path, "w3105", users=("a", "b"), admins=("adm",))
    H = {k: sign_in(k) for k in ("a", "b", "adm")}
    vid = _entity(full["a"], f"{full['a']}-id")
    rep = {"username": full["a"], "user_id": f"{full['a']}-id", "role": "user"}
    from agentic_core.migration import mandate as M
    mid_a = M.make(_doc(vid), by=rep)["mandate_id"]
    body = (FIX / "customers.csv").read_bytes()
    r = client.post(f"/api/v1/migrations/{mid_a}/files", headers={**H["a"], "x-file-name": "customers.csv"},
                    content=body)
    assert r.status_code == 200 and r.json()["kept"] is True and r.json()["item"]["zone"] == "raw", r.text[:300]
    assert r.json()["received_bytes"] == len(body) and "no antivirus engine" in r.json()["item"]["said"]
    s = client.get(f"/api/v1/migrations/{mid_a}/staging", headers=H["a"]).json()
    assert s["zones"]["raw"] == r.json()["item"]["objects"][0]["records"] > 0, s
    nid = str(uuid.uuid4())
    for who in ("b", "adm"):
        _same(client.get(f"/api/v1/migrations/{mid_a}/staging", headers=H[who]),
              client.get(f"/api/v1/migrations/{nid}/staging", headers=H[who]), mid_a, nid, f"staging as {who}")
        _same(client.post(f"/api/v1/migrations/{mid_a}/files", headers={**H[who], "x-file-name": "x.csv"},
                          content=b"n\n1\n"),
              client.post(f"/api/v1/migrations/{nid}/files", headers={**H[who], "x-file-name": "x.csv"},
                          content=b"n\n1\n"), mid_a, nid, f"upload as {who}")
    monkeypatch.setattr(T, "MIGRATION_UPLOAD_CAP", 100)
    r = client.post(f"/api/v1/migrations/{mid_a}/files", headers={**H["a"], "x-file-name": "big.csv"},
                    content=b"n\n" + b"1\n" * 200)
    assert r.status_code == 413, r.text[:200]
    from agentic_core.migration import mandate as _M         # review 2 of G16: a refused body leaves no part-file
    assert not list(_M.zone_path(mid_a, "quarantine", "files").glob("*.upload"))


def _write(tmp_path, name, data):
    p = tmp_path / f"{uuid.uuid4().hex[:6]}-{name}"
    p.write_bytes(data)
    return p


def _zip_add(base, extra):
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(base)) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for i in src.infolist():
            dst.writestr(i, src.read(i.filename))
        for name, data in extra:
            dst.writestr(name, data)
    return out.getvalue()


def _rewrite(base, member, fn):
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(base)) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for i in src.infolist():
            data = src.read(i.filename)
            dst.writestr(i, fn(data) if i.filename == member else data)
    return out.getvalue()


# ══ W3106 (BM-05; P16.7, P16.8) ════════════════════════════════════════════════════════════════════════════════════════

def test_w3106_a_record_never_skips_a_zone_quarantine_opens_only_to_a_person_and_the_zones_are_erased(
        g16_client, monkeypatch, tmp_path):
    """W3106 (BM-05, P16.7). ACCEPT:
    L1 a record never skips a zone: a move from raw to validated, or from quarantine to normalised, is refused; a step
       writes no record that is not validated; normalising touches nothing held in quarantine;
    L2 a quarantined item reaches normalised only with a person's release (migration.release, MEDIUM): no approval, a
       model's marker, the biobus, another item's approval or a reused approval is refused; an upload that passed a
       limit is never released; with a person's approval bound to the item and its sha256 it moves to raw, then on;
    L3 the zones are erased with the mandate (no file left in any zone) or per subject (the subject's records a
       tombstone in every zone, the uploads that held them erased whole, the others kept)."""
    from agentic_core.api import change_control as CC
    from agentic_core.migration import execute as X, mandate as M, spec as S, staging as ST
    from agentic_core.ops import approvals as A
    client = g16_client
    monkeypatch.setattr(A, "store_path", lambda: tmp_path / "w3106_approvals.json")
    monkeypatch.setenv(A.CAP_SETTING, "60")
    _w464(monkeypatch, CC)
    full, sign_in = _people(client, monkeypatch, tmp_path, "w3106", users=("b",), admins=("rep", "board", "filer"))
    H = {k: sign_in(k) for k in ("rep", "board", "filer")}
    rep = {"username": full["rep"], "user_id": f"{full['rep']}-id", "role": "admin"}
    vid = _entity(full["rep"], rep["user_id"])
    mid = M.make(_doc(vid), by=rep)["mandate_id"]

    def approve(kind, args):
        r = client.post("/api/v1/ops/approvals", headers=H["filer"], json={
            "action_id": kind, "targets": [mid], "environment": A.machine_environment()[0],
            "expires_at": _in(hours=2), "args": args})
        assert r.status_code == 200, r.text[:400]
        cid = r.json()["cca_id"]
        r = client.post(f"/api/v1/cca/{cid}/review", headers=H["rep"],
                        json={"override_decision": "approved", "reviewer_notes": "w3106 a person's decision"})
        assert r.status_code == 200, r.text[:400]
        return cid

    good = _land(mid, rep, "customers.csv", (FIX / "customers.csv").read_bytes())
    held = _land(mid, rep, "customers.xlsm", _xlsx(lambda wb: [wb.active.append(["name"]), wb.active.append(["one"])]))
    bomb = _land(mid, rep, "ratio.zip", _zip([("z.csv", b"0" * (2 * 1024 * 1024))]))
    assert good["zone"] == "raw" and held["zone"] == bomb["zone"] == "quarantine" and bomb["verdict"] == "refused"
    raw_refs = sorted(r["source_ref"] for r in ST.zone_records(mid, "raw"))
    #  L1
    with pytest.raises(ST.Refused):
        ST.move(mid, raw_refs[0], "validated", {"rule": "a planted skip"})
    with pytest.raises(ST.Refused):
        ST.move(mid, raw_refs[0], "imported", {"rule": "a planted skip"})
    with pytest.raises(ST.Refused):
        X.upsert(mid, raw_refs[0], {"n": 1})
    with pytest.raises(ST.Refused):
        ST.move(mid, f"{held['item_id']}:0:1", "normalised", {"rule": "a planted skip"})
    sp = S.identity()
    assert ST.normalise(mid, sp)["moved"] == len(raw_refs)
    assert ST.zone_of(mid, raw_refs[0]) == "normalised"
    assert all(r["item"] != held["item_id"] for r in ST._read(mid)["records"].values())
    #  L2
    args = {"item_id": held["item_id"], "sha256": held["sha256"]}         # bound to the item and its bytes
    assert ST.release_args(mid, held["item_id"]) == args
    with pytest.raises(ST.Refused):
        ST.release(mid, held["item_id"], "cca-none")
    with pytest.raises(ST.Refused):
        ST.release(mid, bomb["item_id"], approve("migration.release", ST.release_args(mid, bomb["item_id"])))
    for by in ("biobus", "cca_ai_model_marker"):
        cid = approve("migration.release", args)
        c = CC._load_change(cid)
        for e in c["audit_trail"]:
            if e.get("event") == "approved":
                e["by"] = by
        (CC._CCA_STORE / f"{cid}.json").write_text(json.dumps(c), encoding="utf-8", newline="\n")
        with pytest.raises(ST.Refused) as e:
            ST.release(mid, held["item_id"], cid)
        assert "does not hold" in str(e.value), (by, str(e.value))
    other = approve("migration.release", {"item_id": held["item_id"], "sha256": "0" * 64})
    with pytest.raises(ST.Refused):
        ST.release(mid, held["item_id"], other)
    assert ST.item_view(mid, held["item_id"])["zone"] == "quarantine"
    cid = approve("migration.release", args)
    it = ST.release(mid, held["item_id"], cid)
    assert it["zone"] == "raw" and it["release"]["approval_id"] == cid and it["objects"][0]["records"] == 1
    ref = next(r for r, v in ST._read(mid)["records"].items() if v["item"] == held["item_id"])
    hist = ST._read(mid)["records"][ref]["history"]
    assert [h["zone"] for h in hist] == ["quarantine", "raw"] and hist[1]["rule"] == "released by a person"
    with pytest.raises(ST.Refused):
        ST.release(mid, held["item_id"], cid)
    ST.normalise(mid, sp)
    assert ST.zone_of(mid, ref) == "normalised"
    ST.validate(mid, sp)
    assert ST.zone_of(mid, ref) == "validated"
    #  L3 per subject, then the whole mandate
    subj = [r for r in raw_refs[:1]]
    out = ST.erase_subject(mid, subj, by=rep, reason="w3106 a made-up subject's erasure")
    assert out["records"] == 1 and out["files"] >= 1
    for z in ST.ZONES:
        d = ST._zone_read(mid, z)
        if subj[0] in d:
            #  CHANGED ON PURPOSE (G37, BM-17): the tombstone says when, the journal line and why; the row is kept
            assert {k: v for k, v in d[subj[0]].items() if k != "tombstone"} == {"source_ref": subj[0], "erased": True}
            assert set(d[subj[0]]["tombstone"]) == {"erased_at", "journal_id", "reason"}, (z, d[subj[0]])
    assert not M.zone_path(mid, "raw", "files", good["item_id"]).exists()
    assert ST.zone_of(mid, ref) == "validated"                     # another upload's record stays
    with pytest.raises(ST.Refused):
        ST.erase_mandate(mid, by={"username": full["b"], "user_id": f"{full['b']}-id", "role": "user"}, reason="x")
    out = ST.erase_mandate(mid, by=rep, reason="w3106 the whole mandate erased")
    left = [p for z in ST.ZONES + (ST.AFTER_VALIDATED,) for p in M.zone_path(mid, z).rglob("*") if p.is_file()]
    assert left == [] and out["scope"] == "mandate"
    assert all(not M.zone_path(mid, z).exists() for z in ST.ZONES + (ST.AFTER_VALIDATED,))
    text = ST._index_path(mid).read_text(encoding="utf-8")
    assert "customers.csv" not in text and "customers.xlsm" not in text


def test_w3106_the_mapping_spec_runs_no_code_and_no_model_applies_a_line(monkeypatch, tmp_path):
    """W3106 (BM-05, P16.8). ACCEPT:
    L1 an unknown operation is refused, and so is a line carrying an expression or code; a value is never evaluated;
    L2 a spec without a version or a digest is refused, and one whose digest is not its own;
    L3 a proposed line stays proposed until a person accepts it (never a loop principal, the biobus or an MCP client):
       apply() never runs it;
    L4 the proposal call receives field names, types and counts only (a planted value never reaches the stub), under
       the customer_import class, which the gateway refuses for every model;
    L5 money is Decimal only (a binary float refused) in whole minor units; a spec never fabricates a signature, an
       approval or an audit-trail field; a remediation of an identity or finance field is an exception for a person."""
    from agentic_core.ai import data_class as dc
    from agentic_core.ai.gateway import gateway
    from agentic_core.migration import spec as S, staging as ST
    from agentic_core.migration.sources import files as F
    base = {"spec_id": "customers", "version": 1, "dataset": "customers", "rules": [], "lines": []}
    #  L1
    for bad in ({"line_id": "l", "op": "eval", "field": "x"}, {"line_id": "l", "op": "python", "code": "1"},
                {"line_id": "l", "op": "rename", "from": "a", "to": "b", "expr": "__import__('os')"},
                {"line_id": "l", "op": "lookup", "field": "a", "table": {}, "lambda": "x"}):
        with pytest.raises(S.Refused):
            S.check(S.sealed({**base, "lines": [bad]}))
    sp = S.sealed({**base, "lines": [{"line_id": "c", "op": "constant", "to": "note", "value": "__import__('os')"},
                                      {"line_id": "k", "op": "constant", "to": "calc", "value": "1+1"}]})
    out = S.apply(sp, {})["values"]
    assert out == {"note": "__import__('os')", "calc": "1+1"}, out
    #  L2
    for drop in ("version", "digest"):
        doc = dict(sp)
        doc.pop(drop)
        with pytest.raises(S.Refused):
            S.check(doc)
    with pytest.raises(S.Refused):
        S.check({**S.sealed(base), "version": 0})
    for bad_v in (None, 0, "1", True):                              # sealed over its own body: only the version fails
        doc = S.sealed({**{k: v for k, v in base.items() if k != "version"},
                        **({} if bad_v is None else {"version": bad_v})})
        with pytest.raises(S.Refused) as e:
            S.check(doc)
        assert "version" in str(e.value), (bad_v, str(e.value))
    with pytest.raises(S.Refused):
        S.check({**sp, "lines": sp["lines"][:1]})                   # changed after it was sealed
    #  L3, L4
    mid, by = _one_person_mandate()
    planted = f"PLANTED-VALUE-{uuid.uuid4().hex[:8]}"
    _land(mid, by, "customers.csv", (FIX / "customers.csv").read_bytes().replace(b"Customer One", planted.encode()))
    schema = F.FileSource(mid).schema()
    assert schema["records"] > 0 and schema["fields"]
    seen = []

    def stub(payload):
        seen.append(json.dumps(payload))
        assert dc.current() == "customer_import"
        return [{"op": "rename", "from": "Name", "to": "name"}, {"op": "eval", "field": "x"},
                {"op": "rename", "from": "Amount", "to": "amount", "status": "accepted", "accepted_by": "the model"}]
    v2 = S.propose_with(stub, schema, S.sealed(base), proposed_by="a stub model")
    assert planted not in seen[0] and "Customer" not in seen[0] and "-12.50" not in seen[0], seen[0]
    assert S.FENCE_OPEN in seen[0] and '"count"' in seen[0] and '"types"' in seen[0]
    assert v2["version"] == 2 and [ln["status"] for ln in v2["lines"]] == ["proposed", "proposed"], v2["lines"]
    assert all(ln["evidence_state"] == "AI-inferred" for ln in v2["lines"])
    S.check(v2)
    assert "name" not in S.apply(v2, {"Name": "x"})["values"]          # inert
    loop = {"username": "loop-builder", "user_id": "w3106-loop", "role": "loop_principal",
            "account_kind": "loop_principal", "made_by": "loop_principals", "loop_role": "builder"}
    for who in (loop, {"username": "biobus", "user_id": "w3106-bb", "role": "admin"},
                {"username": "w3106-mcp", "user_id": "w3106-mcp", "role": "user", "account_kind": "mcp_client"}):
        with pytest.raises(S.Refused):
            S.accept_line(v2, v2["lines"][0]["line_id"], by=who)
    planted_accept = json.loads(json.dumps(v2))
    planted_accept["lines"][0]["status"] = "accepted"
    with pytest.raises(S.Refused):
        S.check(S.sealed(planted_accept))                             # a proposed line marked accepted by hand
    v3 = S.accept_line(v2, v2["lines"][0]["line_id"], by=by)
    assert v3["version"] == 3 and S.apply(v3, {"Name": "x"})["values"] == {"name": "x"}

    def calls_a_model(payload):
        return asyncio.run(gateway.query_meta("map these fields", agent="w3106"))
    with pytest.raises(dc.CustomerImportRefused):
        S.propose_with(calls_a_model, schema, S.sealed(base), proposed_by="a model")
    #  L5
    money = S.sealed({**base, "lines": [{"line_id": "m", "op": "money", "field": "amt", "currency": "GBP"}]})
    assert S.apply(money, {"amt": "-12.50"})["values"]["amt"] == -1250
    assert S.apply(money, {"amt": "£1,234.5"})["values"]["amt"] == 123450
    for bad in (12.5, "1.005"):
        with pytest.raises(S.LineFailed):
            S.apply(money, {"amt": bad})
    for field in ("signed_by", "approved_by", "qp_release", "audit_trail"):
        with pytest.raises(S.Refused):
            S.check(S.sealed({**base, "lines": [{"line_id": "f", "op": "constant", "to": field, "value": "x"}]}))
        with pytest.raises(S.Refused):
            S.check(S.sealed({**base, "lines": [{"line_id": "f", "op": "rename", "from": "a", "to": field}]}))
    for field in ("customer_name", "email", "iban"):
        with pytest.raises(S.Refused) as e:
            S.check(S.sealed({**base, "lines": [{"line_id": "t", "op": "trim", "field": field}]}))
        assert "exception for a person" in str(e.value)
    with pytest.raises(S.Refused):
        S.check(S.sealed({**base, "rules": [{"rule": "pattern", "field": "x", "pattern": "^(a+)+$"}]}))
    #    review 2 of G16: what a line reads is named as what it writes; a range's bounds are numbers
    for bad in ({"line_id": "r", "op": "rename", "to": "x"}, {"line_id": "r", "op": "rename", "from": ["a"], "to": "x"},
                {"line_id": "r", "op": "join", "fields": ["a", 1], "sep": " ", "to": "x"},
                {"line_id": "r", "op": "lookup", "to": "x", "table": {}},
                {"line_id": "r", "op": "money", "to": "x", "currency": "GBP"}):
        with pytest.raises(S.Refused):
            S.check(S.sealed({**base, "lines": [bad]}))
    for bad in ({"rule": "range", "field": "n", "min": "abc"}, {"rule": "range", "field": "n"},
                {"rule": "range", "field": "n", "max": True}, {"rule": "range", "field": "n", "min": "NaN"}):
        with pytest.raises(S.Refused):
            S.check(S.sealed({**base, "rules": [bad]}))
    ranged = S.sealed({**base, "rules": [{"rule": "range", "field": "n", "min": 0, "max": "9.5"}]})
    assert S.validate(ranged, [{"n": "3"}, {"n": "10"}]) == [[], ["n: out of range"]]
    rules = S.sealed({**base, "rules": [{"rule": "required", "field": "n"}, {"rule": "unique", "field": "n"},
                                        {"rule": "pattern", "field": "pc", "pattern": "uk_postcode"}]})
    assert S.validate(rules, [{"n": 1, "pc": "SW1A 1AA"}, {"n": 1}, {"pc": "x"}]) == [
        ["n: not unique"], ["n: not unique"], ["n: required", "pc: not a uk_postcode"]]
    #    the no-model path: the identity spec stages every raw record
    assert ST.normalise(mid, S.identity())["moved"] == schema["records"]


# ══ W3107 (BM-06; P16.9) ═══════════════════════════════════════════════════════════════════════════════════════════════

def test_w3107_the_crosswalk_never_guesses_never_rewrites_imports_no_secret_and_is_its_mandates_own(
        g16_client, monkeypatch, tmp_path):
    """W3107 (BM-06, P16.9). ACCEPT:
    L1 two candidates make an exception, never a guess; one candidate under a weaker rule makes one; a person with a
       candidate is never merged automatically (an exception, and joining needs a HIGH migration.remediate_sensitive
       approval ratified by the Board); a person decides an exception, never a rule;
    L2 an entry is never rewritten, only superseded by an appended one: the current mapping is the newest; an entry
       changed on disk refuses the whole crosswalk; a write that changes a kept entry is refused;
    L3 no password, hash or token is imported (by a field's name and a value's shape): in a match key, a directory
       file, a staged record and a step's write; a directory imports as records, never as sign-in accounts;
    L4 a crosswalk read across mandates is an unknown id: another person and an administrator without a grant meet
       "no such mandate", as for an id that names none."""
    from agentic_core.api import change_control as CC
    from agentic_core.auth import core as AC
    from agentic_core.migration import crosswalk as XW, execute as X, mandate as M, spec as S, staging as ST
    from agentic_core.ops import approvals as A
    client = g16_client
    monkeypatch.setattr(A, "store_path", lambda: tmp_path / "w3107_approvals.json")
    monkeypatch.setenv(A.CAP_SETTING, "60")
    _w464(monkeypatch, CC)
    full, sign_in = _people(client, monkeypatch, tmp_path, "w3107", users=("b",), admins=("rep", "board", "filer"))
    H = {k: sign_in(k) for k in ("rep", "board", "filer")}
    rep = {"username": full["rep"], "user_id": f"{full['rep']}-id", "role": "admin"}
    other = {"username": full["b"], "user_id": f"{full['b']}-id", "role": "user"}
    board = {"username": full["board"], "user_id": f"{full['board']}-id", "role": "admin"}
    vid = _entity(full["rep"], rep["user_id"])
    mid = M.make(_doc(vid), by=rep)["mandate_id"]
    mail = "one" + "@" + "example.invalid"
    cands = [{"ws_id": "ws-" + "a" * 20, "keys": {"normalised_email": mail.upper(), "company_number": "01234567"}},
             {"ws_id": "ws-" + "b" * 20, "keys": {"company_number": "01234567", "exact_external_id": "E-9"}}]
    #  L1
    r = XW.resolve(mid, "files", "organisation", "S-1", {"company_number": "0123 4567"}, cands)
    assert "exception" in r and sorted(r["exception"]["candidates"]) == ["ws-" + "a" * 20, "ws-" + "b" * 20], r
    assert XW.current(mid, "files", "organisation", "S-1") is None
    r = XW.resolve(mid, "files", "organisation", "S-2", {"composite": ["x", "y"]},
                   [{"ws_id": "ws-" + "c" * 20, "keys": {"composite": ["X ", "y"]}}])
    assert "exception" in r and "weaker rule" in r["exception"]["why"], r
    r = XW.resolve(mid, "files", "organisation", "S-3", {"exact_external_id": "E-9"}, cands)
    assert r["entry"]["ws_id"] == "ws-" + "b" * 20 and r["entry"]["evidence_state"] == "source-confirmed"
    p = XW.resolve(mid, "files", "person", "P-1", {"exact_external_id": "E-9"}, cands)
    assert "exception" in p and "never merged" in p["exception"]["why"], p
    assert mail not in XW._path(mid).read_text(encoding="utf-8").lower()
    new = XW.resolve(mid, "files", "person", "P-2", {"normalised_email": "someone-else"}, cands)
    assert new["entry"]["rule"] == "new: no candidate"
    pex = p["exception"]["exception_id"]
    with pytest.raises(XW.Refused):
        XW.decide(mid, pex, "ws-" + "b" * 20, by=rep)                # no approval
    with pytest.raises(XW.Refused):
        XW.decide(mid, pex, "ws-" + "b" * 20, by={"rule": "a rule"})

    def approve(kind, args, ratify):
        r = client.post("/api/v1/ops/approvals", headers=H["filer"], json={
            "action_id": kind, "targets": [mid], "environment": A.machine_environment()[0],
            "expires_at": _in(hours=2), "args": args})
        assert r.status_code == 200, r.text[:400]
        cid = r.json()["cca_id"]
        body = {"override_decision": "approved", "reviewer_notes": "w3107 a person's decision"}
        if ratify:
            body["board_ratification_requested"] = True
        assert client.post(f"/api/v1/cca/{cid}/review", headers=H["rep"], json=body).status_code == 200
        if ratify is True:
            r = client.post(f"/api/v1/board/ratifications/{cid}", headers=H["board"],
                            json={"decision": "ratify", "notes": "w3107", "on_owner_direction": True})
            assert r.status_code == 200, r.text[:300]
        return cid
    unratified = approve("migration.remediate_sensitive", XW.merge_args(pex, "ws-" + "b" * 20), "asked, not given")
    with pytest.raises(XW.Refused):
        XW.decide(mid, pex, "ws-" + "b" * 20, by=rep, approval_id=unratified)
    cid = approve("migration.remediate_sensitive", XW.merge_args(pex, "ws-" + "b" * 20), True)
    e = XW.decide(mid, pex, "ws-" + "b" * 20, by=rep, approval_id=cid)
    assert e["ws_id"] == "ws-" + "b" * 20 and e["evidence_state"] == "human-confirmed"
    ex1 = r_ex = XW.exceptions(mid, rep)[0]
    assert ex1["state"] == "open"
    d = XW.decide(mid, r_ex["exception_id"], None, by=rep)
    assert d["rule"].startswith("decided by a person") and XW.exceptions(mid, rep)[0]["state"] == "decided"
    #  L2
    before = XW.entries(mid, rep)
    first = XW.current(mid, "files", "organisation", "S-3")
    s = XW.supersede(mid, first["entry_id"], "ws-" + "d" * 20, by=rep, why="w3107 a correction")
    after = XW.entries(mid, rep)
    assert after[:len(before)] == before and after[-1] == s and s["supersedes"] == first["entry_id"]
    assert XW.current(mid, "files", "organisation", "S-3")["ws_id"] == "ws-" + "d" * 20
    with pytest.raises(XW.Refused):
        XW.supersede(mid, first["entry_id"], "ws-" + "e" * 20, by=rep, why="again")
    with pytest.raises(XW.Refused):
        XW.supersede(mid, e["entry_id"], "ws-" + "e" * 20, by=rep, why="a person moved by hand")
    #    review 2 of G16: a correction is a person's, never a rule's; record() enters no person and joins no two keys
    with pytest.raises(XW.Refused) as a:
        XW.supersede(mid, s["entry_id"], "ws-" + "e" * 20, by={"rule": "a rule"}, why="a rule's correction")
    assert a.value.status == 403
    with pytest.raises(XW.Refused) as a:
        XW.record(mid, "files", "person", "P-9", "ws-" + "b" * 20, "a rule")
    assert a.value.status == 403
    with pytest.raises(XW.Refused) as a:
        XW.record(mid, "files", "organisation", "S-9", s["ws_id"], "a rule")
    assert a.value.status == 409 and XW.current(mid, "files", "organisation", "S-9") is None
    assert XW.entries(mid, rep) == after
    keep = XW._path(mid).read_text(encoding="utf-8")
    doc = json.loads(keep)
    doc["entries"][0]["ws_id"] = "ws-" + "f" * 20
    XW._path(mid).write_text(json.dumps(doc), encoding="utf-8", newline="\n")
    with pytest.raises(XW.Rewritten):
        XW.entries(mid, rep)
    with pytest.raises(XW.Rewritten):
        XW.resolve(mid, "files", "record", "R-1", {}, [])
    XW._path(mid).write_text(keep, encoding="utf-8", newline="\n")
    with pytest.raises(XW.Rewritten):
        cur = XW._read(mid)
        changed = json.loads(json.dumps(cur))
        changed["entries"][0]["ws_id"] = "ws-" + "f" * 20
        XW._write(mid, changed, cur)
    assert XW.entries(mid, rep) == after
    #  L3
    bcrypt = "$2b$12$" + "a" * 53
    jwt = "eyJ" + "a" * 10 + ".eyJ" + "b" * 10 + ".sig"
    for keys in ({"exact_external_id": bcrypt}, {"exact_external_id": jwt}, {"password": "x"}):
        with pytest.raises(XW.Refused):
            XW.resolve(mid, "files", "record", "R-2", keys, [])
    scim = json.loads((FIX / "directory_scim.json").read_text(encoding="utf-8"))
    users_before = AC._load_users()
    people = XW.directory_people(scim)
    assert len(people) == len(scim["Resources"]) and all("never a sign-in account" in p["kind"] for p in people)
    assert AC._load_users() == users_before
    for planted in ({"password": "made-up"}, {"x": {"hash": bcrypt}}, {"apiKey": "k"}, {"note": jwt}):
        bad = json.loads(json.dumps(scim))
        bad["Resources"][0].update(planted)
        with pytest.raises(XW.Refused):
            XW.directory_people(bad)
    for word in ("shipping", "spin_rate", "pinned_note"):
        assert XW.secret_refusal({word: "x"}) is None, word
    _land(mid, rep, "secrets.csv", b"name,passwordHash\none," + bcrypt.encode() + b"\n")
    held = ST.normalise(mid, S.identity(), object_name="secrets.csv")
    assert held["moved"] == 0 and held["held"] == 1 and "never imported" in ST._read(mid)["exceptions"][-1]["why"]
    _land(mid, rep, "plain.csv", b"name\none\n")
    ST.normalise(mid, S.identity(), object_name="plain.csv")
    ST.validate(mid, S.identity())
    ref = next(r["source_ref"] for r in ST.zone_records(mid, "validated"))
    with pytest.raises(X.Refused):
        X.upsert(mid, ref, {"name": "one", "token": "made-up"})
    assert X.upsert(mid, ref, {"name": "one"}).startswith("ws-")
    with pytest.raises(X.Refused):                      # review 2 of G16: only the values as they were validated
        X.upsert(mid, ref, {"name": "not what was validated"})
    assert {v["values"]["name"] for v in X.written(mid).values()} == {"one"}
    #  L4
    vid_b = _entity(full["b"], other["user_id"])
    mid_b = M.make(_doc(vid_b), by=other)["mandate_id"]
    XW.resolve(mid_b, "files", "record", "B-1", {"exact_external_id": "B-1"}, [])
    nid = str(uuid.uuid4())
    for who in (rep, board, None):
        for fn in (lambda m: XW.entries(m, who), lambda m: XW.exceptions(m, who)):
            with pytest.raises(XW.Refused) as a:
                fn(mid_b)
            with pytest.raises(XW.Refused) as n:
                fn(nid)
            assert (a.value.status, str(a.value)) == (n.value.status, str(n.value)) == (404, "no such mandate")
    entry_b = XW.entries(mid_b, other)[0]["entry_id"]
    with pytest.raises(XW.Refused) as a:
        XW.supersede(mid, entry_b, "ws-" + "e" * 20, by=rep, why="another mandate's entry")
    assert a.value.status == 404 and str(a.value) == "no such entry"
    assert len(XW.entries(mid_b, other)) == 1


# ══ the round's static guard ═════════════════════════════════════════════════════════════════════════════════════════

G16_MODULES = ("contract.py", "screens.py", "staging.py", "spec.py", "crosswalk.py", "sources/files.py",
               "sources/__init__.py")


def _pdf_stream(data, filt):
    return (b"%PDF-1.4\n1 0 obj\n<< /Length " + str(len(data)).encode() + b" /Filter " + filt + b" >>\nstream\n"
            + data + b"\nendstream\nendobj\ntrailer\n<<>>\n%%EOF\n")


def test_g16_review1_no_pdf_stream_passes_uncounted_no_formula_slips_and_a_subject_leaves_nothing_imported(
        tmp_path, monkeypatch):
    """G16 review 1 (W3105, W3106). Each leg was a live bypass on the merged round:
    L1 a PDF flate stream is never passed uncounted: one whose compressed bytes hold "endstream" (the screen stopped
       there), one behind /ASCIIHexDecode, and one named by the short /Fl, /LZW or /RL that pypdf also decodes;
    L2 a written CSV cell is neutralised past leading whitespace and in the full-width forms; a number is finite and
       bare (-12.50 still a number);
    L3 a UTF-32 file is read as UTF-32, not as UTF-16 by the first two bytes of its BOM;
    L4 a subject's erasure tombstones the record a step imported (keyed by its ws id) and the uploads' object names;
    L5 a file changed in quarantine after it landed never reaches raw (its bytes are its recorded sha256)."""
    import binascii
    import struct
    from agentic_core.migration import execute as X, mandate as M, screens as SC, spec as S, staging as ST
    from agentic_core.migration.sources import files as F
    #  L1
    big = b"\0" * (8 * 1024 * 1024)
    co = zlib.compressobj(9, zlib.DEFLATED, -15)
    tail = co.compress(big) + co.flush()
    lit = b"endstream"
    planted = (b"\x78\x01" + b"\x00" + struct.pack("<HH", len(lit), 0xFFFF ^ len(lit)) + lit + tail
               + struct.pack(">I", zlib.adler32(big, zlib.adler32(lit))))
    assert zlib.decompress(planted) == lit + big
    cases = {"endstream": _pdf_stream(planted, b"/FlateDecode"),
             "chained": _pdf_stream(binascii.hexlify(zlib.compress(big, 9)) + b">", b"[/ASCIIHexDecode /FlateDecode]"),
             "short_fl": _pdf_stream(zlib.compress(big, 9), b"/Fl"),
             "short_lzw": _pdf_stream(b"\x80\x0b\x60\x50\x22\x0c\x0c\x85\x01", b"/LZW"),
             "short_rl": _pdf_stream(b"\x00a\x80", b"/RL")}
    for k, data in cases.items():
        p = tmp_path / f"{k}.pdf"
        p.write_bytes(data)
        v = SC.screen_file(p, "x.pdf", cap=4 * 1024 * 1024)
        assert v["verdict"] != "pass", (k, v)
    p = tmp_path / "fine.pdf"
    p.write_bytes(_pdf_stream(zlib.compress(b"BT (hello) Tj ET"), b"/FlateDecode"))
    assert SC.screen_file(p, "x.pdf")["verdict"] == "pass"
    #  L2
    for bad in (" =1+1", "\u00a0=cmd|' /C calc'!A0", "\n@SUM(A1)", "\uff1d1+1", "\uff0bcmd", "\uff0d1", "\uff20SUM(A1)"):
        assert SC.neutralise_cell(bad) == "'" + bad, bad
    for bad in ("-Infinity", "+sNaN", " -1", "\t-1"):
        assert SC.neutralise_cell(bad, "money") == "'" + bad, bad
    assert SC.neutralise_cell("-12.50", "money") == "-12.50" and SC.neutralise_cell("plain") == "plain"
    #  L3
    p = tmp_path / "u32.csv"
    p.write_bytes("name\nAda\n".encode("utf-32"))
    assert [r["values"] for r in F._delimited(p, "o", "r")] == [{"name": "Ada"}]
    #  L4
    mid, by = _one_person_mandate()
    _land(mid, by, "Jane Roe made-up.csv", b"name\nJane Roe\n")
    ST.normalise(mid, S.identity())
    ST.validate(mid, S.identity())
    ref = ST.zone_records(mid, "validated")[0]["source_ref"]
    X.upsert(mid, ref, {"name": "Jane Roe"})
    assert "Jane Roe" in ST._zone_store(mid, ST.AFTER_VALIDATED).read_text(encoding="utf-8")
    ST.erase_subject(mid, [ref], by=by, reason="g16 review 1 a made-up subject")
    for z in ST.ZONES + (ST.AFTER_VALIDATED,):
        if ST._zone_store(mid, z).exists():
            assert "Jane Roe" not in ST._zone_store(mid, z).read_text(encoding="utf-8"), z
    assert "Jane Roe" not in ST._index_path(mid).read_text(encoding="utf-8")
    #  L5
    import openpyxl
    b = io.BytesIO()
    wb = openpyxl.Workbook()
    wb.active.append(["n"])
    wb.active.append(["1"])
    wb.save(b)
    held = _land(mid, by, "a.xlsm", b.getvalue())
    assert held["zone"] == "quarantine"
    f = M.zone_path(mid, "quarantine", "files", held["file"])
    f.write_bytes(f.read_bytes() + b"changed after it landed")
    with pytest.raises(ST.Refused):
        ST._to_raw(mid, held["item_id"], {"rule": "released by a person"})
    assert ST.item_view(mid, held["item_id"])["zone"] == "quarantine"


def test_fu2712_a_subjects_erasure_is_journalled_and_no_restore_brings_it_back(tmp_path, monkeypatch,
                                                                                _own_data_root):
    """FU-2712 (G16's own; P16.32: "the journal replays after a restore"). ACCEPT:
    L1 the staging zones and the identity crosswalk are the one erasure journal's data-subject rows
       (erase_person.SUBJECT_HOOKS), not erasers beside it, and not account rows (HOOKS);
    L2 a subject's erasure leaves no value of the subject in any file of the mandate's folder (zones, uploads, staging
       index, crosswalk), supersedes the subject's crosswalk entry by an appended, chained one (the chain still reads
       whole) and is one journal line of ids and counts only; another subject's record stays;
    L3 after a snapshot taken before the erasure is put back (a disk restore: a store restore of migrations/ is
       refused), the replay erases the subject again before anything is served: nothing of it is left, no hold;
    L4 a second replay finds nothing to erase again; a mandate's whole erasure is journalled and replayed too."""
    import shutil
    from agentic_core.auth import erase_person as EP
    from agentic_core.config import data_path
    from agentic_core.migration import crosswalk as XW, execute as X, mandate as M, spec as S, staging as ST
    from agentic_core.ops import snapshots as SN
    monkeypatch.setattr(SN, "folder", lambda: tmp_path / "fu2712_snapshots")
    assert EP.held() is None, "a hold was left by an earlier test"
    #  L1
    #  CHANGED ON PURPOSE (G24): the fidelity key, the equivalence notes and the SQLite cursors are rows of the table
    #  CHANGED ON PURPOSE (G37): the bundles held on the server are a row of the table too
    #  CHANGED ON PURPOSE (2026-12-12, merged round G30): the finance records (W3113, W3114) are a row of the table
    #  CHANGED ON PURPOSE (merged round G38): the records assimilated into a customer business (W3112) are a row too
    #  CHANGED ON PURPOSE (2026-12-13, merged round G39): the named products' runs and round trips (W3117) are a row too
    assert set(EP.SUBJECT_HOOKS) == {"migrations/staging", "migrations/crosswalk", "migrations/fidelity",
                                     "migrations/equivalence", "migrations/sql_cursors", "migrations/bundles",
                                     "migrations/finance", "migrations/assimilated", "migrations/products"}
    assert not set(EP.SUBJECT_HOOKS) & set(EP.HOOKS)
    assert EP.SUBJECT_HOOKS["migrations/staging"][2] == "agentic_core.migration.staging:erase_hook"
    assert EP.SUBJECT_HOOKS["migrations/crosswalk"][2] == "agentic_core.migration.crosswalk:erase_hook"
    with pytest.raises(ValueError):
        EP.register_subject_hook("migrations/staging", "x", "y", "a:b")
    #  L2
    run = uuid.uuid4().hex[:8]
    name, other = f"Ada Madeup{run}", f"Bo Madeup{run}"
    mid, by = _one_person_mandate()
    _land(mid, by, f"{name} made-up.csv", f"name\n{name}\n".encode("utf-8"))
    _land(mid, by, "others made-up.csv", f"name\n{other}\n".encode("utf-8"))
    ST.normalise(mid, S.identity())
    ST.validate(mid, S.identity())
    refs = {}
    for r in ST.zone_records(mid, "validated"):
        X.upsert(mid, r["source_ref"], r["values"])
        refs[r["values"]["name"]] = r["source_ref"]
    ref, kept = refs[name], refs[other]
    folder = M.zone_path(mid)

    def leaks(word):
        return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*")
                      if p.is_file() and word.encode("utf-8") in p.read_bytes())
    assert leaks(name) and leaks(other)
    assert XW.current(mid, X.CROSSWALK_SOURCE, X.CROSSWALK_TYPE, ref) is not None
    snap = SN.take(by="fu2712")["snapshot"]
    out = ST.erase_subject(mid, [ref], by=by, reason="fu2712 a made-up subject")
    assert out["records"] == 1 and out["crosswalk"] == 1 and out["journal"].startswith("journalled"), out
    assert leaks(name) == [], leaks(name)
    assert leaks(other) and ST.zone_of(mid, kept) == ST.AFTER_VALIDATED
    assert XW.current(mid, X.CROSSWALK_SOURCE, X.CROSSWALK_TYPE, ref) is None
    assert XW.current(mid, X.CROSSWALK_SOURCE, X.CROSSWALK_TYPE, kept) is not None
    es = XW.entries(mid, checked=True)                                    # the chain reads whole
    assert es[-1]["source_id"] == XW.ERASED and es[-1]["ws_id"] is None and es[-1]["supersedes"]
    lines = [e for e in EP.read_journal(strict=True)
             if e.get("event") == "subject_erased" and e.get("mandate_id") == mid]
    assert len(lines) == 1 and lines[0]["source_refs"] == [ref] and lines[0]["extent"] == "subject", lines
    assert lines[0]["counts"]["migrations/crosswalk"] == 1 and lines[0]["counts"]["migrations/staging"] > 0
    assert name not in EP.journal_paths()[0].read_text(encoding="utf-8")
    #  L3
    rows = [r["path"] for r in SN.manifest(snap)["files"] if r["path"].startswith(f"migrations/{mid}/")]
    assert any(r.endswith("crosswalk.json") for r in rows) and any(r.endswith("staging.json") for r in rows), rows
    with pytest.raises(SN.Refused):
        SN._restorable(rows[0])
    for rel in rows:                                                      # the Owner's disk restore, as a test can
        dst = pathlib.Path(data_path(rel))
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SN.folder() / snap / "files" / rel, dst)
    assert leaks(name), "the restore did not bring the subject back: the leg would prove nothing"
    assert XW.current(mid, X.CROSSWALK_SOURCE, X.CROSSWALK_TYPE, ref) is not None
    rep = EP.replay(via="fu2712 disk restore")
    assert rep["stopped"] is None and rep["held"] is None, rep
    assert lines[0]["id"] in rep["erased_again"] and rep["subjects_replayed"] >= 1, rep
    assert leaks(name) == [], leaks(name)
    assert XW.current(mid, X.CROSSWALK_SOURCE, X.CROSSWALK_TYPE, ref) is None
    assert leaks(other) and XW.current(mid, X.CROSSWALK_SOURCE, X.CROSSWALK_TYPE, kept) is not None
    XW.entries(mid, checked=True)
    #  L4
    again = EP.replay(via="fu2712 again")
    assert again["stopped"] is None and lines[0]["id"] not in again["erased_again"], again
    snap2 = SN.take(by="fu2712")["snapshot"]
    ST.erase_mandate(mid, by=by, reason="fu2712 the whole mandate")
    assert leaks(other) == []
    for r in SN.manifest(snap2)["files"]:
        if r["path"].startswith(f"migrations/{mid}/"):
            dst = pathlib.Path(data_path(r["path"]))
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SN.folder() / snap2 / "files" / r["path"], dst)
    assert leaks(other)
    rep = EP.replay(via="fu2712 disk restore of the mandate")
    assert rep["stopped"] is None and rep["held"] is None, rep
    left = [p for z in ST.ZONES + (ST.AFTER_VALIDATED,) for p in M.zone_path(mid, z).rglob("*") if p.is_file()]
    assert left == [] and leaks(other) == [] and leaks(name) == []


def test_w2114_r12b_a_snapshot_never_copies_a_customers_upload_and_an_erased_subjects_upload_stays_gone(
        tmp_path, monkeypatch, _own_data_root):
    """r12b review of W2114's verify fix (72fc4524). A customer's upload as received (the quarantine and raw zones'
    files) is never copied into a snapshot: no restore puts migrations/ back (NEVER_RESTORED_MIGRATIONS), so a copy
    could never be restored, and it would outlive the subject's erasure until the snapshot aged out. ACCEPT:
    L1 a held upload, a passed one named .json that is not JSON, and a passed CSV are each named in the manifest's
       omitted list with why, and no file of the snapshot folder is an upload's or holds an upload's bytes; the
       mandate's records and staging index are still copied, and the snapshot verifies;
    L2 after the subject's erasure no file anywhere under the snapshot folder or the mandate's folder is the upload;
       a restore of an upload's path is refused; a replay leaves it gone."""
    from agentic_core.auth import erase_person as EP
    from agentic_core.migration import execute as X, mandate as M, spec as S, staging as ST
    from agentic_core.ops import snapshots as SN
    monkeypatch.setattr(SN, "folder", lambda: tmp_path / "r12b_snapshots")
    assert EP.held() is None, "a hold was left by an earlier test"
    run = uuid.uuid4().hex[:8]
    name = f"Cy Madeup{run}"
    raw_bytes = f"name,tag\n{name},r12b-{run}-upload-only\n".encode("utf-8")
    bad_bytes = ("{ not json r12b-" + run + "-held").encode("utf-8")
    mid, by = _one_person_mandate()
    passed = _land(mid, by, f"{name}.csv", raw_bytes)
    _land(mid, by, "broken.json", bad_bytes)
    held_bytes = _xlsx(lambda wb: [wb.active.append(["name"]), wb.active.append([f"held {run}"])])
    held = _land(mid, by, "held.xlsm", held_bytes)
    assert passed["zone"] == "raw" and held["zone"] == "quarantine", (passed, held)
    ST.normalise(mid, S.identity())
    ST.validate(mid, S.identity())
    ref = None
    for r in ST.zone_records(mid, "validated"):
        X.upsert(mid, r["source_ref"], r["values"])
        if r["values"].get("name") == name:
            ref = r["source_ref"]
    assert ref
    folder = M.zone_path(mid)
    uploads = sorted(p.relative_to(folder).as_posix() for z in ("quarantine", "raw") for d in ("files", "spill")
                     for p in (folder / z / d).rglob("*") if p.is_file())
    assert any(u.startswith("raw/files/") for u in uploads), uploads
    assert any(u.startswith("quarantine/files/") for u in uploads), uploads
    #  L1
    snap = SN.take(by="r12b")["snapshot"]
    man = SN.manifest(snap)
    copied = [r["path"] for r in man["files"]]
    for u in uploads:
        rel = f"migrations/{mid}/{u}"
        assert rel not in copied, rel
        assert {"path": rel, "why": SN.CUSTOMER_UPLOAD_SAID} in man["omitted"], rel
    assert f"migrations/{mid}/staging.json" in copied
    files = [p for p in (SN.folder() / snap).rglob("*") if p.is_file()]
    assert files and not [p for p in files if f"{mid}/raw/files" in p.as_posix()
                          or f"{mid}/quarantine/files" in p.as_posix()]
    assert not [p.name for p in files if any(x in p.read_bytes() for x in (raw_bytes, bad_bytes, held_bytes))]
    assert SN.verify(snap, by="r12b")["state"] == "verified"
    #  L2
    ST.erase_subject(mid, [ref], by=by, reason="r12b a made-up subject")
    assert not [p for p in folder.rglob("*") if p.is_file() and raw_bytes in p.read_bytes()]
    assert not [p for p in (SN.folder() / snap).rglob("*") if p.is_file() and raw_bytes in p.read_bytes()]
    with pytest.raises(SN.Refused):
        SN._restorable(f"migrations/{mid}/{[u for u in uploads if u.startswith('raw/files/')][0]}")
    rep = EP.replay(via="r12b replay")
    assert rep["stopped"] is None and rep["held"] is None, rep
    assert not [p for p in folder.rglob("*") if p.is_file() and raw_bytes in p.read_bytes()]
    assert held["item_id"] not in copied


def test_g16_no_module_the_round_wrote_executes_evaluates_imports_a_model_or_reaches_the_network():
    """Every module G16 wrote under agentic_core/migration/: no eval, exec, compile or __import__; no subprocess, socket,
    urllib, requests, httpx or pickle; no gateway, orchestrator or native AI import; no switch named or set; every
    text file it opens for writing says its encoding and newline="\\n"; the fixtures hold made-up records only."""
    base = ROOT / "agentic_core" / "migration"
    banned_calls = {"eval", "exec", "compile", "__import__"}
    banned_mods = ("subprocess", "socket", "urllib", "requests", "httpx", "pickle", "marshal", "shelve", "ctypes")
    switches = ("AUTH_ENABLED", "SELF_SERVE_SIGNUP", "AI_ALLOW_" + "EXTERNAL", "REAL_MONEY_ENABLED",
                "SOLE_TRADER_PACK_ENABLED", "MIGRATION_PULL_ENABLED")
    for rel in G16_MODULES:
        f = base / rel
        text = f.read_text(encoding="utf-8")
        assert "\r\n" not in text, rel
        assert not any(s in text for s in switches), (rel, "names a switch")
        for n in ast.walk(ast.parse(text)):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
                assert n.func.id not in banned_calls, (rel, n.func.id)
            if isinstance(n, ast.Attribute):
                assert n.attr not in ("environ", "putenv", "literal_eval", "system", "popen"), (rel, n.attr)
            names = ([a.name for a in n.names] if isinstance(n, ast.Import) else
                     [str(n.module or "")] + [a.name for a in n.names] if isinstance(n, ast.ImportFrom) else [])
            for x in names:
                assert not x.startswith(banned_mods), (rel, x)
                assert not any(k in x for k in ("gateway", "orchestrator", "ai.native")), (rel, x)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open":
                mode = n.args[1].value if len(n.args) > 1 and isinstance(n.args[1], ast.Constant) else "r"
                kw = {k.arg: k.value for k in n.keywords}
                if "b" not in str(mode):
                    assert "encoding" in kw, (rel, n.lineno, "text opened without an encoding")
                    if "w" in str(mode) or "a" in str(mode):
                        assert isinstance(kw.get("newline"), ast.Constant) and kw["newline"].value == "\n", (rel, n.lineno)
    for f in FIX.iterdir():
        t = f.read_text(encoding="utf-8")
        assert "@" not in t and "made-up" in t.lower(), f.name
