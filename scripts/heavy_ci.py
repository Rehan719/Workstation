"""The heavy services and the add-on tools in CI: each run on a GitHub runner, in its own environment, with made-up
records (merged round G102; FU-2977, FU-2763, FU-2978, FU-2979: the live runs of W3124-W3128 and W3015; the Owner's
ruling of 23 Dec 2026, decision sheet A2 and A3, "all as recommended": as act 8 runs in CI, G100).

    python scripts/heavy_ci.py tika            # the Tika server, .github/heavy/tika.compose.yml, at 127.0.0.1:9998
    python scripts/heavy_ci.py cdc-setup       # Kafka Connect, .github/heavy/cdc.compose.yml: the connector made
    python scripts/heavy_ci.py cdc             # the change-capture module against it, at 127.0.0.1:8083
    python scripts/heavy_ci.py cdc-topic TABLE # the change log as Kafka holds it, read from stdin (counts and names)
    python scripts/heavy_ci.py pm4py           # .github/heavy/pm4py_service.py in PM4Py's own environment, :8099
    python scripts/heavy_ci.py docling         # Docling in its own worker environment (WS_WORKER_ENVS)
    python scripts/heavy_ci.py openlineage     # the lineage library in its own worker environment
    python scripts/heavy_ci.py duckdb          # DuckDB in its own worker environment
    python scripts/heavy_ci.py caps            # G151 (FU-1861): the release image under 1 GiB and 0.25 of one CPU;
                                               # G195 (FU-3436): and where it says it is busy
    python scripts/heavy_ci.py caps-together   # G195 (FU-3473): the same image, heavy requests worked together
    python scripts/heavy_ci.py agents          # G157 (FU-2950): the pinned coding agents, each in the box, our own stub

Run only by .github/workflows/heavy_tools_live.yml, on a runner, once the service is up or the environment installed
and its lock written in the runner's own checkout (never committed). It does what the Owner's hands would do at a
Sitting (docs/RESUME_ON_MY_MACHINE.md, FU-2977's and FU-2763's acts), with no browser:
- a service: the repository's own module (agentic_core/migration/cdc.py, extract_text.py, process_mining.py) is run
  against it, live, on made-up records only (a mandate of the fixture maker's synthetic source, in a data root made
  here and removed at the end), with the service's switch set in THIS process only, named through
  agentic_core/adapters/service.py and never typed; then each answer's shape is compared with the service's recording
  (agentic_core/adapters/shapes.compare): endpoints, status codes, field names and kinds, never a value;
- a tool: its adapter is run on made-up records with the network none, in its own process. The lineage library runs
  through agentic_core/lab/ext_runner.py under the sandbox block, exactly as the product would start it. DuckDB and
  Docling load native code through ctypes, which the block refuses and, on the Owner's ruling of 26 Dec 2026 ("Keep the
  block"), goes on refusing: they run in their own worker environments in CI only, never under the block (G151:
  own_env() below, held by the operating system instead). The product has no such door: ext_runner still starts neither.

WHAT IT SAYS: only its own lines, each "<tool>: ..." (steps, statuses, field names, counts, yes or no), and pytest's
one result line; each also goes to the job's summary. Never a record's value, a password or a configuration's value.
It connects only to 127.0.0.1, with no proxy and no redirect, and holds no credential (the job's passwords never reach
it: the connector reads its own from the file the job made). Exit 0 read whole, 1 differs, 2 a step was refused."""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

HOST = "127.0.0.1"
SERVICES = ("tika", "cdc", "pm4py")
WORKERS = ("docling", "openlineage", "duckdb")
COMMANDS = SERVICES + WORKERS + ("cdc-setup", "cdc-topic", "caps", "caps-together", "agents")
#  G151: the tools whose library the sandbox block refuses (ctypes), run in CI in their own environments (the ruling)
OUTSIDE_THE_BLOCK = ("docling", "duckdb")
OWN_CHILD = ROOT / ".github/heavy/own_env_child.py"
#  G151: Kafka Connect's own port on the runner (the connector is made there); the kit's port is the change log's reader
CONNECT_PORT = 8183
#  a field's name as a service gives it (letters, digits and a few signs): a name is said, never a value
FIELD_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_:. -]{0,63}")
CONNECTOR_FILE = ROOT / ".github/heavy/cdc/connector.json"
RESULT_LINE = re.compile(r"^=*\s*\d+ (passed|failed|skipped|error|errors|deselected)\b.*$")
WAIT_S = {"tika": 300, "cdc": 600, "pm4py": 120}
#  a made-up person of the install (sign-in is off on a runner; as G60's guards act)
PERSON = {"username": "admin", "user_id": "admin", "role": "admin"}
#  the made-up CSV and JSON-lines files DuckDB profiles (the fixture maker's towns; no person)
MADE_UP_CSV = b"id,town,crates\n1,Sampleford,3\n2,Mockbury,\n3,Fixton,7\n"
MADE_UP_JSONL = b'{"id": 1, "town": "Sampleford", "crates": 3}\n{"id": 2, "town": "Mockbury", "crates": null}\n'
MADE_UP_COLUMNS = ["id", "town", "crates"]


