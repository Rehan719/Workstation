"""G68 (FU-2845; P15.18; docs/OWNER_SITTINGS.md act 8): what the Owner's live run of the two separate services needs.
The live-only credential (agentic_core/adapters/service.py), the made-up-record loader (agentic_core/adapters/
service_load.py, scripts/service_load.py, the fixture maker's load files) and the live run's comparison against the
recordings (agentic_core/adapters/shapes.py; test_g39_live_owner_).

Nothing here leaves the machine: every service is a stand-in this test starts on 127.0.0.1 at a port the system
chooses; every key is made up per run; every switch and credential is set by monkeypatch in this process only."""
from __future__ import annotations

import copy
import http.server
import json
import logging
import pathlib
import re
import socket
import subprocess
import sys
import threading
import traceback
import urllib.parse
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SERVICES_FX = ROOT / "integration_tests/fixtures/services"


@pytest.fixture(autouse=True)
def _off(monkeypatch):
    from agentic_core.adapters import service as SV
    from agentic_core.sandbox import contain
    for n in SV.switches() + SV.credentials() + ("G39_LIVE_SERVICE", "G39_LIVE_PORT", "G39_LIVE_RECORD",
                                                 "G39_LIVE_RELEASE", contain.CONTAINED_MARKER):
        monkeypatch.delenv(n, raising=False)


def _key(form="bearer"):
    if form == "token":
        return f"{uuid.uuid4().hex[:15]}:{uuid.uuid4().hex[:15]}"
    return "made-up-key." + uuid.uuid4().hex + uuid.uuid4().hex


def _rec(name):
    from agentic_core.adapters import recorded as R
    return R.load(SERVICES_FX / f"{name}.json")


class _Stand(http.server.BaseHTTPRequestHandler):
    """A stand-in service on 127.0.0.1. Read mode answers a recording; store mode is a tiny CRM or ERP that keeps what
    is written. It keeps every request's path and Authorization header (seen)."""
    recording: dict = {}
    store = None
    seen: list = []
    status_override = None
    rename = None

    def _send(self, status, body):
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _common(self, method):
        u = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(u.path)
        q = dict(urllib.parse.parse_qsl(u.query, keep_blank_values=True))
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n).decode("utf-8")) if n else None
        type(self).seen.append((method, path, self.headers.get("Authorization"), body))
        return path, q, body

    def do_GET(self):  # noqa: N802
        path, q, _ = self._common("GET")
        if path == "/redirect":
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{type(self).redirect_port}/rest/people")
            self.end_headers()
            return
        if type(self).status_override:
            return self._send(type(self).status_override, {"error": "made-up refusal"})
        if type(self).store is not None:
            return self._send(200, type(self).store.get(path, q))
        for e in self.recording["exchanges"]:
            if e["path"] == path:
                body = copy.deepcopy(e["body"])
                if type(self).rename:
                    type(self).rename(path, body)
                return self._send(e["status"], body)
        self._send(404, {})

    def do_POST(self):  # noqa: N802
        path, q, body = self._common("POST")
        if type(self).store is None:
            return self._send(404, {})
        st, ans = type(self).store.post(path, body)
        self._send(st, ans)

    def log_message(self, *a):
        pass


class _Twenty:
    def __init__(self):
        self.companies, self.people = [], []

    def get(self, path, q):
        rows = {"/rest/people": self.people, "/rest/companies": self.companies}[path]
        key = path.rsplit("/", 1)[1]
        return {"data": {key: rows}, "pageInfo": {"hasNextPage": False, "endCursor": None}, "totalCount": len(rows)}

    def post(self, path, body):
        rid = str(uuid.uuid4())
        row = dict(body, id=rid)
        if path == "/rest/companies":
            self.companies.append(row)
            return 201, {"data": {"createCompany": row}}
        if path == "/rest/people":
            assert any(c["id"] == body["companyId"] for c in self.companies), "companyId resolved to a written id"
            self.people.append(row)
            return 201, {"data": {"createPerson": row}}
        return 404, {}


class _Erp:
    def __init__(self, company="Fixtureby Foods Ltd (made up)", accounts=None):
        self.company = company
        self.accounts = accounts if accounts is not None else [
            f"{a} - FFL" for a in ("Cash", "Capital Stock", "Debtors", "Sales", "Cost of Goods Sold", "Creditors")]
        self.customers, self.gl, self.jes = [], [], 0

    def get(self, path, q):
        doctype = path.rsplit("/", 1)[1]
        start = int(q.get("limit_start", "0"))
        rows = {"Company": [{"name": self.company}], "Account": [{"name": a} for a in self.accounts],
                "Customer": [{"name": c} for c in self.customers], "GL Entry": self.gl}[doctype]
        return {"data": rows[start:start + int(q.get("limit_page_length", "100"))]}

    def post(self, path, body):
        if path == "/api/resource/Customer":
            self.customers.append(body["customer_name"])
            return 200, {"data": {"name": body["customer_name"]}}
        if path == "/api/resource/Journal Entry":
            self.jes += 1
            vno = f"ACC-JV-2026-{self.jes:05d}"
            for i, ln in enumerate(body["accounts"]):
                assert ln["account"] in self.accounts
                self.gl.append({"name": f"{vno}-{i}", "voucher_no": vno, "remarks": "Note: " + body["user_remark"]})
            return 200, {"data": {"name": vno, "docstatus": body["docstatus"]}}
        return 404, {}


