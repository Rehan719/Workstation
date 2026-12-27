"""
Workstation MVP — lean FastAPI application.

Mounts only the spine routers needed for the commercial MVP flow:
  AI CEO → Realm/Domain → Project → Product → Deliverable

Run with:
  uvicorn agentic_core.app_mvp:app --reload --port 8000

All 80+ versioned routers in main.py remain untouched.
"""
from __future__ import annotations

import asyncio
import logging
import os

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("workstation.mvp")
from agentic_core import access_log as _access_log; _access_log.install()  # noqa: E402,E702 - W1746: no full address or query in the request log
#  W3012 (P15.13): a worker-only library (locks/worker/) is refused if anything in this process imports it
from agentic_core.lab import ext_runner as _ext3012; _ext3012.install_refusal()  # noqa: E402,E702
from agentic_core import made_files  # noqa: E402 - FU-3801: a run whose asker has ended is refused in words

from agentic_core.config import settings
# W746 - imported at boot, so the one host observation opens its first sampling window with the process
from agentic_core.organism import host_observation as _host_obs  # noqa: E402

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Workstation",
    description="AI-Mediated Workspace — Commercial MVP",
    version="1.0.0",
)

#  W1712 (FU-1855) - with CORS_ORIGINS unset or empty, only the local origins (localhost, 127.0.0.1, [::1], any port)
#  may read the answers, never '*'; an explicit list is read as before (request_guard.cors_arguments)
from agentic_core.request_guard import cors_arguments as _cors_arguments  # noqa: E402
app.add_middleware(
    CORSMiddleware,
    **_cors_arguments(settings.cors_origins),
)


# W437 — a 422 must SURVIVE the input that caused it. FastAPI's default validation-error body
# echoes the offending input, and a NaN/inf input (rejected by an allow_inf_nan=False field —
# rigor/transduce/quorum) is not JSON-compliant, so the honest refusal itself 500'd in
# serialization. Non-finite floats (and anything else exotic) are stringified in the error body.
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
import math as _math  # noqa: E402


def _json_safe(o):
    if isinstance(o, float) and not _math.isfinite(o):
        return repr(o)
    if isinstance(o, dict):
        return {k: _json_safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_json_safe(x) for x in o]
    if isinstance(o, (str, int, bool)) or o is None:
        return o
    return repr(o)


@app.exception_handler(RequestValidationError)
async def _validation_error_survives_its_input(request, exc):
    return JSONResponse(status_code=422, content={"detail": _json_safe(exc.errors())})


@app.exception_handler(made_files.Ended)
async def _asked_by_an_account_that_has_ended(request, exc):
    """FU-3801 - a run whose asker was erased while it ran: nothing was kept, and that is a refusal and no failure."""
    return JSONResponse(status_code=401, headers={"WWW-Authenticate": "Bearer"},
                        content={"detail": "This account has ended, so nothing of this request was kept."})


# W583 (P3.25, OWNER ruling 2026-09-27) — WHAT THE PLATFORM RECORDS WHEN IT FAILS.
# Until now the handler above was the ONLY one, so an uncaught exception on any route left no record
# anywhere: 13 record_outcome call sites, a hash-chained UEG across 11 modules, psutil vitals in 8 — and
# nothing at all about a 500. The record belongs in the ledger this platform already keeps, which is also
# why the ruling's other half (wiring the OTLP SDK) is not part of this: OTLP still has nowhere to export
# to, so it would move the gap rather than close it.
#
# IT DOES NOT SWALLOW. The caller still receives a 500; recording a failure is not resolving one.
# IT DOES NOT INVENT A CAUSE. It knows the route, the method, the exception CLASS and the time. It does
# not know why, and it says so — `cause_established: False` — because a class name is not a diagnosis and
# a record that guessed would be worse than none.
# IT DOES NOT RAISE. The response is built BEFORE anything is recorded, and every recording step is
# best-effort, so a failure to record a failure can never replace the error the caller came for.
@app.exception_handler(Exception)
async def _unhandled_failure_is_recorded(request, exc):
    import time as _t583
    _route = getattr(getattr(request, "url", None), "path", None) or "(unknown)"
    _method = getattr(request, "method", None) or "(unknown)"
    _cls = exc.__class__.__name__
    _at = _t583.strftime("%Y-%m-%dT%H:%M:%SZ", _t583.gmtime())
    #  the response FIRST: whatever happens below, the caller gets this
    _response = JSONResponse(
        status_code=500,
        content={**({"help_first": exc.help_first} if getattr(exc, "help_first", None) else {}),    # G190 review 2
                 "detail": f"{_method} {_route} failed with {_cls}. The failure is recorded; the cause "
                           f"is not established.",
                 "failure_class": _cls, "route": _route, "cause_established": False}  # W583 — no `recorded_at` here. The ledger row carries created_at and /operations/failures
    #  exposes it per row; a third copy in the error body reached no reader and two fields holding one
    #  fact is how they drift apart.
    )
    try:
        from agentic_core.api.operational_excellence import record_outcome
        record_outcome("route_failure", _route, served_by="platform", success=False,
                       quality_gate=None, ref=f"{_method} {_cls}")
        #  W2107 (merged round G06) - an incident's event, by the route GROUP (never the path: no path parameter)
        __import__("agentic_core.ops.intake", fromlist=["note"]).note(
            "route_failure", __import__("agentic_core.ops.observations", fromlist=["route_group"])
            .route_group(request.scope), _cls)
    except Exception:                 # noqa: BLE001 — a failure to record is never a failure to respond
        pass
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "platform.route_failure", "route": _route, "method": _method,
                         "failure_class": _cls, "at": _at,
                         "basis": "an unhandled exception reached the application boundary; the class and "
                                  "the route are recorded and the cause is NOT established"})
    except Exception:                 # noqa: BLE001
        pass
    #  W2103 (P8.4) - the request's id on the 500 too (this handler answers outside the middleware that sets it on
    #  every other answer); the outcome row and the chain's line above carry the same id
    try:
        from agentic_core.ops.observations import current_request_id as _rid2103
        if _rid2103():
            _response.headers["X-Request-Id"] = _rid2103()
    except Exception:                 # noqa: BLE001
        pass
    return _response


# W554 (P2.11) — THE HORIZON SEAM'S FIRST HALF: a middleware in front of the six domain routes that
# OBSERVES AND RECORDS AND DOES NOT GATE. It takes no decision about the request, changes no response and
# adds no header: the request is served exactly as it would be with this function absent. That is the
# whole design and the reason it could be built without an Owner decision — a membrane that GATED on the
# kernel's own verdict would refuse every request this platform serves, because nothing compresses here
# and an uncompressed request of unknown domain fails closed. See agentic_core/horizon/membrane.py.
#
# IT OBSERVES THE METHOD AND PATH, NEVER THE BODY. Reading the body would mean consuming the request
# stream and replaying it — a correctness risk — for data nobody needs, and a domain request body may hold
# someone's medical note or legal matter. The record says the body was not read.
#
# AND IT OBSERVES AFTER THE HANDLER, IN A `finally`. Observing first recorded a 405 Method Not Allowed as
# a law-domain request — measured, not imagined — and the row was indistinguishable from one the platform
# served. The status is now part of the observation, so a request that reached no handler is not counted
# as domain activity; the `finally` is what keeps a handler that RAISED observed, which is the case
# P2.11's body most wants in this store ("a request, a run failure or an Owner note").
@app.middleware("http")
async def _horizon_observe(request, call_next):
    import time as _t
    #  P3.6 clause (2) — THE REQUEST'S LANGUAGE, CAPTURED HERE because this is the only layer that sees
    #  the headers for every route without each one declaring a field. DomainTool sends Accept-Language
    #  from the reader's saved preference; `ai_text` reads it at the single seam all six domain tools
    #  call, and the output carries a label when it is not delivered in that language. A body field would
    #  have meant adding `language` to six Pydantic models, since an undeclared field is dropped.
    try:
        from agentic_core.api._ai_provenance import set_request_language
        set_request_language((request.headers.get("accept-language") or "").split(",")[0])
    except Exception:          # noqa: BLE001 - a missing header must never fail a request
        pass
    #  W1956 (P6.18) - the request's scope, so a block of the Qur'an Arabic gate is logged under its route's template
    try:
        from agentic_core.ai import quran_arabic_gate as _qag1956
        _qag1956.set_request_scope(request.scope)
    except Exception:          # noqa: BLE001 - never fails a request
        pass
    #  W619 (FU-501) — the authenticated caller, resolved from the bearer token this layer already sees, so the
    #  domain tools (which declare no user dependency) apply THAT person's own profile. Resolution never fails a
    #  request and never grants anything: an unresolvable token leaves no user, and the route's own auth
    #  dependency, where it has one, still decides access.
    try:
        from agentic_core.api._ai_provenance import set_request_account, set_request_user
        set_request_user("")
        _authz = request.headers.get("authorization") or ""
        if _authz.lower().startswith("bearer "):
            from agentic_core.auth.core import auth_enabled as _ae619, _decode_token as _dt619, _get_user as _gu619
            from agentic_core.auth.core import _same_account as _same619
            from agentic_core.auth.core import _sign_in_ended as _ended1503     # W1503 - an ended sign-in sets none
            if _ae619():
                _tok619 = _authz.split(" ", 1)[1].strip()
                #  W683 - an issued key is resolved by the same function the route's own dependency uses, so a
                #  key-holder's profile is applied here exactly as a token-holder's is
                from agentic_core.auth.core import API_KEY_MARK as _km683, _user_for_api_key as _uk683
                if _tok619.startswith(_km683):
                    _u = _uk683(_tok619)
                else:
                    #  W1198b - only an access token issued to the account the name now holds sets a user
                    _pl = _dt619(_tok619) or {}
                    _sub = _pl.get("sub")
                    _u = _gu619(_sub) if _sub else None
                    if _u and (_pl.get("type") != "access" or not _same619(_pl, _u) or _ended1503(_pl, _u)):
                        _u = None
                if _u and _u.get("username"):
                    set_request_user(_u["username"])
                    set_request_account(_u.get("user_id"))           # G186 (FU-3517)
    except Exception:          # noqa: BLE001 - an invalid token is the route's 401 to give, not this layer's
        pass
    _status, _raised = None, None
    # W558 (P2.15) — the clock is here because this is the only layer that brackets the handler. A
    # monotonic clock, not a wall clock, so a system time change cannot produce a negative duration.
    _t0 = _t.monotonic()
    try:
        _response = await call_next(request)
        _status = getattr(_response, "status_code", None)
        #  W631 (FU-559) - NO APP-WIDE CONSTITUTIONAL GATE EXISTS, and every response says so. A gate is applied
        #  only by the routes that call it, and those carry their own governance_checkpoint in the body; this
        #  header tells any caller of any other route that it was not gated. Building a global gate is an
        #  architecture decision for the Owner (the transformation invariant row already reports it NOT held).
        try:
            _response.headers["X-Workstation-GaaS"] = ("route-level only: no app-wide gate - a response is gated "
                                                       "only if its body carries a governance_checkpoint")
        except Exception:     # noqa: BLE001 - a header must never fail a response
            pass
        return _response
    except Exception as _exc:         # noqa: BLE001 — observed, then re-raised unchanged
        _raised = _exc.__class__.__name__
        raise
    finally:
        try:
            from agentic_core.horizon import membrane as _membrane
            #  FU-3826 - the route's own words: an id or a word typed into the address is nobody's to keep here
            _at = getattr(request.scope.get("route"), "path", None) or "/".join(request.url.path.split("/")[:4])
            _membrane.observe_request(request.method, _at,
                                      status=_status, raised=_raised,
                                      wall_ms=round((_t.monotonic() - _t0) * 1000, 3))
        except Exception:             # noqa: BLE001 — a failure to OBSERVE is never a failure to SERVE
            pass                      # (membrane._record counts its own failures; this guards the import)


