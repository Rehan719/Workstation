"""G60 (merged round: BM-23 W3124, BM-24 W3125, BM-25 W3126, BM-26 W3127, BM-27 W3128; FU-2814). Migration 6: the
heavy tools as separate services or in their own environments, each switched off (change capture, document text,
process mining, lineage events, fast profiling), and a restricted customer business's activation.

One guard per absorbed brief (test_w3124_ ... test_w3128_ for P16.34-P16.38) and one for the row (test_fu2814_ for
P16.25's activation), each driving its ACCEPT clauses; test_g60_ guards the registers. Every service is reached only
through its RECORDED fixture (integration_tests/fixtures/migration/heavy/, the fixture maker's): nothing is started,
installed, downloaded or sent; no socket is opened. Every record is made up; sign-in is turned on by monkeypatch only
in the activation's own process."""
from __future__ import annotations

import ast
import datetime
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
HEAVY_FX = ROOT / "integration_tests/fixtures/migration/heavy"
NEW_MODULES = ("agentic_core/migration/cdc.py", "agentic_core/migration/extract_text.py",
               "agentic_core/migration/process_mining.py", "agentic_core/migration/lineage_export.py",
               "agentic_core/migration/profile_large.py")
SWITCHES = ("SERVICE_CDC", "SERVICE_TIKA", "SERVICE_PM4PY", "WORKER_OPENLINEAGE", "WORKER_DUCKDB")
NETWORK_MODULES = ("socket", "urllib", "http", "requests", "httpx", "aiohttp", "ssl", "ftplib", "smtplib")


@pytest.fixture(autouse=True)
def _heavy_off(monkeypatch):
    """Every switch of the kit starts off here, whatever the machine's environment says."""
    from agentic_core.adapters import service as SV
    for sw in SV.switches() + SV.credentials():
        monkeypatch.delenv(sw, raising=False)


@pytest.fixture(autouse=True)
def _own_customer_list(monkeypatch, tmp_path):
    from agentic_core.migration import mandate as _m
    monkeypatch.setattr(_m, "customer_entities_path", lambda: tmp_path / "g60_customer_entities.json")


@pytest.fixture(autouse=True)
def _leave_no_migration_records():
    """What a test here made under data/migrations/ is taken out when it ends."""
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


def _in(days=0.0, hours=0.0):
    t = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=days, hours=hours)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _doc(target=None):
    from agentic_core.migration import synthetic
    return {"entity_target": target or {"kind": "new", "name": "G60 made-up wholesaler"},
            "sources": [{"source_id": synthetic.make_source()["source_id"]}],
            "datasets": ["customers", "records"], "operations": ["discover", "read", "stage", "import"],
            "purposes": ["represent the business's own records on the platform"], "expires_at": _in(days=30),
            "basis_of_authority": "the business's sole director (as stated)"}


def _one_person():
    """With sign-in off, the one person of the install (as G16's and G24's guards act)."""
    return {"username": "admin", "user_id": "admin", "role": "admin"}


def _mandate(rep):
    from agentic_core.migration import mandate as M
    return M.make(_doc(), by=rep)["mandate_id"]


def _land(mid, by, name, data):
    from agentic_core.migration import staging as ST
    item, p = ST.new_upload(mid)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return ST.land(mid, item, name, by=by)


def _heavy_document():
    """The fixture maker's made-up PDF, made in memory (the tree ignores *.pdf)."""
    sys.path.insert(0, str(ROOT / "integration_tests/fixtures/migration"))
    import make as MK
    return MK.heavy_document()


def _tracked():
    out = subprocess.run(["git", "ls-files", "-z"], cwd=str(ROOT), capture_output=True, timeout=120).stdout
    return [f for f in out.decode("utf-8", "replace").split("\0") if f]


def _product_build_files():
    return [f for f in _tracked() if re.match(r"(Dockerfile|docker-compose|deploy/|requirements|pyproject\.toml|"
                                             r"poetry\.lock|package(-lock)?\.json|render\.yaml|"
                                             r"apps/workstation-superapp/package)", f)]


def _imports(rel):
    tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out.update(a.name for a in n.names)
        elif isinstance(n, ast.ImportFrom) and n.module:
            out.add(n.module)
    return out


def _no_java_in_the_product(words):
    """Clause 1 of P16.34 and P16.35: no build file of the product names the Java service or its runtime, and no Java
    archive is tracked."""
    rx = re.compile(words, re.I)
    named = [f for f in _product_build_files() if rx.search((ROOT / f).read_text(encoding="utf-8", errors="replace"))]
    jars = [f for f in _tracked() if f.lower().endswith((".jar", ".war", ".class"))]
    return named, jars


def _switch_clause(monkeypatch, name, svc=None, worker=None):
    """Clause 3 (each tool): the switch is off by default, a protected setting, among contain.SWITCHES and never handed
    to a contained process; only exactly "true" turns it on."""
    from agentic_core.adapters import service as SV
    from agentic_core.sandbox import contain
    prot = json.loads((ROOT / "docs/PROTECTED_PATHS.json").read_text(encoding="utf-8"))
    settings = {s["name"] for s in prot["settings"]}
    sw = (svc or worker).switch
    assert sw == name and sw in contain.SWITCHES and sw in settings, sw
    assert contain.forbidden_name(sw)
    on = (lambda: SV.switch_on(svc)) if svc else (lambda: SV.worker_on(worker))
    assert on() is False
    for word in ("1", "yes", "True", "TRUE", "on", " true"):
        monkeypatch.setenv(sw, word)
        assert on() is False, (sw, word)
    monkeypatch.setenv(sw, "true")
    assert on() is True
    monkeypatch.delenv(sw)
    dep = (ROOT / "docs/DEPLOYMENT.md").read_text(encoding="utf-8")
    assert f"`{sw}`" in dep, f"{sw} is not named in docs/DEPLOYMENT.md"
    for f in ("docker-compose.yml", "render.yaml", ".env.example", "Dockerfile"):
        p = ROOT / f
        if p.is_file():
            assert not re.search(rf"\b{sw}\s*[=:]\s*\"?true", p.read_text(encoding="utf-8", errors="replace")), f
    if svc is not None:
        with pytest.raises(SV.Refused) as r:
            SV.Client(svc, live=True, host="127.0.0.1")
        assert str(r.value) == SV.REFUSE_OFF.format(switch=sw) and r.value.status == 403
        monkeypatch.setenv(sw, "true")
        monkeypatch.setenv(contain.CONTAINED_MARKER, "1")
        assert SV.live_refusal(svc, "127.0.0.1") == SV.REFUSE_CONTAINED
        monkeypatch.delenv(contain.CONTAINED_MARKER)
        for host in ("localhost", "10.0.0.5", "127.0.0.2", "[::1]", ""):
            assert SV.live_refusal(svc, host) == SV.REFUSE_HOST, host
        assert SV.live_refusal(svc, "127.0.0.1") is None
        monkeypatch.delenv(sw)


