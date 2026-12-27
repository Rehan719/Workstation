"""G96 (Wave 3 end, the Owner's word of 23 Dec 2026: post-launch rows built before launch, OFF). Migration pulls:
FU-2372 (P16.17's server part: PostgreSQL and MySQL/MariaDB sources, read-only sessions, polling cursors), FU-2373
(P16.18: the REST and SFTP sources, schema drift, MIGRATION_PULL_ENABLED protected and off) and FU-3033 (P16.27's gate:
a pull with the switch off is refused before anything is opened).

Every source here is a local stand-in: a loopback HTTP server on 127.0.0.1, an SFTP stand-in over a temporary folder
and a SQL stand-in over an in-memory SQLite database, each registered where a driver would be. Every record is made up;
the switch is only ever monkeypatched; nothing leaves the machine."""
from __future__ import annotations

import ast
import datetime
import http.client
import http.server
import json
import logging
import os
import pathlib
import re
import secrets
import sqlite3
import subprocess
import sys
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SWITCH = "MIGRATION_PULL_" + "ENABLED"
SECRET_NAME = "MIGRATION_SECRET_G96_MADE_UP"
FOR = "MIGRATION_CREDENTIALS_FOR"


@pytest.fixture(autouse=True)
def _own_customer_list(monkeypatch, tmp_path):
    from agentic_core.migration import mandate as _m
    monkeypatch.setattr(_m, "customer_entities_path", lambda: tmp_path / "g96_customer_entities.json")


@pytest.fixture(autouse=True)
def _no_drivers(monkeypatch):
    """Each test starts with no driver registered, and the switch unset, whatever the machine says."""
    from agentic_core.adapters import pull as G
    monkeypatch.setattr(G, "_DRIVERS", {})
    monkeypatch.delenv(SWITCH, raising=False)
    monkeypatch.delenv(SECRET_NAME, raising=False)
    monkeypatch.setenv(FOR, "")


@pytest.fixture(autouse=True)
def _leave_no_migration_records():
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
    for p in sorted((p for p in root.rglob("*") if p not in before), key=lambda p: len(p.parts), reverse=True):
        if p.is_dir() and not p.is_symlink():
            shutil.rmtree(p, ignore_errors=True)
        elif p.exists() or p.is_symlink():
            p.unlink(missing_ok=True)


def _in(days=0.0):
    t = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=days)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _mandate(hosts=("127.0.0.1",)):
    from agentic_core.config import single_user_owner
    from agentic_core.migration import mandate as M, synthetic
    by = single_user_owner()
    doc = {"entity_target": {"kind": "new", "name": "G96 made-up bakery"},
           "sources": [{"source_id": synthetic.make_source("pull")["source_id"], "hosts": list(hosts)}],
           "datasets": ["customers"], "operations": ["read", "stage"],
           "purposes": ["move the business's own records onto the platform"], "expires_at": _in(days=30),
           "basis_of_authority": "the business's sole director (as stated)"}
    mid = M.make(doc, by=by)["mandate_id"]
    #  CHANGED ON PURPOSE by G195 (FU-3530): a credential is sent only where the operator says whose it is
    os.environ[FOR] = ",".join([os.environ.get(FOR, ""), *(f"{mid}|{h}|{SECRET_NAME}" for h in hosts)])
    return mid, by


class _Opened:
    """Every connection the HTTP client would open, and every driver factory reached."""

    def __init__(self, monkeypatch):
        self.http = []
        self.drivers = []
        real = http.client.HTTPConnection.connect
        opened = self.http

        def connect(con):
            opened.append((con.host, con.port))
            if con.host not in ("127.0.0.1", "::1"):
                raise AssertionError("a connection past the machine was attempted")
            return real(con)
        monkeypatch.setattr(http.client.HTTPConnection, "connect", connect)


# ── the loopback HTTP stand-in ──────────────────────────────────────────────────────────────────────────────────

class _Server:
    def __init__(self):
        self.routes = {}
        self.seen = []
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                outer.seen.append((self.path, self.headers.get("Authorization")))
                r = outer.routes.get(self.path)
                if r is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                code, body, hdrs = r
                self.send_response(code)
                for k, v in hdrs.items():
                    self.send_header(k, v.format(port=outer.port))
                data = json.dumps(body).encode("utf-8") if body is not None else b""
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *a):
                pass
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        self.t = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.t.start()

    def url(self, path):
        return f"http://127.0.0.1:{self.port}{path}"

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


@pytest.fixture
def server():
    s = _Server()
    yield s
    s.close()


# ── the SFTP and SQL stand-ins ──────────────────────────────────────────────────────────────────────────────────