#  W2114 review 2 of G06 - THE ERASURE HOLD: while the erasure journal's replay has not finished whole (a restore
#  between its swap and its replay, a journal line that is not whole, an erasure that stopped), nothing is served: every
#  request but the liveness check is answered 503 and every stream socket is closed, so a person a restore brought back
#  is never served. Fails closed: a hold that cannot be read is a hold (agentic_core/auth/erase_person.py held()).
class _ErasureHold2114:
    LIVENESS = ("/health", "/api/v1/health")

    def __init__(self, app_):
        self.app = app_

    async def __call__(self, scope, receive, send):
        if scope.get("type") in ("http", "websocket") and scope.get("path") not in self.LIVENESS:
            try:
                from agentic_core.auth import erase_person as _ep_hold
                if _ep_hold.shut_moved():        # review 2 of G193: a store that was shut has changed, so it is looked through first
                    from starlette.concurrency import run_in_threadpool as _pool193
                    await _pool193(_ep_hold.look_again)
                why = _ep_hold.held()
            except Exception:         # noqa: BLE001 - the hold cannot be asked: held (fail closed)
                why = "held: whether the erasure journal's replay finished could not be read"
            if why:
                if scope["type"] == "websocket":
                    await send({"type": "websocket.close", "code": 1013})
                    return
                await JSONResponse(status_code=503, content={"detail": why})(scope, receive, send)
                return
        await self.app(scope, receive, send)


app.add_middleware(_ErasureHold2114)


#  G181 (FU-3771) - THE PERSON'S OWN TICK, PER REQUEST (OWNER RULING 2026-12-27): opens each request's own record of whether
#  it carries the tick that lets words a person typed go to an outside model, and closes it with the answer. It refuses no
#  request. Inside the queue below, so a request the platform was too busy to start has not used its tick
#  (agentic_core/ai/persons_mark.py).
from agentic_core.ai.persons_mark import PersonsMark as _PersonsMark181  # noqa: E402
app.add_middleware(_PersonsMark181)
#  G190 (FU-3610) - HELP FIRST: the words of every request are read for distress or danger before its route runs, and the
#  platform's reviewed help is put first in the answer (one place: agentic_core/help_first.py). Inside the bounded queue, so
#  no body is read past its limits; outside every route, so no door can be mounted without it. It keeps nothing.
from agentic_core.help_first import HelpFirst as _HelpFirst3610  # noqa: E402
app.add_middleware(_HelpFirst3610)


#  G155 (FU-3436) - THE BOUNDED QUEUE: past its limits (one place, with their basis: agentic_core/overload.py) a caller is
#  told the platform is busy, 503 with Retry-After, and nothing of the request is started. Getting help, signing out, the
#  stops, the health checks and the pages are always answered. Inside the two observers below, so a refusal has its
#  request id and is counted; outside the erasure hold, whose own 503 holds whatever is in hand.
from agentic_core.overload import Overload as _Overload8750  # noqa: E402
app.add_middleware(_Overload8750)


#  W2103 (P8.4) - THE REQUEST ID AND THE ROUTE LATENCY: two pure ASGI layers that observe and decide nothing. The first
#  mints an id per request (never a client's), sets X-Request-Id and keeps the id for the outcome ledger's route_failure
#  row and both audit chains; the second counts each answer per route group (no path, no person) with its time and the
#  refusals, for the next observation. Each fails open: a failure to observe never fails a request. Added before the
#  request guard, so the guard stays the outermost layer (agentic_core/ops/observations.py)
from agentic_core.ops.observations import LatencyMiddleware as _Latency2103  # noqa: E402
from agentic_core.ops.observations import RequestIdMiddleware as _RequestId2103  # noqa: E402
app.add_middleware(_Latency2103)
app.add_middleware(_RequestId2103)


#  W1202 (FU-1835) - THE REQUEST GUARD, THE OUTERMOST LAYER. Added after the CORS middleware and after
#  _horizon_observe, so it runs before both: Starlette runs the layer added last first. It acts only where the
#  release machine's startup script names the page origins it serves (WORKSTATION_PAGE_ORIGINS, read at each
#  request), and is off everywhere else, the Owner's own machine and the test suite included. There it refuses a
#  host name other than the machine's own, and a write or a stream socket from a page of another origin. A request
#  it refuses reaches neither CORS nor the membrane, so the membrane does not observe it (agentic_core/request_guard.py).
from agentic_core.request_guard import OriginHostGuard as _OriginHostGuard  # noqa: E402
app.add_middleware(_OriginHostGuard)


#  W3100 (FN1) - THE BODY CAP, OUTERMOST OF ALL (added last, so it runs first, before the request guard). FastAPI
#  parsed a multipart form, spooling its file to disk with no limit, before any dependency asked who the caller was:
#  anyone, sign-in on, could fill the disk on every upload route. Every body is now counted as it arrives and refused
#  with 413 past its route's cap (one table, agentic_core/body_cap.py; 1 MiB for a route without a row).
from agentic_core.body_cap import BodyCap as _BodyCap3100  # noqa: E402
app.add_middleware(_BodyCap3100)


#  W2801 (V02; P13.1, P13.5's gate B) - THE SANDBOX-ONLY REQUEST LOG. Only where the tester-sandbox variable is set
#  (auth/testers.py SANDBOX_VARIABLE, the one file that names it), and then only when it names a real tester sandbox
#  (agentic_core/sandbox_request_log.py), one outermost layer appends each request's route template, method, status and
#  time to a file in that sandbox folder, outside the code copy. Unset, nothing is imported or added and the app is
#  built as before.
from agentic_core.auth.testers import SANDBOX_VARIABLE as _SANDBOX_VARIABLE2801  # noqa: E402
if os.environ.get(_SANDBOX_VARIABLE2801):
    from agentic_core import sandbox_request_log as _srl2801  # noqa: E402
    _srl2801.mount(app)


#  W683 - the caller dependency, imported BEFORE the first mount so every router below can be mounted behind it.
#  (The later imports of the same names are kept: they are the same objects.)
from fastapi import Depends as _Depends
from agentic_core.auth.core import get_current_user as _get_current_user

# ── MVP spine routers ─────────────────────────────────────────────────────────

# 1. Projects (concept → commercialise lifecycle, SSE streaming, governance)
from agentic_core.projects import api as projects_api
app.include_router(projects_api.router, prefix="/api/v1", dependencies=[_Depends(_get_current_user)])

# 2. AI CEO chat (SSE streaming chat)
from agentic_core.api.v138 import ceo as ceo_v138
app.include_router(ceo_v138.router, prefix="/api/v138", dependencies=[_Depends(_get_current_user)])

# 3. CEO generate-blueprint (real AI call → deliverable)
from agentic_core.api.v290 import ceo_generate
app.include_router(ceo_generate.router, prefix="/api/v290", dependencies=[_Depends(_get_current_user)])

# 4. C-Suite metrics - W807 (FU-856): ARCHIVED (_archive/agentic_core/api/csuite.py). Two routes outside the versioned
#    API that no page read; the CFO figure was a fixed demo user's token balance, and the host figures are the
#    organism vitals' own.

# 5. Synthesis (upload → AI → download)
from agentic_core.synthesis import api as synthesis_api
app.include_router(synthesis_api.router, prefix="/api/v1", dependencies=[_Depends(_get_current_user)])

# 6. Avatars / biometrics / status
from agentic_core.avatars import api as avatar_api
app.include_router(avatar_api.router, prefix="/api/v1", dependencies=[_Depends(_get_current_user)])

# 7. Ingestion (file upload pipeline)
from agentic_core.ingestion import api as ingestion_api
app.include_router(ingestion_api.router, prefix="/api/v1", dependencies=[_Depends(_get_current_user)])

# 8. Products (Reactor/Factory/Incubator/Intelligence — all real AI execution)
from agentic_core.api import products as products_api
app.include_router(products_api.router, dependencies=[_Depends(_get_current_user)])

# 9. Marketplace (real listings + WST purchase)
from agentic_core.api import marketplace as marketplace_api
app.include_router(marketplace_api.router, dependencies=[_Depends(_get_current_user)])

# 10. BTO Catalog + Configurator
from agentic_core.catalog import api as catalog_api, bto as bto_api
app.include_router(catalog_api.router, prefix="/api/v1", dependencies=[_Depends(_get_current_user)])
app.include_router(bto_api.router, prefix="/api/v1", dependencies=[_Depends(_get_current_user)])

# 10. Entrepreneur / Business Plan Wizard (v310)
from agentic_core.api.v310 import business as business_api
app.include_router(business_api.router, prefix="/api/v310", dependencies=[_Depends(_get_current_user)])

# 11. Sovereign Realms registry (persist + discover from project store)
from agentic_core.api.v290.realms import router as realms_router
app.include_router(realms_router, prefix="/api", dependencies=[_Depends(_get_current_user)])

# 12. Generic AI query (real gateway call — used by Solutions Platform and CEO assistant)
from agentic_core.api import ai_query as ai_query_api
app.include_router(ai_query_api.router, prefix="/api", dependencies=[_Depends(_get_current_user)])

# 13. (W669, Owner ruling 2026-10-11) The council judiciary route is ARCHIVED, a reversible move to
#     _archive/agentic_core/api/. No page called it and the pages say no council exists.

# 13b. Scholar review (W669, FU-693) - the roster, the queue and the attested decision
from agentic_core.api import scholar_review as scholar_review_api
app.include_router(scholar_review_api.router, dependencies=[_Depends(_get_current_user)])

# 14. Treaties (in-memory treaty creation/signing — Treaty Studio frontend calls /api/v250/treaties/*)
from agentic_core.api.v250 import treaties as treaties_api
app.include_router(treaties_api.router, prefix="/api/v250", dependencies=[_Depends(_get_current_user)])

# 15. Civilization Intelligence (real assistant query via gateway)
from agentic_core.api.v260 import intelligence as civilization_api
app.include_router(civilization_api.router, prefix="/api", dependencies=[_Depends(_get_current_user)])

# 16. DAO/Governance — v310 (proposals, voting, treasury) — called by DAODashboard
from agentic_core.api.v310 import governance as governance_v310
app.include_router(governance_v310.router, prefix="/api/v310", dependencies=[_Depends(_get_current_user)])

# 17. Payments / WST wallet — v310 — called by Wallet and Commerce flows
from agentic_core.api.v310 import payments as payments_v310
app.include_router(payments_v310.router, prefix="/api/v310", dependencies=[_Depends(_get_current_user)])

# 18. Creator Fund — v310 — epoch synthesis + grants
from agentic_core.api.v310 import fund as fund_v310
app.include_router(fund_v310.router, prefix="/api/v310", dependencies=[_Depends(_get_current_user)])

# 19. (W793, FU-984 R5[6]) the v280 gamification router is ARCHIVED (_archive/agentic_core/api/v280/): a stub
#     whose only caller was the archived gamificationStore.ts behind PlayfulEffectsManager. The Quran platform's own
#     persisted awards live at /api/v1/qep/gamification and are untouched.