def _serve(recording=None, store=None, **kw):
    handler = type("H", (_Stand,), {"recording": recording or {}, "store": store, "seen": [], **kw})
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, handler, srv.server_address[1]


def _stop(*srvs):
    for s in srvs:
        s.shutdown()
        s.server_close()


def _deep_text(obj, seen=None):
    """Every string reachable from an object's attributes (to find a value held anywhere in it)."""
    seen = seen if seen is not None else set()
    import types
    if id(obj) in seen or isinstance(obj, (types.ModuleType, types.FunctionType, type)):
        return ""
    seen.add(id(obj))
    if isinstance(obj, (str, bytes)):
        return obj if isinstance(obj, str) else obj.decode("utf-8", "replace")
    if isinstance(obj, dict):
        return " ".join(_deep_text(k, seen) + " " + _deep_text(v, seen) for k, v in obj.items())
    if isinstance(obj, (list, tuple, set)):
        return " ".join(_deep_text(x, seen) for x in obj)
    if hasattr(obj, "__dict__") and not isinstance(obj, type):
        return _deep_text(vars(obj), seen)
    return ""


def _frames(exc):
    """The refusal's text, its chained causes and every local of every frame of the platform's own code it passed."""
    te = traceback.TracebackException.from_exception(exc, capture_locals=True)
    out = [str(exc)]
    while te is not None:
        out += [repr(fs.locals) for fs in te.stack if "agentic_core" in fs.filename]
        te = te.__cause__ or te.__context__
    return "\n".join(out)


# ── 1. the live-only credential ─────────────────────────────────────────────────────────────────────────────────

