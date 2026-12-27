"""G151 (FU-3045, FU-3072, FU-2955, FU-2956, FU-2957, FU-2845, FU-2962, FU-2977, FU-2978, FU-2979, FU-2763, FU-1861): what
the first live runs on GitHub's runners taught, held here with stand-ins (nothing connects outward; every record is made up).

test_g151_reader_    the change log's reader (.github/heavy/changes_service.py): Kafka's own offsets, operations and rows,
                     nothing else; the loopback only; the change-capture module lands through it;
test_g151_module_    the module and the kit as corrected: the PostgreSQL connector's own writing settings, one plain-text line,
                     the text's field in the release read, and an answer that names no text refused;
test_g151_own_env_   DuckDB and Docling outside the sandbox block in CI only (the Owner's ruling of 26 Dec 2026, "Keep the
                     block"): the product has no such door, the process is held by the operating system and refuses itself
                     when it is not;
test_g151_caps_      the release image's measurement: caps read and held, each route's own memory peak, the ramp;
test_g151_records_   the kept records of the runs, and each row closed only on a record that holds what it asks."""
from __future__ import annotations

import http.server
import importlib.util
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
READER = ROOT / ".github/heavy/changes_service.py"
CHILD = ROOT / ".github/heavy/own_env_child.py"


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _serve(handler):
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def _line(offset, table, op, after, front="Partition:0\t"):
    return f"{front}Offset:{offset}\t" + json.dumps({"schema": {}, "payload": {
        "before": None, "after": after, "op": op, "source": {"table": table}}}) + "\n"


def test_g151_reader_gives_kafkas_own_offsets_and_rows_and_leaves_out_what_is_not_a_change():
    C = _load(READER, "g151_reader")
    log = C.Log()
    row = {"id": 7001, "town": "Sampleford"}
    for ln in (_line(0, "customers", "r", row), _line(1, "customers", "c", dict(row, id=7002)), _line(0, "orders", "r", row),
               _line(4, "customers", "d", None), "Partition:0\tOffset:5\tnull\n", "Partition:1\tOffset:9\t{}\n",
               "Offset:6\tnot json\n", 'Partition:0\tOffset:7\t{"payload": {"op": "c"}}\n', "a stray line\n"):
        log.take(ln)
    assert log.after("customers", -1) == [{"offset": 0, "table": "customers", "op": "r", "after": row},
                                          {"offset": 1, "table": "customers", "op": "c", "after": dict(row, id=7002)},
                                          {"offset": 4, "table": "customers", "op": "d", "after": None}]
    assert [c["offset"] for c in log.after("customers", 1)] == [4] and log.after("customers", 4) == []
    assert [c["offset"] for c in log.after("orders", -1)] == [0] and log.left_out == 5
    src = READER.read_text(encoding="utf-8")
    assert C.HOST == "127.0.0.1" and C.PORT == 8083 and set(re.findall(r"\d+(?:\.\d+){3}", src)) == {"127.0.0.1"}
    assert not re.search(r"(?<!op\.)\b(open|write_text|write_bytes)\(", src), "the reader writes a file"
    assert "def do_POST" not in src and "def do_PUT" not in src and "def do_DELETE" not in src