class Stop(Exception):
    """A step refused: the message names the step and codes only."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # noqa: D401 - a redirect is refused
        raise Stop("a redirect was answered; nothing follows a redirect")


def _opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())


class Run:
    """One tool's run: what it said."""

    def __init__(self, tool: str, out=None):
        self.tool = tool.split("-")[0]
        self.said: List[str] = []
        self.out = out or sys.stdout

    def say(self, line: str) -> None:
        line = line if line.startswith(f"{self.tool}: ") else f"{self.tool}: {line}"
        self.said.append(line)
        print(line, file=self.out, flush=True)

    def request(self, method: str, port: int, path: str, body: Any = None, timeout: int = 60) -> Tuple[int, Any]:
        """One request to the loopback literal; the status and the parsed answer (None if it is not JSON)."""
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(f"http://{HOST}:{int(port)}{path}", data=data, method=method)
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with _opener().open(req, timeout=timeout) as r:
                status, raw = r.status, r.read()
        except urllib.error.HTTPError as e:
            status, raw = e.code, e.read()
        except (urllib.error.URLError, OSError) as e:
            raise Stop(f"{method} {path.split('?')[0]}: no answer ({type(e).__name__})") from None
        try:
            return status, json.loads(raw.decode("utf-8"))
        except ValueError:
            return status, None

    def wait(self, port: int, path: str, seconds: int) -> int:
        """Wait for the service to answer at all (any status); the seconds waited."""
        t0 = time.monotonic()
        while True:
            try:
                self.request("GET", port, path, timeout=10)
                return int(time.monotonic() - t0)
            except Stop:
                if time.monotonic() - t0 > seconds:
                    raise Stop(f"the service did not answer on 127.0.0.1:{port} within {seconds} s") from None
                time.sleep(5)


# ── a made-up mandate, in a data root made here ───────────────────────────────────────────────────────────────────

def own_data_root() -> pathlib.Path:
    """A fresh data root for this run (removed at the end), set before the product is imported."""
    d = pathlib.Path(tempfile.mkdtemp(prefix="heavy-ci-data-"))
    for k in ("DATA_DIR", "WORKSTATION_DATA_DIR"):
        os.environ[k] = str(d)
    os.environ["WORKSTATION_UEG_PATH"] = str(d / "ueg.json")
    os.environ["LISTINGS_DIR"] = str(d / "l")
    os.environ["PROJECTS_DIR"] = str(d / "pj")
    os.environ["AI_DISABLE_LOCAL"] = "1"
    return d


def made_up_mandate() -> str:
    import datetime
    from agentic_core.migration import mandate as M, synthetic
    exp = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    doc = {"entity_target": {"kind": "new", "name": "G102 made-up wholesaler"},
           "sources": [{"source_id": synthetic.make_source(note="made-up records for G102's CI run")["source_id"]}],
           "datasets": ["customers", "records"], "operations": ["discover", "read", "stage", "import"],
           "purposes": ["represent the business's own records on the platform"], "expires_at": exp,
           "basis_of_authority": "the business's sole director (as stated)"}
    return M.make(doc, by=PERSON)["mandate_id"]


def land(mid: str, name: str, data: bytes) -> Dict[str, Any]:
    from agentic_core.migration import staging as ST
    item, p = ST.new_upload(mid)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return ST.land(mid, item, name, by=PERSON)


def made_up_pdfs() -> List[Tuple[str, bytes]]:
    """The fixture maker's made-up one-page PDF, and a two-page one built the same way (made-up words only)."""
    sys.path.insert(0, str(ROOT / "integration_tests/fixtures/migration"))
    import make as MK
    pages = ["Order 7 for a made-up joinery: three made-up crates.", "Page two of the same made-up order."]
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R 5 0 R] /Count 2 >>"]
    for i, text in enumerate(pages):
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {4 + 2 * i} 0 R "
                    f"/Resources << /Font << /F1 7 0 R >> >> >>".encode())
        objs.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offs)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return [("delivery-note.pdf", MK.heavy_document()), ("two-pages.pdf", out)]


def compare_lines(run: Run, service: str, cl: Any) -> int:
    """The live answers' shapes against the service's recording: the kit's own report lines (names and kinds)."""
    from agentic_core.adapters import recorded as R, service as SV, shapes as SH
    rec = R.load(ROOT / SV.HEAVY_SERVICES[service].recording)
    report = SH.compare(service, rec, cl.shapes)
    for ln in SH.lines(report):
        run.say(ln.strip() if ln.startswith(f"{service}: ") else f"{service}: {ln.strip()}")
    return 0 if report["verdict"] == SH.READ_WHOLE else 1


def switch_on(service: str) -> None:
    """The service's switch, set in this process only (named through the kit, never typed)."""
    from agentic_core.adapters import service as SV
    os.environ[SV.HEAVY_SERVICES[service].switch] = "true"


# ── the services ──────────────────────────────────────────────────────────────────────────────────────────────────