# 20. Evolution proposals (v191) — called by Proposals + EvolutionDashboard pages
from agentic_core.api.v191 import evolution as evolution_v191
app.include_router(evolution_v191.router, prefix="/api/v191", dependencies=[_Depends(_get_current_user)])

# 21. Contribute / voting (v200) — called by Proposals page vote action
from agentic_core.api.v200 import contribute as contribute_v200
app.include_router(contribute_v200.router, prefix="/api/v200", dependencies=[_Depends(_get_current_user)])

# 22. Career / Employment domain (Application Studio, job search, doc generation)
from agentic_core.api import career as career_api
app.include_router(career_api.router, dependencies=[_Depends(_get_current_user)])

# 23. Law domain (contract analysis, legal document factory)
from agentic_core.api import law as law_api
app.include_router(law_api.router, dependencies=[_Depends(_get_current_user)])

#  P5.18 (W1080) - the enterprise's own agreements: parties and agreement records, kept only for a signed-in person
from agentic_core.api import agreements as agreements_api
app.include_router(agreements_api.router, dependencies=[_Depends(_get_current_user)])
#  P5.19 (W1082) - physical assets as records and evidence, held under an agreement record; nothing is controlled
from agentic_core.api import assets as assets_api
app.include_router(assets_api.router, dependencies=[_Depends(_get_current_user)])
#  P5.18 clause 3 (W1085) - the one list of what waits on a person
from agentic_core.api import waiting as waiting_api
app.include_router(waiting_api.router, dependencies=[_Depends(_get_current_user)])

#  the registers a reader can check: the sources this platform names, and what a person can do here
from agentic_core.api import registers as registers_api
app.include_router(registers_api.router)

# 24. Science domain (research synthesis, hypothesis generation, literature review)
from agentic_core.api import science as science_api
app.include_router(science_api.router, dependencies=[_Depends(_get_current_user)])

# 25. Education domain (curriculum design, lesson plans, assessments)
from agentic_core.api import education as education_api
app.include_router(education_api.router, dependencies=[_Depends(_get_current_user)])

# 26. Care domain (care plans, risk assessment, clinical handover)
from agentic_core.api import care as care_api
app.include_router(care_api.router, dependencies=[_Depends(_get_current_user)])

# ── Agent Collaboration Hub + additional routers ──────────────────────────────

# 27. Agent Collaboration Hub (SSE message bus, handoffs, agent registry)
#     data/agent_messages/, data/handoffs/, data/agent_registry/ must exist
from agentic_core.api import agent_hub
app.include_router(agent_hub.router, prefix="/api/v1", dependencies=[_Depends(_get_current_user)])

# 28. AI Orchestration (multi-agent CEO delegation)
from agentic_core.api import ai_orchestration
app.include_router(ai_orchestration.router, prefix="/api", dependencies=[_Depends(_get_current_user)])

# 29. Partnerships / Diplomatic Corps
from agentic_core.api import partnerships
app.include_router(partnerships.router, prefix="/api", dependencies=[_Depends(_get_current_user)])

# 30. QEP Analytics (Quran Education Platform analytics)
from agentic_core.api import qep_analytics
app.include_router(qep_analytics.router, prefix="/api", dependencies=[_Depends(_get_current_user)])

# 31. Tool Ecosystem (tool discovery and invocation)
from agentic_core.api import tools as tools_api
app.include_router(tools_api.router, prefix="/api", dependencies=[_Depends(_get_current_user)])

# 32. (W793, FU-984 R5[6]) the Cross-Platform Bridge (wearable, voice, AR scaffolding) is ARCHIVED
#     (_archive/agentic_core/api/cross_platform.py): stubs nothing in the product called.

# 33. Religion domain (fiqh research, the Quran's text by its numbers, halal review, interfaith)
from agentic_core.api import religion as religion_api
app.include_router(religion_api.router, dependencies=[_Depends(_get_current_user)])

# 34. Human Synthesis Studio + VSB entity spawning (concept → commercialisation cascade)
from agentic_core.api import synthesis_studio
app.include_router(synthesis_studio.router, dependencies=[_Depends(_get_current_user)])

# 35. AI Agent Swarm Orchestration (CEO → C-Suite → CoE delegation)
# W505 (P2.6, FU-005) — THE FIRST ROUTER PERIMETER. This router carried no dependency and swarm.py has no
# `Depends` of its own, so with AUTH_ENABLED on, the org cascade, CEO delegation, catalogue curation and the
# run histories were callable by anyone. `get_current_user` returns None when auth is DISABLED, so this is
# inert in single-user mode and nothing about today's behaviour changes; with auth on it requires a valid
# token. Authentication is not owner scoping: P2.6 also asks for per-route scoping of the run histories and
# the catalogue, which is the larger half and is recorded in the item's criteria, not claimed here.
from fastapi import Depends as _Depends
from agentic_core.auth.core import get_current_user as _get_current_user
# W505 (P2.6) — the ADMIN perimeter for the routers that govern the PLATFORM rather than one tenant's
# records. require_admin returns a synthetic admin when auth is disabled, so every use is inert in
# single-user mode and becomes real the moment auth is enabled.
from agentic_core.auth.core import require_admin as _require_admin
from agentic_core.api import swarm as swarm_api
app.include_router(swarm_api.router, dependencies=[_Depends(_get_current_user)])

# 36. Digital Twin & Simulation (AI model generation + scenario simulation)
from agentic_core.api import digital_twin as twin_api
app.include_router(twin_api.router, dependencies=[_Depends(_get_current_user)])

# 37. IDBO Self-Healing (circuit breaker status + healing log)
from agentic_core.organism import self_healing as self_healing_api
app.include_router(self_healing_api.router, dependencies=[_Depends(_get_current_user)])

# 38. Management Systems (QMS/BMS/DCS/Audit/Risk Register — ISO 9001-aligned)
from agentic_core.api import management_systems as mgmt_api
app.include_router(mgmt_api.router, dependencies=[_Depends(_get_current_user)])

# 39. Capital Fund + VSB Marketplace
from agentic_core.api import capital_fund as fund_api
app.include_router(fund_api.router, dependencies=[_Depends(_get_current_user)])

# 40. VSB Full Spawn Pipeline (Cascade → MJM → Genomic Registry → Agent Swarm)
from agentic_core.api import vsb as vsb_api
app.include_router(vsb_api.router, dependencies=[_Depends(_get_current_user)])
#  merged round G56 (W1926, P6.15) - AN ENTITY'S CUSTOMERS, under the entity routes' prefix (/api/v1/vsb/{vsb_id}/
#  customers), mounted here as every router is: the entity's own records, request queue and the ratings customers
#  gave (agentic_core/customers/); a second entity reads none of them
from agentic_core.customers import api as customers_api
app.include_router(customers_api.router, prefix="/api/v1/vsb", dependencies=[_Depends(_get_current_user)])

# 41. Nine Cognitive Engines + MJM HTTP surface
from agentic_core.api import cognitive as cognitive_api
app.include_router(cognitive_api.router, dependencies=[_Depends(_get_current_user)])
from agentic_core.api import attestation as attestation_api
app.include_router(attestation_api.router, dependencies=[_Depends(_get_current_user)])

# 42. Business Development Process + Scientific Process Intelligence Engines
from agentic_core.api import intelligence as intelligence_api
app.include_router(intelligence_api.router, dependencies=[_Depends(_get_current_user)])

# 43. Auth (JWT + API key — single-user by default, multi-user with AUTH_ENABLED=true)
from agentic_core.auth import core as auth_api
app.include_router(auth_api.router)
#  W1671 (P4.1) - the invite flow: an administrator's invitation, which asks who is calling through require_admin, and
#  the public route the page an invitation's link opens sets the person's own password with (agentic_core/auth/invite.py)
from agentic_core.auth import invite as invite_api
app.include_router(invite_api.router)
#  W1900 (P6.1 clause 1) - a second factor at sign-in: enrolment, the code step and its verify route (agentic_core/auth/second_factor.py)
from agentic_core.auth import second_factor as second_factor_api
app.include_router(second_factor_api.build_router())
#  W1900 (P6.2 clause 1) - the Quran platform's admin console: accounts and roles, a reversible suspension, the platform's
#  settings and the audit history of every administrator's act (agentic_core/api/qep_admin.py)
from agentic_core.api import qep_admin as qep_admin_api
app.include_router(qep_admin_api.router)
#  G46 (P6.1 clause 2, W1900's unbuilt half) - sign-in with an outside identity provider, held (H10) and off
#  (OUTSIDE_SIGNIN_ENABLED): agentic_core/auth/outside_signin.py
from agentic_core.auth import outside_signin as outside_signin_api
app.include_router(outside_signin_api.router)
#  merged round G58 (FU-2424, the Owner's decision C2): a record that is no one's, offered back by an administrator with
#  a recorded reason and bound only on the person's own confirmation (agentic_core/auth/record_returns.py)
from agentic_core.auth import record_returns as record_returns_api
app.include_router(record_returns_api.router)
#  G46 (W1901, P6.1 clauses 3-4) - the teacher's own view and an institution's own space (held: H28, H55)
from agentic_core.api import qep_identity as qep_identity_api
app.include_router(qep_identity_api.router)
#  G46 (W1922, P6.12) - launch from an institution's learning platform, launch only, held (H19) and off
from agentic_core.integrations import lti_launch as lti_launch_api
app.include_router(lti_launch_api.router)
#  G48 (W1902 + X11, W1904; P6.2 clauses 2 and 5) - moderation by named people with the flag-only assist's door, a child's
#  tell-someone report, and the volunteer translator workflow (held: H58, H60): agentic_core/api/qep_moderation.py
from agentic_core.api import qep_moderation as qep_moderation_api
app.include_router(qep_moderation_api.router)
app.include_router(qep_moderation_api.child_router)
app.include_router(qep_moderation_api.translations_router)
#  G51 (W1914, W1915; P6.7) - boards, events and Ask a Scholar by people (held: H64, H65, H14):
#  agentic_core/api/qep_community.py
from agentic_core.api import qep_community as qep_community_api
app.include_router(qep_community_api.router)
#  G52 (W1916, W1917; P6.8 clauses 1-3) - live teaching sessions on the shared live core, held (H15; inside H28)
from agentic_core.api import qep_teaching as qep_teaching_api
app.include_router(qep_teaching_api.router)
#  G56 (W1921, P6.11) - QEP's own books as a trust: its published books, its governance records (held: H18, H20),
#  the Owner's spends a person approves, and X13's real-money rail built and held (H25): agentic_core/economy/qep_trust.py
from agentic_core.economy import qep_trust as qep_trust_api
app.include_router(qep_trust_api.router)
#  G70 (FU-2921, P6.11) - approved, purpose-named grants and charges between QEP's trust and the Workstation, posted in
#  both books (held: H18): agentic_core/economy/qep_movements.py
from agentic_core.economy import qep_movements as qep_movements_api
app.include_router(qep_movements_api.router)