# ══ W3124 (BM-23; P16.34): DATABASE CHANGE CAPTURE ════════════════════════════════════════════════════════════════

def test_w3124_change_capture_is_a_separate_loopback_read_only_service_and_its_changes_land_in_staging(monkeypatch):
    """W3124 (BM-23, P16.34). ACCEPT:
    L1 no Java component enters the product's image or lock;
    L2 the service reaches only loopback reference databases, read only: the connector's configuration is checked
       before any change is read (a host that is not a loopback literal, another database, read.only not "true" and a
       password in clear are each refused, naming the setting and never its value); every write to the connector set
       is a refused path;
    L3 its switch is off by default and a protected setting;
    L4 a captured change lands in staging as a polled cursor's would: quarantine, the screens, raw by "screens
       passed"; the checkpoint moves forward only after it landed; a backwards offset pauses the source for a person,
       who resumes it with the checkpoint kept; a delete at the source deletes nothing here."""
    from agentic_core.adapters import recorded as R, service as SV
    from agentic_core.migration import cdc as CDC, staging as ST
    svc = SV.HEAVY_SERVICES["cdc"]
    #  L1
    named, jars = _no_java_in_the_product(r"debezium|kafka|openjdk|\bjava\b|\bjre\b|\bjdk\b")
    assert named == [] and jars == [], (named, jars)
    assert svc.runtime.startswith("Java") and "never in the product's image or lock" in svc.runtime
    #  L2
    rec = R.load(HEAVY_FX / "cdc.json")
    good = next(e["body"] for e in rec["exchanges"] if e["path"].endswith("/config"))
    assert CDC.config_refusal(good) is None
    secret = "a-made-up-password-g60"
    for k, v, word in (("database.hostname", "localhost", "loopback"), ("database.hostname", "10.0.0.5", "loopback"),
                       ("database.hostname", "127.0.0.2", "loopback"), ("database.dbname", "sales", "reference"),
                       ("read.only", "false", "read.only"), ("database.password", secret, "in clear"),
                       ("database.history.consumer.sasl.password", secret, "in clear")):
        bad = dict(good, **{k: v})
        why = CDC.config_refusal(bad)
        assert why and word in why and secret not in why, (k, v, why)
    del good["read.only"]
    assert "read.only" in CDC.config_refusal(good)
    for path in svc.refused:
        cl = CDC.client()
        with pytest.raises(SV.Refused) as r:
            cl.get(path)
        assert r.value.status == 403 and cl.calls == [] and cl.replay.calls == [], path
    assert [m for m, _ in svc.allowed] == ["GET"] * len(svc.allowed) and svc.sends == ()
    #    a refused configuration stops the source before any change is read
    rep = _one_person()
    mid = _mandate(rep)
    bad_rec = json.loads(json.dumps(rec))
    for e in bad_rec["exchanges"]:
        if e["path"].endswith("/config"):
            e["body"]["database.hostname"] = "192.0.2.10"
    cl = CDC.client(recording=bad_rec)
    with pytest.raises(CDC.Refused) as r:
        CDC.CdcSource(mid, cl, by=rep)
    assert r.value.status == 409 and "loopback" in str(r.value)
    assert ("GET", CDC.CHANGES_PATH) not in cl.calls and "192.0.2.10" not in str(r.value)
    #  L3
    _switch_clause(monkeypatch, "SERVICE_CDC", svc=svc)
    #  L4
    with pytest.raises(CDC.Refused) as r:
        CDC.CdcSource(mid, CDC.client(), by={"username": "biobus", "user_id": "biobus", "role": "service"})
    assert r.value.status in (403, 404)
    src = CDC.CdcSource(mid, CDC.client(), by=rep)
    assert src.describe()["capabilities"]["incremental"] is True and src.describe()["limitations"]
    before = {r_["source_ref"] for r_ in ST.zone_records(mid, "raw")}
    out = CDC.land_changes(src, "customers")
    assert out["landed"] == 3 and out["deletes_not_landed"] == 1 and out["zone"] == "raw", out
    assert out["verdict"] == "pass"
    item = ST.item_view(mid, out["item"])
    assert item["name_as_stated"] == "cdc-customers.jsonl"
    moves = [m for m in ST._read(mid)["moves"] if m.get("item") == out["item"]]
    assert [m["zone"] for m in moves] == ["quarantine", "raw"] and moves[1]["rule"] == "screens passed", moves
    got = [r_ for r_ in ST.zone_records(mid, "raw") if r_["source_ref"] not in before]
    assert len(got) == 3 and {g["values"]["last_name"] for g in got} <= set(R.LAST_NAMES)
    assert CDC._cursors_read(mid)["workstation-reference|customers"]["checkpoint"]["offset"] == 104
    #    the next read starts past the checkpoint (the recording answers only after=104, then after=105)
    assert CDC.land_changes(src, "customers")["landed"] == 1
    assert CDC.land_changes(src, "customers")["landed"] == 0
    assert ("GET", "/changes") in src.client.calls
    #    a backwards offset pauses the source; a person resumes it; nothing is reset
    with pytest.raises(CDC.Paused):
        CDC.land_changes(src, "orders")
    with pytest.raises(CDC.Paused):
        src.read_changes("orders")
    assert "orders" not in json.dumps([ST.item_view(mid, i) for i in ST._read(mid)["items"]])
    with pytest.raises(CDC.Refused):
        CDC.resume(mid, "orders", by={"username": "biobus", "user_id": "biobus", "role": "service"}, reason="x")
    assert CDC.resume(mid, "orders", by=rep, reason="the change log was checked")["checkpoint"] == "kept"
    assert CDC._cursors_read(mid)["workstation-reference|customers"]["checkpoint"]["offset"] == 105