def tika(run: Run) -> int:
    from agentic_core.adapters import service as SV
    from agentic_core.migration import extract_text as T
    port = SV.HEAVY_SERVICES["tika"].port
    run.say(f"answered after {run.wait(port, '/version', WAIT_S['tika'])} s")
    switch_on("tika")
    cl = T.client(live=True)
    code = 0
    try:
        cl.get("/version")
        run.say("GET /version: answered one line of plain text")
    except SV.Refused as e:
        run.say(f"GET /version: refused by the kit ({e})")
        code = 1
    #  one warm-up parse of a made-up PDF, not counted (the server loads its parsers at its first parse; the kit's
    #  timeout is the product's own, ten seconds)
    warm = urllib.request.Request(f"http://{HOST}:{port}/rmeta/text", data=made_up_pdfs()[0][1], method="PUT",
                                  headers={"Accept": "application/json", "Content-Type": "application/octet-stream"})
    try:
        with _opener().open(warm, timeout=120) as r:
            run.say(f"a warm-up parse answered {r.status} (not counted)")
            parts = json.loads(r.read().decode("utf-8"))
        #  G151: the fields' names and kinds as the server gives them (shapes.py shows a name with a colon as not shown)
        for name, kind in sorted({(str(k), type(v).__name__) for p in parts if isinstance(p, dict)
                                  for k, v in p.items()}):
            run.say(f"a field of the answer: {name if FIELD_NAME.fullmatch(name) else 'KEY_NOT_SHOWN'} ({kind})")
    except (urllib.error.URLError, OSError, ValueError) as e:
        run.say(f"a warm-up parse did not answer ({type(e).__name__}; not counted)")
    mid = made_up_mandate()
    for name, data in made_up_pdfs():
        item = land(mid, name, data)
        if item["zone"] != "raw":
            raise Stop(f"the made-up PDF {name} was not passed by the screens (zone {item['zone']})")
        try:
            out = T.extract(mid, item["item_id"], cl, by=PERSON)
            words = ("Delivery note 0042" if name == "delivery-note.pdf" else "Page two of the same") in out["text"]
            run.say(f"PUT /rmeta/text, made-up {name}: parts {out['parts']}, characters {out['chars']}; "
                    f"the made-up words read back: {'yes' if words else 'no'}")
            code = code or (0 if words else 1)
        except (T.Refused, SV.Refused) as e:
            run.say(f"PUT /rmeta/text, made-up {name}: refused ({e})")
            code = 1
    return max(code, compare_lines(run, "tika", cl))


def cdc_setup(run: Run) -> int:
    """Kafka Connect up: the connector's settings validated (names only), the connector made, and RUNNING."""
    from agentic_core.migration import cdc as CDC
    port = CONNECT_PORT
    run.say(f"Kafka Connect answered after {run.wait(port, '/', WAIT_S['cdc'])} s")
    cfg = json.loads(CONNECTOR_FILE.read_text(encoding="utf-8"))
    why = CDC.config_refusal(cfg)
    if why:
        raise Stop(f"the connector's own configuration is refused by cdc.config_refusal: {why}")
    #  G151: Kafka Connect's validation asks the connector's name too (the first live run: its one error was "name")
    status, ans = run.request("PUT", port, f"/connector-plugins/{cfg['connector.class']}/config/validate",
                              dict(cfg, name=CDC.CONNECTOR))
    if status != 200 or not isinstance(ans, dict):
        raise Stop(f"the settings' validation answered {status}")
    names = {str(((c or {}).get("definition") or {}).get("name")) for c in ans.get("configs") or []}
    bad = sorted(str(((c or {}).get("value") or {}).get("name")) for c in ans.get("configs") or []
                 if ((c or {}).get("value") or {}).get("errors"))
    ans = None
    run.say(f"the connector's settings validated: {len(names)} named by the connector, error_count "
            f"{len(bad)}{' (' + ', '.join(bad) + ')' if bad else ''}")
    for k in sorted(cfg):
        if k not in names:
            run.say(f"a setting the connector does not name: {k}")
    run.say(f"read.only is a setting the connector names: {'yes' if 'read.only' in names else 'no'}")
    status, _ = run.request("POST", port, "/connectors", {"name": CDC.CONNECTOR, "config": cfg})
    if status not in (200, 201):
        raise Stop(f"POST /connectors answered {status}")
    t0 = time.monotonic()
    while True:
        status, st = run.request("GET", port, CDC.STATUS_PATH)
        conn = ((st or {}).get("connector") or {}).get("state") if isinstance(st, dict) else None
        tasks = [t.get("state") for t in (st or {}).get("tasks") or [] if isinstance(t, dict)] \
            if isinstance(st, dict) else []
        if conn == "RUNNING" and tasks and all(t == "RUNNING" for t in tasks):
            run.say(f"the connector is RUNNING, {len(tasks)} task(s), after {int(time.monotonic() - t0)} s")
            return 0
        if conn == "FAILED" or "FAILED" in tasks or time.monotonic() - t0 > 300:
            raise Stop(f"the connector is {conn}, its tasks {tasks}")
        time.sleep(5)


def cdc(run: Run) -> int:
    from agentic_core.adapters import service as SV
    from agentic_core.migration import cdc as CDC
    switch_on("cdc")
    cl = CDC.client(live=True)
    run.say(f"the change log's reader answered after {run.wait(SV.HEAVY_SERVICES['cdc'].port, '/', 120)} s")
    mid = made_up_mandate()
    code = 0
    try:
        src = CDC.CdcSource(mid, cl, by=PERSON)
        run.say(f"the connector's configuration checked: {', '.join(src.checked['checked'])}; "
                f"state {src.checked['state']}")
        for table in ("customers", "orders"):
            try:
                out = CDC.land_changes(src, table)
                run.say(f"{table}: landed {out['landed']}, deletes not landed {out['deletes_not_landed']}, "
                        f"zone {out.get('zone')}")
                #  G151: read again past the checkpoint: nothing is read twice
                again = CDC.land_changes(src, table)
                run.say(f"{table}, read again past the checkpoint: landed {again['landed']}")
                code = code or (0 if out["landed"] and not again["landed"] else 1)
            except (CDC.Refused, SV.Refused) as e:
                run.say(f"{table}: refused ({e})")
                code = 1
    except (CDC.Refused, SV.Refused) as e:
        run.say(f"the change-capture source: refused ({e})")
        code = 1
    return max(code, compare_lines(run, "cdc", cl))