def test_g68_credential_sent_only_live_on_the_switch_to_the_loopback_literal_and_held_nowhere(monkeypatch, capsys,
                                                                                              caplog):
    """C1 sent, as its scheme says, with the switch on, to the stand-in at the loopback literal (both services);
    C2 held nowhere: not in the client, its calls or shapes, the module's globals, a log line or the printed output;
    C3 refused with the switch off: the client, and the header builder itself, before anything is opened;
    C4 a missing or malformed credential refused naming the variable, never its value, nothing opened, and no frame of
       the traceback holds it;
    C5 only to the loopback literal: a URL that opens any other host is refused even with the switch on;
    C6 never after a redirect: the redirect is refused and its target asked nothing; the header is an unredirected one;
    C7 a contained process never receives either variable; no tracked file sets one to a value."""
    from agentic_core.adapters import erpnext as EN, service as SV, twenty as TW
    from agentic_core.sandbox import contain
    caplog.set_level(logging.DEBUG)
    keys = []
    for name, mod, form, scheme in (("twenty", TW, "bearer", "Bearer"), ("erpnext", EN, "token", "token")):
        svc, rec = SV.SERVICES[name], _rec(name)
        key = _key(form)
        keys.append(key)
        srv, h, port = _serve(rec)
        try:
            #  C3
            monkeypatch.setenv(svc.credential_env, key)
            with pytest.raises(SV.Refused) as r:
                SV.Client(svc, live=True, host="127.0.0.1", port=port)
            assert "is off" in str(r.value) and key not in str(r.value)
            with pytest.raises(SV.Refused) as r:
                SV._authorization(svc, "127.0.0.1", f"http://127.0.0.1:{port}/x")
            assert "is off" in str(r.value)
            assert h.seen == []
            #  C1
            monkeypatch.setenv(svc.switch, "true")
            c = SV.Client(svc, live=True, host="127.0.0.1", port=port)
            got = mod.export(c)
            assert got and h.seen and all(a == f"{scheme} {key}" for _m, _p, a, _b in h.seen), name
            #  C2
            assert key not in _deep_text(c) and key not in repr(c.calls) + repr(c.shapes)
            for m in (SV, TW, EN):
                assert key not in _deep_text({k: v for k, v in vars(m).items() if not k.startswith("__")}), m
            #  C5
            for url in ("http://10.0.0.5:3000/rest/people", f"http://localhost:{port}/x", "http://[::1]:3000/x"):
                with pytest.raises(SV.Refused) as r:
                    SV._authorization(svc, "127.0.0.1", url)
                assert str(r.value) == SV.REFUSE_HOST
            with pytest.raises(SV.Refused):
                SV._authorization(svc, "localhost", "http://localhost:3000/x")
            #  C4
            n = len(h.seen)
            bad = [key + "\r\nX-Made-Up: 1", "short", key + " extra", ""]
            for b in bad:
                monkeypatch.setenv(svc.credential_env, b) if b else monkeypatch.delenv(svc.credential_env)
                with pytest.raises(SV.Refused) as r:
                    SV.Client(svc, live=True, host="127.0.0.1", port=port).get(svc.allowed[0][1])
                text = _frames(r.value)
                assert svc.credential_env in str(r.value) and r.value.status == 403
                assert (not b or b not in text) and key not in text, (name, "the value in the refusal or a frame")
            assert len(h.seen) == n, "a malformed or missing credential opened nothing"
            monkeypatch.setenv(svc.credential_env, key)
            #  a refusal by the service (401) carries the status, never the credential, in any frame
            h.status_override = 401
            with pytest.raises(SV.Refused) as r:
                SV.Client(svc, live=True, host="127.0.0.1", port=port).get(svc.allowed[0][1])
            text = _frames(r.value)
            assert "401" in str(r.value) and key not in text
            h.status_override = None
        finally:
            _stop(srv)
        monkeypatch.delenv(svc.switch)
    out = capsys.readouterr()
    for key in keys:
        assert key not in out.out + out.err and key not in caplog.text
    #  C6
    tw = SV.SERVICES["twenty"]
    monkeypatch.setenv(tw.switch, "true")
    monkeypatch.setenv(tw.credential_env, keys[0])
    target, th, tport = _serve(_rec("twenty"))
    srv, h, port = _serve(_rec("twenty"), redirect_port=tport)
    try:
        widened = SV.Service(**{**tw.__dict__, "allowed": tw.allowed + (("GET", "/redirect"),)})
        with pytest.raises(SV.Refused) as r:
            SV.Client(widened, live=True, host="127.0.0.1", port=port).get("/redirect")
        assert "redirect" in str(r.value) and th.seen == [], "the redirect's target was asked"
    finally:
        _stop(srv, target)
    import urllib.request
    held = {}

    def fake_open(self, req, *a, **k):
        held["unredirected"] = dict(req.unredirected_hdrs)
        held["headers"] = dict(req.headers)
        raise OSError("made-up: nothing opened")
    monkeypatch.setattr(urllib.request.OpenerDirector, "open", fake_open)
    with pytest.raises(SV.Refused):
        SV.Client(tw, live=True, host="127.0.0.1", port=3000).get("/rest/people")
    assert "Authorization" in held["unredirected"] and "Authorization" not in held["headers"]
    #  C7
    for env in SV.credentials():
        assert contain.forbidden_name(env), env
    assert set(SV.credentials()) == {"SERVICE_TWENTY_KEY", "SERVICE_ERPNEXT_TOKEN"}
    tracked = subprocess.run(["git", "ls-files", "-z"], cwd=str(ROOT), capture_output=True, timeout=120).stdout
    rx = re.compile(r"SERVICE_(?:TWENTY_KEY|ERPNEXT_TOKEN)\s*[:=]\s*[\"']?[A-Za-z0-9]{6,}")
    for f in tracked.decode("utf-8", "replace").split("\0"):
        if f and f.endswith((".py", ".md", ".json", ".yml", ".yaml", ".env", ".txt", ".ps1", ".sh", ".toml", ".ini")):
            p = ROOT / f
            if p.is_file() and p.stat().st_size < 4_000_000:
                assert not rx.search(p.read_text(encoding="utf-8", errors="replace")), f


# ── 2. the made-up-record loader ────────────────────────────────────────────────────────────────────────────────

def test_g68_review1_no_frame_of_a_failed_live_request_holds_the_credential(monkeypatch):
    """Review 1 of G68: a live request that fails (nothing listening; a redirect) is refused with no chained context,
    and no local of any frame its refusal can reach, urllib's and http.client's included, holds the credential.
    "raise ... from None" alone left urllib's exception on __context__, whose do_open frame held the header."""
    from agentic_core.adapters import service as SV
    tw = SV.SERVICES["twenty"]
    key = _key()
    monkeypatch.setenv(tw.switch, "true")
    monkeypatch.setenv(tw.credential_env, key)

    def every_local(exc):
        out, seen, e = [], set(), exc
        while e is not None and id(e) not in seen:
            seen.add(id(e))
            tb = e.__traceback__
            while tb is not None:
                out += [repr(v) for k, v in tb.tb_frame.f_locals.items() if k != "key"]
                tb = tb.tb_next
            e = e.__cause__ or e.__context__
        return "\n".join(out)

    #  G68 landing (W1133o's FU-1802 rule: no test reads a socket's name to hand a port on): port 1 on loopback is a
    #  privileged port nothing in the suite or a runner listens on, so the connection is refused without a race
    closed = 1
    with pytest.raises(SV.Refused) as r:
        SV.Client(tw, live=True, host="127.0.0.1", port=closed).get("/rest/people")
    assert r.value.status == 503 and r.value.__context__ is None and r.value.__cause__ is None
    assert key not in every_local(r.value), "a frame of the failed request holds the credential"
    target, th, tport = _serve(_rec("twenty"))
    srv, h, port = _serve(_rec("twenty"), redirect_port=tport)
    try:
        widened = SV.Service(**{**tw.__dict__, "allowed": tw.allowed + (("GET", "/redirect"),)})
        with pytest.raises(SV.Refused) as r:
            SV.Client(widened, live=True, host="127.0.0.1", port=port).get("/redirect")
        assert "redirect" in str(r.value) and r.value.__context__ is None
        assert key not in every_local(r.value), "a frame of the redirected request holds the credential"
    finally:
        _stop(srv, target)