# ══ W3125 (BM-24; P16.35): DOCUMENT TEXT EXTRACTION ═══════════════════════════════════════════════════════════════

def test_w3125_document_text_is_asked_of_a_separate_service_only_for_a_file_past_the_screens(monkeypatch):
    """W3125 (BM-24, P16.35). ACCEPT:
    L1 no Java component enters the product's image or lock;
    L2 a file reaches the service only after P16.6's screens: one held in quarantine, refused by a limit, changed
       after the screens, or not a document kind is never sent (the client asked nothing); one in raw is sent as its
       screened bytes to the one named send endpoint, and its text answered;
    L3 its switch is off by default and a protected setting."""
    from agentic_core.adapters import service as SV
    from agentic_core.migration import extract_text as T, staging as ST
    svc = SV.HEAVY_SERVICES["tika"]
    #  L1
    named, jars = _no_java_in_the_product(r"\btika\b|openjdk|\bjava\b|\bjre\b|\bjdk\b")
    assert named == [] and jars == [], (named, jars)
    #  L2
    rep = _one_person()
    mid = _mandate(rep)
    doc = _heavy_document()
    ok = _land(mid, rep, "delivery-note.pdf", doc)
    assert ok["zone"] == "raw" and ok["verdict"] == "pass", ok
    held = _land(mid, rep, "not-really.docx", b"this is not a zip archive at all\n")
    assert held["zone"] == "quarantine", held
    csv = _land(mid, rep, "list.csv", b"a,b\n1,2\n")
    assert csv["zone"] == "raw"
    for item, word in ((held["item_id"], "held in quarantine is never sent"), (csv["item_id"], "uploads are sent"), ("up-0000000000000000",
                                                                                            "no such upload")):
        cl = T.client()
        with pytest.raises(T.Refused) as r:
            T.extract(mid, item, cl, by=rep)
        assert word in str(r.value) and cl.calls == [] and cl.replay.calls == [], (item, str(r.value))
    cl = T.client()
    out = T.extract(mid, ok["item_id"], cl, by=rep)
    assert cl.calls == [("PUT", "/rmeta/text")] and "Delivery note 0042" in out["text"] and out["parts"] == 1
    #    the bytes changed after the screens: never sent
    from agentic_core.migration import mandate as M
    it = ST._read(mid)["items"][ok["item_id"]]
    p = M.zone_path(mid, "raw", "files", ok["item_id"], it["file"])
    p.write_bytes(doc + b"% one more line\n")
    cl = T.client()
    with pytest.raises(T.Refused) as r:
        T.extract(mid, ok["item_id"], cl, by=rep)
    assert "sha256" in str(r.value) and cl.calls == []
    #    only the named send endpoint; the refused paths before any transport
    cl = T.client()
    for m, path in (("PUT", "/tika"), ("POST", "/rmeta/text"), ("PUT", "/unpack/all"), ("PUT", "/tika/form")):
        with pytest.raises(SV.Refused):
            cl.send(m, path, raw=b"x") if m == "PUT" else cl.send(m, path, body={"x": 1})
    assert cl.calls == [] and cl.replay.calls == []
    #    G39's services name no send endpoint
    from agentic_core.adapters import recorded as R
    tw = SV.Client(SV.SERVICES["twenty"], recording=R.load(ROOT / SV.SERVICES["twenty"].recording))
    with pytest.raises(SV.Refused):
        tw.send("POST", "/rest/people", body={"x": 1})
    #  L3
    _switch_clause(monkeypatch, "SERVICE_TIKA", svc=svc)


# ══ W3126 (BM-25; P16.36): PROCESS MINING, A SEPARATE AGPL SERVICE ═════════════════════════════════════════════════