def cdc_topic(run: Run, table: str, stream=None) -> int:
    """The change log as Kafka holds it (the console consumer's lines on stdin): counts and field names, no value."""
    from agentic_core.adapters import shapes as SH
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", table or ""):
        raise Stop("not a table name")
    ops: Dict[str, int] = {}
    fields: set = set()
    n = tomb = other = 0
    for raw in (stream or sys.stdin):
        raw = raw.strip()
        if not raw:
            continue
        if raw == "null":
            tomb += 1
            continue
        try:
            m = json.loads(raw)
        except ValueError:
            other += 1
            continue
        n += 1
        p = m.get("payload", m) if isinstance(m, dict) else None
        if not isinstance(p, dict):
            other += 1
            continue
        ops[str(p.get("op"))[:3]] = ops.get(str(p.get("op"))[:3], 0) + 1
        fields |= {k for k in SH.shape_of(p) if k != "$" and not k.startswith("source.")}
        fields |= {"source" for k in p if k == "source"}
    run.say(f"the change log as Kafka holds it, table {table}: {n} message(s) (ops "
            + ", ".join(f"{k} {v}" for k, v in sorted(ops.items())) + f"), {tomb} tombstone(s), {other} not JSON")
    run.say(f"the change log's fields, table {table}: " + ", ".join(sorted(fields)))
    return 0 if n else 1


def pm4py(run: Run) -> int:
    from agentic_core.adapters import recorded as R, service as SV
    from agentic_core.migration import process_mining as PM
    port = SV.HEAVY_SERVICES["pm4py"].port
    run.say(f"answered after {run.wait(port, '/health', WAIT_S['pm4py'])} s")
    switch_on("pm4py")
    cl = PM.client(live=True)
    code = 0
    try:
        cl.get("/health")
        log = PM.synthetic_log(3)
        out = PM.discover(log, cl)
        rec = R.load(ROOT / SV.HEAVY_SERVICES["pm4py"].recording)
        want = next(e["body"] for e in rec["exchanges"] if e["path"] == "/discover")
        same = out["activities"] == want["activities"] and out["edges"] == want["edges"]
        run.say(f"POST /discover, the made-up log ({out['events']} events): {len(out['activities'])} activities, "
                f"{len(out['edges'])} edges; the graph equals the recorded one: {'yes' if same else 'no'}")
        code = 0 if same else 1
    except (PM.Refused, SV.Refused) as e:
        run.say(f"refused ({e})")
        code = 1
    return max(code, compare_lines(run, "pm4py", cl))


# ── the tools, each in its own worker environment ────────────────────────────────────────────────────────────────

def _pinned(run: Run, lib: str) -> Dict[str, Any]:
    from agentic_core.lab import ext_runner as X
    head = X.lock(lib)
    if head["status"] != "pinned" or not head.get("adapter"):
        raise Stop(f"locks/worker/{lib}.txt is {head['status']} on this runner: the environment was not installed")
    run.say(f"locks/worker/{lib}.txt pinned on this runner (not committed): {len(head['requirements'])} package(s); "
            f"the adapter {head['adapter']}; its site {'present' if X.env_site(lib) else 'absent'}")
    return head


OWN_SAID = ("started in its own worker environment, not under the sandbox block (the Owner's ruling of 26 Dec 2026); held "
            "by the operating system: no interface but the loopback, no write outside its work folder, the checkout and "
            "the data root not readable (its process checks this before the library is loaded)")


def _no_holder() -> Optional[str]:
    """Why systemd cannot hold a process here, or None. Off Linux there is no systemd and no user id to start it as."""
    if sys.platform.startswith("linux") and hasattr(os, "getuid"):
        return None
    return f"this system is {sys.platform}: nothing here holds a tool started outside the sandbox block, so none is started"


