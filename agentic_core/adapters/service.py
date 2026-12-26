"""THE SEPARATE-SERVICE KIT (OS-07a, W3016; P15.18; merged round G39), on the one recorded-fixture adapter kit.

AN OUTSIDE AGPL OR GPL APPLICATION IS A SEPARATE SERVICE. It runs as its own process, from its own project's release,
on the Owner's machine; the platform reaches it over plain HTTP on a loopback address only, through one adapter
module per service, and never imports, links, copies, vendors or installs any of its code: no module under
agentic_core imports it, no product Dockerfile or compose file copies, pulls or installs it, and no lock names it
(static guards in integration_tests/test_g39_products.py). Its licence stays with its own project, outside this tree:
LICENCE_BOUNDARY says so, and the capability register carries one row per service with its licence class
(scripts/capability_census.py, kind outside_service; integration I3).

ONE PROTECTED SWITCH EACH, OFF (P15.18 clause 3): SERVICE_<NAME> (SERVICES[...].switch). The live transport is used
only while that switch is exactly "true"; every switch is off, is among agentic_core/sandbox/contain.SWITCHES (so no
contained process ever receives one) and is a protected setting (docs/PROTECTED_PATHS.json). Switching one on, and
starting the service itself, is the Owner's act at Sitting 1 (docs/OWNER_SITTINGS.md act 8), never a round's or an AI's;
its use in production waits on the Owner's licence choice at release (OD-O4, ruled 6 Dec 18:05).

MADE-UP DATA ONLY (clause 2). Every answer, recorded or live, passes the kit's synthetic screen
(recorded.synthetic_refusal over the service's person and company fields): a person's record is refused, naming the
field, and nothing of it is kept. The data class of every answer is made-up data only; a migration that imports an export
declares customer_import around it (agentic_core/migration/products.py), so none of it reaches a model.

THE TRANSPORTS. Recorded (the default): the kit's Replay over the service's recording; offline, deterministic, and the
only transport any test or round uses. Live: urllib with no proxy and no redirect, http to a loopback address only, a
timeout and a byte cap, JSON only; refused, before anything is opened, while the switch is off, inside a contained
process, or for any host that is not a loopback address. The live interop run (the services need Postgres, Redis and
Docker, and the host's Docker socket is barred here) is the Owner's, on the Owner's own machine.

EVERY ENDPOINT IS NAMED. A service lists the (method, path) pairs its adapter may call (allowed) and the paths it may
never call (refused: for the CRM, every path under its Enterprise licence); a call outside the list, or on a refused
path, is refused before any transport is asked. Every call is kept (Client.calls), so a guard reads exactly what was
called. Only GET is listed: nothing here writes to a service (the made-up-record loader, service_load.py, is the one
writer, under the same switch, credential and loopback rules, and only into a service that holds no record but the
fixture maker's).

THE LIVE-ONLY CREDENTIAL (merged round G68; FU-2845). Each service names one environment variable (credential_env):
SERVICE_TWENTY_KEY (the CRM's API key, sent as "Bearer <key>") and SERVICE_ERPNEXT_TOKEN (the ERP's "<api key>:<api
secret>", sent as "token <api key>:<api secret>"). It is read from this process's own environment at the moment a live
request is built, and from nowhere else: never from a file, an argument or a record. It is read only after
live_refusal() passed for that very request (outside a contained process, the switch exactly "true", the host one of
the two loopback literals), and the URL the request opens is checked again to be that literal before the header is put
on it. It is put on as an unredirected header (urllib never copies it to a redirect, and a redirect is refused in any
case), held in no attribute, global, call list, log line, exception or answer, and refused, naming the variable and
never its value, when it is missing or not in its expected form (so nothing can be smuggled into the header). The
contained-process screen never hands either variable to a contained process (contain.forbidden_name: a key, a token).

THE HEAVY TOOLS (merged round G60; P16.34-P16.38, the Owner's ruling OD-B6/OD-B7 of 6 Dec, "heavy tools kept"). Three
more separate services on this same kit, each one kind (HEAVY_SERVICES): database change capture (a Java service,
kind cdc, P16.34), document text extraction (a Java service, kind text_extraction, P16.35) and process mining (an AGPL
Python service, kind process_mining, P16.36). Two more tools run in their own pinned worker environments behind the
subprocess boundary (agentic_core/lab/ext_runner.py), never as a service and never in the product's process (WORKERS):
lineage events (kind lineage_events, P16.37) and fast profiling of large files (kind large_file_profiling, P16.38).
Each has one protected switch, off (SERVICE_CDC, SERVICE_TIKA, SERVICE_PM4PY, WORKER_OPENLINEAGE, WORKER_DUCKDB),
among contain.SWITCHES and in docs/PROTECTED_PATHS.json; the migration modules that use them are
agentic_core/migration/cdc.py, extract_text.py, process_mining.py, lineage_export.py and profile_large.py. Their
runtimes (Java, the AGPL service's image, the two pinned environments) are the Owner's to install, at a Sitting; no
round installs, downloads or starts one. A heavy service takes no credential of its own (credential_form "none": no
header is sent, and the same switch, loopback and contained-process refusals are read before anything is opened); a
service that is sent a body names each such endpoint in `sends` (a JSON POST, or a PUT of a file's bytes), and the
recorded transport keys it by the sha256 of what would be sent, so a test sends nothing anywhere.

Nothing here calls a model, sets a switch, deletes anything or reaches anything but a loopback address."""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.adapters import recorded as R