class _SftpStandIn:
    """A loopback SFTP stand-in: a folder of the test's own made-up files, listed, stated and read."""

    def __init__(self, folder: pathlib.Path):
        self.folder = folder
        self.opened = []
        self.mtimes = {}

    def listdir(self, path):
        assert path == "/exports", path
        return sorted(p.name for p in self.folder.iterdir())

    def stat(self, path):
        name = path.rsplit("/", 1)[1]
        p = self.folder / name
        return p.stat().st_size, self.mtimes.get(name, 100)

    def read(self, path, cap):
        name = path.rsplit("/", 1)[1]
        assert "/" not in name and not name.startswith(".") and ".." not in name, name
        self.opened.append(name)
        return (self.folder / name).read_bytes()[:cap]

    def close(self):
        pass


class _SqlStandIn:
    """A SQL stand-in for a server driver: an in-memory SQLite database with the schemas "public" and
    "information_schema" attached; every statement it is handed is recorded; the read-only session statements are
    recorded and not run (SQLite has none)."""

    def __init__(self):
        self.con = sqlite3.connect(":memory:", check_same_thread=False)
        self.con.execute("ATTACH DATABASE ':memory:' AS public")
        self.con.execute("ATTACH DATABASE ':memory:' AS information_schema")
        self.con.execute("CREATE TABLE information_schema.columns (table_schema TEXT, table_name TEXT, "
                         "column_name TEXT, data_type TEXT, ordinal_position INTEGER)")
        self.statements = []

    def table(self, name, cols, rows):
        self.con.execute(f"DROP TABLE IF EXISTS public.{name}")
        self.con.execute(f"CREATE TABLE public.{name} ({', '.join(f'{c} {t}' for c, t in cols)})")
        self.con.execute("DELETE FROM information_schema.columns WHERE table_name = ?", (name,))
        for i, (c, t) in enumerate(cols, 1):
            self.con.execute("INSERT INTO information_schema.columns VALUES ('public', ?, ?, ?, ?)", (name, c, t, i))
        self.con.executemany(f"INSERT INTO public.{name} VALUES ({', '.join('?' * len(cols))})", rows)

    def execute(self, sql, params):
        self.statements.append(sql)
        if not sql.startswith("SELECT"):
            return []
        return self.con.execute(sql, params).fetchall()

    def close(self):
        pass


def _scan_for(value: str, *roots: pathlib.Path):
    hits = []
    for root in roots:
        if not root.exists():
            continue
        for p in root.rglob("*"):
            if p.is_file() and value.encode() in p.read_bytes():
                hits.append(str(p))
    return hits


# ═══ FU-3033 (P16.27 clause 2) and P16.18 clause 1: off, nothing is opened ══════════════════════════════════════