def own_env():
    """G151 - ext_runner.run's stand-in for OUTSIDE_THE_BLOCK, in CI only: the same lock, the same adapter file (one of
    ext_runner.ADAPTERS, by its real path), the same request, inputs and answer; the process held by systemd on the
    runner in place of the block. Refused anywhere but a GitHub runner, and for any other library."""
    from agentic_core.lab import ext_runner as X
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise Stop("a tool is started outside the sandbox block on a GitHub runner only")
    why = _no_holder()                                  # GitHub has Windows runners too
    if why:
        raise Stop(why)

    def start(lib: str, request: Dict[str, Any], *, seconds: float = 30.0, cap: int = 256 * 1024,
              inputs: Optional[Dict[str, bytes]] = None, **_: Any) -> Dict[str, Any]:
        head = X.lock(lib)
        if lib not in OUTSIDE_THE_BLOCK or head["status"] != "pinned":
            raise Stop(f"{lib} is not a pinned tool the ruling names")
        body = json.dumps(request, ensure_ascii=True, separators=(",", ":"))
        given = dict(inputs or {})
        if len(body) > 256 * 1024 or any(not X.INPUT_NAME.match(k) for k in given):
            raise Stop("the request is past the call's ceiling, or an input is not a plain file name")
        work = pathlib.Path(tempfile.mkdtemp(prefix="ext-call-")).resolve()
        out: Dict[str, Any] = {"outcome": "failed", "result": None, "why": None, "exit": None, "network": OWN_SAID,
                               "limits": {"seconds": int(seconds)}, "lib": lib, "lock_status": head["status"]}
        try:
            cwd = work / "cwd"
            cwd.mkdir()
            shutil.copyfile(str(OWN_CHILD), str(work / "child.py"))
            shutil.copyfile(X._adapter_real(head["adapter"]), str(work / "adapter.py"))
            for name, data in given.items():
                (cwd / name).write_bytes(bytes(data))
            data_dir, site = X.env_data(lib), X.env_site(lib)
            env = {"HOME": str(work), "TMPDIR": str(cwd), "PYTHONIOENCODING": "utf-8", "WS_OWN_BESIDE": str(work.parent),
                   "WS_OWN_DENIED": str(ROOT), "WS_EXT_SITE": str(site.resolve()) if site else "",
                   "WS_EXT_DATA": str(data_dir.resolve()) if data_dir else ""}
            if os.environ.get("LD_LIBRARY_PATH"):
                env["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH"]
            hold = ["PrivateNetwork=yes", "ProtectSystem=strict", f"ReadWritePaths={work}", f"InaccessiblePaths={ROOT}",
                    f"InaccessiblePaths={os.environ['DATA_DIR']}", "PrivateDevices=yes", "NoNewPrivileges=yes",
                    f"RuntimeMaxSec={int(seconds)}"]
            argv = ["sudo", "-n", "systemd-run", "--quiet", "--pipe", "--wait", "--collect", f"--uid={os.getuid()}",
                    f"--gid={os.getgid()}", f"--working-directory={cwd}"]
            argv += [f"--property={h}" for h in hold] + [f"--setenv={k}={v}" for k, v in env.items()]
            argv += [sys.executable, "-s", "-B", str(work / "child.py"), str(work / "adapter.py")]
            p = subprocess.run(argv, input=(body + "\n").encode("ascii"), capture_output=True, timeout=seconds + 60)
            out["exit"] = p.returncode
            line = p.stdout.strip()
            if not line or len(line) > cap:
                last = (p.stderr.decode("utf-8", "replace").strip().splitlines() or ["no answer"])[-1]
                out["why"] = f"no answer within the ceiling ({last[:200]})"
                return out
            doc = json.loads(line.decode("ascii"))
            out.update(outcome="answered" if doc["ok"] else "failed", result=doc.get("result"),
                       why=None if doc["ok"] else str(doc.get("why") or "")[:300])
            return out
        except subprocess.TimeoutExpired:
            out["why"] = "no answer within the call's seconds"
            return out
        finally:
            shutil.rmtree(str(work), ignore_errors=True)
    return start


def docling(run: Run) -> int:
    from agentic_core.ingestion import documents as DOC
    from agentic_core.lab import ext_runner as X
    _pinned(run, "docling")
    data = X.env_data("docling")
    run.say(f"its data folder (the layout files): {'present' if data else 'absent'}")
    X.run = own_env()                               # this process only: the ingestion path's own comparison, unchanged
    run.say(OWN_SAID)
    st = DOC.docling_state()
    run.say(f"docling_state: installed {'yes' if st['installed'] else 'no'}, lock {st['lock_status']}")
    code = 0
    for name, pdf in made_up_pdfs():
        try:
            c = DOC.compare(pdf, name)
            run.say(f"compare, made-up {name}: plain {c['plain']['pages']} page(s) {c['plain']['chars']} characters; "
                    f"docling {c['docling']['pages']} page(s) {c['docling']['chars']} characters; pages whose words "
                    f"differ {c['pages_whose_words_differ']}")
            code = code or (0 if c["docling"]["pages"] else 1)
        except DOC.DocRefused as e:
            run.say(f"compare, made-up {name}: refused ({e.code}: {e.reason})"[:400])
            code = 1
    p = subprocess.run([sys.executable, "-m", "pytest", "integration_tests/test_g25_science3.py", "-k", "test_w3015_",
                        "-q", "--tb=line", "-p", "no:cacheprovider", "--no-header", "-rN"], cwd=str(ROOT),
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=1800)
    for ln in p.stdout.splitlines():
        if RESULT_LINE.match(ln.strip()):
            run.say(f"test_w3015_: {ln.strip()}")
    return max(code, 0 if p.returncode == 0 else 1)


def _made_up_events() -> List[Dict[str, Any]]:
    from agentic_core.migration import fidelity as F, lineage_export as LE
    out = []
    for i in range(1, 4):
        rec = F.lineage_record({"id": f"ledger-{i}", "kind": "fidelity ledger", "source_set_digest": "sha256:" + f"{i}" * 64},
                               {"id": f"account:ledger-{i}", "kind": "migration accounting",
                                "at": f"2026-12-2{i}T10:00:00Z"},
                               {"id": f"acct-{i}", "kind": "person"}, [f"snapshot:src|s{i}"], [f"ledger:ledger-{i}"])
        out.append(LE.to_event(rec))
    return out


def openlineage(run: Run) -> int:
    from agentic_core.lab import ext_runner as X
    _pinned(run, "openlineage")
    events = _made_up_events()
    bad = dict(events[0], eventTime="yesterday")
    got = X.run("openlineage", {"op": "evaluate", "events": events + [bad]}, seconds=120)
    run.say(f"the adapter's answer: {got['outcome']} (exit {got.get('exit')})"
            + (f"; {got.get('why')}" if got.get("why") else ""))
    res = got.get("result") if got.get("outcome") == "answered" else None
    if not isinstance(res, dict):
        return 2
    results = res.get("results") or []
    run.say(f"openlineage-python {res.get('library_version')}: {res.get('valid')} of {res.get('events')} events "
            "taken whole (the last is a made-up bad one)")
    good = results[:-1]
    added = sorted({p for r in good if r.get("valid") for p in r.get("added_by_library") or []})
    left = sorted({p for r in good if r.get("valid") for p in r.get("left_out_by_library") or []})
    run.say("the paths the library's serialisation adds: " + (", ".join(added) or "none"))
    run.say("the paths the library's serialisation leaves out: " + (", ".join(left) or "none"))
    run.say(f"the schema URL: {'added by the library' if 'schemaURL' in added else 'not added by the library'}")
    last = results[-1] if results else {}
    run.say(f"the made-up bad event refused by the library: {'yes' if last.get('valid') is False else 'no'}"
            + (f" (at {last.get('step')}, {last.get('error')})" if last.get("valid") is False else ""))
    ok = all(r.get("valid") for r in good) and len(good) == len(events) and last.get("valid") is False
    return 0 if ok else 1