KIT = "separate-service/1"
DATA_CLASS = "made-up data only (synthetic)"
LOOPBACK_LITERALS = ("127.0.0.1", "::1")
TIMEOUT_S = 10
BYTES_MOST = 8 * 1024 * 1024
LICENCE_BOUNDARY = ("a separate process from the product's own release, reached over HTTP on a loopback address "
                    "only; none of its code, image, package or licence text is in this tree, the product's image or "
                    "its locks; production use waits on the Owner's licence choice at release (OD-O4)")
REFUSE_OFF = ("{switch} is off: the service is not reached (switching it on, and starting the service, is the "
              "Owner's act at Sitting 1); nothing was opened")
REFUSE_CONTAINED = "a contained process never reaches a separate service; nothing was opened"
REFUSE_HOST = "a separate service is reached on a loopback address only; nothing was opened"
REFUSE_PATH = "{method} {path} is not an endpoint this adapter may call; nothing was asked"
REFUSE_REFUSED = "{path} is a path the adapter may never call ({why}); nothing was asked"
REFUSE_NO_CREDENTIAL = ("{env} is not set in this process: the Owner sets it in the one terminal of the live run "
                        "(docs/OWNER_SITTINGS.md act 8); nothing was opened")
REFUSE_BAD_CREDENTIAL = "{env} is not in the form {form}; nothing was opened (its value is not shown)"
#  the forms a credential may take: plain token characters only, so no line break, space or header can be smuggled in
CREDENTIAL_FORMS = {
    "bearer": (re.compile(r"[A-Za-z0-9._~+/=-]{16,4096}"), "an API key of 16 to 4096 token characters"),
    "token": (re.compile(r"[A-Za-z0-9]{6,128}:[A-Za-z0-9]{6,128}"), "<api key>:<api secret>, letters and digits"),
}
CREDENTIAL_SCHEMES = {"bearer": "Bearer", "token": "token"}
#  G60: a heavy service takes no credential of its own; no Authorization header is ever put on its request
NO_CREDENTIAL = "none"
SEND_METHODS = ("POST", "PUT")
SEND_BYTES_MOST = 64 * 1024 * 1024
PLAIN_LINE = re.compile(r"[\x20-\x7e]{1,200}")          # G151: a plain-text answer is one short printable line


class Refused(ValueError):
    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


@dataclass(frozen=True)
class Service:
    name: str
    product: str
    kind: str
    licence: str
    brief: str
    port: int
    allowed: Tuple[Tuple[str, str], ...]
    refused: Tuple[str, ...] = ()
    refused_why: str = ""
    person_fields: Tuple[str, ...] = ()
    company_fields: Tuple[str, ...] = ()
    recording: str = ""
    basis: str = R.FROM_MEMORY
    notes: Tuple[str, ...] = field(default_factory=tuple)
    credential_env: str = ""
    credential_form: str = "bearer"
    #  G60: the (method, path) pairs a body is sent to (a JSON POST, or a PUT of a file's bytes); empty for G39's two
    sends: Tuple[Tuple[str, str], ...] = ()
    #  G151 (FU-2977, FU-3072): the GET paths a service answers in one line of plain text, never JSON (read live in CI,
    #  26 Dec 2026: the Tika server's /version answers 406 to a request for JSON); each is also in `allowed`
    plain: Tuple[str, ...] = ()
    runtime: str = ""
    item: str = ""

    @property
    def switch(self) -> str:
        return "SERVICE_" + self.name.upper()