def test_g68_loader_writes_the_makers_records_only_into_an_empty_service_at_loopback(monkeypatch, tmp_path):
    """L1 the maker's load files: made-up records only, every address at example.invalid, as make.py makes them;
    L2 into an empty CRM and ERP stand-in: every write named, the credential on each, ids resolved; again: "already
       loaded", nothing written;
    L3 a service holding a record the maker did not make, or part of the maker's, a second company or a chart without
       an account the journals name: refused, nothing written, no record's value in the refusal;
    L4 a host that is not the loopback literal, or the switch off: refused before any socket is opened;
    L5 a body off the made-up screen, an address not at .invalid, or a path not among the named writes: refused;
    L6 the command takes no credential argument and prints none; the ports check passes only loopback bindings."""
    from agentic_core.adapters import recorded as R, service as SV, service_load as L
    #  L1
    sys.path.insert(0, str(ROOT / "integration_tests/fixtures/migration"))
    import make as MK
    made = MK.everything()
    for name in ("twenty", "erpnext"):
        p = SERVICES_FX / "load" / f"{name}.json"
        assert p.read_bytes().replace(b"\r\n", b"\n") == made[f"services/load/{name}.json"]
        doc = L.load_file(name)
        emails = R.EMAIL.findall(p.read_text(encoding="utf-8"))
        assert all(d.endswith(".invalid") for d in emails) and not R.text_refusals(
            p.read_text(encoding="utf-8").replace(".invalid", ".example")), name
        assert {(w["method"], w["path"]) for w in doc["writes"]} == set(L.WRITES[name])
    #  L2 (the CRM)
    tw, en = SV.SERVICES["twenty"], SV.SERVICES["erpnext"]
    key = _key()
    monkeypatch.setenv(tw.switch, "true")
    monkeypatch.setenv(tw.credential_env, key)
    crm = _Twenty()
    srv, h, port = _serve(store=crm)
    try:
        out = L.load("twenty", "127.0.0.1", port)
        assert out["state"] == "loaded" and out["written"] == 9 and len(crm.companies) == 3 and len(crm.people) == 6
        posts = [s for s in h.seen if s[0] == "POST"]
        assert all(a == f"Bearer {key}" for _m, _p, a, _b in h.seen) and len(posts) == 9
        assert all(R.email_refusal(json.dumps(b)) is None and "@" in json.dumps(b) or "name" in b
                   for _m, _p, _a, b in posts)
        n = len(h.seen)
        assert L.load("twenty", "127.0.0.1", port) == {"service": "twenty", "state": L.LOADED, "written": 0}
        assert not [s for s in h.seen[n:] if s[0] == "POST"]
        #  L3 (the CRM)
        for mutate, said in ((lambda: crm.companies.append({"id": "x", "name": R.COMPANIES[5]}), "did not make"),
                             (lambda: (crm.companies.pop(), crm.people.clear()), "part of the maker's")):
            crm.companies, crm.people = crm.companies[:3], crm.people[:6]
            mutate()
            n = len(h.seen)
            with pytest.raises(L.Refused) as r:
                L.load("twenty", "127.0.0.1", port)
            assert r.value.status == 409 and said in str(r.value) and R.COMPANIES[5] not in str(r.value)
            assert not [s for s in h.seen[n:] if s[0] == "POST"], "a write after a refused check"
    finally:
        _stop(srv)
    #  L2, L3 (the ERP)
    monkeypatch.setenv(en.switch, "true")
    monkeypatch.setenv(en.credential_env, _key("token"))
    erp = _Erp()
    srv, h, port = _serve(store=erp)
    try:
        out = L.load("erpnext", "127.0.0.1", port)
        assert out["state"] == "loaded" and out["written"] == 8 and len(erp.customers) == 4 and erp.jes == 4
        n = len(h.seen)
        assert L.load("erpnext", "127.0.0.1", port)["state"] == L.LOADED
        assert not [s for s in h.seen[n:] if s[0] == "POST"]
        for mutate, said in ((lambda: erp.gl.append({"name": "x", "voucher_no": "ACC-JV-9", "remarks": ""}),
                              "did not make"),
                             (lambda: erp.customers.append(R.COMPANIES[5]), "did not make"),
                             (lambda: setattr(erp, "company", R.COMPANIES[0]), "not exactly the maker's"),
                             (lambda: erp.accounts.remove("Cash - FFL"), "Cash - FFL")):
            erp.company, erp.customers, erp.gl = R.COMPANIES[2], erp.customers[:4], erp.gl[:8]
            erp.accounts = [a for a in erp.accounts] if "Cash - FFL" in erp.accounts else erp.accounts + ["Cash - FFL"]
            mutate()
            n = len(h.seen)
            with pytest.raises(L.Refused) as r:
                L.load("erpnext", "127.0.0.1", port)
            assert r.value.status == 409 and said in str(r.value), str(r.value)
            assert not [s for s in h.seen[n:] if s[0] == "POST"]
    finally:
        _stop(srv)
    #  L4
    opened = []
    monkeypatch.setattr(socket.socket, "connect", lambda self, *a: opened.append(a) or (_ for _ in ()).throw(
        AssertionError("a socket was opened")))
    for host in ("localhost", "10.0.0.5", "127.0.0.2", "::ffff:127.0.0.1", "example.invalid"):
        with pytest.raises(SV.Refused) as r:
            L.load("twenty", host, 3000)
        assert str(r.value) == SV.REFUSE_HOST, host
    monkeypatch.delenv(tw.switch)
    with pytest.raises(SV.Refused) as r:
        L.load("twenty", "127.0.0.1", 3000)
    assert "is off" in str(r.value) and opened == []
    monkeypatch.setenv(tw.switch, "true")
    #  L5
    doc = json.loads((SERVICES_FX / "load/twenty.json").read_text(encoding="utf-8"))
    for i, (where, value, said) in enumerate((
            (("writes", 3, "body", "emails", "primaryEmail"), "ardelo.samplewood@example.com", "example.invalid"),
            (("writes", 3, "body", "name", "firstName"), "John", "synthetic"),
            (("writes", 0, "path"), "/rest/workflows", "may never call"),
            (("writes", 0, "method"), "DELETE", "not an endpoint"))):
        bad = copy.deepcopy(doc)
        t = bad
        for k in where[:-1]:
            t = t[k]
        t[where[-1]] = value
        f = tmp_path / f"bad{i}.json"
        f.write_text(json.dumps(bad), encoding="utf-8")
        with pytest.raises(SV.Refused) as r:
            L.load("twenty", "127.0.0.1", 3000, path=f)
        assert said in str(r.value) and "John" not in str(r.value), (where, str(r.value))
    assert opened == []
    w = L.Writer(tw, "127.0.0.1", 3000)
    with pytest.raises(SV.Refused):
        w.post("/rest/people", {"name": {"firstName": "John", "lastName": "Mockridge"}})
    with pytest.raises(SV.Refused):
        w.post("/api/resource/Customer", {"customer_name": R.COMPANIES[0]})
    assert w.writes == [] and opened == []
    for host in ("localhost", "10.0.0.5"):
        with pytest.raises(SV.Refused) as r:
            L.Writer(tw, host, 3000)
        assert str(r.value) == SV.REFUSE_HOST
    w = L.Writer(tw, "127.0.0.1", 3000)
    monkeypatch.delenv(tw.switch)
    body = json.loads((SERVICES_FX / "load/twenty.json").read_text(encoding="utf-8"))["writes"][0]["body"]
    with pytest.raises(SV.Refused) as r:
        w.post("/rest/companies", body)
    assert "is off" in str(r.value) and w.writes == [] and opened == []
    monkeypatch.undo()