def _snapshot(root: pathlib.Path) -> Dict[str, Tuple[int, int]]:
    return {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in root.rglob("*") if p.is_file()} \
        if root.exists() else {}


def _git_status() -> str:
    return subprocess.run(["git", "status", "--porcelain"], cwd=str(ROOT), capture_output=True, text=True,
                          timeout=300).stdout


def duckdb(run: Run, data_root: pathlib.Path) -> int:
    from agentic_core.migration import profile_large as PL, staging as ST
    from agentic_core.migration import mandate as M
    _pinned(run, "duckdb")
    start = own_env()
    run.say(OWN_SAID)
    mid = made_up_mandate()
    code = 0
    tmp = pathlib.Path(tempfile.gettempdir())
    wrote: List[str] = []

    def contained(request: Dict[str, Any], inputs: Optional[Dict[str, bytes]] = None) -> Dict[str, Any]:
        """One worker run, with what it could have written read before and after it: the data root, the checkout and
        the temporary folder's work folders (ext_runner removes its own when the run ends)."""
        before = (_snapshot(data_root), _git_status(), sorted(p.name for p in tmp.glob("ext-call-*")))
        got = start("duckdb", request, seconds=120, inputs=inputs)
        after = (_snapshot(data_root), _git_status(), sorted(p.name for p in tmp.glob("ext-call-*")))
        for part, a, b in zip(("the data root", "the checkout", "a work folder left"), before, after):
            if a != b:
                wrote.append(part)
        return got

    for name, data in (("made-up.csv", MADE_UP_CSV), ("made-up.jsonl", MADE_UP_JSONL)):
        item = land(mid, name, data)
        why = PL.staged_refusal(mid, item["item_id"])
        if why:
            raise Stop(f"the made-up file {name} is not staged: {why}")
        it = ST._read(mid)["items"][item["item_id"]]
        kind = PL.PROFILE_KINDS[str(it["ext"]).lower()]
        staged = M.zone_path(mid, "raw", "files", item["item_id"], it["file"]).read_bytes()
        #  as profile_large.profile hands it over (a copy, a plain name), without its lead's promotion: a person's
        #  act this run does not take (the run checks the environment; it promotes nothing)
        got = contained({"op": "profile", "file": PL.INPUT[kind], "kind": kind}, {PL.INPUT[kind]: staged})
        cols = (got.get("result") or {}).get("columns") if got.get("outcome") == "answered" else None
        if not isinstance(cols, list):
            run.say(f"profile of the made-up {name}: {got['outcome']} (exit {got.get('exit')}); {got.get('why')}")
            code = 1
            continue
        shape_ok = all(isinstance(c, dict) and tuple(c) == PL.PROFILE_KEYS for c in cols)
        names = [c.get("column") for c in cols]
        run.say(f"profile of the made-up {name}: answered, {len(cols)} column(s) {names}; each is name, type, count, "
                f"null share and distinct estimate only: {'yes' if shape_ok else 'no'}; the columns are the file's: "
                f"{'yes' if names == MADE_UP_COLUMNS else 'no'}")
        code = code or (0 if shape_ok and names == MADE_UP_COLUMNS else 1)
    got = contained({"op": "refusals"})
    tries = (got.get("result") or {}).get("tries") if got.get("outcome") == "answered" else None
    if not isinstance(tries, dict):
        run.say(f"the refusals: {got['outcome']} (exit {got.get('exit')}); {got.get('why')}")
        code = 1
    else:
        for k in ("extension_load", "remote_path", "setting_after_lock"):
            t = tries.get(k) or {}
            run.say(f"{k.replace('_', ' ')} refused: {'yes' if t.get('refused') else 'no'}"
                    + (f" ({t.get('error')})" if t.get("refused") else ""))
            code = code or (0 if t.get("refused") else 1)
    run.say("nothing written outside its work folder (the data root, the checkout, no work folder left): "
            + ("yes" if not wrote else "no (" + ", ".join(sorted(set(wrote))) + ")"))
    return code or (0 if not wrote else 1)


# ── the release image under the release machine's caps (G151; FU-1861) ───────────────────────────────────────────

CAPS_CONTAINER = "workstation-ci"
CAPS = {"memory_limit_mib": 1024.0, "memory_swap_limit_mib": 0.0, "cpu_share": 0.25}
CAPS_MACHINE = ("a GitHub-hosted runner started by hand (heavy_tools_live.yml), not the release machine: the image and the "
                "caps are the release's, the processor is the runner's")


def _caps_group(cid: str) -> Tuple[str, str]:
    """The container's memory group and its processor group (one, on the runner)."""
    group = f"/sys/fs/cgroup/system.slice/docker-{cid}.scope"
    return group, group