#  THE SERVICES BUILT BEFORE THE AUDIT (OS-07c, OS-07d). The billing service (OS-07b, W3017) is after launch (rounds v2
#  section 4) and has no row until its round. Paths are the adapters' own, from memory (each basis says so).
SERVICES: Dict[str, Service] = {
    "twenty": Service(
        name="twenty", product="Twenty (CRM)", kind="crm", licence="AGPL-3.0", brief="OS-07c (W3018)", port=3000,
        allowed=(("GET", "/rest/people"), ("GET", "/rest/companies")),
        #  the product keeps some files under a commercial "@license Enterprise" header; from memory these are its
        #  single sign-on, billing, custom domain and workflow parts. Never called, whatever the allowed list says
        refused=("/rest/workflows", "/rest/workflowRuns", "/rest/workflowVersions", "/rest/workflowAutomatedTriggers",
                 "/auth/sso", "/auth/saml", "/auth/oidc", "/rest/sso", "/rest/billing", "/rest/customDomain",
                 "/rest/approvedAccessDomains", "/rest/auditLogs"),
        refused_why="under the product's Enterprise licence (\"@license Enterprise\"), not its AGPL one",
        person_fields=("firstName", "lastName"), company_fields=("companies.name",),
        recording="integration_tests/fixtures/services/twenty.json",
        notes=("synthetic contacts only",), credential_env="SERVICE_TWENTY_KEY", credential_form="bearer"),
    "erpnext": Service(
        name="erpnext", product="ERPNext (ERP)", kind="erp", licence="GPL-3.0", brief="OS-07d (W3019)", port=8000,
        allowed=(("GET", "/api/resource/Company"), ("GET", "/api/resource/Account"), ("GET", "/api/resource/Customer"),
                 ("GET", "/api/resource/GL Entry"), ("GET", "/api/resource/Fiscal Year"),
                 ("GET", "/api/method/frappe.desk.query_report.run")),
        refused=("/api/method/frappe.client.delete", "/api/method/run_doc_method", "/api/method/frappe.desk.form.save"),
        refused_why="a write or a server-side method call: the adapter only reads",
        person_fields=(), company_fields=("company_name", "company", "customer_name"),
        recording="integration_tests/fixtures/services/erpnext.json",
        notes=("a synthetic company only", "the native ledger is the incumbent"),
        credential_env="SERVICE_ERPNEXT_TOKEN", credential_form="token"),
}


