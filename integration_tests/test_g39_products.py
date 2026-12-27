"""G39 (merged round: OS-07a W3016, OS-07c W3018, OS-07d W3019 (P15.18 in part), BM-16 W3117 (P16.19, P16.20)).
Outside products offline: the separate-service kit on the one recorded-fixture adapter kit (I12), the CRM (Twenty) and
ERP (ERPNext) adapters, the named products' profiles and fixtures, and the round trips with the ERP and the CRM.

One guard per absorbed brief (test_w3016_, test_w3018_, test_w3019_, test_w3117_), each driving its ACCEPT clauses.
Every record is made up (the fixture maker's, integration_tests/fixtures/migration/make.py); sign-in is turned on by
monkeypatch in each test's own process; no switch is set except by monkeypatch; nothing leaves the machine but a
request to a server this test starts on a loopback address. The last test is the Owner's live run (Sitting 1, act 8)
and is skipped unless the Owner sets it up."""
from __future__ import annotations

import ast
import asyncio
import copy
import datetime
import http.server
import io
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import threading
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
FX = ROOT / "integration_tests/fixtures/migration/products"
SERVICES_FX = ROOT / "integration_tests/fixtures/services"
G39_MODULES = ("adapters/__init__.py", "adapters/recorded.py", "adapters/service.py", "adapters/twenty.py",
               "adapters/erpnext.py", "migration/products.py")
SERVICE_PACKAGES = ("twenty", "twentyhq", "frappe", "erpnext", "lago", "getlago", "pm4py")


@pytest.fixture(autouse=True)
def _own_customer_list(monkeypatch, tmp_path):
    from agentic_core.migration import mandate as _m
    monkeypatch.setattr(_m, "customer_entities_path", lambda: tmp_path / "g39_customer_entities.json")


@pytest.fixture(autouse=True)
def _own_snapshots_and_logs(monkeypatch, tmp_path):
    from agentic_core.auth import access_grants as AG
    from agentic_core.mcp import grants as G
    from agentic_core.ops import snapshots as SN
    monkeypatch.setattr(SN, "folder", lambda: tmp_path / "g39_snapshots")
    monkeypatch.setattr(G, "ledger_path", lambda: tmp_path / "g39_grants.json")
    monkeypatch.setattr(AG, "log_path", lambda: tmp_path / "g39_access_log.jsonl")
    yield
    from agentic_core.migration import bundle as B
    shutil.rmtree(B.folder(), ignore_errors=True)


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


@pytest.fixture(autouse=True)
def _services_off(monkeypatch, request):
    """Every service switch starts off here, whatever the machine's environment says, except for the Owner's live run
    (Sitting 1, act 8), which reads the switch the Owner set in the Owner's own terminal (else it could never run)."""
    from agentic_core.adapters import service as SV
    if request.node.name.startswith("test_g39_live_owner_"):
        return
    for sw in SV.switches() + SV.credentials():
        monkeypatch.delenv(sw, raising=False)


def _people(monkeypatch, tmp_path, tag, users=("a", "b"), admins=("rep", "adm")):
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
        n: {"user_id": f"{n}-id", "username": n, "role": "admin" if k in admins else "user",
            "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-11-29T00:00:00Z", "api_keys": []}
        for k, n in full.items()}), encoding="utf-8")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    who = {k: {"username": n, "user_id": f"{n}-id", "role": "admin" if k in admins else "user"}
           for k, n in full.items()}
    return full, who


def _entity(owner_name, owner_id, tag="G39"):
    from agentic_core.api import vsb as V
    vid = f"vsb-{uuid.uuid4().hex[:10]}"
    V._save_vsb({"vsb_id": vid, "name": f"{tag} made-up business {vid[-4:]}", "owner_id": owner_name,
                 "owner_account_id": owner_id, "stage": "launch", "status": "operating",
                 "created_at": "2026-12-01T00:00:00Z"})
    return vid


def _mandate(rep, vid):
    from agentic_core.migration import mandate as M, synthetic
    t = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return M.make({"entity_target": {"kind": "existing", "vsb_id": vid},
                   "sources": [{"source_id": synthetic.make_source()["source_id"]}],
                   "datasets": ["contacts", "records"], "operations": ["read", "stage", "import", "export"],
                   "purposes": ["move the business's own records onto the platform"], "expires_at": t,
                   "basis_of_authority": "the business's sole director (as stated)"}, by=rep)["mandate_id"]


def _recording(name):
    from agentic_core.adapters import recorded as R
    return R.load(SERVICES_FX / f"{name}.json")


def _files(profile):
    from agentic_core.migration import products as PR
    p = PR.load(profile)
    if p["source"] == "file":
        return {e["file"]: (FX / e["file"]).read_bytes() for e in p["exports"]}
    return PR.service_files(profile, _recording(p["source"].split(":", 1)[1]))[1]