def test_g96_fu3033_a_pull_with_the_switch_off_is_refused_before_anything_is_opened(monkeypatch, tmp_path, server):
    """FU-3033's ACCEPT; P16.27 clauses 1-2; P16.18 clause 1.
    L1 the switch is a protected setting, one of contain.SWITCHES (never handed to a contained process), unset here,
       read only by the pull gate (agentic_core/adapters/pull.py), and no tracked file sets it on;
    L2 with it off (unset, or any word but exactly "true") a pull of each kind (REST, SFTP, PostgreSQL, MySQL) is
       refused with the fixed sentence, to the loopback and to an outside host alike: no connection is made and no
       driver is reached;
    L3 with it on (monkeypatched) a host that is not a loopback literal is refused in a test even when it is on the
       mandate's list, and a loopback host off the list is refused: nothing is opened;
    L4 with it on, the loopback stand-in on the list is read (the gate does open what it admits)."""
    from agentic_core.adapters import pull as G
    from agentic_core.migration.sources import remote as R
    from agentic_core.sandbox import contain
    #  L1
    prot = json.loads((ROOT / "docs" / "PROTECTED_PATHS.json").read_text(encoding="utf-8"))
    assert SWITCH in {s["name"] for s in prot["settings"]}
    assert SWITCH in contain.SWITCHES and contain.forbidden_name(SWITCH) and G.SETTING == SWITCH
    with pytest.raises(contain.Refused):
        contain.scrubbed_env(str(tmp_path), {SWITCH: "true"})
    readers = []
    for p in sorted((ROOT / "agentic_core").rglob("*.py")):
        if SWITCH in p.read_text(encoding="utf-8", errors="replace"):
            readers.append(p.relative_to(ROOT).as_posix())
    assert readers == ["agentic_core/adapters/pull.py", "agentic_core/sandbox/contain.py"], readers
    tracked = subprocess.run(["git", "ls-files"], cwd=str(ROOT), capture_output=True, text=True, timeout=120).stdout
    setter = re.compile(SWITCH + r"[\"']?\s*[:=,]\s*[\"']?true", re.I)
    for rel in tracked.splitlines():
        if rel.startswith("integration_tests/") or not rel.endswith(
                (".py", ".json", ".yml", ".yaml", ".toml", ".env", ".sh", ".ps1", ".bat", ".cfg", ".ini", ".example",
                 "Dockerfile")):
            continue
        p = ROOT / rel
        if p.is_file() and p.stat().st_size < 4_000_000:
            assert not setter.search(p.read_text(encoding="utf-8", errors="replace")), rel

    #  L2
    mid, _ = _mandate(hosts=("127.0.0.1", "records.example.test"))
    opened = _Opened(monkeypatch)
    reached = []
    for kind in G.KINDS:
        G.install_driver(kind, lambda **k: reached.append(k) or _SqlStandIn())
    server.routes["/c"] = (200, {"items": [{"id": 1}], "next": None}, {})
    monkeypatch.setenv(SECRET_NAME, "made-up-" + secrets.token_hex(8))
    for word in (None, "false", "TRUE", "1", "yes", " true", "on"):
        if word is None:
            monkeypatch.delenv(SWITCH, raising=False)
        else:
            monkeypatch.setenv(SWITCH, word)
        for host in ("127.0.0.1", "records.example.test"):
            srcs = [R.RestSource(mid, {"url": server.url("/c") if host == "127.0.0.1" else f"http://{host}/c",
                                       "credential_ref": SECRET_NAME}),
                    R.SftpSource(mid, {"host": host, "folder": "/exports", "credential_ref": SECRET_NAME}),
                    R.ServerSqlSource(mid, {"dialect": "postgresql", "host": host, "port": 5432, "database": "crm",
                                            "credential_ref": SECRET_NAME}),
                    R.ServerSqlSource(mid, {"dialect": "mysql", "host": host, "port": 3306, "database": "crm"})]
            for s in srcs:
                with pytest.raises(R.Refused) as e:
                    s.read_batch("customers") if s.KIND != "rest" else s.read_batch()
                assert str(e.value) == G.OFF, (word, host, s.KIND, str(e.value))
            with pytest.raises(G.Refused) as e:
                G.http_get(mid, f"http://{host}/c")
            assert str(e.value) == G.OFF
    assert opened.http == [] and reached == [] and server.seen == []

    #  L3
    monkeypatch.setenv(SWITCH, "true")
    for s in (R.RestSource(mid, {"url": "http://records.example.test/c"}),
              R.SftpSource(mid, {"host": "records.example.test", "folder": "/exports"}),
              R.ServerSqlSource(mid, {"dialect": "postgresql", "host": "records.example.test", "port": 5432,
                                      "database": "crm"})):
        with pytest.raises(R.Refused) as e:
            s.read_batch("customers") if s.KIND != "rest" else s.read_batch()
        assert str(e.value) == G.LOOPBACK_ONLY, str(e.value)
    for s in (R.RestSource(mid, {"url": "http://[::1]:9/c"}), R.SftpSource(mid, {"host": "::1", "folder": "/exports"})):
        with pytest.raises(R.Refused) as e:
            s.read_batch("x") if s.KIND != "rest" else s.read_batch()
        assert str(e.value) == G.OFF_LIST, str(e.value)
    other, _ = _mandate(hosts=())
    with pytest.raises(R.Refused) as e:
        R.RestSource(other, {"url": server.url("/c")}).read_batch()
    assert str(e.value) == G.OFF_LIST
    assert opened.http == [] and reached == [] and server.seen == []

    #  L4
    got = R.RestSource(mid, {"url": server.url("/c")}).read_batch()
    assert [r["values"] for r in got] == [{"id": 1}] and opened.http == [("127.0.0.1", server.port)]


# ═══ FU-2373 (P16.18): REST, redirects, next pages, drift, credentials ══════════════════════════════════════════