# 44. QEP — Quran Education Platform (Hifz SM-2 + Tajweed + Gamification)
from agentic_core.religious_domain import api as qep_api
app.include_router(qep_api.router)
#  W943 (P5.21) - the children's tools: every route under one prefix, held by the gate until sign-in is on and a
#  scholar on the roster has approved the current pack
from agentic_core.api import qep_children as qep_children_api
app.include_router(qep_children_api.router, dependencies=[_Depends(_get_current_user)])
#  W1958 (P6.19) - child mode and the guardian's page: a made-up child's review account and its guardian only
from agentic_core.api import child_mode as child_mode_api
app.include_router(child_mode_api.router, dependencies=[_Depends(_get_current_user)])
#  G47 (W1903, P6.2 clause 4) - settings from what an adult states (age band, role, skill, preference), held (H57)
from agentic_core.api import stated_settings as stated_settings_api
app.include_router(stated_settings_api.router, dependencies=[_Depends(_get_current_user)])
#  G55 (W1923, P6.13 clauses 1-2) - Describe in every medium and the AI CEO chat by voice: signed-in, nothing kept
from agentic_core.api import describe as describe_api
app.include_router(describe_api.router, dependencies=[_Depends(_get_current_user)])

# 45. IDBO Nervous System (signal routing, reflex arcs, arousal state)
from agentic_core.organism import nervous as nervous_api
app.include_router(nervous_api.router, dependencies=[_Depends(_get_current_user)])

# 45. IDBO Reconfiguration Engine (runtime feature flags, provider config)
from agentic_core.organism import reconfiguration as reconfig_api
app.include_router(reconfig_api.router, dependencies=[_Depends(_get_current_user)])

# 46. IDBO Genome System (project trait encoding, crossover, mutation)
from agentic_core.organism import genome as genome_api
app.include_router(genome_api.router, dependencies=[_Depends(_require_admin)])   # W505 (P2.6): the entity genome is the platform's own DNA

# 47. Master Organism Status + Homeostasis
from agentic_core.api import organism_status as organism_status_api
app.include_router(organism_status_api.router, dependencies=[_Depends(_require_admin)])   # W505 (P2.6): organism status reports the whole platform's state
# W2001 (P7.4) - the permitted-use and provider-feature registers, read whole and strictly, served to an administrator
from agentic_core.ai import use_register as use_register_api
app.include_router(use_register_api.router, dependencies=[_Depends(_require_admin)])
# W2003 (P7.3) - the money ledger's period and figures, served to an administrator; no route writes the record or ledger
from agentic_core.ai import spend_ledger as spend_ledger_api
app.include_router(spend_ledger_api.router, dependencies=[_Depends(_require_admin)])
# W2002 (P7.2), G83 (FU-2231) - the boot log refuses, once, each former alias of a model setting that is set (never its value)
from agentic_core.ai import model_roles as _model_roles2002
_model_roles2002.log_deprecated_aliases()

# 48. Change Control Agency (arms-length governance for organism changes)
from agentic_core.api import change_control as cca_api
# W505 (P2.6, CORRECTED) — AUTHENTICATED, NOT ADMIN-ONLY. My first cut mounted the whole Change Control
# router behind require_admin because P2.6 names 'CCA' among its routers. The suite caught what that
# breaks: with auth on, a non-admin could no longer SUBMIT a change request, and the arms-length model is
# that ANYONE may propose a change while only an admin DECIDES one. W459 encodes exactly that split, and
# the decision paths already enforce it inside their handlers — review_change refuses a non-admin's
# override, and a ratification requires an admin principal. A blanket perimeter here would have replaced
# a governed intake with an admin-only one, which is a narrower platform, not a safer one.
app.include_router(cca_api.router, dependencies=[_Depends(_get_current_user)])

# 48b. THE DELIVERY METHOD, held by the arms-length agency (W508, P2.10). Mounted beside Change
# Control on purpose: the agency that checks a change against the method also OWNS the method, and the
# method is amended only through a change record. Authenticated, not admin-only, for the same reason
# the CCA is: anyone may PROPOSE a method amendment; only an admin decides one.
from agentic_core.api import method as method_api
app.include_router(method_api.router, prefix="/api/v1", dependencies=[_Depends(_get_current_user)])

# 49. Constitutional GaaS v5 (v16-Omega interceptor + self-tuning breaker + UEG audit log)
from agentic_core.api import constitutional_gaas as gaas_api
app.include_router(gaas_api.router, dependencies=[_Depends(_get_current_user)])

# 50. Frontier Phase 4 — RETIRED (W441). Its five consumer pages (Cosmic/Reality/AR-VR/
# Wearables/Embodiment) were archived to _archive/frontend-pages as "off-vision … not part of
# the Workstation IDBO vision" (see App.tsx); the router outlived them as a mounted, unreached,
# write-capable orphan. The W441 audit (30 findings) found a parallel money surface bypassing
# the economy ledger, an unlocked non-atomic store, a fabricated wss:// render target, and
# organic-source signal injection into the organism feed — so the off-vision ruling was
# extended to the backend: the router now lives at _archive/backend-api/frontier.py and must
# not be re-mounted as-is (its archive header lists the defects to fix first).

# 51. QEP Intelligence (explainability/XAI, translation pipeline, cross-domain adaptation)
from agentic_core.api import qep_intelligence as qep_intel_api
app.include_router(qep_intel_api.router, dependencies=[_Depends(_get_current_user)])

# 52. Genesis — unified Sovereign Journey orchestrator (Concept → Design → Commercialisation)
from agentic_core.api import genesis as genesis_api
app.include_router(genesis_api.router, dependencies=[_Depends(_get_current_user)])

# 53. Sovereign Evolution Office — autonomous self-improvement curated by the VSB org
from agentic_core.api import sovereign_evolution as sov_evo_api
app.include_router(sov_evo_api.router, dependencies=[_Depends(_require_admin)])   # W505 (P2.6): sovereign evolution proposes changes to the platform itself
# W2004 (P7.5) - the commission store: what the loop is asked to do, on what authority, to what testable outcome. Signed
# in, not admin-only: the loop's principals (W2005) move commissions; each route answers only the caller's scope
from agentic_core.api import commissions as commissions_api
app.include_router(commissions_api.router, dependencies=[_Depends(_get_current_user)])

# 54. Resource Fabric — unified reconfigurable/combinable resource catalogue
from agentic_core.api import resource_fabric as resource_fabric_api
app.include_router(resource_fabric_api.router, dependencies=[_Depends(_get_current_user)])
#  W640 (P3.31) — the Instrument Cell: availability, contract, proposal and verification OVER the fabric's own
#  registry. Its paths are two segments under the fabric's prefix, so the fabric's `/{resource_id}` never
#  takes them.
from agentic_core.api import instrument_cell as instrument_cell_api
app.include_router(instrument_cell_api.router, dependencies=[_Depends(_get_current_user)])

# 55. Board of Directors — apex governance; Chief = Owner's digital twin, above the AI CEO
#  W689 - the review cell's records: the one door that writes a review, the administrator's alone
from agentic_core.api import review_cell as review_cell_api
app.include_router(review_cell_api.router, dependencies=[_Depends(_require_admin)])
#  W925 (P5.15, release) - both options where a tool is offered: the tier it has reached, and when a qualified person
#  is warranted. Every signed-in person reads it before using a tool; the records above stay the administrator's
from agentic_core.api import review_options as review_options_api
app.include_router(review_options_api.router, dependencies=[_Depends(_get_current_user)])
#  G81 (FU-2967, P6.20) - the review checklist, answered to the Owner's review accounts only (404 to everyone else)
from agentic_core.api import review_checklist as review_checklist_api
app.include_router(review_checklist_api.router, dependencies=[_Depends(_get_current_user)])
#  W932 (P5.15 clause 6) - an entity's own specialists: a short roster per entity, not a registry of people. Under
#  sign-in only the entity's owner, or an administrator, reaches it
from agentic_core.api import entity_specialists as entity_specialists_api
app.include_router(entity_specialists_api.router, dependencies=[_Depends(_get_current_user)])
#  W939 (P5.2) - a price in WST is recomputed on read from inputs it names, null while any is absent; the cost a
#  deliverable carries is a person's declaration. Owner-scoped like the rest of the economy
from agentic_core.api import pricing as pricing_api
app.include_router(pricing_api.router, dependencies=[_Depends(_get_current_user)])
#  W1783 (merged round M30, P5.2) - the catalogue's versions for administrators (decision 2 of 2026-11-27) and an
#  entity owner's recorded choice of terms (held from the public)
app.include_router(pricing_api.pricing_router, dependencies=[_Depends(_get_current_user)])
#  W941 (P5.3) - a claim that an output is wrong: recorded with its provenance, filed with Change Control at a tier
#  only a person decides, logged to the UEG, and OPEN until a person answers it
from agentic_core.api import support_claims as support_claims_api
app.include_router(support_claims_api.router, dependencies=[_Depends(_get_current_user)])
#  G176 (FU-3489) - a complaint about how a person's data is used: open to anyone, with an account or without
#  (docs/PUBLIC_ROUTES.json); its list and its steps are an administrator's, each route asking for itself
from agentic_core.api import data_complaints as data_complaints_api
app.include_router(data_complaints_api.router)
#  W953 (P5.20 clause 6) - the one page of where help is: how to find a qualified scholar, where regulated and free
#  legal help is, and how to complain about an answer. Links and the platform's own words only
from agentic_core.api import where_help as where_help_api
app.include_router(where_help_api.router, dependencies=[_Depends(_get_current_user)])
app.include_router(where_help_api.open_router)   # G190 review 1 - the ways to get help, for a person not signed in too
from agentic_core.api import board as board_api
#  W2005 (P7.6) - a loop principal is refused the Board by the rule's name (it never ratifies), before the admin check
app.include_router(board_api.router, dependencies=[_Depends(cca_api.loop_principal_refused),
                                                   _Depends(_require_admin)])   # W505 (P2.6): the Board is the apex governance tier

# 56. Living Plan — self-updating current-state + progress spine of the D&D Action Plan
from agentic_core.api import living_plan as living_plan_api
app.include_router(living_plan_api.router, dependencies=[_Depends(_get_current_user)])

# 57. VSB Economy — living biomimetic economic metabolism (Waqf/Trust hybrid, virtual/simulated)
from agentic_core.api import economy as economy_api
app.include_router(economy_api.router, dependencies=[_Depends(_get_current_user)])

# 58. Vision→Realisation→Transformation — the living alignment engine (computed from live evidence)
from agentic_core.api import transformation as transformation_api
app.include_router(transformation_api.router, dependencies=[_Depends(_get_current_user)])

# 59. Organism Heartbeat — continuous-autonomy circadian scheduler (the organism runs itself)
from agentic_core.api import heartbeat as heartbeat_api
app.include_router(heartbeat_api.router, dependencies=[_Depends(_require_admin)])   # W505 (P2.6): stopping the rhythm stops the platform — P2.6's acceptance example
app.include_router(heartbeat_api.organism_router, dependencies=[_Depends(_require_admin)])   # W2006 + W2007 (P7.7, P7.12): the job queue and the loop's stop, an administrator's

# 60. Cognition & Alignment — wires the knowledge system into every living tier
from agentic_core.api import cognition as cognition_api
app.include_router(cognition_api.router, dependencies=[_Depends(_get_current_user)])

# 61. Forge — executable digital-resource pipelines (Petri/Incubator/Lab/Factory/Generator/Simulator/Reactor)
from agentic_core.api import forge as forge_api
app.include_router(forge_api.router, dependencies=[_Depends(_get_current_user)])

# 62. Unified Compliance — Sharia/Halal · UK Legal (London) · Regulatory · EHS · Ethical · Constitutional
from agentic_core.api import compliance as compliance_api
app.include_router(compliance_api.router, dependencies=[_Depends(_get_current_user)])

# 63. Living Business-Plan management — Chief/Board own the plan for Workstation + per-VSB
from agentic_core.api import business_plan as business_plan_api
app.include_router(business_plan_api.router, dependencies=[_Depends(_get_current_user)])