#  merged round G60 (P16.34-P16.36): THE HEAVY SERVICES, each one kind, on this kit. Endpoints are from memory (the
#  basis of each recording says so); the Owner's run at a Sitting checks them (FU rows). None takes a credential.
HEAVY_SERVICES: Dict[str, Service] = {
    "cdc": Service(
        name="cdc", product="Debezium on Kafka Connect (database change capture)", kind="cdc", licence="Apache-2.0",
        brief="BM-23 (W3124)", port=8083, runtime="Java (a separate service; never in the product's image or lock)",
        item="P16.34",
        #  the connector's own configuration and status (Kafka Connect's REST interface), and the captured changes
        #  as the Owner's service bundle serves them read only (the change log, by table and offset)
        allowed=(("GET", "/connectors/workstation-reference/config"),
                 ("GET", "/connectors/workstation-reference/status"), ("GET", "/changes")),
        #  every write to the connector set: the adapter never makes, changes, pauses or deletes a connector
        refused=("/connectors/workstation-reference/restart", "/connectors/workstation-reference/pause",
                 "/connectors/workstation-reference/resume", "/connectors/workstation-reference/offsets",
                 "/connector-plugins"),
        refused_why="a change to the connector set: the adapter only reads",
        person_fields=("first_name", "last_name"), company_fields=("company_name",),
        recording="integration_tests/fixtures/migration/heavy/cdc.json",
        notes=("loopback reference databases with made-up records only", "read only"),
        credential_form=NO_CREDENTIAL),
    "tika": Service(
        name="tika", product="Apache Tika server (document text extraction)", kind="text_extraction",
        licence="Apache-2.0", brief="BM-24 (W3125)", port=9998,
        runtime="Java (a separate service; never in the product's image or lock)", item="P16.35",
        allowed=(("GET", "/version"),), sends=(("PUT", "/rmeta/text"),), plain=("/version",),
        refused=("/tika/form", "/unpack", "/unpack/all", "/rmeta/form", "/meta/form"),
        refused_why="a form upload or an unpack of embedded files: only one screened file's text is asked",
        recording="integration_tests/fixtures/migration/heavy/tika.json",
        notes=("offline", "a file only after the migration screens"), credential_form=NO_CREDENTIAL),
    "pm4py": Service(
        name="pm4py", product="PM4Py behind a small HTTP service (process mining)", kind="process_mining",
        licence="AGPL-3.0", brief="BM-25 (W3126)", port=8099,
        runtime="Python, in its own image (AGPL: a separate service, never imported, linked or copied)", item="P16.36",
        allowed=(("GET", "/health"),), sends=(("POST", "/discover"),),
        refused=("/import", "/upload", "/admin"),
        refused_why="the service is sent one synthetic event log at a time and never asked to fetch or keep one",
        person_fields=("resource",), recording="integration_tests/fixtures/migration/heavy/pm4py.json",
        notes=("synthetic event logs only",), credential_form=NO_CREDENTIAL),
}


@dataclass(frozen=True)
class Worker:
    """A heavy tool run in its own pinned worker environment (locks/worker/<lock>.txt) behind ext_runner's subprocess
    boundary: never a service, never imported into the product's process (merged round G60, P16.37 and P16.38)."""
    name: str
    product: str
    kind: str
    licence: str
    brief: str
    lock: str
    lead_id: str
    item: str
    module: str

    @property
    def switch(self) -> str:
        return "WORKER_" + self.name.upper()


WORKERS: Dict[str, Worker] = {
    "openlineage": Worker(name="openlineage", product="OpenLineage (lineage events)", kind="lineage_events",
                          licence="Apache-2.0", brief="BM-26 (W3127)", lock="locks/worker/openlineage.txt",
                          lead_id="lead_library_openlineage", item="P16.37",
                          module="agentic_core/migration/lineage_export.py"),
    "duckdb": Worker(name="duckdb", product="DuckDB (fast profiling of large staged files)",
                     kind="large_file_profiling", licence="MIT", brief="BM-27 (W3128)", lock="locks/worker/duckdb.txt",
                     lead_id="lead_library_duckdb", item="P16.38", module="agentic_core/migration/profile_large.py"),
    #  merged round G98 (OS-04b W3013; P15.15): the evaluation harness. It is started to be EVALUATED, while it is a lead,
    #  so what refuses it is agentic_core/lab/harness.py refusal(), not worker_refusal() below (which asks a promotion)
    "inspect_ai": Worker(name="inspect_ai", product="Inspect AI (an evaluation harness)", kind="evaluation_harness",
                         licence="MIT", brief="OS-04b (W3013)", lock="locks/worker/inspect_ai.txt",
                         lead_id="lead_library_inspect_ai", item="P15.15", module="agentic_core/lab/harness.py"),
}


def get(name: str) -> Service:
    if name in SERVICES:
        return SERVICES[name]
    if name in HEAVY_SERVICES:
        return HEAVY_SERVICES[name]
    raise Refused("no such separate service", 404)


def switches() -> Tuple[str, ...]:
    """Every switch of this kit: G39's services, G60's heavy services and its two worker tools."""
    return (tuple(s.switch for s in SERVICES.values()) + tuple(s.switch for s in HEAVY_SERVICES.values())
            + tuple(w.switch for w in WORKERS.values()))


def worker_on(w: Worker) -> bool:
    """Whether a worker tool's switch is exactly "true" (read, never written)."""
    return os.environ.get(w.switch, "") == "true"