def test_g96_w3116_the_rest_source_pages_on_the_loopback_refuses_a_redirect_off_the_list_and_pauses_on_drift(
        monkeypatch, tmp_path, server, caplog):
    """P16.18 (FU-2373). ACCEPT:
    L1 a paged REST reader against a loopback reference server: pages followed by the answer's next address, records
       made {source_ref, object, values, bytes, disposition} through contract/1;
    L2 a redirect to a host off the mandate's list is refused and NOTHING is opened toward it; a next page off the
       list is refused the same way; a redirect on the list is followed, and the credential is not sent past the host
       the pull began at; a redirect to another scheme or with a user part is refused;
    L3 schema drift pauses the source for a person, saying counts only (no field's name, no value); reading stays
       refused; a machine cannot resume it; a person's resume adopts the new schema and keeps the checkpoint;
       a cursor that goes backwards pauses;
    L4 a credential is a name only: a config carrying a value is refused; a missing value says the name only; the
       made-up value reaches the server in its header and is never in a record, the polling store, a log line, a
       refusal or any file of the data root (where a bundle is made from); no tracked file names a value for it."""
    from agentic_core.adapters import pull as G
    from agentic_core.migration import contract as C, mandate as M
    from agentic_core.migration.sources import remote as R
    monkeypatch.setenv(SWITCH, "true")
    secret = "made-up-" + secrets.token_hex(12)
    monkeypatch.setenv(SECRET_NAME, secret)
    mid, by = _mandate()
    opened = _Opened(monkeypatch)
    caplog.set_level(logging.DEBUG)
    #  L1
    server.routes["/c?page=1"] = (200, {"items": [{"id": 1, "name": "Made-up one", "total": 1.5},
                                                  {"id": 2, "name": "Made-up two", "total": 2.5}],
                                        "next": "/c?page=2"}, {})
    server.routes["/c?page=2"] = (200, {"items": [{"id": 3, "name": "Made-up three", "total": 3.5}], "next": None}, {})
    src = R.RestSource(mid, {"url": server.url("/c?page=1"), "cursor": "id", "credential_ref": SECRET_NAME,
                             "source": "crm", "object": "customers"})
    assert C.admit(src)
    first = src.read_changes()
    assert [r["values"]["id"] for r in first] == [1, 2, 3]
    assert first[0]["values"]["total"] == "1.5" and first[0]["object"] == "crm!customers"
    assert all(set(r) == {"source_ref", "object", "values", "bytes", "disposition"} for r in first)
    src.checkpoint()
    assert [a for _, a in server.seen] == [f"Bearer {secret}"] * 2
    server.routes["/c?page=2"] = (200, {"items": [{"id": 3, "name": "Made-up three", "total": 3.5},
                                                  {"id": 4, "name": "Made-up four", "total": 4.5}], "next": None}, {})
    assert [r["values"]["id"] for r in src.read_changes()] == [4]
    src.checkpoint()

    #  L2 - a redirect off the list (::1 is a loopback literal, but not on this mandate's list): nothing opened there
    server.seen.clear()
    opened.http.clear()
    server.routes["/r"] = (302, None, {"Location": "http://[::1]:{port}/c?page=1"})
    with pytest.raises(R.Refused) as e:
        R.RestSource(mid, {"url": server.url("/r")}).read_batch()
    assert str(e.value) == G.REDIRECT_OFF_LIST
    assert opened.http == [("127.0.0.1", server.port)], opened.http
    server.routes["/r2"] = (302, None, {"Location": "http://records.example.test/c"})
    with pytest.raises(R.Refused) as e:
        R.RestSource(mid, {"url": server.url("/r2")}).read_batch()
    assert str(e.value) == G.REDIRECT_OFF_LIST
    for loc in ("ftp://127.0.0.1/c", "http://someone@127.0.0.1:{port}/c?page=1"):
        server.routes["/r3"] = (302, None, {"Location": loc})
        with pytest.raises(R.Refused) as e:
            R.RestSource(mid, {"url": server.url("/r3")}).read_batch()
        assert str(e.value) == G.REDIRECT_SCHEME, loc
    server.routes["/n"] = (200, {"items": [{"id": 9}], "next": "http://records.example.test/c?page=2"}, {})
    with pytest.raises(R.Refused) as e:
        R.RestSource(mid, {"url": server.url("/n")}).read_batch()
    assert str(e.value) == G.LOOPBACK_ONLY
    assert {h for h, _ in opened.http} == {"127.0.0.1"}, opened.http
    #    on the list: followed; the credential stays with the first host and port
    other = _Server()
    try:
        other.routes["/c"] = (200, {"items": [{"id": 7}], "next": None}, {})
        server.routes["/r4"] = (307, None, {"Location": other.url("/c")})
        server.seen.clear()
        got = R.RestSource(mid, {"url": server.url("/r4"), "credential_ref": SECRET_NAME}).read_batch()
        assert [r["values"] for r in got] == [{"id": 7}]
        assert server.seen == [("/r4", f"Bearer {secret}")] and other.seen == [("/c", None)], (server.seen, other.seen)
        #    nor past it on a later page: the other host's own next page (and a next page naming it) is a new GET,
        #    but the pull still began at the first host and port, so the credential is not sent there
        other.routes["/c"] = (200, {"items": [{"id": 7}], "next": "/c2"}, {})
        other.routes["/c2"] = (200, {"items": [{"id": 8}], "next": None}, {})
        server.routes["/n2"] = (200, {"items": [{"id": 6}], "next": other.url("/c")}, {})
        for start in ("/r4", "/n2"):
            server.seen.clear()
            other.seen.clear()
            got = R.RestSource(mid, {"url": server.url(start), "credential_ref": SECRET_NAME}).read_batch()
            assert [r["values"]["id"] for r in got][-2:] == [7, 8]
            assert server.seen == [(start, f"Bearer {secret}")], server.seen
            assert other.seen == [("/c", None), ("/c2", None)], (start, other.seen)
    finally:
        other.close()

    #  L3 - drift: a field added and one changes kind
    server.routes["/c?page=2"] = (200, {"items": [{"id": 5, "name": "Made-up five", "total": "5.50",
                                                   "secret_note": "Made-up value never said"}], "next": None}, {})
    with pytest.raises(R.Paused) as e:
        src.read_changes()
    said = str(e.value)
    assert "1 field(s) added" in said and "1 changed kind" in said, said
    assert "secret_note" not in said and "Made-up" not in said and "5.50" not in said
    with pytest.raises(R.Paused):
        src.read_changes()
    with pytest.raises(R.Paused):
        src.read_batch()
    for machine in ({"username": "biobus", "role": "admin", "user_id": "biobus-id"},
                    {"username": "loop", "role": "loop", "user_id": "loop-id"}):
        with pytest.raises(R.Refused) as e:
            R.resume(mid, "rest", "crm", "customers", by=machine, reason="a machine")
        assert e.value.status in (403, 404)
    st = json.loads(M.zone_path(mid, "sql_cursors.json").read_text(encoding="utf-8"))["rest:crm|customers"]
    assert st["checkpoint"]["value"] == 4 and st["paused"]
    assert R.resume(mid, "rest", "crm", "customers", by=by, reason="the new field is expected") == {
        "resumed": True, "checkpoint": "kept"}
    assert [r["values"]["id"] for r in src.read_changes()] == [5]
    src.checkpoint()
    #    a cursor that goes backwards pauses
    server.routes["/c?page=1"] = (200, {"items": [{"id": 1, "name": "Made-up one", "total": 1.5, "secret_note": "x"},
                                                  {"id": 2, "name": "Made-up two", "total": "2.50",
                                                   "secret_note": "y"}], "next": None}, {})
    with pytest.raises(R.Paused) as e:
        src.read_changes()
    assert "backwards" in str(e.value)

    #  L4
    for cfg in ({"url": server.url("/c"), "password": "made-up"}, {"url": server.url("/c"), "token": "made-up"},
                {"url": server.url("/c"), "credential_ref": secret}, {"url": server.url("/c"),
                                                                     "credential_ref": "HOME"}):
        with pytest.raises(R.Refused) as e:
            R.RestSource(mid, cfg)
        assert secret not in str(e.value) and "made-up" not in str(e.value)
    with pytest.raises(R.Refused) as e:
        R.RestSource(mid, {"url": f"http://user:{secret}@127.0.0.1:{server.port}/c"})
    assert secret not in str(e.value)
    monkeypatch.delenv(SECRET_NAME)
    with pytest.raises(R.Refused) as e:
        R.RestSource(mid, {"url": server.url("/c?page=1"), "credential_ref": SECRET_NAME}).read_batch()
    assert str(e.value) == G.NO_CREDENTIAL.format(name=SECRET_NAME)
    from agentic_core.config import data_path
    assert _scan_for(secret, pathlib.Path(data_path("migrations")), pathlib.Path(data_path()), tmp_path) == []
    assert secret not in caplog.text and all(secret not in json.dumps(r) for r in first)
    tracked = subprocess.run(["git", "ls-files"], cwd=str(ROOT), capture_output=True, text=True, timeout=120).stdout
    named = re.compile(r"MIGRATION_SECRET_[A-Z0-9_]+[\"']?\s*[:=]\s*[\"'][^\"'\s]{4,}")
    for rel in tracked.splitlines():
        p = ROOT / rel
        if rel.endswith((".py", ".json", ".yml", ".yaml", ".toml", ".env", ".example", ".sh", ".md")) and p.is_file() \
                and p.stat().st_size < 4_000_000:
            assert not named.search(p.read_text(encoding="utf-8", errors="replace")), rel