def test_g151_reader_serves_the_module_which_lands_the_changes_once(monkeypatch):
    """The module, live over the reader, the reader over a stand-in for Kafka Connect: its two reads passed on, the changes
    landed in staging, nothing read twice; any other path is not found."""
    import dataclasses
    import heavy_ci as H
    from agentic_core.adapters import recorded as R, service as SV
    from agentic_core.migration import cdc as CDC
    rec = R.load(ROOT / SV.HEAVY_SERVICES["cdc"].recording)
    bodies = {e["path"]: e["body"] for e in rec["exchanges"] if e["path"] != "/changes"}

    class Connect(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            raw = json.dumps(bodies.get(self.path, {})).encode()
            self.send_response(200 if self.path in bodies else 404)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
    C = _load(READER, "g151_reader_live")
    up, up_port = _serve(Connect)
    C.CONNECT = f"http://127.0.0.1:{up_port}"
    changes = next(e["body"]["changes"] for e in rec["exchanges"] if e["path"] == "/changes")
    for ch in changes:
        C.LOG.take(_line(ch["offset"], ch["table"], ch["op"], ch["after"]))
    srv, port = _serve(C.Handler)
    try:
        svc = SV.HEAVY_SERVICES["cdc"]
        monkeypatch.setitem(SV.HEAVY_SERVICES, "cdc", dataclasses.replace(svc, port=port))
        monkeypatch.setenv(svc.switch, "true")
        src = CDC.CdcSource(H.made_up_mandate(), CDC.client(live=True), by=H.PERSON)
        out = CDC.land_changes(src, "customers")
        assert (out["landed"], out["deletes_not_landed"], out["zone"]) == (3, 1, "raw"), out
        assert CDC.land_changes(src, "customers")["landed"] == 0
        run = H.Run("cdc", io.StringIO())
        for path, want in (("/connectors", 404), ("/changes?table=customers", 422), ("/changes?table=x;y&after=1", 422),
                           ("/connectors/workstation-reference/config?x=1", 404)):
            assert run.request("GET", port, path)[0] == want, path
    finally:
        for s in (srv, up):
            s.shutdown()
            s.server_close()


def test_g151_module_refuses_a_postgresql_connector_that_would_write_and_keeps_every_earlier_refusal():
    from agentic_core.adapters import recorded as R, service as SV
    from agentic_core.migration import cdc as CDC
    rec = R.load(ROOT / SV.HEAVY_SERVICES["cdc"].recording)
    good = next(e["body"] for e in rec["exchanges"] if e["path"].endswith("/config"))
    assert CDC.config_refusal(good) is None
    for k, v in (("publication.autocreate.mode", "all_tables"), ("publication.autocreate.mode", None),
                 ("heartbeat.action.query", "INSERT INTO x VALUES (1)"), ("signal.data.collection", "public.signals")):
        why = CDC.config_refusal(dict(good, **{k: v}))
        assert why and k in why and "INSERT" not in why, (k, why)
    assert "read.only" in CDC.config_refusal({k: v for k, v in good.items() if k != "read.only"})
    #  the live run's settings are the committed connector's, and the recording holds them (with Kafka Connect's "name")
    sent = json.loads((ROOT / ".github/heavy/cdc/connector.json").read_text(encoding="utf-8"))
    assert dict(sent, name=CDC.CONNECTOR) == good


def test_g151_module_reads_one_plain_line_where_named_and_refuses_an_answer_that_names_no_text(monkeypatch):
    import dataclasses
    import heavy_ci as H
    from agentic_core.adapters import service as SV
    from agentic_core.migration import extract_text as T
    answer = {"version": b"Apache Tika 0.0.0\n", "part": [{"Content-Type": "application/pdf", "tk:content": "made up"}]}
    asked = []

    class Server(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _reply(self):
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            asked.append((self.path, self.headers.get("Accept")))
            plain = self.path == "/version"
            ok = not plain or self.headers.get("Accept") == "text/plain"     # as the live server: 406 to a JSON request
            raw = (answer["version"] if plain else json.dumps(answer["part"]).encode()) if ok else b""
            self.send_response(200 if ok else 406)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        do_GET = do_PUT = _reply
    srv, port = _serve(Server)
    try:
        svc = SV.HEAVY_SERVICES["tika"]
        assert svc.plain == ("/version",) and all(("GET", p) in svc.allowed for p in svc.plain)
        assert not any(s.plain for s in list(SV.SERVICES.values()) + [SV.HEAVY_SERVICES["cdc"], SV.HEAVY_SERVICES["pm4py"]])
        monkeypatch.setitem(SV.HEAVY_SERVICES, "tika", dataclasses.replace(svc, port=port))
        monkeypatch.setenv(svc.switch, "true")
        cl = T.client(live=True)
        assert cl.get("/version") == "Apache Tika 0.0.0" and asked[-1] == ("/version", "text/plain")
        for bad in (b"two\nlines", b"", b"x" * 201, b"\xff\xfe"):
            answer["version"] = bad
            with pytest.raises(SV.Refused, match="not one short line"):
                cl.get("/version")
        mid = H.made_up_mandate()
        item = H.land(mid, "delivery-note.pdf", H.made_up_pdfs()[0][1])
        assert T.extract(mid, item["item_id"], cl, by=H.PERSON)["text"] == "made up"
        assert asked[-1][1] == "application/json"
        answer["part"] = [{"Content-Type": "application/pdf", "another:name": "made up"}]
        with pytest.raises(T.Refused, match="names no text"):
            T.extract(mid, item["item_id"], cl, by=H.PERSON)
    finally:
        srv.shutdown()
        srv.server_close()


def test_g151_own_env_is_ci_only_for_the_two_tools_the_ruling_names_and_the_product_has_no_such_door(monkeypatch, tmp_path):
    import heavy_ci as H
    from agentic_core.lab import ext_runner as X
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    with pytest.raises(H.Stop, match="GitHub runner only"):
        H.own_env()
    assert H.OUTSIDE_THE_BLOCK == ("docling", "duckdb")
    #  nothing the product runs names the child, the driver or systemd's holder; ext_runner still starts under the block
    hits = [p.relative_to(ROOT).as_posix() for p in (ROOT / "agentic_core").rglob("*.py")
            if re.search(r"own_env_child|heavy_ci|systemd-run|OUTSIDE_THE_BLOCK", p.read_text(encoding="utf-8", errors="replace"))]
    assert hits == [], hits
    runner = (ROOT / "agentic_core/lab/ext_runner.py").read_text(encoding="utf-8")
    assert '"sitecustomize.py"' in runner and '"WS_SANDBOX_NET": "none"' in runner
    child = (ROOT / "agentic_core/lab/_ext_child.py").read_text(encoding="utf-8")
    assert "if not _block_loaded():" in child
    #  the process is started held: its own network, the file system read only but its folder, the tree and data unreadable
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    #  G161: a system with no user ids (Windows) has no systemd to hold the process: refused, said; the rest is driven
    #  there with made-up ids, since nothing is started here on any system
    with monkeypatch.context() as m:
        m.delattr(H.os, "getuid", raising=False)
        with pytest.raises(H.Stop, match="nothing here holds a tool"):
            H.own_env()
    for name in ("getuid", "getgid"):
        if not hasattr(H.os, name):
            monkeypatch.setattr(H.os, name, lambda: 1001, raising=False)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    #  G175: a GitHub runner that is not Linux has no systemd to hold it, so none is started, and it says so
    with monkeypatch.context() as m:
        m.setattr(H.sys, "platform", "win32")
        with pytest.raises(H.Stop, match="this system is win32: nothing here holds"):
            H.own_env()
    if not sys.platform.startswith("linux"):
        with pytest.raises(H.Stop, match="nothing here holds"):
            H.own_env()
    #  what systemd is asked to hold is read on every system: the command line is composed here and nothing is started
    monkeypatch.setattr(H, "_no_holder", lambda: None)
    for name in ("getuid", "getgid"):
        monkeypatch.setattr(os, name, lambda: 1001, raising=False)
    head = dict(X.lock("duckdb"), status="pinned")
    monkeypatch.setattr(X, "lock", lambda lib, folder=None: dict(head, lib=lib, status=head["status"]))
    seen = []

    def fake(argv, **kw):
        cwd = pathlib.Path(next(a for a in argv if a.startswith("--working-directory=")).split("=", 1)[1])
        seen.append((argv, kw, sorted(p.name for p in cwd.iterdir()), (cwd.parent / "adapter.py").read_bytes()))
        return subprocess.CompletedProcess(argv, 0, b'{"ok":true,"result":{"columns":[]}}\n', b"")
    monkeypatch.setattr(H.subprocess, "run", fake)
    start = H.own_env()
    got = start("duckdb", {"op": "refusals"}, seconds=120, inputs={"staged.csv": b"id\n1\n"})
    assert got["outcome"] == "answered" and got["result"] == {"columns": []} and "ruling of 26 Dec 2026" in got["network"]
    argv, kw, files, adapter = seen[0]
    work = str(pathlib.Path(argv[-1]).parent)
    held = {a.split("=", 1)[1] for a in argv if a.startswith("--property=")}
    assert argv[:4] == ["sudo", "-n", "systemd-run", "--quiet"] and {
        "PrivateNetwork=yes", "ProtectSystem=strict", f"ReadWritePaths={work}", f"InaccessiblePaths={ROOT}",
        f"InaccessiblePaths={tmp_path / 'data'}", "NoNewPrivileges=yes", "RuntimeMaxSec=120"} <= held, held
    assert files == ["staged.csv"] and adapter == (ROOT / head["adapter"]).read_bytes() and not os.path.exists(work)
    env = {a.split("=", 2)[1] for a in argv if a.startswith("--setenv=")}
    assert env <= {"HOME", "TMPDIR", "PYTHONIOENCODING", "WS_OWN_BESIDE", "WS_OWN_DENIED", "WS_EXT_SITE", "WS_EXT_DATA",
                   "LD_LIBRARY_PATH"}, env                  # nothing of the runner's environment is handed on
    with pytest.raises(H.Stop):
        start("openlineage", {"op": "evaluate"})            # any other tool stays under the block
    head["status"] = "pending"
    with pytest.raises(H.Stop):
        start("duckdb", {"op": "refusals"})
    assert len(seen) == 1


def test_g151_own_env_child_refuses_itself_when_it_is_not_held(monkeypatch, tmp_path):
    C = _load(CHILD, "g151_child")
    denied = tmp_path / "denied"
    monkeypatch.setenv("WS_OWN_BESIDE", str(tmp_path))
    monkeypatch.setenv("WS_OWN_DENIED", str(denied))         # a folder that cannot be listed (absent)
    monkeypatch.setattr(C.socket, "if_nameindex", lambda: [(1, "lo"), (2, "eth0")])
    assert C.held() == "an interface beyond the loopback"
    monkeypatch.setattr(C.socket, "if_nameindex", lambda: [(1, "lo")])
    routes = ["Iface\tDestination\n"]
    real_open = open
    monkeypatch.setattr(C, "open", lambda p, *a, **k: io.StringIO("".join(routes)) if p == "/proc/net/route"
                        else real_open(p, *a, **k), raising=False)
    routes.append("lo\t0\n")
    assert C.held() == "a route leads out"
    routes.pop()
    assert C.held() == "a file could be made outside the work folder" and list(tmp_path.iterdir()) == []
    monkeypatch.setenv("WS_OWN_BESIDE", str(tmp_path / "absent"))      # nothing can be made there
    denied.mkdir()
    assert C.held() == "the checkout could be read"
    denied.rmdir()
    assert C.held() is None
    src = CHILD.read_text(encoding="utf-8")
    assert src.index("why = held()") < src.index("exec(compile("), "the adapter is loaded before the check"


def test_g151_caps_are_read_and_held_each_route_has_its_own_peak_and_the_ramp_ends_at_a_refusal(monkeypatch, tmp_path):
    import heavy_ci as H
    import release_caps_measure as RCM
    #  each route's own memory, read while it is asked: the peak is seen though it is gone when the answer is
    level = [100.0]

    def get(path):
        import time
        level[0] = 300.0 if path == "/heavy" else 100.0
        time.sleep(0.2 if path == "/heavy" else 0.12)
        level[0] = 100.0
        return 200, 0.2 if path == "/heavy" else 0.1
    rec = RCM.measure(get, lambda: level[0], None, routes=("/light", "/heavy"), rounds=1, callers=(1,), watch=True)
    assert [r["memory_peak_mib"] for r in rec["routes"]] == [100.0, 300.0], rec["routes"]
    assert rec["refusal"]["callers_tried"][0]["memory_peak_mib"] == 300.0
    assert "memory_peak_mib" not in RCM.measure(get, lambda: 1.0, None, routes=("/light",), rounds=1, callers=(1,))["routes"][0]
    #  swap: a v2 group's own limit is read
    (tmp_path / "memory.max").write_text(str(1 << 30))
    (tmp_path / "memory.swap.max").write_text("0")
    (tmp_path / "cpu.max").write_text("25000 100000")
    assert {k: RCM.cgroup_caps(str(tmp_path), str(tmp_path))[k] for k in H.CAPS} == H.CAPS
    #  a container not held to the three caps is refused before anything is asked
    monkeypatch.setattr(H.Run, "wait", lambda *a, **k: pytest.fail("a container not held to the caps was asked"))
    monkeypatch.setattr(H.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, "a" * 64 + "\n", ""))
    for k, v in (("cpu_share", None), ("memory_limit_mib", 2048.0), ("memory_swap_limit_mib", None)):
        monkeypatch.setattr(RCM, "cgroup_caps", lambda m, c, k=k, v=v: dict(H.CAPS, **{k: v}))
        with pytest.raises(H.Stop, match="not held to the release machine's caps"):
            H.caps(H.Run("caps", io.StringIO()))


# ── the kept records, and the rows closed on them ───────────────────────────────────────────────────────────────────

RUNS = ROOT / "docs/ci_live_runs_2026-12-26.json"
CAPS = ROOT / "docs/release_caps_2026-12-26.json"
BY = "W3491"


def _kept(tool):
    k = json.loads(RUNS.read_text(encoding="utf-8"))["kept"][tool]
    return k["run"], k["said"]


#  what each row's ACCEPT asks, as the lines of the kept runs that show it (a pattern each; all must be found)
ASKED = {
    "FU-2955": {"twenty": [r"loaded; 9 record\(s\) written", r"^twenty: read whole$"],
                "erpnext": [r"loaded; 8 record\(s\) written", r"^erpnext: read whole$"]},
    "FU-2956": {"erpnext": [r"GL Entry: same \(status \[200\]\)", r"4 journal\(s\), 5 account\(s\) agree, 0 differ"]},
    "FU-2957": {"twenty": [r"no credential: SERVICE_TWENTY_KEY is not set .*nothing was opened", r"wrong credential: the service answered 401"],
                "erpnext": [r"no credential: SERVICE_ERPNEXT_TOKEN is not set .*nothing was opened", r"wrong credential: the service answered 401"]},
    "FU-2845": {"twenty": [r"^twenty: read whole$"], "erpnext": [r"^erpnext: read whole$"]},
    "FU-2962": {"erpnext": [r"the site was created", r"^erpnext: read whole$"]},
    "FU-3045": {"twenty": [r"API key were made in the job"], "erpnext": [r"API key and secret were made in the job"]},
    #  review: the log's own word that read.only is not a setting this connector names is kept beside "read only" checked
    "FU-2977": {"tika": [r"^tika: read whole$", r"delivery-note\.pdf: .*read back: yes", r"two-pages\.pdf: .*read back: yes"],
                "cdc": [r"^cdc: read whole$", r"customers: landed 4, deletes not landed 1, zone raw", r"read again past the checkpoint: landed 0",
                        r"read\.only is a setting the connector names: no"],
                "pm4py": [r"^pm4py: read whole$", r"equals the recorded one: yes"]},
    "FU-2978": {"openlineage": [r"3 of 4 events taken whole", r"schema URL: added by the library", r"bad event refused by the library: yes"]},
    "FU-2979": {"duckdb": [r"made-up\.csv: answered, 3 column\(s\) .*: yes; the columns are the file's: yes",
                           r"made-up\.jsonl: answered, 3 column\(s\) .*: yes; the columns are the file's: yes",
                           r"extension load refused: yes", r"remote path refused: yes", r"setting after lock refused: yes",
                           r"nothing written outside its work folder .*: yes", r"not under the sandbox block"]},
    "FU-2763": {"docling": [r"delivery-note\.pdf: .*docling 1 page\(s\) [1-9]", r"two-pages\.pdf: .*docling 2 page\(s\) [1-9]",
                            r"test_w3015_: 1 passed", r"not under the sandbox block"]},
}


def test_g151_records_hold_what_each_closed_row_asks_and_no_row_is_closed_without_it():
    rows = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    doc = json.loads(RUNS.read_text(encoding="utf-8"))
    by_run = {r["run"]: r for r in doc["runs"]}
    for rid, tools in ASKED.items():
        for tool, wants in tools.items():
            run, said = _kept(tool)
            for w in wants:
                assert any(re.search(w, ln) for ln in said), (rid, tool, w)
            job = "act8-live" if tool in ("twenty", "erpnext") else f"heavy-{tool}"
            assert by_run[run]["jobs"][job]["result"] == "success", (rid, "the kept lines are of a run that was not green")
        assert (rows[rid]["status"], rows[rid]["closed_by"]) == ("done", BY), rid
    assert (rows["FU-3072"]["status"], rows["FU-1861"]["status"]) == ("done", "done")
    assert "journals suffice" in doc["found"]["FU-2956"]


def test_g151_records_name_nothing_but_the_tools_and_the_limits_are_the_rules_over_the_measured_runs():
    """W1678's rule over each job's own runs (a 2-CPU private runner takes twice as long as the public one), as the release
    image's limit was set (G90): the larger of twice the slowest run, rounded up to a multiple of 5 minutes, never under 5."""
    import math
    import yaml
    for p in (RUNS, CAPS):
        raw = p.read_text(encoding="utf-8")
        assert not re.search(r"\d{1,3}(?:\.\d{1,3}){3}|https?://|/tmp|/home|/sys/fs|@example|[A-Za-z]:\\\\", raw), p.name
        assert "GitHub" in json.loads(raw)["machine"] and "release machine" in json.loads(raw)["machine"], p.name
        for made_up in ("Bexima", "Corvane", "Ardelo", "Samplewood", "Sampleford", "Delivery note"):
            assert made_up not in raw, (p.name, made_up)
    runs = json.loads(RUNS.read_text(encoding="utf-8"))["runs"]
    slowest: dict = {}
    for r in runs:
        assert r["taught"] and re.fullmatch(r"[0-9a-f]{12}", r["commit"])
        for j, v in r["jobs"].items():
            slowest[j] = max(slowest.get(j, 0), v["seconds"])
    jobs = {}
    for wf in ("act8_live.yml", "heavy_tools_live.yml"):
        jobs.update(yaml.safe_load((ROOT / ".github/workflows" / wf).read_text(encoding="utf-8"))["jobs"])
    assert set(jobs) == set(slowest)
    for j, job in jobs.items():
        #  CHANGED ON PURPOSE by G195 (2026-12-27): the release image's job does more than its kept runs did, so the rule has no
        #  figure for it yet: 40 minutes until its first run is kept here, then the rule again
        if j == "heavy-caps" and not any("caps-together" in r["taught"] for r in runs):
            assert job["timeout-minutes"] == 40
            continue
        assert job["timeout-minutes"] == max(5, 5 * math.ceil(2 * slowest[j] / 60 / 5)), (j, slowest[j])


def test_g151_records_the_release_image_was_held_to_its_caps_and_the_guide_says_the_records_own_figures():
    import release_caps_measure as RCM
    rec = json.loads(CAPS.read_text(encoding="utf-8"))
    caps = rec["caps"]
    assert (caps["memory_limit_mib"], caps["memory_swap_limit_mib"], caps["cpu_share"], caps["oom_kills"]) == (1024.0, 0.0, 0.25, 0)
    assert [r["route"] for r in rec["routes"]] == list(RCM.ROUTES) and rec["not_measured"] == []
    assert all(r["answered"] == 5 and 0 < r["memory_peak_mib"] <= caps["memory_peak_whole_run_mib"] < 1024 for r in rec["routes"])
    assert "release image" in rec["of_what"] and "not the release machine" in rec["machine"]
    assert rec["container_after"] == {"running": True, "ended_for_memory": False}
    heavy = next(r for r in rec["routes"] if r["route"] == rec["refusal"]["route"])
    most = rec["refusal"]["callers_tried"][-1]
    guide = (ROOT / "docs/DEPLOYMENT.md").read_text(encoding="utf-8")
    part = guide[guide.index("THE RELEASE IMAGE UNDER ITS CAPS (G151, FU-1861)"):][:3000]
    for figure in (f"{heavy['memory_peak_mib']} MiB", f"{heavy['seconds_median']} s", f"{heavy['seconds_max']} s",
                   f"{caps['memory_peak_whole_run_mib']} MiB", f"{most['callers']:,} callers", f"{most['seconds_max']} s",
                   f"{rec['health_answered_after_s']} s", "docs/release_caps_2026-12-26.json", "GitHub's runner",
                   "not the release machine", "ALREADY COMPUTED", "were not tried"):
        assert figure in part, figure
    #  review: the brief no longer gives the older run's refusal at 4 callers as the platform's state
    brief = (ROOT / "docs/business/PRODUCTION_HARDENING_BRIEF.md").read_text(encoding="utf-8")
    after = brief[brief.index("refused work at 4 callers at once"):][:600]
    assert "docs/release_caps_2026-12-26.json" in after and f"{most['callers']:,} callers" in after and \
        "not the release machine" in after


def test_g151_review_each_narrowed_close_says_what_its_run_did_not_show():
    rows = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    for rid, words in (("FU-2763", ("made-up stand-in", "still refuses to start Docling")),
                       ("FU-2955", ("no email or phone", "not verified live")),
                       ("FU-1861", ("already computed", "no more than 1,024", "part 7"))):
        for w in words:
            assert w in rows[rid]["close_note"], (rid, w)


def test_g151_review_the_layout_weights_licence_is_recorded_and_they_stay_out_of_the_tree_and_the_image():
    """The weights pulled to the runner: their licence recorded beside their digests, permissive; no weights file is
    tracked, and the image's build context holds neither .github nor the runner's folder."""
    text = (ROOT / ".github/heavy/docling.layout.sha256").read_text(encoding="utf-8")
    assert re.search(r"(?m)^#  LICENCE: Apache-2\.0, .*at that commit", text)
    tracked = subprocess.run(["git", "ls-files", "-z"], cwd=str(ROOT), capture_output=True, timeout=120).stdout.decode().split("\0")
    assert len(tracked) > 1000
    assert [p for p in tracked if p.lower().endswith((".safetensors", ".onnx", ".gguf", ".ckpt", ".pth"))] == []
    ignored = [ln.strip() for ln in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()]
    assert ".github" in ignored and "!.github" not in ignored
    assert not re.search(r"docling|huggingface", (ROOT / "Dockerfile").read_text(encoding="utf-8"), re.I)