def test_w3126_process_mining_is_never_imported_and_runs_on_synthetic_event_logs_only(monkeypatch):
    """W3126 (BM-25, P16.36). ACCEPT:
    L1 no AGPL code is imported, linked or copied into the product: no tracked module imports the library, no build
       file, lock or manifest names it, no file carries its licence text, and the module that reaches it imports the
       standard library and the kit only;
    L2 it runs on synthetic event logs only: a log without the maker's marker, with a field naming a mandate or a
       source, a resource outside the fixture name list, an address or a real-looking value is refused before
       anything is sent; a log built from staged records is refused; the synthetic log's graph is answered;
    L3 its switch is off by default and a protected setting."""
    from agentic_core.adapters import recorded as R, service as SV
    from agentic_core.migration import process_mining as PM
    svc = SV.HEAVY_SERVICES["pm4py"]
    assert svc.licence == "AGPL-3.0"
    #  L1
    rx = re.compile(r"^\s*(?:import\s+pm4py|from\s+pm4py\b)|__import__\(\s*['\"]pm4py|import_module\(\s*['\"]pm4py",
                    re.M)
    code = [f for f in _tracked() if f.endswith((".py", ".pyi")) and not f.startswith("integration_tests/fixtures/")]
    importing = [f for f in code if rx.search((ROOT / f).read_text(encoding="utf-8", errors="replace"))]
    #  CHANGED ON PURPOSE (merged round G102, 2026-12-24, the Owner's ruling of 23 Dec, decision sheet A2): "PM4Py
    #  behind a small HTTP service" needs that service, and PM4Py serves no HTTP of its own; the one file is admitted by
    #  name, outside the product (.github/, run only on a CI runner in PM4Py's own environment, a separate process at
    #  127.0.0.1; test_g102_ holds it). No module of the product, build file, lock or manifest names the library
    assert importing in ([], [".github/heavy/pm4py_service.py"]), importing
    named = [f for f in _product_build_files() + [f for f in _tracked() if f.startswith("locks/")]
             if re.search(r"pm4py", (ROOT / f).read_text(encoding="utf-8", errors="replace"), re.I)]
    assert named == [], named
    vendored = [f for f in _tracked() if re.search(r"(^|/)pm4py(/|$)", f)]
    assert vendored == [], vendored
    imps = _imports("agentic_core/migration/process_mining.py")
    assert imps <= {"__future__", "pathlib", "re", "typing", "agentic_core.adapters"}, imps
    #  L2
    good = PM.synthetic_log(3)
    assert PM.log_refusal(good) is None
    bad = []
    bad.append({k: v for k, v in good.items() if k != "marker"})
    bad.append(dict(good, mandate_id="m-0000"))
    for field, value in (("resource", "Jane"), ("resource", "Ardelo Samplewood"), ("case", "order-7"),
                         ("activity", "Email someone@realmail.co.uk"), ("timestamp", "yesterday")):
        b = json.loads(json.dumps(good))
        b["events"][0][field] = value
        bad.append(b)
    b = json.loads(json.dumps(good))
    b["events"][0]["email"] = "someone@realmail.co.uk"
    bad.append(b)
    staged = {"kit": PM.LOG_KIT, "marker": "", "events": [{"case": "case-1", "activity": "Receive order",
                                                           "timestamp": "2026-11-01T09:00:00Z", "resource": "Ardelo"}]}
    bad.append(staged)
    for b in bad:
        cl = PM.client()
        with pytest.raises(PM.Refused):
            PM.discover(b, cl)
        assert cl.calls == [] and cl.replay.calls == []
    cl = PM.client()
    out = PM.discover(good, cl)
    assert cl.calls == [("POST", "/discover")] and out["kind"] == "directly-follows graph"
    assert set(out["activities"]) == {e["activity"] for e in good["events"]} and out["edges"]
    assert "separate process" in out["licence_boundary"]
    #    a log one event different is another body: the recording does not answer it, nothing is guessed
    other = json.loads(json.dumps(good))
    other["events"][0]["resource"] = R.FIRST_NAMES[0] if good["events"][0]["resource"] != R.FIRST_NAMES[0] \
        else R.FIRST_NAMES[1]
    with pytest.raises(PM.Refused) as r:
        PM.discover(other, PM.client())
    assert r.value.status == 404
    #  L3
    _switch_clause(monkeypatch, "SERVICE_PM4PY", svc=svc)


# ══ W3127 (BM-26; P16.37): LINEAGE EVENTS ═════════════════════════════════════════════════════════════════════════

#  CHANGED ON PURPOSE (batch-2 landing): G91 (W3423, the lock round) changed poetry.lock, requirements.txt,
#  package-lock.json and pyproject.toml on the Owner's word of 23 Dec 2026, for that one round, and froze the three lock
#  files again at the bytes it wrote (test_g91_lock_round.FROZEN). Comparing with int-base's merge-base read G91's own
#  sanctioned change as this round's. The guard now holds the lock to the bytes the last sanctioned change wrote: the
#  three lock files to G91's frozen pins, and pyproject.toml to its digest as G91 wrote it. Any other change still fails.
#  CHANGED ON PURPOSE (G134, 25 Dec 2026): on the Owner's word of 25 Dec 2026, "i want to go with your recommendations",
#  pyproject.toml declares three of the four security updates' fixed releases (python-multipart 0.0.31, pypdf 7.2.0,
#  cryptography 50.0.0) and FastAPI ^0.133.0, the one knock-on, which lets the lock hold starlette 1.3.1; the digest is pyproject.toml as G134 wrote it (it
#  was 403fd2a4f3f2 as G91 wrote it). The three lock files follow test_g91_lock_round.FROZEN, re-pinned the same way.
#  CHANGED ON PURPOSE (G134's landing, W3456): the comment's placeholder id FU-4604 reads FU-3102 (its landed id), so the
#  digest moved with it (5e6b45aa0773 as the round wrote it); no declaration changed.
#  CHANGED ON PURPOSE (G137a, 25 Dec 2026): on the Owner's word of 25 Dec 2026, "follow recommendations", pyproject.toml
#  declares fpdf2 2.8.8 (was 2.8.7) and notes the lock-only moves; the digest is pyproject.toml as G137a wrote it (it was
#  51c6d681e14f after G134's landing). The three lock files follow test_g91_lock_round.FROZEN, re-pinned the same way.
PYPROJECT_AS_LAST_SANCTIONED = "8ab0e4a67a3e0516d4e566a25da6b0cee92e5ee1cece29e57be505ced27828e9"


def _lock_unchanged(root: pathlib.Path = ROOT):
    """The product's lock files are byte-identical to the last sanctioned lock change (P15.13 clause 1): G91's freeze."""
    sys.path.insert(0, str(ROOT / "integration_tests"))
    from test_g91_lock_round import FROZEN
    pins = dict(FROZEN, **{"pyproject.toml": PYPROJECT_AS_LAST_SANCTIONED})
    changed = []
    for f in ("poetry.lock", "requirements.txt", "pyproject.toml", "package-lock.json"):
        p = root / f
        if not p.is_file() or hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != pins[f]:
            changed.append(f)
    return changed


def test_g60_lock_guard_follows_g91s_freeze_and_still_fails_on_a_changed_lock(tmp_path):
    """the lock guard reads G91's frozen bytes: the tree's lock files pass, a copy passes, and a copy with one more pin
    in requirements.txt, or another dependency in pyproject.toml, fails."""
    assert _lock_unchanged() == []
    for f in ("poetry.lock", "requirements.txt", "pyproject.toml", "package-lock.json"):
        shutil.copyfile(ROOT / f, tmp_path / f)
    assert _lock_unchanged(tmp_path) == []
    (tmp_path / "requirements.txt").write_bytes((ROOT / "requirements.txt").read_bytes() + b"autogen==0.9.10\r\n")
    (tmp_path / "pyproject.toml").write_bytes((ROOT / "pyproject.toml").read_bytes() + b"\nopenlineage-python = \"1\"\n")
    assert _lock_unchanged(tmp_path) == ["requirements.txt", "pyproject.toml"]