def test_g96_w3116_the_sftp_source_reads_one_folder_through_its_driver_and_pauses_on_drift_or_regression(
        monkeypatch, tmp_path):
    """P16.18 (FU-2373), the SFTP reader against a loopback stand-in. ACCEPT:
    L1 with no SFTP driver registered (none is, in this tree) a pull is refused after admission, saying so;
    L2 the stand-in is reached only after admission, with the credential's value handed to the driver and kept
       nowhere; only .csv and .jsonl files directly in the folder are opened (a name with "..", a leading dot or
       another extension is never opened);
    L3 a CSV header that changes pauses the file for a person (counts only); a folder whose newest time goes
       backwards, or whose files fall, pauses the folder; a person resumes."""
    from agentic_core.adapters import pull as G
    from agentic_core.migration.sources import remote as R
    monkeypatch.setenv(SWITCH, "true")
    secret = "made-up-" + secrets.token_hex(12)
    monkeypatch.setenv(SECRET_NAME, secret)
    mid, by = _mandate()
    cfg = {"host": "127.0.0.1", "port": 2222, "folder": "/exports", "credential_ref": SECRET_NAME, "source": "files"}
    #  L1
    with pytest.raises(R.Refused) as e:
        R.SftpSource(mid, cfg).read_changes()
    assert str(e.value) == G.NO_DRIVER.format(kind="sftp")
    #  L2
    folder = tmp_path / "sftp"
    folder.mkdir()
    (folder / "customers.csv").write_text("id,name\n1,Made-up one\n2,Made-up two\n", encoding="utf-8", newline="")
    (folder / "orders.jsonl").write_text('{"id": 10, "total": 1.5}\n', encoding="utf-8", newline="\n")
    (folder / ".hidden.csv").write_text("id\n1\n", encoding="utf-8")
    (folder / "notes.txt").write_text("not read", encoding="utf-8")
    stand = _SftpStandIn(folder)
    handed = []
    G.install_driver("sftp", lambda **k: handed.append(k) or stand)
    src = R.SftpSource(mid, cfg)
    got = src.read_changes()
    assert sorted(stand.opened) == ["customers.csv", "orders.jsonl"]
    assert [r["values"] for r in got] == [{"id": "1", "name": "Made-up one"}, {"id": "2", "name": "Made-up two"},
                                          {"id": 10, "total": "1.5"}]
    assert handed[0]["secret"] == secret and handed[0]["host"] == "127.0.0.1"
    assert secret not in json.dumps(src.__dict__, default=str)
    src.checkpoint()
    assert [i["object"] for i in src.discover()] == ["files!/exports/customers.csv", "files!/exports/orders.jsonl"]
    #  L3
    stand.mtimes = {"customers.csv": 200, "orders.jsonl": 100}
    (folder / "customers.csv").write_text("id,name,email\n3,Made-up three,x\n", encoding="utf-8", newline="")
    with pytest.raises(R.Paused) as e:
        src.read_changes()
    assert "1 field(s) added" in str(e.value) and "email" not in str(e.value) and "Made-up" not in str(e.value)
    assert R.resume(mid, "sftp", "files", "/exports/customers.csv", by=by, reason="seen")["checkpoint"] == "kept"
    assert [r["values"]["id"] for r in src.read_changes()] == ["3"]
    src.checkpoint()
    stand.mtimes = {"customers.csv": 50, "orders.jsonl": 50}
    with pytest.raises(R.Paused) as e:
        src.read_changes()
    assert "backwards" in str(e.value)
    assert R.resume(mid, "sftp", "files", "/exports", by=by, reason="restored")["resumed"] is True
    stand.mtimes = {"customers.csv": 300, "orders.jsonl": 300}
    assert len(src.read_changes()) == 2
    src.checkpoint()
    (folder / "orders.jsonl").unlink()
    with pytest.raises(R.Paused) as e:
        src.read_changes()
    assert "fell from 2 to 1" in str(e.value)


