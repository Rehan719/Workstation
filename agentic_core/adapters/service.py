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
                 ("GET", "/api/resource/GL Entry"), ("GET", "/api/method/frappe.desk.query_report.run")),
        refused=("/api/method/frappe.client.delete", "/api/method/run_doc_method", "/api/method/frappe.desk.form.save"),
        refused_why="a write or a server-side method call: the adapter only reads",
        person_fields=(), company_fields=("company_name", "company", "customer_name"),
        recording="integration_tests/fixtures/services/erpnext.json",
        notes=("a synthetic company only", "the native ledger is the incumbent"),
        credential_env="SERVICE_ERPNEXT_TOKEN", credential_form="token"),
}


def get(name: str) -> Service:
    if name not in SERVICES:
        raise Refused("no such separate service", 404)
    return SERVICES[name]


def switches() -> Tuple[str, ...]:
    return tuple(s.switch for s in SERVICES.values())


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
          body: Optional[Any] = None) -> Tuple[int, Any]:
    """One live request: GET for the adapters, POST (body JSON) for the made-up-record loader only."""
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
    if method not in ("GET", "POST") or (method == "GET") != (body is None):
        raise Refused("a live request is a GET, or the loader's POST with a body", 422)
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method, headers={"Accept": "application/json"})
    if data is not None:
        req.add_header("Content-Type", "application/json")
    req.add_unredirected_header("Authorization", _authorization(svc, host, url))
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
        from agentic_core.adapters import shapes as SH
        self.shapes.append(("GET", path, int(status), SH.shape_of(body)))
        if status != 200:
            raise Refused(f"the service answered {int(status)}", 502)
        why = R.synthetic_refusal(body, self.svc.person_fields, self.svc.company_fields)
        if why:
            raise Refused(f"synthetic data only: the answer holds a person's record ({why}); nothing was kept", 422)
        return body


def row(svc: Service) -> Dict[str, Any]:
    """The service as the capability register reads it (one row per service, kind outside_service)."""
    return {"service": svc.name, "product": svc.product, "kind": svc.kind, "licence": svc.licence,
            "licence_boundary": LICENCE_BOUNDARY, "switch": svc.switch, "switch_default": "off",
            "brief": svc.brief, "transport": "HTTP on a loopback address only; recorded fixtures by default",
            "endpoints": [f"{m} {p}" for m, p in svc.allowed], "refused_paths": list(svc.refused),
            "data_class": DATA_CLASS, "basis": svc.basis, "verified": R.NOT_VERIFIED}