# 64. Integration Surface — wires 18 previously-broken frontend calls to real backend data
from agentic_core.api import integration_surface as integration_surface_api
app.include_router(integration_surface_api.router, dependencies=[_Depends(_get_current_user)])

# 65. Transformation Orchestration — runs the whole transformation through the VSB
# delivery org end-to-end (Chief→Board→AI CEO→C-Suite→CoE→BTO), governed + biomimetic
from agentic_core.api import transformation_orchestration as transformation_orchestration_api
app.include_router(transformation_orchestration_api.router, dependencies=[_Depends(_get_current_user)])

# 66. Native AI Fabric (W1) — Workstation's OWN AI resources: model-resource registry,
# in-house-first orchestrator, and bespoke swarm cascades (not external API calls)
from agentic_core.api import native_ai as native_ai_api
app.include_router(native_ai_api.router, dependencies=[_Depends(_get_current_user)])

from agentic_core.api import vbs_systems as vbs_systems_api
app.include_router(vbs_systems_api.router, dependencies=[_Depends(_get_current_user)])

# P3.18 — autonomous technical support, told truthfully. The archived version of this surface
# slept a tier-shaped latency and returned a formatted 'Simulated resolution' with success=True
# always; this one records what served each answer, never resolves itself, and reports a rate
# only over confirmations.
from agentic_core.api import support as support_api
app.include_router(support_api.router, dependencies=[_Depends(_get_current_user)])
#  G185 (FU-3514) - a barrier reported or another format asked for, by anyone: no account is asked (docs/PUBLIC_ROUTES.json;
#  its bounds are the module's own), and reading or closing a report is the administrator's (require_admin on each)
from agentic_core.api import accessibility as accessibility_api
app.include_router(accessibility_api.router)
from agentic_core.api import ops as ops_api
app.include_router(ops_api.router, dependencies=[_Depends(_require_admin)])   # W2101 (P8.2): ATS's stop and mode, the administrator's
from agentic_core.api import release_lists as release_lists_api   # W2702: the lists before public release
app.include_router(release_lists_api.router, dependencies=[_Depends(_require_admin)])   # the administrator's read
#  G119a (P18.12) - IVVA, the arm's-length agency: its record, its status and the Owner's start of a run (the
#  administrator's only; a machine and anyone instructing it on the AI CEO's behalf refused 403)
from agentic_core.api import ivva as ivva_api
app.include_router(ivva_api.router, dependencies=[_Depends(_require_admin)])
app.include_router(ops_api.beat_router)   # W2103 (P8.4): /health/beat, 404 unless the Owner's OPS_BEAT_PATH is on

# W543 (P3.19) — the six biogeochemical cycles, reported. Nothing reached them before this: no live
# module imports any of the six classes, while the architecture layer on the UCI interception path
# described itself as six-cycle PID-controlled homeostasis. This surface says what each cycle is bound
# to, and for the three bound to nothing it names the reader that would bind them.
from agentic_core.api import cycles as cycles_api
app.include_router(cycles_api.router, dependencies=[_Depends(_get_current_user)])

# W548 (P3.17) — the Biomimetic Minimisation Engine, reported. Nothing reached any of it: the Sinkhorn
# router was imported by no live module and could only report its missing solver by raising, and the
# Ω-functional was in the archive defaulting every absent term to zero — which in a minimisation is the
# optimum, so the least-measured candidate always won.
from agentic_core.api import minimisation as minimisation_api
app.include_router(minimisation_api.router, dependencies=[_Depends(_get_current_user)])

# W550 (P2.11) — HORIZON, the membrane that compresses a request before anything acts on it. Its bar
# asks that each compression state and each decision state be REACHABLE, and a state reachable only by
# calling an internal function is a state no user ever meets.
from agentic_core.api import send_outside as send_outside_api       # OWNER RULING 2026-12-27 (FU-3771)
app.include_router(send_outside_api.router, dependencies=[_Depends(_get_current_user)])

from agentic_core.api import horizon as horizon_api
app.include_router(horizon_api.router, dependencies=[_Depends(_get_current_user)])

from agentic_core.api import ueg as ueg_api
app.include_router(ueg_api.router, dependencies=[_Depends(_get_current_user)])

from agentic_core.api import deliverables as deliverables_api
app.include_router(deliverables_api.router, dependencies=[_Depends(_get_current_user)])

from agentic_core.api import operational_excellence as operational_excellence_api
app.include_router(operational_excellence_api.router, dependencies=[_Depends(_get_current_user)])

from agentic_core.api import mesh as mesh_api
app.include_router(mesh_api.router, dependencies=[_Depends(_get_current_user)])

from agentic_core.api import mega_project as mega_project_api
app.include_router(mega_project_api.router, dependencies=[_Depends(_get_current_user)])

from agentic_core.api import optimizer as optimizer_api
app.include_router(optimizer_api.router, dependencies=[_Depends(_get_current_user)])

from agentic_core.api import collective as collective_api
app.include_router(collective_api.router, dependencies=[_Depends(_get_current_user)])

from agentic_core.api import employment as employment_api
app.include_router(employment_api.router, dependencies=[_Depends(_get_current_user)])

from agentic_core.api import refine as refine_api
app.include_router(refine_api.router, dependencies=[_Depends(_get_current_user)])

# §9 — the user's OWN durable workspace (work history + interface preferences), owner-scoped so it
# follows the authenticated user across devices instead of living in one browser's localStorage.
from agentic_core.api import user_workspace as user_workspace_api
app.include_router(user_workspace_api.router, dependencies=[_Depends(_get_current_user)])

#  W1692 (P5.9) - the Owner's sole-trader pack: a ledger from a bank's CSV export and a Self Assessment self-employment
#  summary. Its router carries its own gate (pack_gate, then pack_owner): on the Owner's own install with sign-in off
#  (not a production deployment), or with sign-in on where the machine's own setting SOLE_TRADER_PACK_ENABLED turns it
#  on, and then for the administrator alone; a machine where it is off answers 404 (agentic_core/api/sole_trader.py)
from agentic_core.api import sole_trader as sole_trader_api
app.include_router(sole_trader_api.router, dependencies=[_Depends(_get_current_user)])

#  W1800 and W1801 (merged round M11; P5.8 clauses 1 and 2) - an entity's seats and its virtual pay runs. With sign-in
#  on they answer only the Owner's review accounts (hold H26, agentic_core/holds.py); another person's entity is
#  answered as an id that names none (agentic_core/api/people.py)
from agentic_core.api import people as people_api
app.include_router(people_api.router, dependencies=[_Depends(_get_current_user)])
#  W2203 (merged round R02; P9.3 clauses 4-5) - an entity's organisation view: for its members only (W2202's
#  membership; anyone else, an administrator with no seat included, is answered as for no entity), then hold H26
from agentic_core.api import org as org_api
app.include_router(org_api.router, dependencies=[_Depends(_get_current_user)])
#  W2204 (merged round R03; P9.4) - an entity's channels and messages: its members only, read at every call (W2202's
#  membership; anyone else, an administrator with no seat included, answered as for an id that names nothing), then
#  the hold "organisation channels and messages"; sign-in off keeps nothing (agentic_core/api/comms.py)
from agentic_core.api import comms as comms_api
app.include_router(comms_api.router, dependencies=[_Depends(_get_current_user)])
#  W2205 (merged round R04, P9.5) - the one notification centre: a signed-in person's own notices only, in-app only,
#  every kind off until switched on; the hold "the notification centre" (agentic_core/api/notifications.py)
from agentic_core.api import notifications as notifications_api
app.include_router(notifications_api.router, dependencies=[_Depends(_get_current_user)])

#  W1758 (merged round M18; P4.2) - what is kept of a signed-in person's questions on the Care, Education, Science,
#  Employment and Religion pages, seen and deleted by them (the Law page's own routes are on law.py's router)
from agentic_core.api import kept as kept_api
app.include_router(kept_api.router, dependencies=[_Depends(_get_current_user)])

#  W1802 (merged round M18; P5.8 clause 3) - a person's own record of their week: held from the public (hold H07),
#  answering 423 before any read or write until it opens (agentic_core/api/wellbeing.py)
from agentic_core.api import wellbeing as wellbeing_api
app.include_router(wellbeing_api.router, dependencies=[_Depends(_get_current_user)])

#  W1956 (P6.18 clause 1) - the renderer's source: the licensed dataset's bytes for each passage an AI quoted by
#  reference, for the Owner's review accounts only (its hold); every other account is answered 404, as a path not served
from agentic_core.api import quran_quotes as quran_quotes_api
app.include_router(quran_quotes_api.router, dependencies=[_Depends(_get_current_user)])

#  W2402 (P11.5; merged round D02) - whether the light theme and the appearance switch open for the account signed in:
#  its hold, decided by holds.is_open for the caller as the Quran platform's device features are (never a child's account)
from agentic_core.api import appearance as appearance_api
app.include_router(appearance_api.router, dependencies=[_Depends(_get_current_user)])

#  W3129 and W3104 (merged round G08; P16.1, P16.2, P16.33) - the migration mandate (the customer's representative's own,
#  another person's answered as an unknown id; synthetic sources only until the Owner's dated customer-import release)
#  and the administrator's access grants to a customer business's records (a person's acts only; every access logged
#  and shown to the customer)
from agentic_core.api import migrations as migrations_api
app.include_router(migrations_api.router, dependencies=[_Depends(_get_current_user)])
from agentic_core.api import access_grants as access_grants_api
app.include_router(access_grants_api.router, dependencies=[_Depends(_get_current_user)])

#  W3306 (merged round G26; P17.7) - the A2A Agent Card, internally (an administrator's read); publishing it is P17.43.
#  Only the card's read is here: the protocol listener is its own app, never mounted in this one (W3302)
from agentic_core.api import agent_card as agent_card_api
app.include_router(agent_card_api.router, dependencies=[_Depends(_get_current_user)])
#  W3333 (merged round G41; P17.33) - the Collaboration Centre's reads for the one Centre page (held: H66): the
#  protocols' computed states, the peers, delegations, stops, the coverage matrix and the MCP grants tab
from agentic_core.api import collaboration as collaboration_api
app.include_router(collaboration_api.router, dependencies=[_Depends(_get_current_user)])
#  merged round G88 (FU-2841, FU-2854, FU-2971, FU-2974; P17.33) - a person's acts on the Collaboration Centre (a
#  scoped stop with the scope typed back, an administrator's peer moves; no lift) and its two reviewer-safe reads (the
#  Agent Card, the lifecycle's states and bases): held with the one Centre page (H66)
from agentic_core.api import centre_acts as centre_acts_api
app.include_router(centre_acts_api.router, dependencies=[_Depends(_get_current_user)])
#  W3313 (merged round G21; P17.14) - a person's own AG-UI runs: read again from Last-Event-ID, stopped, re-checked
#  after an interrupt (a person's decision only). Each route answers the caller's own run log only; the remote AG-UI
#  endpoint is the separate listener's, never mounted here
from agentic_core.api import agui as agui_api
app.include_router(agui_api.router, dependencies=[_Depends(_get_current_user)])