# ═══ FU-2372 (P16.17's server part) ═══════════════════════════════════════════════════════════════════════════

class _Spy:
    def __init__(self):
        self.calls = []

    def execute(self, *a, **k):
        self.calls.append(a)
        raise AssertionError("the driver was reached")

    def close(self):
        pass


def test_g96_w3115_a_server_source_is_read_only_refuses_a_write_before_the_driver_and_pauses_on_a_regression(
        monkeypatch, tmp_path):
    """P16.17 (FU-2372), PostgreSQL and MySQL/MariaDB through a driver in its own environment. ACCEPT:
    L1 a write statement is refused BEFORE it reaches the driver (the driver is a spy that fails if reached): UPDATE,
       a second statement, a DELETE behind a WITH, a SET other than the session's own, a transaction's COMMIT;
    L2 with no driver registered (none is, in this tree) a pull is refused after admission, saying so;
    L3 the session is read only before its first SELECT: the dialect's fixed statements come first, in order; every
       other statement is one SELECT;
    L4 incremental polling by the declared cursor column; a cursor regression, a fallen count or a drifted schema
       PAUSES the source; a person resumes it and the checkpoint is kept;
    L5 the product's lock is byte-identical: no SQL or SFTP driver is in poetry.lock or requirements.txt, and none is
       imported under agentic_core."""
    from agentic_core.adapters import pull as G
    from agentic_core.migration.sources import remote as R
    monkeypatch.setenv(SWITCH, "true")
    mid, by = _mandate()
    #  L1
    for dialect in ("postgresql", "mysql"):
        src = R.ServerSqlSource(mid, {"dialect": dialect, "host": "127.0.0.1", "port": 5432, "database": "crm"})
        spy = _Spy()
        src._d = spy
        for bad in ("UPDATE customers SET name = 'x'", "SELECT 1; DELETE FROM customers",
                    "WITH x AS (SELECT 1) DELETE FROM customers", "SET SESSION TRANSACTION READ WRITE",
                    "COMMIT", "SELECT pg_terminate_backend(1) FROM x; DROP TABLE x", "INSERT INTO t VALUES (1)",
                    "START TRANSACTION"):
            with pytest.raises(R.Refused):
                src._run(bad)
            with pytest.raises(R.Refused):
                R.server_statement(dialect, bad)
        assert spy.calls == []
    #  L2
    cfg = {"dialect": "postgresql", "host": "127.0.0.1", "port": 5432, "database": "crm", "cursors": {"customers": "id"},
           "source": "pg"}
    with pytest.raises(R.Refused) as e:
        R.ServerSqlSource(mid, cfg).read_changes("customers")
    assert str(e.value) == G.NO_DRIVER.format(kind="postgresql")
    #  L3
    stand = _SqlStandIn()
    stand.table("customers", [("id", "INTEGER"), ("name", "TEXT")], [(1, "Made-up one"), (2, "Made-up two")])
    G.install_driver("postgresql", lambda **k: stand)
    src = R.ServerSqlSource(mid, cfg)
    assert [r["values"] for r in src.read_changes("customers")] == [{"id": 1, "name": "Made-up one"},
                                                                     {"id": 2, "name": "Made-up two"}]
    assert stand.statements[:2] == list(R.READ_ONLY_SESSION["postgresql"])
    assert all(s.startswith("SELECT ") for s in stand.statements[2:]), stand.statements
    src.checkpoint()
    #  L4
    stand.con.execute("INSERT INTO public.customers VALUES (3, 'Made-up three')")
    assert [r["values"]["id"] for r in src.read_changes("customers")] == [3]
    src.checkpoint()
    stand.con.execute("DELETE FROM public.customers WHERE id = 3")
    with pytest.raises(R.Paused) as e:
        src.read_changes("customers")
    assert "backwards" in str(e.value) or "fell" in str(e.value)
    with pytest.raises(R.Paused):
        src.read_changes("customers")
    assert R.resume(mid, "sql_server", "pg", "customers", by=by, reason="the row was removed at the source") == {
        "resumed": True, "checkpoint": "kept"}
    stand.con.execute("INSERT INTO public.customers VALUES (4, 'Made-up four')")
    assert [r["values"]["id"] for r in src.read_changes("customers")] == [4]
    src.checkpoint()
    stand.table("customers", [("id", "INTEGER"), ("name", "TEXT"), ("email", "TEXT")],
                [(1, "a", "x"), (2, "b", "y"), (4, "c", "z"), (5, "d", "w")])
    with pytest.raises(R.Paused) as e:
        src.read_changes("customers")
    assert "drifted" in str(e.value) and "email" not in str(e.value)
    my = _SqlStandIn()
    G.install_driver("mysql", lambda **k: my)
    my.table("t", [("id", "INTEGER")], [(1,)])
    m = R.ServerSqlSource(mid, {"dialect": "mysql", "host": "127.0.0.1", "port": 3306, "database": "public"})
    assert len(m.read_batch("t")) == 1 and my.statements[:3] == list(R.READ_ONLY_SESSION["mysql"])
    #  L5
    drivers = ("psycopg", "psycopg2", "pymysql", "mysqlclient", "mysql-connector", "mariadb", "paramiko", "asyncssh",
               "asyncpg", "aiomysql", "pysftp")
    for lock in ("poetry.lock", "requirements.txt"):
        p = ROOT / lock
        if p.exists():
            text = p.read_text(encoding="utf-8").lower()
            for d in drivers:
                assert f'name = "{d}"' not in text and not re.search(rf"^{re.escape(d)}\b", text, re.M), (lock, d)
    for p in sorted((ROOT / "agentic_core").rglob("*.py")):
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            names = ([a.name for a in n.names] if isinstance(n, ast.Import) else
                     [str(n.module or "")] if isinstance(n, ast.ImportFrom) else [])
            for x in names:
                assert x.split(".")[0] not in {d.replace("-", "_") for d in drivers}, (p.name, x)