def lead_state(w: Worker) -> str:
    """"promoted" only when the last promotion or retirement of the tool's lead in the lifecycle's decisions
    (data/capability_decisions.json, appended only by capability_lifecycle.promote and retire after a person's
    approval) is a person's promotion; "retired" after a person's retirement; else "lead" (P16.37, P16.38 clause 3)."""
    from agentic_core import capability_lifecycle as CL
    state = "lead"
    for d in CL.decisions(w.lead_id):
        if not CL.decided_by_a_person(d):
            continue
        if d.get("kind") == "promote":
            state = "promoted"
        elif d.get("kind") == "retire":
            state = "retired"
    return state


def worker_refusal(w: Worker) -> Optional[str]:
    """Why the tool's own environment may not be started now, or None: in this order, inside a contained process,
    the switch off, the lock not pinned (nothing is fetched: a pin is the Owner's, at a Sitting), the lead not
    promoted by a person. Read at every call."""
    from agentic_core.sandbox import contain
    from agentic_core.lab import ext_runner as X
    if contain.contained():
        return "a contained process never starts a heavy tool's environment; nothing was started"
    if not worker_on(w):
        return (f"{w.switch} is off: the tool's environment is not started (switching it on is the Owner's act); "
                "nothing was started")
    try:
        head = X.lock(w.name)
    except X.Refused as e:
        return f"{e}; nothing was started"
    if head.get("status") != "pinned":
        return f"{w.lock} is pending: its environment is the Owner's to install and pin; nothing was started"
    if lead_state(w) != "promoted":
        return (f"{w.lead_id} is a lead until a person promotes it (capability.promote); nothing was started")
    return None


def switch_on(svc: Service) -> bool:
    """Whether the service's switch is exactly "true" (read, never written)."""
    return os.environ.get(svc.switch, "") == "true"


def credentials() -> Tuple[str, ...]:
    return tuple(s.credential_env for s in SERVICES.values())


def is_loopback(host: Any) -> bool:
    """Review 1 of G39: only the two literal loopback addresses, exactly as written ("127.0.0.1" or "::1"). A name
    ("localhost", which a hosts file or resolver can point anywhere), another 127/8 address, an IPv4-mapped or
    otherwise spelled IPv6 form, brackets or surrounding space are refused, so what is checked is what is opened."""
    return isinstance(host, str) and host in LOOPBACK_LITERALS


def endpoint_refusal(svc: Service, method: str, path: str) -> Optional[str]:
    """Why this call may not be made, or None: a refused path first (whatever the allowed list says), then a call
    outside the allowed list."""
    p = str(path or "")
    for r in svc.refused:
        if p == r or p.startswith(r.rstrip("/") + "/") or p.lower().startswith(r.lower()):
            return REFUSE_REFUSED.format(path=p[:80], why=svc.refused_why)
    if (str(method), p) not in svc.allowed:
        return REFUSE_PATH.format(method=str(method)[:8], path=p[:80])
    return None


def live_refusal(svc: Service, host: Any) -> Optional[str]:
    """Why the live transport may not be opened, or None: in this order, inside a contained process, the switch
    off, a host that is not a loopback address."""
    from agentic_core.sandbox import contain
    if contain.contained():
        return REFUSE_CONTAINED
    if not switch_on(svc):
        return REFUSE_OFF.format(switch=svc.switch)
    if not is_loopback(host):
        return REFUSE_HOST
    return None


def _authorization(svc: Service, host: Any, url: str) -> str:
    """The Authorization header's value for one live request, read from this process's environment now (see the
    module's words). Refused, before anything is opened, unless the live transport may be opened to this host and the
    URL opens that same loopback literal; the refusal names the variable, never its value."""
    import urllib.parse
    why = live_refusal(svc, host)
    if why:
        raise Refused(why, 403)
    if urllib.parse.urlsplit(url).hostname not in LOOPBACK_LITERALS or urllib.parse.urlsplit(url).hostname != host:
        raise Refused(REFUSE_HOST, 403)
    if svc.credential_form == NO_CREDENTIAL and not svc.credential_env:
        return ""                                       # G60: a heavy service takes no credential; no header is put on
    env = svc.credential_env
    if not env or svc.credential_form not in CREDENTIAL_FORMS:
        raise Refused("this service names no credential; nothing was opened", 403)
    value = os.environ.get(env, "")
    if not value:
        raise Refused(REFUSE_NO_CREDENTIAL.format(env=env), 403)
    rx, form = CREDENTIAL_FORMS[svc.credential_form]
    if rx.fullmatch(value) is None:
        value = None                                    # not left in a frame a traceback would show
        raise Refused(REFUSE_BAD_CREDENTIAL.format(env=env, form=form), 403)
    return f"{CREDENTIAL_SCHEMES[svc.credential_form]} {value}"