def _caps_started(run: Run, RCM: Any) -> Tuple[str, str, Dict[str, Any], int]:
    """The container the job started: its groups, what they hold it to, and the seconds until /health answered."""
    cid = subprocess.run(["docker", "inspect", "--format", "{{.Id}}", CAPS_CONTAINER], capture_output=True, text=True,
                         timeout=60).stdout.strip()
    if not re.fullmatch(r"[0-9a-f]{64}", cid):
        raise Stop("the release image's container is not running")
    mem, cpu = _caps_group(cid)
    held = RCM.cgroup_caps(mem, cpu)
    if any(held.get(k) != v for k, v in CAPS.items()):
        raise Stop(f"the container is not held to the release machine's caps ({ {k: held.get(k) for k in CAPS} })")
    boot = run.wait(8000, "/health", 900)
    run.say(f"held to {held['memory_limit_mib']} MiB, no swap, {held['cpu_share']} of one CPU; /health after {boot} s")
    return mem, cpu, held, boot


def _caps_after() -> Dict[str, bool]:
    """Whether the container still runs, and whether it was ended for memory: the daemon's own word."""
    alive, oom = (subprocess.run(["docker", "inspect", "--format", "{{.State.Running}} {{.State.OOMKilled}}", CAPS_CONTAINER],
                                 capture_output=True, text=True, timeout=60).stdout.split() + ["", ""])[:2]
    return {"running": alive == "true", "ended_for_memory": oom == "true"}


#  said in each load record, and in short beside each figure: the job lifts it for its own containers, the product never does
PACE = ("the gateway's pace is lifted for this measurement (GATEWAY_RPM=6000 in the job's own docker line), so the work is "
        "measured. As shipped the gateway lets 20 calls a minute through, about one composed journey's, whether or not a model "
        "is asked: a person who composes while another does can wait over a minute for that alone (FU-3661)")


def _load_said(run: Run, RCM: Any, what: str, rec: Dict[str, Any]) -> List[str]:
    """One load record said: a line a step, what keeps it from being whole, and the record itself."""
    def lines(name: str, x: Any) -> None:
        for y in x if isinstance(x, list) else ():
            lines(name, y)
        if isinstance(x, dict) and "at_once" in x:
            no = x.get("refused") or {}
            run.say(f"{name}, {x['at_once']} at once: statuses {x['statuses']}, slowest answer {x['answered_slowest_s']} s, "
                    f"told busy {no.get('count', 0)} (slowest {no.get('slowest_s')} s, try again after {no.get('retry_after')}), "
                    f"/health {x['health_meanwhile']['answered']} of {x['health_meanwhile']['asked']} (slowest "
                    f"{x['health_meanwhile']['slowest_s']} s), memory at most {x['memory_peak_mib']} MiB [gateway's pace lifted]")
        elif isinstance(x, dict):
            if "refused_from" in x:
                run.say(f"{name}: told busy from {x['refused_from']} at once; asked again after: {x['asked_again_after']}")
            for y in x.values():
                lines(name, y)
    for name, part in rec["parts"].items():
        lines(name, part)
    after = rec["container_after"]
    bad = RCM.load_problems(rec["parts"]) + ([] if after["running"] and not after["ended_for_memory"] else [
        f"the container after it: {after}"])
    for b in bad:
        run.say(f"NOT WHOLE - {b}")
    run.say(PACE)
    run.say(f"{what} record " + json.dumps(rec, separators=(",", ":"), sort_keys=True))
    return bad


#  the first container's part leaves its word here, so the second is still measured and the job is red at its end
def _not_whole() -> pathlib.Path:
    return pathlib.Path(os.environ["RUNNER_TEMP"]) / "heavy" / "caps.not_whole"


def _load_record(run: Run, RCM: Any, mem: str, cpu: str, held: Dict[str, Any], boot: int, parts: Dict[str, Any],
                 of_what: str, pace: Any) -> Dict[str, Any]:
    now = RCM.cgroup_caps(mem, cpu)
    return {"measured_on": time.strftime("%Y-%m-%d", time.gmtime()), "machine": CAPS_MACHINE, "of_what": of_what,
            "commit": str(os.environ.get("GITHUB_SHA") or "")[:12], "health_answered_after_s": boot,
            "caps": now if now.get("memory_limit_mib") is not None else dict(
                held, read_when="before the run: the group ended with the container"),
            "container_after": _caps_after(), "gateway_pacing": pace, "gateway_pace": PACE, "parts": parts}


def caps_together(run: Run) -> int:
    """G195 (FU-3473) - a second container of the same image, the shares of those not signed in lifted
    (.github/heavy/caps_server.py), so that heavy requests of several kinds, and changes past the shipped limit, are worked
    at once. Red when this part, or the first container's, was not measured whole; what is slow or refused is a finding."""
    RCM = _instrument()
    mem, cpu, held, boot = _caps_started(run, RCM)
    paced = RCM.pacing_between(RCM._http_pacing(f"http://{HOST}:8000"))
    parts = RCM.worked_together(RCM.asker(f"http://{HOST}:8000"), RCM._cgroup_stats(mem), run.say)
    rec = _load_record(run, RCM, mem, cpu, held, boot, parts, "the release image with the shares lifted "
                       "(.github/heavy/caps_server.py) and the gateway's pace too, so the limits themselves are met", paced())
    bad = _load_said(run, RCM, "together", rec)
    if _not_whole().exists():
        bad.append("the first container")
        run.say("the first container was not measured whole: its lines say what")
    return 1 if bad else 0


def _instrument() -> Any:
    sys.path.insert(0, str(ROOT / "scripts"))
    import release_caps_measure as RCM
    return RCM