def test_g96_review1_a_server_select_that_writes_hides_or_calls_is_refused_before_the_driver(monkeypatch):
    """G96 review 1 (P16.17 clause 1). sources/sql.py's statement() leans on SQLite's authorizer, which a server does
    not have: a PostgreSQL or MySQL SELECT can still write or call out. Each of these is refused before the driver (a
    spy that fails if reached), for both dialects; the statements the source itself builds still pass."""
    from agentic_core.migration.sources import remote as R
    monkeypatch.setenv(SWITCH, "true")
    mid, _ = _mandate()
    bad = ("SELECT * INTO made_up_copy FROM customers", "SELECT * FROM customers INTO OUTFILE '/tmp/made-up'",
           "SELECT * FROM customers INTO DUMPFILE '/tmp/made-up'", "SELECT * FROM customers LOCK IN SHARE MODE",
           "SELECT nextval('made_up_seq')", "SELECT setval('made_up_seq', 1)",
           "SELECT set_config('default_transaction_read_only', 'off', false)", "SELECT lo_export(1, '/tmp/made-up')",
           "SELECT dblink_exec('x', 'x')", "SELECT pg_read_file('/etc/hostname')", "SELECT load_file('/etc/hostname')",
           "SELECT sleep(100)", "SELECT get_lock('x', 1)", "PRAGMA main.table_xinfo(customers)",
           "SELECT 1 /* made-up */", "SELECT 1 -- made-up", "SELECT 1 # made-up", "SELECT $$made-up$$",
           "SELECT `id` FROM customers", "SELECT 1 UNION SELECT made_up_call()", "SELECT \"x\"\"\" FROM t; CALL p()",
           "select * into made_up_copy from customers", "SELECT * FROM customers FOR SHARE")
    for dialect in ("postgresql", "mysql"):
        src = R.ServerSqlSource(mid, {"dialect": dialect, "host": "127.0.0.1", "port": 5432, "database": "crm"})
        spy = _Spy()
        src._d = spy
        for s in bad:
            with pytest.raises(R.Refused):
                R.server_statement(dialect, s)
            with pytest.raises(R.Refused):
                src._run(s)
        assert spy.calls == []
        for good in ('SELECT max("id"), count(*) FROM "public"."cu""st"',
                     'SELECT "id", "name" FROM "public"."customers" WHERE "id" > ? ORDER BY "id" LIMIT 10',
                     'SELECT "table_name", "column_name", "data_type" FROM "information_schema"."columns" '
                     'WHERE "table_schema" = ? ORDER BY "table_name", "ordinal_position"'):
            assert R.server_statement(dialect, good) == good