def test_g68_loader_command_takes_no_credential_and_prints_none_and_the_ports_check_is_loopback_only(tmp_path):
    """L6 (as a separate process, as the Owner runs it)."""
    import os
    src = (ROOT / "scripts/service_load.py").read_text(encoding="utf-8")
    assert not re.search(r"add_argument\([^)]*(key|token|secret|credential|password)", src, re.I)
    assert "os.environ" not in src and "getenv" not in src, "the command reads no credential itself"
    key = _key()
    crm = _Twenty()
    srv, h, port = _serve(store=crm)
    env = {k: v for k, v in os.environ.items() if not k.startswith("SERVICE_")}
    env.update(SERVICE_TWENTY="true", SERVICE_TWENTY_KEY=key, PYTHONPATH=str(ROOT))
    try:
        for argv, code, said in ((["check", "twenty", "--port", str(port)], 0, "twenty: empty"),
                                 (["load", "twenty", "--port", str(port)], 0, "9 record(s) written"),
                                 (["load", "twenty", "--port", str(port)], 0, "already loaded"),
                                 (["load", "twenty", "--host", "localhost", "--port", str(port)], 2, "REFUSED")):
            p = subprocess.run([sys.executable, str(ROOT / "scripts/service_load.py")] + argv, cwd=str(tmp_path),
                               env=env, capture_output=True, text=True, timeout=120)
            assert p.returncode == code and said in p.stdout, (argv, p.stdout, p.stderr)
            assert key not in p.stdout + p.stderr and key not in " ".join(argv)
        env2 = dict(env, SERVICE_TWENTY="")
        p = subprocess.run([sys.executable, str(ROOT / "scripts/service_load.py"), "load", "twenty", "--port",
                            str(port)], cwd=str(tmp_path), env=env2, capture_output=True, text=True, timeout=120)
        assert p.returncode == 2 and "is off" in p.stdout and key not in p.stdout + p.stderr
    finally:
        _stop(srv)
    assert all(a == f"Bearer {key}" for _m, _p, a, _b in h.seen)
    ok = {"services": {"server": {"ports": [{"host_ip": "127.0.0.1", "target": 3000, "published": "3000"}]},
                       "db": {}, "redis": {"ports": [{"host_ip": "::1", "target": 6379, "published": "6379"}]}}}
    cases = ((ok, 0, "ok"),
             ({"services": {"server": {"ports": [{"target": 3000, "published": "3000"}]}}}, 1, "server: port 3000"),
             ({"services": {"f": {"ports": [{"host_ip": "0.0.0.0", "target": 8080}]}}}, 1, "f: port 8080"),
             ({"services": {"f": {"network_mode": "host"}}}, 1, "host's network"),
             ({"services": {"f": {"ports": ["8080:8080"]}}}, 1, "short form"),
             ({"name": "x"}, 1, "not a resolved compose file"))
    for i, (doc, code, said) in enumerate(cases):
        f = tmp_path / f"c{i}.json"
        f.write_text(json.dumps(doc), encoding="utf-8")
        p = subprocess.run([sys.executable, str(ROOT / "scripts/service_load.py"), "ports", str(f)],
                           capture_output=True, text=True, timeout=120, cwd=str(tmp_path))
        assert p.returncode == code and said in p.stdout, (doc, p.stdout, p.stderr)
    #  review 2: act 8 step 4 on Windows PowerShell 5.1, whose `>` writes UTF-16 with a byte-order mark (and
    #  Out-File -Encoding utf8, which writes UTF-8 with one): the check still reads it, and still refuses a bad port
    for i, (doc, code, said) in enumerate((cases[0], cases[2])):
        for enc in ("utf-16", "utf-16-be", "utf-8-sig"):
            f = tmp_path / f"w{i}-{enc}.json"
            body = json.dumps(doc).encode(enc)
            f.write_bytes((b"\xfe\xff" + body) if enc == "utf-16-be" else body)
            p = subprocess.run([sys.executable, str(ROOT / "scripts/service_load.py"), "ports", str(f)],
                               capture_output=True, text=True, timeout=120, cwd=str(tmp_path))
            assert p.returncode == code and said in p.stdout, (enc, doc, p.stdout, p.stderr)