def caps(run: Run) -> int:
    """The release image, started by the job with its caps, measured by the repository's own instrument
    (scripts/release_caps_measure.py: the read routes, then where it says it is busy, G195). The caps are read from the
    container's own control group; a run not held to them is refused. Each record is said whole, as one line of JSON (it
    holds no address and no path). What was not measured whole is said and makes the job red at its second part, so that
    one break never costs the other half of the run."""
    RCM = _instrument()
    mem, cpu, held, boot = _caps_started(run, RCM)
    bad = caps_reads(run, RCM, mem, cpu, held, boot)
    paced = RCM.pacing_between(RCM._http_pacing(f"http://{HOST}:8000"))
    parts = RCM.busy_as_shipped(RCM.asker(f"http://{HOST}:8000"), RCM._cgroup_stats(mem), run.say)
    bad += _load_said(run, RCM, "busy", _load_record(run, RCM, mem, cpu, held, boot, parts,
                                                     "the release image, built from the Dockerfile in the same job, with "
                                                     "the gateway's pace lifted (GATEWAY_RPM)", paced()))
    if bad:
        _not_whole().parent.mkdir(parents=True, exist_ok=True)
        _not_whole().write_text("\n".join(bad), encoding="utf-8", newline="\n")
    return 0


def caps_reads(run: Run, RCM: Any, mem: str, cpu: str, held: Dict[str, Any], boot: int) -> List[str]:
    """The read routes, by the instrument's own run; [] when every one answered."""
    out = pathlib.Path(os.environ["DATA_DIR"]) / "caps.json"
    if RCM.main(["--base-url", f"http://{HOST}:8000", "--cgroup", mem, "--cpu-cgroup", cpu, "--timeout", "120",
                 "--callers-most", "1024", "--out", str(out)]) != 0:
        run.say("NOT WHOLE - the instrument examined nothing")
        return ["the read routes"]
    rec = json.loads(out.read_text(encoding="utf-8"))
    #  a container ended at its memory limit takes its control group with it: what the kernel held was read before, and
    #  whether it was ended for memory is the daemon's own word
    rec["container_after"] = _caps_after()
    if rec["caps"].get("memory_limit_mib") is None:
        rec["caps"] = dict(held, read_when="before the run: the group ended with the container")
    rec.update(machine=CAPS_MACHINE, commit=str(os.environ.get("GITHUB_SHA") or "")[:12], health_answered_after_s=boot,
               of_what="the release image, built from the Dockerfile in the same job")
    for r in rec["routes"]:
        run.say(f"{r['route']}: median {r['seconds_median']} s, slowest {r['seconds_max']} s, memory at most "
                f"{r.get('memory_peak_mib')} MiB, answered {r['answered']} of {len(r['statuses'])}")
    run.say(f"the heaviest route: {rec['refusal']['route']}; {rec['refusal']['said']}")
    for c in rec["refusal"]["callers_tried"]:
        run.say(f"{c['callers']} caller(s) at once: slowest {c['seconds_max']} s, memory at most {c.get('memory_peak_mib')} MiB, "
                f"answered {sum(1 for x in c['statuses'] if x == 200)}")
        c["statuses"] = {str(s): c["statuses"].count(s) for s in sorted(set(c["statuses"]), key=str)}    # counts, kept small
    run.say(f"memory at most {rec['memory_peak_mib']} MiB while asked; the container after it: running "
            f"{'yes' if rec['container_after']['running'] else 'no'}, ended for memory "
            f"{'yes' if rec['container_after']['ended_for_memory'] else 'no'}")
    run.say("record " + json.dumps(rec, separators=(",", ":"), sort_keys=True))
    #  green means measured whole: every route answered. Where it refuses is a finding, said above, never a pass or a fail
    return [f"{r['route']} did not answer" for r in rec["not_measured"]]


# ── the coding agents at their pinned releases (G157; FU-2950) ────────────────────────────────────────────────────

def agents(run: Run) -> int:
    """scripts/agents_ci.py: each pinned agent driven once in the box against the platform's own stub, no switch left on;
    the release files are where the job put them ($RUNNER_TEMP/heavy/agents)."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import agents_ci
    return agents_ci.run(run.say, pathlib.Path(os.environ["RUNNER_TEMP"]) / "heavy" / "agents")


# ── the run ───────────────────────────────────────────────────────────────────────────────────────────────────────

def summary(run: Run, code: int) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    head = {0: "read whole", 1: "differs", 2: "a step was refused"}[code]
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(f"### Heavy tools in CI: {run.tool} ({head})\n\n```\n" + "\n".join(run.said) + "\n```\n\n")


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in COMMANDS or len(argv) != (2 if argv[0] == "cdc-topic" else 1):
        print("usage: python scripts/heavy_ci.py " + "|".join(COMMANDS) + " (cdc-topic TABLE)")
        return 2
    run = Run(argv[0])
    data_root = own_data_root()
    try:
        if argv[0] == "cdc-topic":
            code = cdc_topic(run, argv[1])
        elif argv[0] == "cdc-setup":
            code = cdc_setup(run)
        elif argv[0] == "duckdb":
            code = duckdb(run, data_root)
        else:
            code = {"tika": tika, "cdc": cdc, "pm4py": pm4py, "docling": docling,
                    "openlineage": openlineage, "caps": caps, "caps-together": caps_together,
                    "agents": agents}[argv[0]](run)
    except Stop as e:
        run.say(f"STOPPED - {e}")
        code = 2
    finally:
        shutil.rmtree(str(data_root), ignore_errors=True)
    summary(run, code)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