# ═══ the static guard ═════════════════════════════════════════════════════════════════════════════════════════

def test_g96_the_pulled_sources_open_nothing_themselves_and_the_gate_alone_reads_the_switch():
    """remote.py opens nothing: no socket, http, urllib, ssl, subprocess or ftplib import; no eval, exec, compile or
    __import__; it never reads the environment or names a switch. The gate (adapters/pull.py) is the only module that
    reads MIGRATION_PULL_ENABLED and a credential's value, and it writes no file. The lab's redirect scenario names
    this round's guard."""
    from agentic_core.migration import lab_scenarios as LS
    rem = (ROOT / "agentic_core/migration/sources/remote.py").read_text(encoding="utf-8")
    gate = (ROOT / "agentic_core/adapters/pull.py").read_text(encoding="utf-8")
    for text in (rem, gate):
        assert "\r\n" not in text and "/home/" not in text
    banned = ("socket", "http", "urllib", "ssl", "subprocess", "ftplib", "requests", "httpx", "pickle", "ctypes")
    for n in ast.walk(ast.parse(rem)):
        names = ([a.name for a in n.names] if isinstance(n, ast.Import) else
                 [str(n.module or "")] if isinstance(n, ast.ImportFrom) else [])
        for x in names:
            assert not x.split(".")[0].startswith(banned), x
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            assert n.func.id not in ("eval", "exec", "compile", "__import__", "open"), n.func.id
        if isinstance(n, ast.Attribute):
            assert n.attr not in ("environ", "getenv", "putenv"), n.attr
    assert "ENABLED" not in rem
    for n in ast.walk(ast.parse(gate)):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            assert n.func.id not in ("eval", "exec", "compile", "__import__", "open"), n.func.id
        if isinstance(n, ast.Attribute):
            assert n.attr not in ("putenv", "write_text", "write_bytes", "setdefault_env"), n.attr
    sc = LS.INJECTIONS["redirect_off_list"]
    assert sc["guard"] == "test_g96_w3116_the_rest_source_pages_on_the_loopback" and sc["here"] is False, sc