def test_w3127_lineage_events_are_an_export_of_the_one_record_type_emitted_nowhere_and_a_lead_until_promoted(
        monkeypatch, tmp_path):
    """W3127 (BM-26, P16.37). ACCEPT:
    L1 the product's lock is byte-identical: the library is a pending worker lock of its own, and its module is
       refused in the product's process;
    L2 nothing is emitted to any outside host: the export imports no network module, writes no file and returns the
       events of the ONE lineage record type (a record of another shape is refused);
    L3 it is a lead until a person promotes it: its run is refused while its switch is off, its lock pending, or its
       lead not promoted by a person (a marker's or a loop's promotion does not count)."""
    from agentic_core.adapters import service as SV
    from agentic_core.lab import ext_runner as X
    from agentic_core.migration import fidelity as F, lineage_export as LE
    w = SV.WORKERS["openlineage"]
    #  L1
    assert _lock_unchanged() == []
    head = X.lock("openlineage")
    assert head["status"] == "pending" and "openlineage" in X.refused_modules()
    with pytest.raises(ImportError):
        X.WorkerOnlyFinder(X.refused_modules()).find_spec("openlineage.client")
    assert not [m for m in sys.modules if m.split(".")[0] == "openlineage"]
    #  L2
    imps = _imports("agentic_core/migration/lineage_export.py")
    assert not {i for i in imps if i.split(".")[0] in NETWORK_MODULES}, imps
    assert not re.search(r"https?://", (ROOT / "agentic_core/migration/lineage_export.py").read_text(encoding="utf-8"))
    rec = F.lineage_record({"id": "ledger-1", "kind": "fidelity ledger", "source_set_digest": "sha256:" + "a" * 64},
                           {"id": "account:ledger-1", "kind": "migration accounting", "at": "2026-12-20T10:00:00Z"},
                           {"id": "acct-1", "kind": "person"}, ["snapshot:src|s1"], ["ledger:ledger-1"])
    ev = LE.to_event(rec)
    assert tuple(ev) == LE.EVENT_KEYS and ev["inputs"] == [{"namespace": "workstation", "name": "snapshot:src|s1"}]
    assert ev["run"]["runId"] == LE.to_event(rec)["run"]["runId"], "the same record gives the same run id"
    assert not re.search(r"https?://", json.dumps(ev))
    for bad in (dict(rec, extra=1), {**rec, "type": "another/1"}, {k: rec[k] for k in list(rec)[::-1]}):
        with pytest.raises(LE.Refused):
            LE.to_event(bad)
    monkeypatch.setattr(F, "lineage", lambda mid, lid, user: rec)
    from agentic_core.config import data_path
    root = pathlib.Path(data_path("x")).parent
    snap = {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()} if root.exists() else {}
    out = LE.export("m-any", ["ledger-1"], _one_person())
    after = {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()} if root.exists() else {}
    assert out["events"] == [ev] and out["emitted_to"].startswith("nothing") and after == snap
    assert out["library"]["state"] == "lead"
    #  L3
    calls = []
    monkeypatch.setattr(X, "run", lambda *a, **k: calls.append((a, k)) or {"outcome": "answered", "result": {}})
    with pytest.raises(LE.Refused) as r:
        LE.evaluate([ev])
    assert "WORKER_OPENLINEAGE is off" in str(r.value)
    monkeypatch.setenv("WORKER_OPENLINEAGE", "true")
    with pytest.raises(LE.Refused) as r:
        LE.evaluate([ev])
    assert "pending" in str(r.value)
    monkeypatch.setattr(X, "lock", lambda lib, folder=None: {"lib": lib, "status": "pinned", "modules": [lib]})
    with pytest.raises(LE.Refused) as r:
        LE.evaluate([ev])
    assert "a lead until a person promotes it" in str(r.value)
    from agentic_core import capability_lifecycle as CL
    for by in ("cca_ai_model_marker", "loop", "biobus"):
        monkeypatch.setattr(CL, "decisions", lambda lead_id=None, _b=by: [
            {"lead_id": w.lead_id, "kind": "promote", "decided_by_kind": "marker" if _b.startswith("cca") else "person",
             "decided_by": _b}])
        assert SV.lead_state(w) == "lead", by
        with pytest.raises(LE.Refused):
            LE.evaluate([ev])
    monkeypatch.setattr(CL, "decisions", lambda lead_id=None: [
        {"lead_id": w.lead_id, "kind": "promote", "decided_by_kind": "person", "decided_by": "a made-up person"}])
    assert SV.lead_state(w) == "promoted" and calls == []
    LE.evaluate([ev])
    assert calls and calls[0][0][0] == "openlineage", "only once promoted, pinned and switched on is it started"
    monkeypatch.setattr(CL, "decisions", lambda lead_id=None: [
        {"lead_id": w.lead_id, "kind": "promote", "decided_by_kind": "person", "decided_by": "a made-up person"},
        {"lead_id": w.lead_id, "kind": "retire", "decided_by_kind": "person", "decided_by": "a made-up person"}])
    assert SV.lead_state(w) == "retired"
    from agentic_core.sandbox import contain
    monkeypatch.setenv(contain.CONTAINED_MARKER, "1")
    assert "contained" in SV.worker_refusal(w)
    monkeypatch.delenv(contain.CONTAINED_MARKER)
    monkeypatch.delenv("WORKER_OPENLINEAGE")
    _switch_clause(monkeypatch, "WORKER_OPENLINEAGE", worker=w)


# ══ W3128 (BM-27; P16.38): FAST PROFILING OF LARGE FILES ══════════════════════════════════════════════════════════