#  W3325, W3326, W3328 (merged round G35; P17.25, P17.26, P17.28) - the Agentic Commerce facade (checkout, orders,
#  refunds, disputes, the entity's feed) and the trusted surface's AP2 signing route, inside this instance only: an agent
#  prepares, a person completes with an exact approval; virtual WST or synthetic; real money refused; every POST on the
#  reviewer's floor (scripts/reviewer_money_census.py)
from agentic_core.api import agent_commerce as agent_commerce_api
app.include_router(agent_commerce_api.router, dependencies=[_Depends(_get_current_user)])
from agentic_core.api import ap2_surface as ap2_surface_api
app.include_router(ap2_surface_api.router, dependencies=[_Depends(_get_current_user)])

#  Merged round G22 (W3318-W3320; P17.18-P17.20) - A2UI surfaces for the platform's own pages: the composition cascade
#  (a page's link, a reviewed template, local generation through the gateway when asked, a composition, the static
#  fallback), each surface validated with the trusted-surface guard; a button's action opens a page, nothing executes
from agentic_core.api import a2ui as a2ui_api
app.include_router(a2ui_api.router, dependencies=[_Depends(_get_current_user)])

# ── Health ────────────────────────────────────────────────────────────────────

import datetime


def _circadian_cycle() -> str:
    hour = datetime.datetime.now().hour
    if 6 <= hour < 9 or 17 <= hour < 20:
        return "ACTIVE_REST"
    if 9 <= hour < 17:
        return "ACTIVE_FOCUS"
    if 20 <= hour < 23:
        return "MAINTENANCE_FOCUS"
    return "MAINTENANCE_REST"


@app.get("/api/v1/biometrics/status", dependencies=[_Depends(_get_current_user)])
async def biometrics_status(user: dict | None = _Depends(_get_current_user)):
    """Organism vitals: psutil + project store + immune system + ATPSimulator + NervousSystem."""
    from agentic_core.projects.api import _all_projects
    from agentic_core.organism.immune import immune
    from agentic_core.organism.nervous import nervous

    try:
        #  W3104 (merged round G08; FU-2185's third reading) - with sign-in on, the caller's own projects only (their
        #  own; an administrator every project but a customer business's, the one helper's rule), as the vitals
        #  broadcast counts each listener's own (W2200); with sign-in off, the one person's, as before
        from agentic_core.auth import owner_ids as _oi3104
        _u3104 = user if isinstance(user, dict) else None
        projects = [p for p in _all_projects() if _oi3104.may_reach(_u3104, p)]
        active = sum(1 for p in projects if p.status == "running")
    except Exception:
        projects = []
        active = 0

    #  W2704 - A MACHINE WITH NO HOST READER IS ANSWERED, NOT REFUSED. Every page asked this route and logged its 503
    #  where psutil is not installed (a Python above 3.12): nothing failed, there is simply nothing to read the host
    #  with. The answer says so, carries no figure (none is 0) and is marked not measured, so no page draws it as live;
    #  a reading that was TRIED and failed still refuses below (W746)
    if not _host_obs.reader_installed():
        return {"measured": False, "said": _host_obs.NO_READER, "circadian": {"cycle": _circadian_cycle()},
                "communication": {"active_channels": [], "is_active": False, "streams_served": streams_served(),
                                  "streams_basis": STREAMS_BASIS}}
    #  W746 - THE ONE HOST OBSERVATION, over a window it states. resource_flow, the load label and the ATP load
    #  below are all derived from these two figures, so a figure that could not be read refuses the route
    #  with its reason rather than letting a 0 stand in for it.
    _host = _host_obs.observe()["host"]
    if _host["cpu_percent"] is None or _host["memory_percent"] is None:
        from fastapi import HTTPException as _HTTPExc
        raise _HTTPExc(status_code=503, detail=("the host could not be read, so no vital derived from it is "
                                                f"given: {_host['cpu_basis']}; {_host['memory_basis']}"))
    cpu  = _host["cpu_percent"]
    mem_percent = _host["memory_percent"]
    #  FU-2205 (merged round G59; P9.1 clause 1, HQ4) - THE SOCKET COUNT IS AN ADMINISTRATOR'S, AS ON THE VITALS SOCKET
    #  (W2200): with sign-in on, any other account is answered the count of its OWN open sockets (the ones its own sign-in
    #  opened), never every account's, and nothing below is derived from anyone else's; sign-in off as it was
    ws, _ws_basis2205 = _sockets_for(user if isinstance(user, dict) else None)
    imm  = immune.status()
    nervous_status = nervous.status()

    resource_flow = max(0.0, 100.0 - cpu)
    peristaltic_delay = round(max(1, mem_percent / 20), 1)

    # ATP Simulator — molecular energy model (real biomimetic calculation)
    try:
        from agentic_core.molecular.atp_simulator import ATPSimulator
        if not hasattr(biometrics_status, "_atp"):
            biometrics_status._atp = ATPSimulator()
        circadian_efficiency = 1.0 if _circadian_cycle() == "ACTIVE_FOCUS" else 0.8
        metabolic_load = cpu / 100.0
        biometrics_status._atp.update(dt=1.0, metabolic_load=metabolic_load, circadian_efficiency=circadian_efficiency)
        # W506 (P2.7(4), FU-265a) — /15.0, WHICH THIS READER ALONE WAS MISSING. `ratio` is clamped to
        # 0.5-15.0, so min(1.0, ratio) published a CONSTANT 1.0 and the Introspection surface printed
        # "Metabolic (ATP 100%)" as a live vital that could not come out otherwise.
        atp_ratio = round(max(0.0, min(1.0, biometrics_status._atp.ratio / 15.0)), 3)
        # W506 (P2.7(4)) - the basis is COMPUTED. It used to say the figure never depletes because it is
        # "floored at 0.5 of 15"; measured from the arithmetic, that floor NEVER BINDS - production
        # exceeds consumption fourfold at the worst efficiency this code passes, so the ratio only
        # rises. A basis naming a mechanism that never operates is the W494 class.
        from agentic_core.organism.biobus import atp_depletion_state as _atp_state
        _dep = _atp_state()
        atp_basis = ("simulated — an ATP production/consumption model on a load derived from CPU. "
                     + _dep["basis"] + " It is not a live vital.")
        # OWNER RULING 2026-09-30 (18.1) - the figure that CAN run down, named beside the one that
        # cannot. W742 (re-measured): NO PAGE renders this route's metabolic.atp_basis - Introspection reads
        # atp_ratio only and the vitals hook never reads `metabolic` - so this clause is API-only. The budget
        # reaches a page through the native homeostasis answer's `work_budget` (work_budget.gate()), which
        # NativeAI prints on the homeostasis card.
        _wb = _dep.get("the_figure_that_can_deplete") or {}
        if _wb.get("unit"):
            atp_basis += (f" THE REAL BUDGET, measured in {_wb['unit']}: "
                          f"{_wb.get('seconds_spent')}s of {_wb.get('capacity_seconds')}s spent "
                          f"({round((_wb.get('fraction_spent') or 0) * 100)}%) over "
                          f"{_wb.get('calls_recorded')} recorded run(s)"
                          #  W742 (S18.1) - the budget's own computed sentence: what it gates in this process
                          #  and whether it is holding, where this clause only knew the switch
                          + (f" — and {_wb['gate_basis']}" if _wb.get("gate_basis")
                             else " — and it gates nothing yet, by ruling"))
        elif _wb.get("unavailable"):
            atp_basis += f" The work budget could not be read: {_wb['unavailable']}."
    except Exception:
        # the fallback is a REAL cpu measurement, so it must not inherit the simulator's disclaimer
        atp_ratio = round(resource_flow / 100.0, 3)
        atp_basis = "measured — (100 - cpu_percent) / 100 from psutil; the ATP simulator was unavailable, so this is host CPU headroom rather than a metabolic model"

    # Cognition degrades under immune stress
    immune_health = imm["health"]
    if active > 2 or cpu > 70:
        cognition_state = "FLOURISHING" if immune_health > 0.5 else "STRESSED"
        primary_drive   = "SYNTHESIS"
    elif cpu > 40 or len(projects) > 0:
        cognition_state = "STABLE"
        primary_drive   = "ACHIEVEMENT"
    else:
        cognition_state = "STABLE"
        primary_drive   = "DISCOVERY"

    if ws > 0:
        neurotransmitter = "Dopamine"
    elif active > 0:
        neurotransmitter = "Serotonin"
    else:
        neurotransmitter = "Oxytocin"

    #  W901 (FU-1112, S18.1) - the figure the self-report page shows is derived from the work budget: the share of
    #  the window's stated capacity left. The simulator's figure stays in atp_ratio, with its basis, for the record
    try:
        from agentic_core.molecular import work_budget as _wb901
        _energy901 = _wb901.energy()
    except Exception as _exc901:            # said, never substituted
        _energy901 = {"ratio": None, "acts": False,
                      "basis": f"the work budget could not be read ({_exc901.__class__.__name__})"}
    _e901 = _energy901["ratio"] if _energy901.get("ratio") is not None else atp_ratio

    # Metabolic: the energy figure + project stage ratio combined
    total_projects = len(projects)
    concept_count = sum(1 for p in projects if p.stage == "concept")
    stage_efficiency = round(
        1.0 - (concept_count / total_projects) if total_projects > 0 else 1.0, 3
    )
    metabolic_efficiency = round((_e901 + stage_efficiency) / 2, 3)

    return {
        "circadian":      {"cycle": _circadian_cycle()},
        # W489 (sweep S11.14, C3) — SAY WHICH MACHINE EACH READING IS OF.
        # `resource_flow` is 100 − host CPU%, i.e. the HOST'S SPARE CAPACITY, and the shell derived the
        # state label "Work" from flow > 60 — so an IDLE host read as working, and the cardiovascular
        # dot went green ("healthy flow") precisely when the least was happening. The number stays (five
        # readers), but it now travels with what it measures and with a reading of the PLATFORM'S own
        # work, which is what a "working" label should be derived from. `peristaltic_delay` is host RAM
        # percent over 20 — not a delay in milliseconds — and says so too.
        "cardiovascular": {"resource_flow": round(resource_flow, 1), "peristaltic_delay": peristaltic_delay,
                           "host_cpu_percent": round(cpu, 1),
                           #  W746 - how long the CPU figure's window was, and what it covers, travel with it
                           "host_cpu_window_seconds": _host["cpu_window_seconds"],
                           "host_cpu_basis": _host["cpu_basis"],
                           "resource_flow_basis": "host CPU headroom (100 − cpu%) — spare capacity, not workload",
                           "peristaltic_delay_basis": "host memory percent ÷ 20 — a load index, not milliseconds"},
        # the platform's OWN activity: running projects and open websocket channels, nothing about the host
        "workload": {"platform_busy": bool(active > 0 or ws > 0), "active_projects": active,
                     "open_channels": ws,
                     #  FU-2205 - whose sockets the count is (an administrator's: every one; anyone else's: their own)
                     "open_channels_basis": _ws_basis2205,
                     "basis": "the platform's own running projects and open channels"},
        #  W633 (FU-567) - NOTHING COGNITIVE IS MEASURED: the state is a host-load reading and says so
        "cognition":      {"state": cognition_state, "primary_drive": primary_drive,
                           "basis": ("a LOAD reading, not cognition: derived from host CPU% and the running-project "
                                     "count, qualified by immune health. No cognitive engine is read")},
        "communication":  {"active_channels": ["WS"] if ws > 0 else [], "neurotransmitter": neurotransmitter, "is_active": ws > 0,
                           #  W2704 - whether this server answers the stream's handshake at all; the shell opens it only then
                           "streams_served": streams_served(), "streams_basis": STREAMS_BASIS,
                           #  W670 (ledger v16 R4.9) - what the name stands for; nothing signals anything
                           "basis": ("a label, not a signal: it names which of three cases holds - "
                                     + ("a live socket is open" if ws > 0 else
                                        "no socket is open and a project is running" if active > 0 else
                                        "no socket is open and no project is running"))},
        "immune":         imm,
        # W506 (P2.7(4), FU-265a) — the qualifier travels WITH the figure: atp_basis set above and not
        # returned would label nothing, and the Introspection surface reads this dict.
        "metabolic":      {"efficiency": metabolic_efficiency, "atp_ratio": atp_ratio,
                           "atp_measured": atp_basis.startswith("measured"),
                           "atp_basis": atp_basis,
                           "efficiency_basis": (("the mean of energy_ratio (the work budget's remaining share, "
                                                 "derived from the seconds spent) and stage_efficiency")
                                                if _energy901.get("ratio") is not None else
                                                ("the mean of atp_ratio and stage_efficiency, because the work "
                                                 "budget could not be read, so it inherits atp_ratio's basis and "
                                                 "is not a measured vital")),
                           #  W901 (FU-1112, S18.1) - the figure derived from the work budget, with its basis
                           "energy_ratio": _energy901.get("ratio"),
                           "energy_acts": bool(_energy901.get("acts")),
                           "energy_basis": _energy901.get("basis"),
                           #  W1765 (OWNER RULING 2026-11-22) - whose figure it is, as the work budget says it
                           "energy_scope": _energy901.get("scope"),
                           "energy_scope_said": _energy901.get("scope_said"),
                           "concept_projects": concept_count, "total_projects": total_projects},
        "nervous":        {"arousal_state": nervous_status["arousal_state"], "signal_rate": nervous_status["signal_rate_per_second"]},
    }