# ── 3. the live run compares against the recordings ─────────────────────────────────────────────────────────────

def _run_live_test(monkeypatch, capsys, name, port, key):
    import test_g39_products as G39
    monkeypatch.setenv("G39_LIVE_SERVICE", name)
    monkeypatch.setenv("G39_LIVE_PORT", str(port))
    monkeypatch.setenv(f"SERVICE_{name.upper()}", "true")
    from agentic_core.adapters import service as SV
    monkeypatch.setenv(SV.SERVICES[name].credential_env, key)
    try:
        G39.test_g39_live_owner_reads_each_endpoint_of_a_running_service_at_the_loopback_address()
        err = None
    except AssertionError as e:
        err = str(e)
    return err, capsys.readouterr().out


def test_g68_compare_the_live_run_reports_read_whole_or_each_difference_and_never_a_value(monkeypatch, capsys,
                                                                                           tmp_path):
    """R1 a stand-in answering as recorded: the Owner's live test prints "read whole" for both services and passes;
    R2 a field renamed, a kind changed or a field added: the test fails naming the endpoint and the exact field path;
    R3 a 401 at the first call: the status is reported, the later endpoints "not called", and the test fails;
    R4 no value of any record is in the report or the printed lines, only endpoints, statuses, names and kinds;
    R5 the recordings' basis changes only through a recorded live run: a run that read whole is kept only with
       G39_LIVE_RECORD=on; the maker writes the basis from a matching run record only; a run record edited by hand or
       against another shape is ignored; the shipped recordings are the maker's, from memory, with no run record yet;
       write_run has one caller, the live test."""
    from agentic_core.adapters import shapes as SH
    sys.path.insert(0, str(ROOT / "integration_tests"))
    monkeypatch.setattr(SH, "LIVE_RUNS", tmp_path / "live_runs.json")
    for name, form in (("twenty", "bearer"), ("erpnext", "token")):
        rec = _rec(name)
        srv, h, port = _serve(rec)
        try:
            err, out = _run_live_test(monkeypatch, capsys, name, port, _key(form))
            assert err is None and f"{name}: read whole" in out, (err, out)
            assert not SH.LIVE_RUNS.exists(), "kept without G39_LIVE_RECORD=on"
        finally:
            _stop(srv)
    #  R2
    rec = _rec("twenty")

    def rename(path, body):
        if path == "/rest/people":
            for p in body["data"]["people"]:
                p["jobRole"] = p.pop("jobTitle")
                p["createdAt"] = 7          # G75: v2.74.0's person has no city (sitting D)
                p["madeUpOnlyLive"] = None  # G78 CHANGED ON PURPOSE: avatarUrl is recorded now (sitting E)
    srv, h, port = _serve(rec, rename=rename)
    try:
        err, out = _run_live_test(monkeypatch, capsys, "twenty", port, _key())
    finally:
        _stop(srv)
    assert err and "twenty: differs" in out
    for said in ("missing live: data.people[].jobTitle", "only live: data.people[].jobRole",
                 "only live: data.people[].madeUpOnlyLive", "kinds differ: data.people[].createdAt recorded str, live int"):
        assert said in out, (said, out)
    assert "GET /rest/companies: same" in out
    #  R3
    srv, h, port = _serve(rec, status_override=401)
    try:
        err, out = _run_live_test(monkeypatch, capsys, "twenty", port, _key())
    finally:
        _stop(srv)
    assert err and "status recorded [200], live [401]" in out and "not called" in out and "answered 401" in out
    same_but_status = [("GET", e["path"], 201 if e["path"] == "/rest/people" else 200, SH.shape_of(e["body"]))
                       for e in rec["exchanges"]]
    rep = SH.compare("twenty", rec, same_but_status)
    assert rep["verdict"] == SH.DIFFERS and "  GET /rest/people: status recorded [200], live [201]" in SH.lines(rep)
    #  R4
    values = set()

    def leaves(v):
        if isinstance(v, dict):
            for x in v.values():
                leaves(x)
        elif isinstance(v, list):
            for x in v:
                leaves(x)
        elif isinstance(v, str) and len(v) > 3:
            values.add(v)
    for name in ("twenty", "erpnext"):
        r = _rec(name)
        for e in r["exchanges"]:
            leaves(e["body"])
        rep = SH.compare(name, r, [("GET", e["path"], 200, SH.shape_of(e["body"])) for e in r["exchanges"]])
        text = json.dumps(rep) + "\n".join(SH.lines(rep))
        assert rep["verdict"] == SH.READ_WHOLE
        paths = " ".join(e["path"] for e in r["exchanges"])
        assert not [v for v in values if v in text and v not in paths], name
    assert not [v for v in values if v in out and v not in "/rest/people /rest/companies /api/resource/Company"]
    weird = SH.shape_of({"data": [{"Ardelo.Mockridge@example.com": 1, "ok_name": "Ardelo"}]})
    assert "data[].KEY_NOT_SHOWN" in weird and not [k for k in weird if "Ardelo" in k]
    #  R5
    srv, h, port = _serve(rec)
    try:
        monkeypatch.setenv("G39_LIVE_RECORD", "on")
        monkeypatch.setenv("G39_LIVE_RELEASE", "v1.2.3")
        err, out = _run_live_test(monkeypatch, capsys, "twenty", port, _key())
    finally:
        _stop(srv)
    assert err is None and SH.LIVE_RUNS.is_file()
    run = SH.read_runs()["runs"]["twenty"]
    assert run["release"] == "v1.2.3" and SH.run_refusal(run, rec) is None
    basis = SH.basis_for("twenty", rec)
    assert basis and basis.startswith("read from live-twenty-v1.2.3 on ")
    from agentic_core.adapters import recorded as R
    assert R.basis_refusal(basis) is None
    forged = copy.deepcopy(run)
    forged["report"]["endpoints"][0]["live_status"] = [201]
    assert SH.run_refusal(forged, rec)
    other = copy.deepcopy(rec)
    other["exchanges"][0]["body"]["data"]["people"][0]["extra"] = "x"
    assert SH.basis_for("twenty", other) is None
    with pytest.raises(SH.Refused):
        SH.run_record(dict(SH.compare("twenty", rec, []), verdict=SH.DIFFERS), rec, "v1", "2026-12-22")
    sys.path.insert(0, str(ROOT / "integration_tests/fixtures/migration"))
    import make as MK
    monkeypatch.setattr(MK.SH, "LIVE_RUNS", tmp_path / "live_runs.json")
    assert json.loads(MK.everything()["services/twenty.json"])["basis"] == basis
    monkeypatch.setattr(MK.SH, "LIVE_RUNS", tmp_path / "none.json")
    for name in ("twenty", "erpnext"):
        assert _rec(name)["basis"] == R.FROM_MEMORY
        assert (SERVICES_FX / f"{name}.json").read_bytes().replace(b"\r\n", b"\n") == MK.everything()[
            f"services/{name}.json"], "a recording not as the maker makes it"
    assert not (SERVICES_FX / "live_runs.json").exists(), "no live run has been recorded yet"
    callers = []
    for p in list((ROOT / "agentic_core").rglob("*.py")) + list((ROOT / "scripts").glob("*.py")) + \
            list((ROOT / "integration_tests").glob("*.py")):
        t = p.read_text(encoding="utf-8", errors="replace")
        if "write_run(" in t and "shapes" in t and p.name not in ("shapes.py", pathlib.Path(__file__).name):
            callers.append(p.name)
    assert callers == ["test_g39_products.py"], callers
    g39 = (ROOT / "integration_tests/test_g39_products.py").read_text(encoding="utf-8")
    live = g39[g39.index("def test_g39_live_owner_"):]
    assert "SH.compare(name, rec, c.shapes)" in live and 'report["verdict"] == SH.READ_WHOLE' in live