def test_w3128_large_file_profiling_reads_staged_files_only_never_writes_a_zone_and_is_a_lead_until_promoted(
        monkeypatch):
    """W3128 (BM-27, P16.38). ACCEPT:
    L1 the product's lock is byte-identical: the library is a pending worker lock of its own, its module refused in
       the product's process, and its adapter imports nothing of it at module level;
    L2 it reads staged files only and never writes a zone: an upload held in quarantine, erased, changed after the
       screens or of another kind is refused before anything is started; the worker is handed a copy of the screened
       bytes under a plain name, never a path, and every zone file is byte- and time-identical after the run;
    L3 it is a lead until a person promotes it."""
    from agentic_core.adapters import service as SV
    from agentic_core.lab import ext_runner as X
    from agentic_core.migration import mandate as M, profile_large as PL, staging as ST
    w = SV.WORKERS["duckdb"]
    #  L1
    assert _lock_unchanged() == []
    head = X.lock("duckdb")
    assert head["status"] == "pending" and head["adapter"] == "agentic_core/lab/workers/duckdb_worker.py"
    assert "duckdb" in X.refused_modules() and head["adapter"] in X.ADAPTERS
    top = ast.parse((ROOT / head["adapter"]).read_text(encoding="utf-8")).body
    assert not [n for n in top if isinstance(n, (ast.Import, ast.ImportFrom))
                and any(a.name.split(".")[0] == "duckdb" for a in n.names)]
    src = (ROOT / head["adapter"]).read_text(encoding="utf-8")
    assert "min" not in re.findall(r'"(\w+)":', src) and "max" not in re.findall(r'"(\w+)":', src)
    #  L2
    rep = _one_person()
    mid = _mandate(rep)
    good = _land(mid, rep, "big.csv", b"id,town\n1,Exampletown\n2,Sampleford\n")
    held = _land(mid, rep, "held.docx", b"not a zip\n")
    pdf = _land(mid, rep, "note.pdf", _heavy_document())
    calls = []
    monkeypatch.setattr(X, "run", lambda lib, req, **k: calls.append((lib, req, k)) or {
        "outcome": "answered", "result": {"columns": [{"column": "id", "type": "BIGINT", "count": 2,
                                                       "null_share": "0.00", "distinct_estimate": 2}]},
        "network": X.NETWORK_SAID, "lock_status": "pinned"})
    monkeypatch.setattr(SV, "worker_refusal", lambda w_: None)
    for item, word in ((held["item_id"], "staged"), (pdf["item_id"], "profiled"), ("up-0000000000000000", "no such")):
        with pytest.raises(PL.Refused) as r:
            PL.profile(mid, item, by=rep)
        assert word in str(r.value) and calls == [], (item, str(r.value))
    zroot = M.zone_path(mid)
    snap = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in zroot.rglob("*") if p.is_file()}
    out = PL.profile(mid, good["item_id"], by=rep)
    assert out["outcome"] == "answered" and out["columns"][0]["column"] == "id"
    [(lib, req, kw)] = calls
    assert lib == "duckdb" and req == {"op": "profile", "file": "staged.csv", "kind": "csv"}
    assert set(kw["inputs"]) == {"staged.csv"} and hashlib.sha256(kw["inputs"]["staged.csv"]).hexdigest() == \
        ST._read(mid)["items"][good["item_id"]]["sha256"]
    assert str(zroot) not in json.dumps(req) and str(M.root()) not in json.dumps(req)
    after = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in zroot.rglob("*") if p.is_file()}
    assert after == snap, "a zone was written"
    it = ST._read(mid)["items"][good["item_id"]]
    M.zone_path(mid, "raw", "files", good["item_id"], it["file"]).write_bytes(b"id,town\n1,Changed\n")
    with pytest.raises(PL.Refused) as r:
        PL.profile(mid, good["item_id"], by=rep)
    assert "sha256" in str(r.value) and len(calls) == 1
    #    an answer holding a record's value (a minimum) is refused
    good2 = _land(mid, rep, "big2.csv", b"id\n1\n")
    monkeypatch.setattr(X, "run", lambda lib, req, **k: {"outcome": "answered", "result": {"columns": [
        {"column": "id", "type": "BIGINT", "count": 1, "null_share": "0", "distinct_estimate": 1, "min": "1"}]}})
    with pytest.raises(PL.Refused):
        PL.profile(mid, good2["item_id"], by=rep)
    #  L3
    monkeypatch.undo()
    from agentic_core.adapters import service as SV2
    assert "WORKER_DUCKDB is off" in SV2.worker_refusal(w)
    monkeypatch.setenv("WORKER_DUCKDB", "true")
    assert "pending" in SV2.worker_refusal(w)
    monkeypatch.setattr(X, "lock", lambda lib, folder=None: {"lib": lib, "status": "pinned", "modules": [lib]})
    assert "a lead until a person promotes it" in SV2.worker_refusal(w)
    with pytest.raises(PL.Refused) as r:
        PL.profile(mid, good2["item_id"], by=rep)
    assert r.value.status == 403
    monkeypatch.delenv("WORKER_DUCKDB")
    _switch_clause(monkeypatch, "WORKER_DUCKDB", worker=w)


# ══ FU-2814 (P16.25): A RESTRICTED CUSTOMER BUSINESS'S ACTIVATION ═════════════════════════════════════════════════

@pytest.fixture(scope="module")
def g60_client():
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


def _people(client, monkeypatch, tmp_path, tag, users=("a",), admins=("rep", "board", "filer")):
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


def _blueprint(mid, target="new"):
    from agentic_core.migration import mandate as M
    src = M.current(mid)["versions"][-1]["doc"]["sources"][0]["source_id"]
    return {"areas": ["people"], "sources": [src], "specs": ["identity"], "crosswalk_rules": ["derived from (mandate, "
            "ref)"], "authority_plan": [], "equivalence": [], "graph": {"stage": {"after": []}}, "rehearsal_plan": [],
            "rpo_rto": {"rpo_minutes": 60, "rto_minutes": 240}, "mode": "shadow", "target": {"kind": target}}