@app.get("/health")
@app.get("/api/v1/health")
async def health():
    return {"status": "healthy", "version": "1.0.0", "app": "workstation-mvp"}


@app.get("/api/v1/system/info", dependencies=[_Depends(_get_current_user)])
async def system_info():
    """Non-sensitive system configuration summary for ops/monitoring."""
    return {
        "environment": settings.environment,
        "auth_enabled": settings.auth_enabled,
        "has_ai_provider": settings.has_ai_provider,
        #  ledger v17 (FU-968) - the two echoes below read as "an external model serves by default" on a
        #  deployment where nothing routes to one. Each says what it is, and where the serving mode is reported.
        "has_ai_provider_basis": ("true when an ANTHROPIC_API_KEY or OPENAI_API_KEY value is configured. "
                                  "Presence only: it is not permission to use an external provider "
                                  "(see external_use_permitted) and not a working key"),
        "external_use_permitted": os.getenv("AI_ALLOW_EXTERNAL", "false").lower() == "true",
        "gateway_rpm": settings.gateway_rpm,
        #  W891 (FU-1141) - what the figure is, beside it
        "gateway_rpm_basis": ("GATEWAY_RPM: the default the governed rpm_limit lever starts from. A governed change "
                              "to the lever replaces it at run time; the lever's value is at "
                              "/api/v1/organism/config"),
        "default_model": settings.default_model,
        "default_model_basis": ("the runtime role's model as the Owner's setting names it (WS_MODEL_RUNTIME_SMALL; empty "
                                "when none is named, and then no outside call is made), echoed. It is NOT what serves a request: "
                                "an owned local model serves when one is reachable, an external model only "
                                "when external use is permitted and a key works, and otherwise the "
                                "deterministic floor answers"),
        "effective_serving_mode_at": "/api/v1/avatar/status",
        "cors_origins_count": len(settings.cors_origins),
        "cors_wildcard": "*" in settings.cors_origins,
        "config_warnings": settings.validate(),
    }


@app.get("/api/v1/claude/status", dependencies=[_Depends(_get_current_user)])
async def claude_status():
    return {"authenticated": bool(os.getenv("ANTHROPIC_API_KEY"))}


# ── Real-time vitals WebSocket ────────────────────────────────────────────────

#  W1712 (FU-1896) - THE STREAM SOCKET ASKS WHO IS LISTENING, with sign-in on. The page offers two protocols in
#  Sec-WebSocket-Protocol: the fixed one, which the server selects on accept, and its access token (never in the URL,
#  which an access log keeps; never echoed: the server selects the fixed one). The token is checked as get_current_user
#  checks a bearer: an access token of its own account, its sign-in not ended (W1503), access not revoked (W1672); an
#  API key or a refresh token is not taken. Otherwise the socket is closed with 1008 before it is accepted. Review 1:
#  the socket keeps what W1703's held_sign_in keeps for the hub's stream (the token's claims, never the token) and is
#  judged at every broadcast by held_sign_in.ended against the accounts store read once for the broadcast (its expiry,
#  its account, its generation and chain, access revoked), so one whose sign-in ends while it is open is closed then.
#  With sign-in off nothing is asked, as before.
STREAM_PROTOCOL = "workstation.streams.v1"
STREAM_PATH = "/api/v154/ws/streams"           # G58 review 1 - the socket's path, asked of a reviewer's scope


def _offered_protocols(websocket) -> list[str]:
    raw = ",".join(websocket.headers.getlist("sec-websocket-protocol"))
    return [p.strip() for p in raw.split(",") if p.strip()]


async def _stream_listener(token):
    """The account a socket's token admits, as get_current_user admits a bearer; None for anything else."""
    from agentic_core.auth import core as _core
    if not isinstance(token, str) or not token or token.startswith(_core.API_KEY_MARK):
        return None
    try:
        user = await _core.get_current_user(token=token, request=None)
    except Exception:                                  # noqa: BLE001 - every refusal of the token is a refusal here
        return None
    if _core.is_child_account(user):                   # W1958 - review 1: the socket is outside child mode
        return None
    if _core.enrol_first_refusal(user):                 # W1900 review 1 - nor for an account that must enrol first
        return None
    #  G58 review 1 (FU-2666) - get_current_user was asked with no request, so no path: the socket's own path is asked
    #  of a reviewer's scope here (a reviewer scoped to other areas opened it)
    if _core.reviewer_access_refusal(user, STREAM_PATH):
        return None
    return user if isinstance(user, dict) else None


class _VSManager:
    def __init__(self):
        self.connections: list[WebSocket] = []
        self._held: dict = {}                          # W1712 - id(socket) -> held_sign_in.held(): claims, no token

    async def connect(self, ws: WebSocket, subprotocol=None, token=None):
        from agentic_core.auth import held_sign_in as _held1712
        await ws.accept(subprotocol=subprotocol)
        self.connections.append(ws)
        #  an access token's claims (W1703's held(); the handshake refuses an API key); None with sign-in off
        hold = _held1712.held(token, {}) if token else None
        if hold is not None:
            self._held[id(ws)] = hold

    def disconnect(self, ws: WebSocket):
        self.connections.discard(ws) if hasattr(self.connections, 'discard') else None
        if ws in self.connections:
            self.connections.remove(ws)
        self._held.pop(id(ws), None)

    async def broadcast(self, payload: dict, for_listener=None):
        """W2200 - `for_listener(payload, hold, account)`, when given, makes the one dict THIS socket is sent (its
        account's own figures), in this same pass over the sockets; without it every socket is sent `payload`."""
        from agentic_core.auth import held_sign_in as _held1712
        dead = []
        accounts = None
        for ws in list(self.connections):
            hold = self._held.get(id(ws))
            if hold is not None and accounts is None:   # read once a broadcast, as the hub's stream reads it
                from agentic_core.api.agent_hub import _accounts_now
                accounts = _accounts_now()
            if hold is not None and _held1712.ended(hold, accounts) is not None:
                try:                                   # W1712 - its sign-in ended while it was open
                    await ws.close(code=1008)
                except Exception:
                    pass
                dead.append(ws)
                continue
            try:
                if for_listener is not None:
                    acct = (accounts.get(hold.get("sub")) if isinstance(hold, dict) and isinstance(accounts, dict)
                            and isinstance(hold.get("sub"), str) else None)
                    await ws.send_json(for_listener(payload, hold, acct))
                    continue
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)

_ws = _VSManager()


#  W2704 - THE STREAM IS OPENED ONLY WHERE IT IS SERVED. uvicorn answers a WebSocket handshake only with a WebSocket
#  library installed (websockets, or wsproto); without one (requirements.txt installs websockets on Python 3.11 and 3.12
#  only) the handshake fell through to the HTTP routes and every page logged a 404, again on each reconnect. The vitals
#  answer says whether the stream is served, and the shell opens it only then
STREAMS_BASIS = ("the live stream is served only where this server's Python has a WebSocket library (websockets or "
                 "wsproto); without one it is not opened and the vitals are read by asking")


def streams_served() -> bool:
    """W2704 - whether a WebSocket library uvicorn can use is installed on this Python (found, never imported here)."""
    import importlib.util as _iu
    for name in ("websockets", "wsproto"):
        try:
            if _iu.find_spec(name) is not None:
                return True
        except (ImportError, ValueError):
            continue
    return False


@app.websocket("/api/v154/ws/streams")
async def ws_stream(websocket: WebSocket):
    from agentic_core.auth.core import auth_enabled as _auth_on1712
    offered = _offered_protocols(websocket)
    chosen = STREAM_PROTOCOL if STREAM_PROTOCOL in offered else None
    token = None
    if _auth_on1712():                                 # W1712 - with sign-in on, who is listening
        others = [p for p in offered if p != STREAM_PROTOCOL]
        token = others[0] if chosen and len(others) == 1 else None
        if await _stream_listener(token) is None:
            await websocket.close(code=1008)           # before it is accepted; nothing is said of why
            return
    await _ws.connect(websocket, subprotocol=chosen, token=token)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        _ws.disconnect(websocket)


#  W2200 - NOTHING SHOWS WHAT IS NOT THERE, AND NO LISTENER IS TOLD OF OTHER PEOPLE. With sign-in on, each socket is sent
#  its OWN account's figures (the projects its account owns, read from the claims the socket holds) and is not told how
#  many other sockets are open, except an administrator's. The projects are read once a beat and counted once per owner,
#  so each socket's dict is a lookup in the one pass the broadcast already makes. With sign-in off (one person) the
#  payload is as it was.
VITALS_CONNECTIONS_NOT_SHOWN = "not shown: how many others are connected is not yours to see"
VITALS_OWN_PROJECTS_BASIS = "the projects your own account owns; no other account's are counted"


SOCKETS_OWN_BASIS = ("the sockets your own sign-in opened; how many other people have one open is not said to an "
                     "account that is not an administrator's (HQ4: no presence)")
SOCKETS_ALL_BASIS = "every open socket of this server"


def _sockets_for(user) -> tuple:
    """FU-2205 - (the socket count this caller is answered, its basis): every socket for an administrator or with sign-in
    off (the one person's); with sign-in on, only the caller's own (the sockets whose sign-in names their account)."""
    from agentic_core.auth.core import auth_enabled as _on2205
    if not _on2205() or (isinstance(user, dict) and user.get("role") == "admin"):
        return len(_ws.connections), SOCKETS_ALL_BASIS
    name = user.get("username") if isinstance(user, dict) else None
    if not isinstance(name, str) or not name:
        return 0, SOCKETS_OWN_BASIS
    mine = sum(1 for h in list(_ws._held.values()) if isinstance(h, dict) and h.get("sub") == name)
    return mine, SOCKETS_OWN_BASIS