# ── 4. the Owner's steps and the records ────────────────────────────────────────────────────────────────────────

def test_g68_census_act_8_is_exact_steps_and_fu_2845_stays_open(monkeypatch):
    """S1 act 8's steps: the two compose sources named by repository and file, every published port at 127.0.0.1 and
    the ports check, made-up details at example.invalid, the key and the key and secret made in each service and set in
    one terminal only, the loader, the live test, full removal; no web host but the loopback literal;
    S2 FU-2845 open, its note recording G68; the registers name the new guards."""
    sit = (ROOT / "docs/OWNER_SITTINGS.md").read_text(encoding="utf-8")
    sec = sit[sit.index("### Act 8, step by step"):]
    sec = sec[:sec.index("\n## ")] if "\n## " in sec else sec
    for said in ("twentyhq/twenty", "packages/twenty-docker", "frappe/frappe_docker", "pwd.yml", "127.0.0.1:3000:3000",
                 "127.0.0.1:8080:8080", "service_load.py ports", "docker compose config --format json",
                 "example.invalid", "SERVICE_TWENTY_KEY", "SERVICE_ERPNEXT_TOKEN", "Read-Host -AsSecureString",
                 "service_load.py load twenty", "service_load.py load erpnext --port 8080", "-k live_owner",
                 "G39_LIVE_PORT", "down --volumes", "Remove-Item Env:", "Fixtureby Foods Ltd (made up)",
                 "API key", "Generate Keys", "G39_LIVE_RECORD"):
        assert said in sec, said
    hosts = re.findall(r"https?://([^/\s:`]+)", sec)
    assert set(hosts) <= {"127.0.0.1"}, hosts
    row = next(ln for ln in sit.splitlines() if ln.startswith("| 8 |"))
    assert "Act 8, step by step" in row and "SERVICE_TWENTY" in row and "OD-O4" in row
    fu = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    #  CHANGED ON PURPOSE (G151, W3491): FU-2845 closed on act 8's run in CI reading both services whole; its note is kept
    assert (fu["FU-2845"]["status"], fu["FU-2845"].get("closed_by")) in (("open", None), ("done", "W3491")) and "G68" in fu["FU-2845"]["note"]
    census = json.loads((ROOT / "docs/ATTACK_CENSUS.json").read_text(encoding="utf-8"))
    legs = {a["id"]: a for a in census["partitions"]["MIGRATION_ATTACKS"]["rows"]}
    assert {"MIG-11", "MIG-12", "MIG-13"} <= set(legs), sorted(legs)[-5:]
    assert all(legs[k]["driven_by"].startswith("test_g68_") for k in ("MIG-11", "MIG-12", "MIG-13"))
    tm = json.loads((ROOT / "docs/THREAT_MODEL.json").read_text(encoding="utf-8"))
    b = next(x for x in tm["boundaries"] if x["id"] == "outside-service")
    assert "test_g68_" in b["guards"] and {"MIG-11", "MIG-12", "MIG-13"} <= set(b["attack_census"]["legs"])
    prot = json.loads((ROOT / "docs/PROTECTED_PATHS.json").read_text(encoding="utf-8"))
    assert "scripts/service_load.py" in {p["glob"] for p in prot["paths"]}