def test_fu2814_a_restricted_customer_business_is_activated_only_by_a_persons_ratified_high_act(
        g60_client, monkeypatch, tmp_path):
    """FU-2814 (P16.25; G38's restricted entity). ACCEPT: activation is a person's migration.activate (HIGH, ratified
    by the Board) under a current mandate and an approval of the blueprint's current digest, after the Owner's
    customer-import release (P16.26); it appends the activation to the entity's record and its profile, lifts
    restricted and restores an existing business's status. Driven red: before the release; a machine; an approval
    not ratified; a stale approval (the blueprint changed); a revoked mandate; another person (the unknown id); a
    second activation."""
    from agentic_core.api import change_control as CC, genesis as GN, vsb as V
    from agentic_core.assurance import entity as AE
    from agentic_core.migration import blueprint as BP, execute as X, mandate as M
    from agentic_core.ops import approvals as A
    client = g60_client
    monkeypatch.setattr(A, "store_path", lambda: tmp_path / "fu2814_approvals.json")
    monkeypatch.setenv(A.CAP_SETTING, "60")
    _w464(monkeypatch, CC)
    full, sign_in = _people(client, monkeypatch, tmp_path, "fu2814")
    H = {k: sign_in(k) for k in ("rep", "board", "filer", "a")}
    rep = {"username": full["rep"], "user_id": f"{full['rep']}-id", "role": "admin"}
    own = f"vsb-{uuid.uuid4().hex[:10]}"
    V._save_vsb({"vsb_id": own, "name": "G60 made-up existing business", "owner_id": rep["username"],
                 "owner_account_id": rep["user_id"], "stage": "launch", "status": "operating",
                 "created_at": "2026-12-01T00:00:00Z"})
    mid = M.make(_doc(target={"kind": "existing", "vsb_id": own}), by=rep)["mandate_id"]
    v1 = BP.propose(mid, _blueprint(mid, "existing"), by=rep)
    BP.approve(mid, v1["current"]["digest"], by=rep)
    GN.established_genesis(mid, rep)
    assert V.is_restricted(own) and V._load_vsb(own)["status_before_restriction"] == "operating"

    def approve(digest, ratify=True, vid=own):
        args = X.activation_args(vid, digest)
        r = client.post("/api/v1/ops/approvals", headers=H["filer"], json={
            "action_id": X.ACTIVATE_KIND, "targets": [mid], "environment": A.machine_environment()[0],
            "expires_at": _in(hours=2), "args": args})
        assert r.status_code == 200, r.text[:400]
        cid = r.json()["cca_id"]
        body = {"override_decision": "approved", "reviewer_notes": "fu2814 a person's decision"}
        if ratify:
            body["board_ratification_requested"] = True
        r = client.post(f"/api/v1/cca/{cid}/review", headers=H["rep"], json=body)
        assert r.status_code == 200, r.text[:400]
        if ratify is True:
            r = client.post(f"/api/v1/board/ratifications/{cid}", headers=H["board"],
                            json={"decision": "ratify", "notes": "fu2814", "on_owner_direction": True})
            assert r.status_code == 200, r.text[:300]
        return cid

    url = "/api/v1/genesis/established/activate"
    d1 = BP.current(mid)["digest"]
    cid = approve(d1)
    #    before the Owner's customer-import release (P16.26): refused, nothing written
    assert M.real_import_refusal() is not None
    r = client.post(url, headers=H["rep"], json={"mandate_id": mid, "vsb_id": own, "approval_id": cid})
    assert r.status_code == 409 and "P16.26" in r.text and V.is_restricted(own), r.text[:300]
    monkeypatch.setattr(M, "real_import_refusal", lambda: None)
    #    a machine, and another person (the unknown id, answered as an id that names nothing)
    with pytest.raises(X.Refused) as e:
        X.activate(mid, own, cid, by={"username": "biobus", "user_id": "biobus", "role": "service"})
    assert e.value.status in (403, 404)
    #    review 2 of G60: a machine on the representative's own account id (a service, a loop principal, the biobus's
    #    name) meets the person check itself, not the unknown id: activate()'s person_refusal is driven red here
    for machine in ({**rep, "account_kind": "service"}, {**rep, "username": "biobus"},
                    {**rep, "role": "loop_principal"}):
        with pytest.raises(X.Refused) as e:
            X.activate(mid, own, cid, by=machine)
        assert e.value.status == 403 and "person" in str(e.value) and V.is_restricted(own), str(e.value)[:300]
    ra = client.post(url, headers=H["a"], json={"mandate_id": mid, "vsb_id": own, "approval_id": cid})
    rn = client.post(url, headers=H["a"], json={"mandate_id": str(uuid.uuid4()), "vsb_id": own, "approval_id": cid})
    assert ra.status_code == rn.status_code == 404 and ra.json() == rn.json()
    #    a HIGH approval not ratified by the Board
    cid_nr = approve(d1, ratify="asked, not ratified")
    r = client.post(url, headers=H["rep"], json={"mandate_id": mid, "vsb_id": own, "approval_id": cid_nr})
    assert r.status_code == 403 and "Board" in r.text and V.is_restricted(own), r.text[:300]
    #    review 1 of G60 (B17's plant): were the kind's filed type ever not HIGH, approvals.authorise would ask no
    #    ratification; activate()'s own check is then the only refusal of an unratified approval
    monkeypatch.setitem(CC._TIER_MAP, A.action(X.ACTIVATE_KIND)["filed_as"], "MEDIUM")
    cid_md = approve(d1, ratify=False)
    r = client.post(url, headers=H["rep"], json={"mandate_id": mid, "vsb_id": own, "approval_id": cid_md})
    assert r.status_code == 403 and "Board" in r.text and V.is_restricted(own), r.text[:300]
    monkeypatch.setitem(CC._TIER_MAP, A.action(X.ACTIVATE_KIND)["filed_as"], "HIGH")
    #    a decision that is not a person's (the record's approval rewritten as the biobus's)
    cid_m = approve(d1)
    c = CC._load_change(cid_m)
    for ev in c["audit_trail"]:
        if ev.get("event") == "approved":
            ev["by"] = "biobus"
    (CC._CCA_STORE / f"{cid_m}.json").write_text(json.dumps(c), encoding="utf-8", newline="\n")
    r = client.post(url, headers=H["rep"], json={"mandate_id": mid, "vsb_id": own, "approval_id": cid_m})
    assert r.status_code == 403 and V.is_restricted(own), r.text[:300]
    #    a stale approval: the blueprint changed after it (its approval voided, then the new digest approved)
    changed = _blueprint(mid, "existing")
    changed["rpo_rto"] = {"rpo_minutes": 30, "rto_minutes": 240}
    v2 = BP.propose(mid, changed, by=rep)
    r = client.post(url, headers=H["rep"], json={"mandate_id": mid, "vsb_id": own, "approval_id": cid})
    assert r.status_code == 409 and "blueprint" in r.text, r.text[:300]
    BP.approve(mid, v2["current"]["digest"], by=rep)
    r = client.post(url, headers=H["rep"], json={"mandate_id": mid, "vsb_id": own, "approval_id": cid})
    assert r.status_code == 403 and "not_exact" in r.text and V.is_restricted(own), r.text[:300]
    #    the activation
    cid2 = approve(v2["current"]["digest"])
    n_before = len(AE.history(own))
    r = client.post(url, headers=H["rep"], json={"mandate_id": mid, "vsb_id": own, "approval_id": cid2})
    assert r.status_code == 200, r.text[:400]
    ent = V._load_vsb(own)
    assert ent["restricted"] is False and not V.is_restricted(own) and ent["status"] == "operating"
    assert ent["established"]["activated"]["approval_id"] == cid2 and len(ent["activations"]) == 1
    assert ent["activations"][0]["ratified_by"] == f"{full['board']}-id"
    h = AE.history(own)
    assert len(h) == n_before + 1 and h[-1]["migration_profile"]["activated"]["approval_id"] == cid2
    assert h[-1]["migration_profile"]["restricted"] is False and h[-2]["migration_profile"]["restricted"] is True
    #    once: a second activation (and a reused approval) is refused
    r = client.post(url, headers=H["rep"], json={"mandate_id": mid, "vsb_id": own, "approval_id": cid2})
    assert r.status_code == 409
    #    a revoked mandate: a born entity of another mandate stays restricted
    mid2 = M.make(_doc(), by=rep)["mandate_id"]
    BP.approve(mid2, BP.propose(mid2, _blueprint(mid2), by=rep)["current"]["digest"], by=rep)
    born = GN.established_genesis(mid2, rep)["entities"][0]["vsb_id"]
    mid_keep = mid
    mid = mid2
    cid3 = approve(BP.current(mid2)["digest"], vid=born)
    M.revoke(mid2, by=rep, reason="fu2814 a revocation")
    r = client.post(url, headers=H["rep"], json={"mandate_id": mid2, "vsb_id": born, "approval_id": cid3})
    assert r.status_code == 409 and "revoked" in r.text and V.is_restricted(born), r.text[:300]
    assert mid_keep != mid2