def _vitals_for_listener(payload: dict, hold, account, own: dict) -> dict:
    """The one dict a listener is sent with sign-in on: its own account's counts, and the socket count only for an
    administrator (the role read from the accounts store the broadcast read, never from the token)."""
    name = hold.get("sub") if isinstance(hold, dict) else None
    total, running = own.get(name, (0, 0)) if isinstance(name, str) and name else (0, 0)
    inner = dict(payload.get("payload") or {})
    inner["totalProjects"], inner["activeAgents"] = total, running
    inner["totalProjects_basis"] = VITALS_OWN_PROJECTS_BASIS
    if not (isinstance(account, dict) and account.get("role") == "admin"):
        inner.pop("connections", None)
        inner["connections_basis"] = VITALS_CONNECTIONS_NOT_SHOWN
    return {**payload, "payload": inner}


async def _vitals_loop():
    from agentic_core.projects.api import _all_projects
    from agentic_core.auth.core import auth_enabled as _auth_on2200
    while True:
        try:
            projects = _all_projects()
            _host = _host_obs.observe()["host"]          # W746 - the one host observation; None when unread, never 0
            cpu, mem = _host["cpu_percent"], _host["memory_percent"]
            active = sum(1 for p in projects if p.status == "running")
            payload = {
                "type": "SYSTEM_VITALS",
                "payload": {
                    "cpu": cpu,
                    "memory": mem,
                    "activeAgents": active,
                    "totalProjects": len(projects),
                    "connections": len(_ws.connections),
                    #  W768 (FU-1132) - both were typed: a health computed from the project COUNT and a fixed 12 ms.
                    #  Nothing here measures either, so neither is sent as a figure.
                    "swarmHealth": None,
                    "swarmHealth_basis": "not measured: no instrument here observes the swarm's health",
                    "latency_ms": None,
                    "latency_basis": "not measured: this broadcast times nothing",
                },
            }
            if _auth_on2200():                           # W2200 - each listener its own figures
                own: dict = {}
                for p in projects:
                    c = own.setdefault(getattr(p, "owner_id", None), [0, 0])
                    c[0] += 1
                    c[1] += 1 if p.status == "running" else 0
                await _ws.broadcast(payload, for_listener=lambda pl, hold, acct: _vitals_for_listener(
                    pl, hold, acct, own))
            else:
                await _ws.broadcast(payload)
        except Exception as exc:
            logger.debug("vitals loop error: %s", exc)
        await asyncio.sleep(5)


@app.on_event("startup")  # noqa: deprecated — lifespan refactor is Phase 1
async def _startup():
    #  W2703 (F07) - THE ONE-TIME MIGRATION: every entity record made before W2703 is bound to its owner's account id
    #  (auth/owner_ids.py: migrate), before a request is served; counts only are logged. Never raises.
    try:
        from agentic_core.auth import owner_ids as _oi2703
        _said2703 = _oi2703.migrate(confirm=True)
        logger.info("entity owners by account id: %s", {k: v for k, v in _said2703.items() if k != "stopped"})
    except Exception as exc:          # noqa: BLE001 - every unbound entity stays the administrator's only
        logger.warning("entity owners by account id: not migrated (%s)", type(exc).__name__)
    #  W2114 (merged round G06, P8.13 clause 3) - THE ERASURE JOURNAL REPLAYED BEFORE SERVING: after any restore (a
    #  snapshot's, or the Owner's restore of the disk) an erased person whose account the users store holds again is
    #  erased again before a request is served; counts only are logged. Never raises.
    try:
        from agentic_core.auth import erase_person as _ep2114
        _said2114 = _ep2114.replay(via="the server's start")
        if _said2114.get("held"):     # review 2 of G06: the replay did not finish whole; nothing is served
            logger.error("erasure journal: %s", _said2114["held"])
        else:
            (logger.error if _said2114.get("shut") else logger.info)("erasure journal: %s", _said2114.get("said"))
    except Exception as exc:          # noqa: BLE001 - said, never raised; review 2 of G06: held, never served
        logger.warning("erasure journal: not replayed (%s)", type(exc).__name__)
        try:
            from agentic_core.auth import erase_person as _ep2114h
            _ep2114h.hold(f"the replay at the server's start raised {type(exc).__name__}")
        except Exception:             # noqa: BLE001 - said; the hold layer fails closed when it cannot ask
            logger.error("erasure journal: the hold could not be made")
    #  G188 (FU-3821; the Owner's ruling MQ10) - a local snapshot older than 7 days is removed at the start, whether or not a new
    #  one is taken (agentic_core/ops/snapshots.py); after the erasure journal, whose replay may still read one. Never raises.
    from agentic_core.ops import snapshots as _snpmq10
    logger.info("local snapshots past their 7 days: %s", _snpmq10.remove_old("the server's start"))
    #  G156 (FU-3453) - a marketplace purchase an earlier process was killed in is finished or given back, once, before a
    #  request is served; counts only are logged. Never raises.
    try:
        from agentic_core.api import marketplace as _mk156
        logger.info("marketplace sales left open: %s", await _mk156.recover_sales())
    except Exception as exc:          # noqa: BLE001 - said; the next purchase settles them
        logger.warning("marketplace sales left open: not settled (%s)", type(exc).__name__)
    #  G186 - a bundle a killed restore had opened, a day old, goes from the temporary folder; beside the start, never before it
    try:
        from agentic_core.migration import restore as _rs186
        asyncio.get_running_loop().run_in_executor(None, _rs186.sweep_opened)
    except Exception as exc:          # noqa: BLE001 - said; the next restore sweeps them
        logger.warning("bundles left opened: not swept (%s)", type(exc).__name__)
    asyncio.create_task(_vitals_loop())
    # Start the continuous-autonomy circadian heartbeat — the organism runs itself.
    try:
        from agentic_core.organism.heartbeat import heartbeat
        heartbeat.start()
    except Exception as exc:
        logger.debug("heartbeat start deferred: %s", exc)
    logger.info("Workstation MVP started — spine routers + organism heartbeat.")


#  W2103 (P8.4) - A CLEAN STOP: on shutdown the heartbeat is stopped (its flag; a loop inside its sleep exits when it
#  wakes, W666) and a "clean stop" observation is written. The startup's deprecated style, as above. Never raises.
@app.on_event("shutdown")  # noqa: deprecated — as the startup handler
async def _shutdown():
    try:
        from agentic_core.organism.heartbeat import heartbeat
        heartbeat.stop()
    except Exception as exc:          # noqa: BLE001
        logger.debug("heartbeat stop at shutdown: %s", exc)
    try:
        from agentic_core.ops import observations as _obs2103
        _obs2103.record_clean_stop()
    except Exception as exc:          # noqa: BLE001
        logger.debug("clean stop observation: %s", exc)


# ── Single-service SPA serving (optional: dev preview + single-service deploy) ─────────
# When the frontend has been built (apps/workstation-superapp/dist), serve it from the backend so the
# API and UI share ONE origin: the backend root (/) shows the app instead of a bare {"detail":"Not
# Found"}, deep links / refresh work via SPA fallback, and same-origin /api calls need no proxy. These
# routes are registered AFTER every router, so /api/*, /health and /docs always win. Skipped entirely
# when no build exists (CI, or pure-API dev with Vite on :5173) — so it never affects boot or the suite.
from pathlib import Path as _Path  # noqa: E402
from fastapi import HTTPException as _HTTPException  # noqa: E402
from fastapi.responses import FileResponse as _FileResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles as _StaticFiles  # noqa: E402
#  W1263 - the public names' search set-up: a listed name's tags in the shell, and its own sitemap and robots.txt
from fastapi import Request as _Request  # noqa: E402
from fastapi.responses import HTMLResponse as _HTMLResponse  # noqa: E402
from agentic_core import site_hosts as _site_hosts  # noqa: E402

import re as _re  # noqa: E402
from starlette.convertors import Convertor as _Convertor, register_url_convertor as _register_url_convertor  # noqa: E402

_FRONTEND_DIST = _Path(__file__).resolve().parent.parent / "apps" / "workstation-superapp" / "dist"
# What the page fallback never shadows: the API, health, the docs and the socket. Matched as a prefix of the path.
_API_PREFIXES = ("api/", "api", "health", "docs", "openapi", "redoc", "ws/", "ws")


#  FU-1801 (W1133n) - THE PAGE FALLBACK NEVER MATCHES AN API PATH. It was GET /{full_path:path}, whose path matches
#  every path. A GET to an unserved /api path reached it and was refused with 404, but any other method never
#  reached the handler: the router found the fallback's path matching and its method not, and answered
#  405 Method Not Allowed with "Allow: GET". So, wherever the pages are built (the image included), a POST to an API
#  path no route serves said that the path exists and only the method is wrong. The fallback's path is now a
#  convertor that refuses those prefixes, computed from the same tuple, so such a request matches no route and is a
#  404. A real 405 (a wrong method on a route that exists, or on a page) is unchanged.
class _PagePath(_Convertor):
    regex = "(?!(?:" + "|".join(_re.escape(p) for p in _API_PREFIXES) + ")).*"

    def convert(self, value: str) -> str:
        return value

    def to_string(self, value: str) -> str:
        return value


_register_url_convertor("page", _PagePath())


def _mount_pages(target, dist) -> bool:
    """Serve the built pages from `dist` on `target` when it holds a build: the assets, the shell at /, and the
    fallback for client routes. Registered after every router, so the API always wins. False, and nothing mounted,
    when there is no build. A function so a guard can drive it on a fresh app with a planted build.
    W1263: under a name SITE_HOSTS lists, the shell carries that name's canonical address, hreflang alternates and
    verification tag, and the name answers /sitemap.xml and /robots.txt of its own; under any other host, every
    answer is what it was before (agentic_core/site_hosts.py)."""
    if not (dist / "index.html").is_file():
        return False
    assets = dist / "assets"
    if assets.is_dir():
        target.mount("/assets", _StaticFiles(directory=str(assets)), name="spa-assets")

    def _shell(request):
        #  W1263 - under a listed name, the built page with that name's tags in its head; under any other host, the
        #  built file exactly as before
        page = _site_hosts.page_for(request, dist / "index.html")
        #  G62 (FU-2189, P4.1) - the shell carries the SPA's Content-Security-Policy (agentic_core/spa_csp.py)
        from agentic_core import spa_csp as _csp2189
        return _csp2189.with_policy(_FileResponse(str(dist / "index.html")) if page is None else _HTMLResponse(page))

    @target.get("/", include_in_schema=False)
    async def _spa_root(request: _Request):
        return _shell(request)

    @target.get("/{full_path:page}", include_in_schema=False)
    async def _spa_fallback(full_path: str, request: _Request):
        # the convertor already refuses these prefixes; this is the second wall, kept
        if full_path.startswith(_API_PREFIXES):
            raise _HTTPException(status_code=404)
        #  W1263 - a listed name's own sitemap and robots.txt; under any other host, what was answered before
        own = _site_hosts.host_file_for(request, full_path)
        if own is not None:
            return own
        candidate = (dist / full_path).resolve()
        # stay inside dist (no path traversal); serve a real asset if present, else the SPA shell, which the shell's
        # own file is too (W1263: /index.html carries its name's tags as / does)
        if str(candidate).startswith(str(dist.resolve())) and candidate.is_file() \
                and candidate != (dist / "index.html").resolve():
            return _FileResponse(str(candidate))
        return _shell(request)

    return True


if _mount_pages(app, _FRONTEND_DIST):
    logger.info("SPA serving enabled — backend serves the built UI from %s", _FRONTEND_DIST)