def _imports_of(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
            out.add(n.module.split(".")[0])
        elif isinstance(n, ast.Call) and n.args and isinstance(n.args[0], ast.Constant) \
                and isinstance(n.args[0].value, str):
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            if name in ("import_module", "__import__"):
                out.add(n.args[0].value.split(".")[0])
    return out


class _Recorded(http.server.BaseHTTPRequestHandler):
    """A stand-in service on a loopback address: it answers the recording's exchanges, nothing else."""
    recording: dict = {}
    seen: list = []

    def do_GET(self):  # noqa: N802 - the handler's own name
        import urllib.parse
        u = urllib.parse.urlsplit(self.path)
        q = sorted([list(x) for x in urllib.parse.parse_qsl(u.query, keep_blank_values=True)])
        path = urllib.parse.unquote(u.path)
        type(self).seen.append(path)
        if path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/rest/people")
            self.end_headers()
            return
        for e in self.recording["exchanges"]:
            if e["path"] == path and sorted(e.get("query") or []) == q:
                body = json.dumps(e["body"]).encode("utf-8")
                self.send_response(e["status"])
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
        self.send_response(404)
        self.end_headers()

    def log_message(self, *a):  # quiet
        pass


def _serve(recording):
    """A stand-in on the loopback address at a port the system chooses (named before anything asks it: w1133o)."""
    handler = type("H", (_Recorded,), {"recording": recording, "seen": []})
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, handler, srv.server_address[1]


# ── W3016 (OS-07a): the separate-service kit ─────────────────────────────────────────────────────────────────────

def test_w3016_the_separate_service_kit_is_off_loopback_only_made_up_only_and_imports_no_service_code(
        monkeypatch, tmp_path):
    """W3016 (OS-07a; P15.18 clauses 1-3). ACCEPT:
    L1 NO SERVICE CODE: no module under agentic_core imports a service's package (by import or import_module); no
       product Dockerfile, compose file, deploy file, lock or manifest names one; no tracked product file carries a
       service's licence header; the licence boundary is recorded in the kit and in the capability register (one
       outside_service row per service, its licence class, the boundary, its switch off);
    L2 ONE PROTECTED SWITCH EACH, OFF: SERVICE_<NAME> per service, in contain.SWITCHES and PROTECTED_PATHS' settings;
       unset or anything but exactly "true" is off; the live transport refuses while off, inside a contained process
       and for a host that is not a loopback address, before anything is opened; the Owner's sitting names the act;
    L3 THE ONE RECORDED-FIXTURE KIT: a recording without the marker, with another basis wording or without "not
       verified" is refused; an unrecorded request is refused and nothing is sent anywhere; figures read as exact text;
    L4 MADE-UP DATA ONLY: an answer holding a name off the fixture list, an address at a real-looking domain or a phone
       number outside the drama ranges is refused, naming the field and never the value;
    L5 LIVE, ON THE SWITCH, AT A LOOPBACK ADDRESS: with the switch on (monkeypatched) the adapter reads a stand-in
       service on the loopback address; a redirect is refused; turning the switch off stops the next call."""
    from agentic_core.adapters import recorded as R, service as SV, twenty as TW
    from agentic_core.sandbox import contain
    #  L1
    for p in sorted((ROOT / "agentic_core").rglob("*.py")):
        bad = _imports_of(p) & set(SERVICE_PACKAGES)
        assert not bad, ("a module imports a separate service's code", p.relative_to(ROOT).as_posix(), bad)
    tracked = subprocess.run(["git", "ls-files", "-z"], cwd=str(ROOT), capture_output=True, timeout=120).stdout
    tracked = [f for f in tracked.decode("utf-8", "replace").split("\0") if f]
    product = [f for f in tracked if re.match(r"(Dockerfile|docker-compose|deploy/|requirements|pyproject\.toml|"
                                              r"poetry\.lock|package(-lock)?\.json|locks/|render\.yaml|"
                                              r"apps/workstation-superapp/package)", f)]
    assert any(f == "Dockerfile" for f in product) and any(f == "poetry.lock" for f in product), product[:5]
    rx = re.compile(r"twentyhq|twenty-server|\bfrappe\b|erpnext|getlago|\blago\b", re.I)
    named = [f for f in product if rx.search((ROOT / f).read_text(encoding="utf-8", errors="replace"))]
    assert named == [], ("a product build file names a separate service", named)
    hdr = re.compile(r"^\s*(?:/\*+|//|#)\s*@license Enterprise|GNU Affero General Public License", re.M)
    carried = [f for f in tracked if f.startswith(("agentic_core/", "apps/workstation-superapp/src/", "locks/"))
               and f.endswith((".py", ".ts", ".tsx", ".js", ".txt", ".json"))
               and hdr.search((ROOT / f).read_text(encoding="utf-8", errors="replace"))]
    assert carried == [], ("a product file carries a separate service's licence text", carried)
    assert "separate process" in SV.LICENCE_BOUNDARY and "OD-O4" in SV.LICENCE_BOUNDARY
    census = json.loads((ROOT / "docs/CAPABILITY_CENSUS.json").read_text(encoding="utf-8"))
    rows = {c["id"]: c for c in census["capabilities"] if c["kind"] == "outside_service"}
    #  CHANGED ON PURPOSE (merged round G60, P16.34-P16.38): the heavy tools are rows of the same kind (test_g60_)
    assert set(rows) == {f"outside_service:{n}" for n in (*SV.SERVICES, *SV.HEAVY_SERVICES, *SV.WORKERS)}, sorted(rows)
    for n, svc in SV.SERVICES.items():
        r = rows[f"outside_service:{n}"]
        assert r["licence_declared"] == svc.licence and r["licence_boundary"] == SV.LICENCE_BOUNDARY
        assert r["switch"] == svc.switch and r["switch_default"] == "off"
    assert rows["outside_service:twenty"]["licence_class"] == "network_copyleft"
    assert rows["outside_service:erpnext"]["licence_class"] == "strong_copyleft"
    #  L2
    prot = json.loads((ROOT / "docs/PROTECTED_PATHS.json").read_text(encoding="utf-8"))
    settings = {s["name"] for s in prot["settings"]}
    assert "agentic_core/adapters/**" in {p["glob"] for p in prot["paths"]}
    for svc in SV.SERVICES.values():
        assert svc.switch == "SERVICE_" + svc.name.upper()
        assert svc.switch in contain.SWITCHES and svc.switch in settings, svc.switch
        assert contain.forbidden_name(svc.switch), "a contained process would receive the switch"
        assert SV.switch_on(svc) is False
        for word in ("1", "yes", "True", "TRUE", "on", " true"):
            monkeypatch.setenv(svc.switch, word)
            assert SV.switch_on(svc) is False, (svc.switch, word)
        monkeypatch.delenv(svc.switch)
        with pytest.raises(SV.Refused) as r:
            SV.Client(svc, live=True)
        assert r.value.status == 403 and svc.switch in str(r.value) and "is off" in str(r.value)
    sit = (ROOT / "docs/OWNER_SITTINGS.md").read_text(encoding="utf-8")
    act = next(ln for ln in sit.splitlines() if ln.startswith("| 8 |"))
    assert "SERVICE_TWENTY" in act and "SERVICE_ERPNEXT" in act and "FU-2845" in act and "OD-O4" in act
    tw = SV.SERVICES["twenty"]
    monkeypatch.setenv(tw.switch, "true")
    import ipaddress
    for host in (str(ipaddress.ip_address(10 << 24 | 5)), str(ipaddress.ip_address(192 << 24 | 168 << 16 | 258)),
                 "example.com", str(ipaddress.ip_address(0)), "::"):
        with pytest.raises(SV.Refused) as r:
            SV.Client(tw, live=True, host=host)
        assert str(r.value) == SV.REFUSE_HOST, host
    monkeypatch.setenv(contain.CONTAINED_MARKER, "1")
    with pytest.raises(SV.Refused) as r:
        SV.Client(tw, live=True)
    assert str(r.value) == SV.REFUSE_CONTAINED
    monkeypatch.delenv(contain.CONTAINED_MARKER)
    monkeypatch.delenv(tw.switch)
    #  L3
    rec = _recording("twenty")
    for bad, why in ((dict(rec, marker="made by hand"), "marker"), (dict(rec, basis="checked against the docs"), "basis"),
                     (dict(rec, basis="read from somewhere"), "basis"), (dict(rec, verified="verified"), "verified")):
        with pytest.raises(R.Refused):
            R.check_recording(bad)
    assert R.basis_refusal(R.FROM_MEMORY) is None and R.basis_refusal("read from the-vendor-page on 2026-12-01") is None
    assert R.basis_refusal("read from the-vendor-page on 2026-13-40") and R.basis_refusal("from memory")
    sent = []
    with monkeypatch.context() as m:
        m.setattr(socket.socket, "connect", lambda self, *a: sent.append(a) or (_ for _ in ()).throw(
            AssertionError("the recorded transport opened a socket")))
        c = SV.Client(tw, recording=rec)
        with pytest.raises(R.Unrecorded):
            c.get("/rest/people", [["limit", "61"]])
        er = SV.Client(SV.SERVICES["erpnext"], recording=_recording("erpnext"))
        gl = er.get("/api/resource/GL Entry", next(e["query"] for e in er.replay.recording["exchanges"]
                                                   if e["path"] == "/api/resource/GL Entry"))
    assert sent == []
    assert all(isinstance(x["debit"], str) for x in gl["data"]) and gl["data"][4]["debit"] == "400.5"
    #  L4
    for plant, field in ((("name", "firstName"), "John"), (("emails", "primaryEmail"), "someone@mailhost-made-up.org"),
                         (("phones", "primaryPhoneNumber"), "7911123456")):
        bad = copy.deepcopy(rec)
        bad["exchanges"][0]["body"]["data"]["people"][0][plant[0]][plant[1]] = field
        with pytest.raises(SV.Refused) as r:
            TW.export(SV.Client(tw, recording=bad))
        assert plant[1] in str(r.value) and field not in str(r.value), str(r.value)
    bad = copy.deepcopy(rec)
    bad["exchanges"][1]["body"]["data"]["companies"][0]["name"] = "Acme Corporation"
    with pytest.raises(SV.Refused):
        TW.export(SV.Client(tw, recording=bad))
    #  L5
    srv, handler, port = _serve(rec)
    try:
        monkeypatch.setenv(tw.switch, "true")
        monkeypatch.setenv(tw.credential_env, "made-up-key-" + uuid.uuid4().hex)     # G68: the live-only credential
        live = SV.Client(tw, live=True, host="127.0.0.1", port=port)
        got = TW.export(live)
        assert got == TW.export(SV.Client(tw, recording=rec))
        assert handler.seen == ["/rest/people", "/rest/companies"]
        with pytest.raises(SV.Refused):
            live.get("/redirect")                           # not an endpoint: refused before anything is asked
        assert handler.seen[-1] == "/rest/companies"
        redirect_svc = SV.Service(**{**tw.__dict__, "allowed": tw.allowed + (("GET", "/redirect"),)})
        with pytest.raises(SV.Refused) as r:
            SV.Client(redirect_svc, live=True, host="127.0.0.1", port=port).get("/redirect")
        assert "redirect" in str(r.value)
        monkeypatch.delenv(tw.switch)
        with pytest.raises(SV.Refused) as r:
            live.get("/rest/people", [["limit", "60"]])
        assert "is off" in str(r.value)
    finally:
        srv.shutdown()
        srv.server_close()


# ── W3018 (OS-07c): the CRM adapter ──────────────────────────────────────────────────────────────────────────────

def test_w3018_the_crm_adapter_calls_only_its_read_endpoints_and_never_an_enterprise_path(monkeypatch):
    """W3018 (OS-07c). ACCEPT:
    L1 the export reads the people and the companies through exactly the two allowed endpoints, every call kept;
    L2 no allowed endpoint is under the Enterprise licence, and a refused path is refused even when a list names it
       (the refusal is read first); every path the module names is an allowed one (a static read of its literals);
    L3 made-up contacts only: the export's people and companies pass the screen; the flat records keep every field the
       profile maps."""
    from agentic_core.adapters import service as SV, twenty as TW
    tw = SV.SERVICES["twenty"]
    #  L1
    c = SV.Client(tw, recording=_recording("twenty"))
    got = TW.export(c)
    assert c.calls == [("GET", "/rest/people"), ("GET", "/rest/companies")]
    assert len(got["people"]) == 6 and len(got["companies"]) == 3
    assert set(got["people"][0]) == set(TW.PEOPLE_FIELDS) and set(got["companies"][0]) == set(TW.COMPANY_FIELDS)
    #  L2
    for m, p in tw.allowed:
        assert m == "GET" and SV.endpoint_refusal(tw, m, p) is None
        assert not any(p.startswith(r) for r in tw.refused), p
    for r in tw.refused:
        widened = SV.Service(**{**tw.__dict__, "allowed": tw.allowed + (("GET", r),)})
        with pytest.raises(SV.Refused) as e:
            SV.Client(widened, recording=_recording("twenty")).get(r)
        assert "Enterprise" in str(e.value), r
        assert SV.endpoint_refusal(widened, "GET", r + "/x") and "Enterprise" in SV.endpoint_refusal(widened, "GET",
                                                                                                     r + "/x")
    assert SV.endpoint_refusal(tw, "POST", "/rest/people"), "only reads are listed"
    lits = {n.value for n in ast.walk(ast.parse((ROOT / "agentic_core/adapters/twenty.py").read_text("utf-8")))
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.startswith("/")}
    assert lits and lits <= {p for _, p in tw.allowed}, lits
    #  L3
    from agentic_core.adapters import recorded as R
    for row in got["people"]:
        assert R.synthetic_refusal(row, ("first_name", "last_name")) is None
        assert row["email"].endswith(R.RESERVED_DOMAINS)


# ── W3019 (OS-07d): the ERP adapter, against the native ledger ───────────────────────────────────────────────────

def test_w3019_the_erp_adapter_reads_one_made_up_company_and_the_native_ledger_stays_the_incumbent(monkeypatch):
    """W3019 (OS-07d). ACCEPT:
    L1 the export reads exactly one company, on the fixture company list: a second company, or one off the list, is
       refused; only read endpoints are listed and a write is refused;
    L2 the native reading (finance.py's: integer minor units from exact text, each journal balanced, the trial balance
       zero) agrees with the ERP's own trial balance on the recording; a cancelled entry is left out and counted;
    L3 a difference is shown with both figures and absorbed nowhere: no plug, the native trial balance unchanged;
    L4 nothing is posted or cut over: no module of the round imports the economy package or the authority register."""
    from agentic_core.adapters import erpnext as EN, service as SV
    from agentic_core.migration import finance as F
    erp = SV.SERVICES["erpnext"]
    rec = _recording("erpnext")
    #  L1
    got = EN.export(SV.Client(erp, recording=rec))
    assert got["company"]["company_name"] in __import__("agentic_core.adapters.recorded", fromlist=["x"]).COMPANIES
    two = copy.deepcopy(rec)
    two["exchanges"][0]["body"]["data"].append(dict(two["exchanges"][0]["body"]["data"][0], name="Second (made up)"))
    with pytest.raises(SV.Refused):
        EN.export(SV.Client(erp, recording=two))
    off = copy.deepcopy(rec)
    off["exchanges"][0]["body"]["data"][0]["company_name"] = "Real Trading Limited"
    with pytest.raises(SV.Refused) as r:
        EN.export(SV.Client(erp, recording=off))
    assert "company_name" in str(r.value) and "Real Trading" not in str(r.value)
    for m, p in erp.allowed:
        assert m == "GET"
    for w in ("/api/method/frappe.client.delete", "/api/method/frappe.desk.form.save"):
        assert SV.endpoint_refusal(erp, "GET", w)
    #  L2
    nr = EN.native_reading(got)
    assert nr["incumbent"] == EN.INCUMBENT and nr["said"] == EN.NO_CUTOVER
    assert nr["differ"] == [] and len(nr["agree"]) == 6 and nr["journals"] == 4 and nr["cancelled_entries_left_out"] == 2
    tb = nr["native_trial_balance"]["GBP"]
    assert sum(tb.values()) == 0 and tb["Cost of Goods Sold - FFL"] == 40050 and all(isinstance(v, int) for v in
                                                                                         tb.values())
    #  L3
    moved = copy.deepcopy(got)
    row = next(x for x in moved["trial_balance"] if x["account"] == "Sales - FFL")
    row["credit"] = "1250.01"
    nr2 = EN.native_reading(moved)
    assert nr2["differ"] == [{"account": "Sales - FFL", "native_minor": -125000, "erp_minor": -125001}]
    assert nr2["native_trial_balance"] == nr["native_trial_balance"]
    plug = copy.deepcopy(got)
    plug["gl_entries"][0]["debit"] = "5000.01"
    with pytest.raises(F.Unbalanced):
        EN.native_reading(plug)
    frac = copy.deepcopy(got)
    frac["gl_entries"][0]["debit"] = frac["gl_entries"][1]["credit"] = "5000.001"
    with pytest.raises(F.Refused):
        EN.native_reading(frac)
    #  L4
    for rel in G39_MODULES:
        imp = ast.dump(ast.parse((ROOT / "agentic_core" / rel).read_text(encoding="utf-8")))
        assert "agentic_core.economy" not in imp and "migration.authority" not in imp and "'authority'" not in imp, rel


# ── W3117 (BM-16): the profiles, the fixtures, the runs ──────────────────────────────────────────────────────────

def test_w3117_every_profile_says_its_basis_every_fixture_is_made_up_and_maps_to_the_ledger_with_none_unaccounted(
        monkeypatch, tmp_path):
    """W3117 (BM-16; P16.19). ACCEPT:
    L1 the named products each have a profile; each profile's basis is one of the two wordings and nothing else (any
       other refused), it says it was not verified against the live service and built on fixtures; its specs are
       sealed in BM-05's language;
    L2 every fixture carries the synthetic marker: the manifest names every product file with its sha256 (LF form) and
       the marker; every recording holds the marker; the maker makes every file again byte for byte, and refuses when
       it made nothing;
    L3 a scan finds no real-looking personal data (the fixture name list only): every export of every profile is
       clean, and a planted real name, address or phone number is found;
    L4 each profile maps its fixture through to the ledger with zero unaccounted records: every record imported and
       accounted operational; a record the rules hold is accounted unresolved, still zero unaccounted."""
    from agentic_core.adapters import recorded as R
    from agentic_core.migration import fidelity as FD, products as PR, spec as S
    #  L1
    named = {"xero", "quickbooks_online", "sage", "hubspot", "salesforce", "shopify", "woocommerce",
             "google_workspace", "microsoft_365", "slack", "jira", "confluence", "notion", "github", "twenty",
             "erpnext"}
    assert set(PR.names()) == named, sorted(set(PR.names()) ^ named)
    for n in PR.names():
        p = PR.load(n)
        assert p["fixture_basis"] in (R.FROM_MEMORY,) or R.READ_FROM.match(p["fixture_basis"]), n
        assert p["verified"] == R.NOT_VERIFIED and p["built_on"] == PR.BUILT_ON, n
        for e in p["exports"]:
            S.check(e["spec"])
    base = PR.load("hubspot")
    for wording in ("verified against the live service", "read from the product's page", "from memory",
                    "read from the-vendors-page on 2026-02-30", "", None):
        with pytest.raises(PR.Refused):
            PR.check_profile(dict(copy.deepcopy(base), fixture_basis=wording))
    with pytest.raises(PR.Refused):
        PR.check_profile(dict(copy.deepcopy(base), verified="verified"))
    with pytest.raises(PR.Refused):
        PR.check_profile(dict(copy.deepcopy(base), built_on="from a live account"))
    PR.check_profile(dict(copy.deepcopy(base), fixture_basis="read from the-vendors-page on 2026-12-01"))
    tampered = copy.deepcopy(base)
    tampered["exports"][0]["spec"]["lines"][0]["to"] = "something_else"
    with pytest.raises(PR.Refused):
        PR.check_profile(tampered)
    #  L2
    man = json.loads((FX / "MANIFEST.json").read_text(encoding="utf-8"))
    assert man["marker"] == R.MARKER and man["basis"] == R.FROM_MEMORY and man["verified"] == R.NOT_VERIFIED
    on_disk = sorted(p.relative_to(FX).as_posix() for p in FX.rglob("*") if p.is_file() and p.name != "MANIFEST.json")
    assert sorted(man["files"]) == on_disk and len(on_disk) >= 20
    import hashlib
    for rel, digest in man["files"].items():
        assert digest == "sha256:" + hashlib.sha256((FX / rel).read_bytes().replace(b"\r\n", b"\n")).hexdigest(), rel
    profiled = {e["file"] for n in PR.names() for e in PR.load(n)["exports"] if PR.load(n)["source"] == "file"}
    assert profiled == set(on_disk), sorted(profiled ^ set(on_disk))
    for svc in ("twenty", "erpnext"):
        assert json.loads((SERVICES_FX / f"{svc}.json").read_text(encoding="utf-8"))["marker"] == R.MARKER
    import importlib.util
    spec_ = importlib.util.spec_from_file_location("g39_make", ROOT / "integration_tests/fixtures/migration/make.py")
    mk = importlib.util.module_from_spec(spec_)
    spec_.loader.exec_module(mk)
    assert mk.main(["check"]) == 0
    with monkeypatch.context() as m:
        m.setattr(mk, "everything", lambda: {})
        assert mk.main(["check"]) == 2
    #  L3
    for n in PR.names():
        files = _files(n)
        for e in PR.load(n)["exports"]:
            assert PR.scan(e, files[e["file"]]) == [], (n, e["export"], PR.scan(e, files[e["file"]]))
    e = PR.export_of(base, "contacts")
    clean = (FX / e["file"]).read_bytes()
    first = R.FIRST_NAMES[3]
    for planted in (clean.replace(first.encode(), b"Margaret", 1),
                    clean.replace(b"@example.", b"@mailhost-made-up.", 1),
                    clean.replace(b"07700 900", b"07911 123", 1)):
        assert planted != clean and PR.scan(e, planted), "a planted person was not found"
    assert PR.scan(e, b"Record ID,First Name\n")[-1].endswith("(examined nothing)")
    cf = PR.export_of(PR.load("confluence"), "pages")
    xml = (FX / cf["file"]).read_bytes()
    planted = xml.replace(b"<!-- ", b"<!-- write to someone@mailhost-made-up.org ", 1)
    assert planted != xml and PR.read_records(cf["file"], planted) == PR.read_records(cf["file"], xml)
    assert PR.scan(cf, planted), "an address outside the records (a comment the reader skips) was not found"
    #  L4
    full, who = _people(monkeypatch, tmp_path, "w3117")
    rep = who["rep"]
    vid = _entity(full["rep"], rep["user_id"])
    mid = _mandate(rep, vid)
    for n in PR.names():
        out = PR.run(mid, n, _files(n), by=rep)
        assert out["unaccounted"] == 0, (n, out)
        for x in out["exports"]:
            assert x["records"] >= 1 and x["imported"] == x["records"] and x["failed"] == x["unresolved"] == 0, (n, x)
            lg = next(lg for lg in FD.ledgers(mid, rep) if lg["ledger_id"] == x["ledger_id"])
            FD.check(lg)
            assert lg["count"] == x["records"] and lg["dispositions"]["operational"]["count"] == x["records"]
    bad = dict(_files("hubspot"))
    e = PR.export_of(PR.load("hubspot"), "contacts")
    bad[e["file"]] = bad[e["file"]].replace(b"5103,", b",", 1)          # one record loses its required id
    out = PR.run(mid, "hubspot", bad, by=rep)
    x = out["exports"][0]
    assert x["unresolved"] == 1 and x["imported"] == x["records"] - 1 and out["unaccounted"] == 0, x


def test_w3117_round_trips_with_the_erp_and_crm_compare_canonical_forms_and_every_difference_has_a_disposition(
        monkeypatch, tmp_path):
    """W3117 (BM-16; P16.20). ACCEPT:
    L1 the round trip exports the made-up company and contacts through the adapters (recorded), imports them, re-exports
       them through BM-18's bundle and compares canonical forms: zero unaccounted, every difference with a disposition
       of the fixed list and the profile's line ids, the bundle's server copy removed;
    L2 a re-export that differs from what the profile maps (a value changed, a field lost, a record missing) is
       UNACCOUNTED: refused, and its record kept saying so;
    L3 no service code is imported (the static read of W3016 holds for products.py and the adapters)."""
    from agentic_core.migration import bundle as B, products as PR
    full, who = _people(monkeypatch, tmp_path, "w3117rt")
    rep = who["rep"]
    vid = _entity(full["rep"], rep["user_id"])
    #  L1
    for name, n_exports in (("twenty", 2), ("erpnext", 3)):
        mid = _mandate(rep, vid)
        rt = PR.roundtrip(mid, name, _recording(name), by=rep)
        assert rt["unaccounted"] == 0 and len(rt["exports"]) == n_exports, rt
        for x in rt["exports"]:
            assert x["records"] >= 3 and x["unaccounted"] == [] and x["source_canonical"] == x["reexport_canonical"]
            for d in x["differences"]:
                assert d["disposition"] in PR.DISPOSITIONS and d["lines"], d
        assert not list(B.folder().glob("*.zip")), "the bundle's server copy was left"
        kept = PR.record(mid, rep)["roundtrips"][rt["id"]]
        assert kept["unaccounted"] == 0
        assert not re.search(r"@example\.|Samplewood|Mockridge|07700", json.dumps(kept)), "a value was kept"
    people = next(x for x in rt["exports"] if x["export"] == "gl_entries")
    assert {d["disposition"] for d in people["differences"]} >= {"renamed by the profile", "normalised by the profile"}
    tw = PR.record(_mandate(rep, vid), rep)                       # a fresh mandate holds no round trip
    assert tw["roundtrips"] == {}
    #  L2
    def changed(rows):
        rows = copy.deepcopy(rows)
        r = next(x for x in rows if (x.get("record") or {}).get("values", {}).get("email"))
        r["record"]["values"]["email"] = "changed@example.com"
        return rows

    def lost(rows):
        rows = copy.deepcopy(rows)
        next(x for x in rows if (x.get("record") or {}).get("values", {}).get("role_as_stated"))["record"][
            "values"].pop("role_as_stated")
        return rows

    def missing(rows):
        return [x for x in rows if not str((x.get("record") or {}).get("source_ref", "")).endswith(":1")]
    for hook in (changed, lost, missing):
        mid = _mandate(rep, _entity(full["rep"], rep["user_id"]))       # its own business: only its rows in the bundle
        with pytest.raises(PR.Unaccounted) as r:
            PR.roundtrip(mid, "twenty", _recording("twenty"), by=rep, _back_hook=hook)
        assert r.value.record["unaccounted"] >= 1 and r.value.status == 409
        kept = PR.record(mid, rep)["roundtrips"][r.value.record["id"]]
        assert kept["unaccounted"] == r.value.record["unaccounted"]
    #  L3
    for rel in G39_MODULES:
        assert not (_imports_of(ROOT / "agentic_core" / rel) & set(SERVICE_PACKAGES)), rel


def test_w3117_runs_keep_customer_import_refuse_fields_stay_isolated_erase_through_the_journal_and_export_safely(
        monkeypatch, tmp_path):
    """W3117 (BM-16). The customer-records rules:
    L1 a run keeps the customer_import class throughout (a model call inside it is refused by the gateway's rule);
    L2 the field refusals: a credential, pay or performance field, or religious content, in a record is refused by
       field (the record accounted failed, the field named, never its value, zero unaccounted); a profile whose spec
       carries such a field forward is refused; a field of that kind may be dropped;
    L3 each business's records stay isolated: another person, a model, the biobus and a loop principal are refused a
       run, a round trip, the record and a table, as for an unknown mandate;
    L4 erasure goes through the one journal: a mandate's whole erasure tombstones every difference row of its round
       trips (SUBJECT_HOOKS migrations/products), journalled;
    L5 the exports are injection-safe: a cell a spreadsheet could read as a formula is written as text in the CSV and
       in the XLSX (no formula cell), numbers stay numbers."""
    from agentic_core.ai import data_class as dc
    from agentic_core.auth import erase_person as EP
    from agentic_core.migration import products as PR, staging as ST
    full, who = _people(monkeypatch, tmp_path, "w3117cr")
    rep = who["rep"]
    vid = _entity(full["rep"], rep["user_id"])
    mid = _mandate(rep, vid)
    #  L1
    seen = []
    real = ST.normalise

    def watch(*a, **k):
        seen.append(dc.customer_import_refusal())
        return real(*a, **k)
    monkeypatch.setattr(ST, "normalise", watch)
    PR.run(mid, "xero", _files("xero"), by=rep)
    assert seen and all(s == dc.CUSTOMER_IMPORT_REFUSED for s in seen), seen
    assert dc.customer_import_refusal() is None, "the class is declared only around a run"
    monkeypatch.setattr(ST, "normalise", real)
    #  L2
    files = _files("slack")
    users = json.loads(files["slack/users.json"])
    plants = (("salary", "52000"), ("performanceRating", "4"), ("api_token", "made-up-token-value"),
              ("notes", "prays at the church on sundays"))
    for i, (k, v) in enumerate(plants):
        users[i]["profile"][k] = v
    files["slack/users.json"] = json.dumps(users).encode("utf-8")
    out = PR.run(mid, "slack", files, by=rep)
    x = out["exports"][0]
    #  the credential is held already by the staging zones (BM-06: no password, hash or token goes past raw), so it is
    #  accounted unresolved, for a person; the other three are refused by field and accounted failed
    assert x["failed"] == 3 and x["unresolved"] == 1 and x["imported"] == 0 and out["unaccounted"] == 0, x
    whys = " | ".join(r["why"] for r in x["refusals"])
    assert "salary" in whys and "performanceRating" in whys and "religious" in whys, whys
    held = [e["why"] for e in ST._read(mid)["exceptions"] if e.get("source_ref", "").startswith(x["item"])]
    assert any("token" in w for w in held), held
    assert not re.search("52000|church|made-up-token-value", whys + json.dumps(held))
    for k in ("salary", "hourly_rate", "PerformanceScore", "appraisal", "password", "api_key"):
        assert PR.name_refusal(k), k
    for k in ("rated_by_customer", "pay_grade"):
        assert PR.name_refusal(k), k
    for k in ("given_name", "email", "company", "Lifecycle Stage", "Total Spent", "Order Total"):
        assert PR.name_refusal(k) is None, k
    p = copy.deepcopy(PR.load("hubspot"))
    from agentic_core.migration import spec as S
    sp = p["exports"][0]["spec"]
    sp["lines"].append({"line_id": "lpay", "op": "rename", "from": "Salary", "to": "salary"})
    p["exports"][0]["spec"] = S.sealed(sp)
    with pytest.raises(PR.Refused) as r:
        PR.check_profile(p)
    assert "pay field" in str(r.value)
    sp = copy.deepcopy(PR.load("hubspot"))["exports"][0]["spec"]
    sp["lines"].append({"line_id": "ldrop", "op": "drop", "field": "Salary", "reason": "never imported"})
    p["exports"][0]["spec"] = S.sealed(sp)
    PR.check_profile(p)
    #  L3
    for other in (who["a"], who["adm"], {"username": "biobus", "user_id": "biobus", "role": "service"},
                  {**rep, "role": "loop_principal"}):
        for call in (lambda: PR.run(mid, "xero", _files("xero"), by=other),
                     lambda: PR.roundtrip(mid, "twenty", _recording("twenty"), by=other),
                     lambda: PR.export_table(mid, "pr-0000000000000000", "contacts", "csv", other)):
            with pytest.raises(PR.Refused) as r:
                call()
            assert r.value.status in (403, 404), (other.get("username"), str(r.value))
        if other in (who["a"], who["adm"]):
            with pytest.raises(PR.Refused) as r:
                PR.record(mid, other)
            assert r.value.status == 404 and str(r.value) == "no such mandate"
    with pytest.raises(PR.Refused) as r:
        PR.record("0" * 8 + "-0000-4000-8000-" + "0" * 12, rep)
    assert r.value.status == 404 and str(r.value) == "no such mandate"
    #  L5
    mid2 = _mandate(rep, vid)
    rt = PR.roundtrip(mid2, "twenty", _recording("twenty"), by=rep)
    run_id = rt["run"]
    csv_text = PR.export_table(mid2, run_id, "people", "csv", rep)
    assert "'=SUM(1,2) planner" in csv_text and "\n=SUM" not in csv_text and ",=SUM" not in csv_text
    xlsx = PR.export_table(mid2, run_id, "people", "xlsx", rep)
    from openpyxl import load_workbook
    ws = load_workbook(io.BytesIO(xlsx)).active
    cells = [c for row in ws.iter_rows() for c in row]
    assert all(c.data_type != "f" for c in cells) and any(c.value == "'=SUM(1,2) planner" for c in cells)
    from agentic_core.migration import screens as SC
    wb = load_workbook(io.BytesIO(SC.export_xlsx(["n", "t"], [["-12.50", "=1+2"]], ["money", "text"]))).active
    assert float(wb.cell(2, 1).value) == -12.5 and wb.cell(2, 2).value == "'=1+2" and wb.cell(2, 2).data_type == "s"
    #  L4
    assert EP.SUBJECT_HOOKS["migrations/products"][2] == "agentic_core.migration.products:erase_hook"
    before = PR.record(mid2, rep)["roundtrips"][rt["id"]]
    assert any(x["differences"] for x in before["exports"])
    done = ST.erase_mandate(mid2, by=rep, reason="the customer asked")
    assert done["scope"] == "mandate"
    after = PR._read(mid2)["roundtrips"][rt["id"]]
    rows = [d for x in after["exports"] for d in x["differences"]]
    assert rows and all(d.get("erased") is True and set(d) == {"source_ref", "erased", "tombstone"} for d in rows)
    line = [e for e in EP.read_journal(strict=True) if e.get("event") == "subject_erased"
            and e.get("mandate_id") == mid2][-1]
    assert all(d["tombstone"]["journal_id"] == line["id"] for d in rows)
    assert after["exports"][0]["records"] == before["exports"][0]["records"], "counts and ids are kept"


# ── review 1 of G39 ──────────────────────────────────────────────────────────────────────────────────────────────

def test_g39r1_the_live_transport_reaches_only_a_literal_loopback_address(monkeypatch):
    """Review 1 of G39: the live transport is opened only for "127.0.0.1" or "::1" exactly as written. A name that a
    hosts file or resolver can point anywhere ("localhost"), another 127/8 address, an IPv4-mapped or otherwise spelled
    IPv6 form, brackets or surrounding space are refused before anything is opened."""
    from agentic_core.adapters import service as SV
    from agentic_core.sandbox import contain
    monkeypatch.delenv(contain.CONTAINED_MARKER, raising=False)
    for svc in SV.SERVICES.values():
        monkeypatch.setenv(svc.switch, "true")
        for host in ("localhost", "LOCALHOST", "localhost.", "127.0.0.2", "127.1.2.3", "::ffff:127.0.0.1",
                     "::ffff:7f00:1", "0:0:0:0:0:0:0:1", "[::1]", " 127.0.0.1", "127.0.0.1 ", "2130706433",
                     "0x7f000001", "127.1", "0177.0.0.1", "", None):
            assert SV.live_refusal(svc, host) == SV.REFUSE_HOST, (svc.name, host)
            with pytest.raises(SV.Refused) as r:
                SV.Client(svc, live=True, host=host)
            assert str(r.value) == SV.REFUSE_HOST and r.value.status == 403, (svc.name, host)
        for host in ("127.0.0.1", "::1"):
            assert SV.live_refusal(svc, host) is None, (svc.name, host)
        monkeypatch.delenv(svc.switch)


def test_g39r1_the_field_refusals_hold_under_glued_names_look_alikes_and_a_religion_field():
    """Review 1 of G39: a pay, performance, credential or religion field is refused whatever its spelling: glued
    words, upper case, full-width forms, letters drawn like Latin ones, invisible characters, at any depth; a field
    named for a person's religion is religious content whatever its value says; a profile line may not carry one."""
    from agentic_core.migration import products as PR, spec as S
    for k in ("basesalary", "annualsalary", "AnnualSALARY", "\u0455alary", "\uff33\uff21\uff2c\uff21\uff32\uff39",
              "sal\u200bary", "employeepayroll", "monthlyremuneration"):
        assert "pay field" in (PR.name_refusal(k) or ""), k
    for k in ("performancescore", "lastappraisal", "p\u0435rformance_review"):
        assert "performance" in (PR.name_refusal(k) or ""), k
    for k in ("religion", "Religion", "RELIGIOUS_AFFILIATION", "faith", "denomination", "relig\u0456on",
              "placeOfWorship"):
        assert "religious" in (PR.name_refusal(k) or ""), k
    for k in ("userpassword", "p\u0430ssword", "myApiKeyValue", "secretkey"):
        assert "password, hash or token" in (PR.name_refusal(k) or ""), k
    for k in ("given_name", "email", "company", "Lifecycle Stage", "Total Spent", "Order Total", "operating_hours",
              "corporate", "jobTitle", "temperature", "contemplate", "separate"):
        assert PR.name_refusal(k) is None, k
    for rec in ({"profile": {"religion": "Made-up value"}}, {"a": [{"b": {"basesalary": "52000"}}]},
                {"x": {"\u0455alary": "1"}}):
        why = PR.field_refusal(rec)
        assert why and "52000" not in why and "Made-up value" not in why, rec
    assert PR.field_refusal({"religion": ""}) is None, "an empty field carries nothing"
    p = copy.deepcopy(PR.load("hubspot"))
    sp = p["exports"][0]["spec"]
    sp["lines"].append({"line_id": "lrel", "op": "rename", "from": "Religion", "to": "faith"})
    p["exports"][0]["spec"] = S.sealed(sp)
    with pytest.raises(PR.Refused) as r:
        PR.check_profile(p)
    assert "religious" in str(r.value)
    for n in PR.names():
        PR.load(n)                                      # no shipped profile names a refused field


# ── the Owner's live run (Sitting 1, act 8): skipped unless the Owner sets it up ─────────────────────────────────

def test_g39_live_owner_reads_each_endpoint_of_a_running_service_at_the_loopback_address():
    """docs/OWNER_SITTINGS.md Sitting 1, act 8: run by the Owner only, with the service started on the Owner's own machine,
    G39_LIVE_SERVICE naming it and its switch and credential (G68: SERVICE_TWENTY_KEY or SERVICE_ERPNEXT_TOKEN) set for
    that terminal. Never run by a round: skipped otherwise.

    G68: it compares every endpoint the adapter called against the recording (agentic_core/adapters/shapes.py: status
    codes, field names and kinds of value, never a value) and prints "read whole" or each difference; it fails unless it
    read whole. With G39_LIVE_RECORD=on and G39_LIVE_RELEASE=<the release run> a run that read whole is kept as a run
    record, from which the fixture maker (make.py write) then writes the recording's basis: the only way it changes."""
    from agentic_core.adapters import erpnext as EN, service as SV, shapes as SH, twenty as TW
    from agentic_core.migration import finance as F
    name = os.environ.get("G39_LIVE_SERVICE", "")
    if name not in SV.SERVICES or not SV.switch_on(SV.SERVICES[name]):
        pytest.skip("the Owner's live run (Sitting 1, act 8): not set up here")
    svc = SV.SERVICES[name]
    rec = _recording(name)
    c = SV.Client(svc, live=True, host="127.0.0.1", port=int(os.environ.get("G39_LIVE_PORT") or svc.port))
    stopped = None
    try:
        got = {"twenty": TW, "erpnext": EN}[name].export(c)
        if name == "erpnext":                               # G151: the adapter's purpose, on the live figures; counts only
            nr = EN.native_reading(got)
            print(f"erpnext: the native reading beside the ERP's own trial balance: {nr['journals']} journal(s), "
                  f"{len(nr['agree'])} account(s) agree, {len(nr['differ'])} differ")
    except (SV.Refused, F.Refused) as e:
        stopped = str(e) if isinstance(e, SV.Refused) else type(e).__name__
    report = SH.compare(name, rec, c.shapes)
    said = SH.lines(report) + ([f"{name}: the run stopped: {stopped}"] if stopped else [])
    print("\n".join(said))
    assert c.calls and all(m == "GET" for m, _ in c.calls)
    if stopped is None and report["verdict"] == SH.READ_WHOLE and os.environ.get("G39_LIVE_RECORD") == "on":
        kept = SH.write_run(SH.run_record(report, rec, os.environ.get("G39_LIVE_RELEASE", ""),
                                          datetime.date.today().isoformat()))
        print(f"{name}: run record kept in integration_tests/fixtures/services/{kept.name}; run make.py write")
    assert stopped is None and report["verdict"] == SH.READ_WHOLE, "\n".join(said)