# ══ the registers ═════════════════════════════════════════════════════════════════════════════════════════════════

def test_g60_registers_name_every_heavy_tool_its_switch_its_licence_and_its_attacks():
    """The capability register carries one outside_service row per heavy tool (its licence class and switch, off);
    the protected paths hold the new modules and switches; MIGRATION_ATTACKS holds G60's rows, each naming a guard of
    this file; every new module imports no model path; the fixture maker makes the heavy recordings as checked in."""
    from agentic_core.adapters import service as SV
    from agentic_core import capability_lifecycle as CL
    census = json.loads((ROOT / "docs/CAPABILITY_CENSUS.json").read_text(encoding="utf-8"))
    rows = {c["id"]: c for c in census["capabilities"] if c["kind"] == "outside_service"}
    tools = list(SV.HEAVY_SERVICES.values()) + list(SV.WORKERS.values())
    #  merged round G98 (P15.15) added a sixth, the evaluation harness, held by test_g98_; the row checks below read it too
    assert len(tools) == 6 and {t.switch for t in tools} == {*SWITCHES, "WORKER_INSPECT_AI"} == set(SV.heavy_switches())
    for t in tools:
        r = rows[f"outside_service:{t.name}"]
        assert r["switch"] == t.switch and r["switch_default"] == "off" and r["licence_declared"] == t.licence
        assert r["licence_class"] == CL.classify_licence(t.licence)["class"]
    assert rows["outside_service:pm4py"]["licence_class"] == "network_copyleft"
    prot = json.loads((ROOT / "docs/PROTECTED_PATHS.json").read_text(encoding="utf-8"))
    globs = [p["glob"] for p in prot["paths"]]
    import fnmatch
    for f in NEW_MODULES + ("locks/worker/openlineage.txt", "locks/worker/duckdb.txt",
                            "agentic_core/lab/workers/duckdb_worker.py"):
        assert any(fnmatch.fnmatch(f, g) or f == g for g in globs), f
    att = json.loads((ROOT / "docs/ATTACK_CENSUS.json").read_text(encoding="utf-8"))["partitions"]["MIGRATION_ATTACKS"]
    mine = [r for r in att["rows"] if "G60" in r.get("held", "") or r["driven_by"].startswith(
        #  CHANGED ON PURPOSE (merged round G44, second half, W3498): the census's rows of W3120, W3121 and W3129 are others'
        ("test_w3124_", "test_w3125_", "test_w3126_", "test_w3127_", "test_w3128_", "test_fu2814"))]
    assert len(mine) >= 6, mine
    here = (ROOT / "integration_tests/test_g60_heavy_tools.py").read_text(encoding="utf-8")
    for r in mine:
        assert f"def {r['driven_by']}" in here, r["id"]
    for rel in NEW_MODULES:
        imps = _imports(rel)
        assert not [i for i in imps if i.startswith(("agentic_core.ai", "agentic_core.api.chat"))], (rel, imps)
    sys.path.insert(0, str(ROOT / "integration_tests/fixtures/migration"))
    import make as MK
    made = MK.everything()
    for k in ("migration/heavy/cdc.json", "migration/heavy/tika.json", "migration/heavy/pm4py.json"):
        assert (ROOT / "integration_tests/fixtures" / k).read_bytes().replace(b"\r\n", b"\n") == made[k], k