def _live(svc: Service, host: str, port: int, method: str, path: str, query: Any,
          body: Optional[Any] = None, raw: Optional[bytes] = None) -> Tuple[int, Any]:
    """One live request: GET for the adapters, POST (body JSON) for the made-up-record loader and a heavy service's
    named send, PUT (raw: a screened file's bytes) for a heavy service's named send only (G60)."""
    import urllib.error
    import urllib.parse
    import urllib.request

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):  # noqa: D401 - a redirect is refused
            raise Refused("the service answered with a redirect, which is refused", 502)

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    q = urllib.parse.urlencode([tuple(x) for x in R._canonical_query(query)])
    hostpart = f"[{host}]" if ":" in host else host
    url = f"http://{hostpart}:{int(port)}{urllib.parse.quote(path)}" + (f"?{q}" if q else "")
    if raw is not None:
        if method != "PUT" or body is not None or (method, path) not in svc.sends or not isinstance(raw, bytes):
            raise Refused("a PUT of a file's bytes is a heavy service's named send only", 422)
    elif method not in ("GET", "POST") or (method == "GET") != (body is None):
        raise Refused("a live request is a GET, or the loader's POST with a body", 422)
    data = raw if raw is not None else (None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8"))
    plain = method == "GET" and path in svc.plain               # G151: named in `plain`, never guessed from an answer
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Accept": "text/plain" if plain else "application/json"})
    if raw is not None:
        req.add_header("Content-Type", "application/octet-stream")
    elif data is not None:
        req.add_header("Content-Type", "application/json")
    auth = _authorization(svc, host, url)
    if auth:
        req.add_unredirected_header("Authorization", auth)
    auth = ""
    #  Review 1 of G68: the refusal is raised OUTSIDE the except block. "raise ... from None" only hides the context
    #  from a printed traceback; __context__ still held urllib's exception, whose frames (do_open's headers,
    #  http.client's request bytes) held the Authorization header. Raised here, it has no context at all.
    failure: Optional[Refused] = None
    try:
        with opener.open(req, timeout=TIMEOUT_S) as resp:
            status = resp.status
            body = resp.read(BYTES_MOST + 1)
    except urllib.error.HTTPError as e:
        status, body = e.code, e.read(BYTES_MOST + 1)
    except Refused as e:
        failure = Refused(str(e), e.status)             # a fresh refusal: no frame of urllib's holding the request
    except (urllib.error.URLError, OSError, ValueError) as e:
        failure = Refused(f"the service did not answer ({type(e).__name__})", 503)
    finally:
        req.remove_header("Authorization")
        req.unredirected_hdrs.clear()
        del req
    if failure is not None:
        raise failure
    if len(body) > BYTES_MOST:
        raise Refused("the service's answer is larger than the kit reads", 502)
    if plain and status == 200:
        line = body.decode("ascii", "replace").strip()
        if PLAIN_LINE.fullmatch(line) is None:
            raise Refused("the service's answer is not one short line of plain text", 502)
        return status, line
    try:
        from decimal import Decimal
        return status, R._exact(json.loads(body.decode("utf-8"), parse_float=Decimal, parse_constant=lambda c: None))
    except (ValueError, UnicodeDecodeError):
        if status != 200:
            return status, None                         # the status is what is reported; the body is not read
        raise Refused("the service's answer is not JSON", 502) from None


class Client:
    """One service's client: recorded by default (the service's recording through the kit's Replay); live only on
    the Owner's switch, a loopback host, outside a contained process. Every answer passes the synthetic screen."""

    def __init__(self, svc: Service, *, recording: Optional[Dict[str, Any]] = None, live: bool = False,
                 host: str = "127.0.0.1", port: Optional[int] = None):
        self.svc = svc
        self.live = bool(live)
        self.calls: List[Tuple[str, str]] = []
        #  G68: each answer's status and shape (field names and value kinds only, never a value: shapes.shape_of),
        #  read by the Owner's live run to compare against the recording
        self.shapes: List[Tuple[str, str, int, Dict[str, List[str]]]] = []
        if self.live:
            why = live_refusal(svc, host)
            if why:
                raise Refused(why, 403)
            self.host, self.port, self.replay = str(host), int(port or svc.port), None
        else:
            if recording is None:
                raise Refused("a recorded client is given its recording")
            if recording.get("service") != svc.name:
                raise Refused("a recording of another service is refused")
            self.replay = R.Replay(recording)

    def get(self, path: str, query: Any = None) -> Any:
        why = endpoint_refusal(self.svc, "GET", path)
        if why:
            raise Refused(why, 403)
        self.calls.append(("GET", path))
        if self.live:
            why = live_refusal(self.svc, self.host)           # read again at every call: a switch turned off stops it
            if why:
                raise Refused(why, 403)
            status, body = _live(self.svc, self.host, self.port, "GET", path, query)
        else:
            status, body = self.replay.request("GET", path, query)
        return self._answer("GET", path, status, body)

    def _answer(self, method: str, path: str, status: Any, body: Any) -> Any:
        from agentic_core.adapters import shapes as SH
        self.shapes.append((method, path, int(status), SH.shape_of(body)))
        if status != 200:
            raise Refused(f"the service answered {int(status)}", 502)
        why = R.synthetic_refusal(body, self.svc.person_fields, self.svc.company_fields)
        if why:
            raise Refused(f"synthetic data only: the answer holds a person's record ({why}); nothing was kept", 422)
        return body

    def send(self, method: str, path: str, *, body: Any = None, raw: Optional[bytes] = None) -> Any:
        """G60: one body sent to a heavy service's NAMED send endpoint (a JSON POST, or a PUT of bytes): refused for
        any other (method, path) and for G39's services (which name none). Recorded, it is matched by the sha256 of
        what would be sent (nothing is sent anywhere); live, under the same refusals as a read, re-read now."""
        import hashlib
        m, p = str(method), str(path or "")
        for r in self.svc.refused:
            if p == r or p.startswith(r.rstrip("/") + "/") or p.lower().startswith(r.lower()):
                raise Refused(REFUSE_REFUSED.format(path=p[:80], why=self.svc.refused_why), 403)
        if m not in SEND_METHODS or (m, p) not in self.svc.sends:
            raise Refused(REFUSE_PATH.format(method=m[:8], path=p[:80]), 403)
        if (m == "PUT") != (raw is not None) or (m == "POST") != (body is not None):
            raise Refused("a PUT sends a file's bytes and a POST a JSON body", 422)
        data = raw if raw is not None else json.dumps(body, ensure_ascii=False, sort_keys=True,
                                                      separators=(",", ":")).encode("utf-8")
        if len(data) > SEND_BYTES_MOST:
            raise Refused("what would be sent is larger than the kit sends", 413)
        self.calls.append((m, p))
        if self.live:
            why = live_refusal(self.svc, self.host)
            if why:
                raise Refused(why, 403)
            status, ans = _live(self.svc, self.host, self.port, m, p, None, body=body, raw=raw)
        else:
            status, ans = self.replay.request(m, p, [["body_sha256", hashlib.sha256(data).hexdigest()]])
        return self._answer(m, p, status, ans)


def heavy_switches() -> Tuple[str, ...]:
    return tuple(s.switch for s in HEAVY_SERVICES.values()) + tuple(w.switch for w in WORKERS.values())


def row(svc: Service) -> Dict[str, Any]:
    """The service as the capability register reads it (one row per service, kind outside_service)."""
    return {"service": svc.name, "product": svc.product, "kind": svc.kind, "licence": svc.licence,
            "licence_boundary": LICENCE_BOUNDARY, "switch": svc.switch, "switch_default": "off",
            "brief": svc.brief, "transport": "HTTP on a loopback address only; recorded fixtures by default",
            "endpoints": [f"{m} {p}" for m, p in svc.allowed], "refused_paths": list(svc.refused),
            "data_class": DATA_CLASS, "basis": svc.basis, "verified": R.NOT_VERIFIED}
