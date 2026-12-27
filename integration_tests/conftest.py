"""
Clean conftest for integration tests.
Does NOT mock pydantic, psutil, or other real dependencies
that the MVP spine requires.
"""
import json
import os
import time as _time889
import pytest

# Use isolated test data directories so tests don't pollute real data.
#  FU-460 (P2.21 clause 3) — `setdefault`, NOT plain assignment. These three lines USED to overwrite an
#  explicit value, so the isolated-run recipe every verification run uses ("PROJECTS_DIR=<scratch> ...")
#  silently had no effect for them and the suite wrote into the repository's own data/. The SUBDIVIDED loop
#  below then appended __gw0..__gw7 to each, which is where the 24 leftover directories came from: the
#  symptom of this line, not a separate defect. DATA_DIR two blocks down always used setdefault and was
#  always honoured, which is why the leak was invisible — the store looked isolated because it was.
#  The principle is already stated thirty lines below, against the subdivision: "An explicit value defeating
#  the isolation is W394's original defect one layer over."
os.environ.setdefault("PROJECTS_DIR", "data/test_projects")
#  W891 (FU-1141) - THE SUITE'S RATE LIMIT. Every model call goes through the gateway's limiter, and the suite never
#  calls out of the platform, so the limit guards no spend here. At the default 20 a minute the limiter slept for a
#  measured share of every run (W889). setdefault, so a run that sets GATEWAY_RPM itself is limited as it asks.
SUITE_GATEWAY_RPM = "6000"
os.environ.setdefault("GATEWAY_RPM", SUITE_GATEWAY_RPM)
os.environ.setdefault("SYNTHESIS_OUTPUT_DIR", "data/test_synthesis")
os.environ.setdefault("PROPOSALS_DIR", "data/test_proposals")

# W394 — the three lines above promised isolation they did not deliver. DATA_DIR was never set, and
# DATA_DIR is where the things that actually accumulate live: VSB entities, the token ledger, the UEG
# chain, marketplace listings. Running the suite wrote straight into the developer's real store.
#
# The evidence: 1,552 VSB entities across only 45 distinct names, 1,526 of them sitting on a
# duplicated name — "pytest VSB business-plan seed check" ×185, "pytest per-vsb swarm" ×184,
# "list-flags test" ×184, "avatar grounding test" ×183. Every local run added more, and the VSB
# Cockpit's entity picker rendered all of them.
#
# Set BEFORE any agentic_core import, because the stores capture their directory at import time.
# An explicit DATA_DIR from the environment always wins, so the isolated-run recipe used for release
# checks (DATA_DIR + WORKSTATION_DATA_DIR + WORKSTATION_UEG_PATH pointing at a temp dir) is unaffected.
# W507 (FU-249) — EVERY XDIST WORKER GETS ITS OWN STORE, or the suite cannot run in parallel at all.
#
# The suite is 42-50 minutes at ~24% CPU, and a sample showed one end-to-end test taking 115s of 173s:
# the wall time is a few tests waiting on sequential I/O, which parallel workers fix. But every test
# shares ONE DATA_DIR, and parallel workers over one store is the documented corruption mode (two
# concurrent suites once produced ~40 false failures on shared memory.json / UEG ledgers).
#
# `PYTEST_XDIST_WORKER` is set by xdist in each worker process ("gw0", "gw1", ...) and is absent on a
# serial run, so a serial run keeps exactly the path it had.
_XDIST_WORKER = os.environ.get("PYTEST_XDIST_WORKER") or ""


def _per_worker(path: str, worker: str = None) -> str:
    """The same path, made this worker's own. Unchanged when not running under xdist.

    P2.17 ACCEPT (b) — `worker` is a PARAMETER so the isolation can be PROVEN. It was read only from the
    module-level `_XDIST_WORKER`, which binds at import, so no test could vary it: setting the env var later
    changes nothing, and reloading the module rebinds its instance while every importer keeps the old one.
    The requirement is a test that would FAIL if two workers shared the store, and a property that cannot be
    driven cannot be proven. Default None means "use this process's worker", so both call sites below and
    every serial run behave exactly as before.

    The SPLIT MATTERS: the suffix goes before the extension, so `ueg.jsonl` becomes `ueg__gw0.jsonl` and
    stays a .jsonl file. Appending after it would produce `ueg.jsonl__gw0`, which every reader keyed on the
    extension would then miss.
    """
    w = _XDIST_WORKER if worker is None else worker
    if not w:
        return path
    base, ext = os.path.splitext(path)
    return f"{base}__{w}{ext}"


_TEST_STORE = _per_worker(os.path.abspath(os.path.join("data", "_test_store")))
# W507 — created only if it is actually going to be USED. This ran unconditionally, so a run with an
# explicit DATA_DIR (the recipe every verification run uses) still made the default directory it would never
# write to — and under `-n 8` it made eight of them, leaving data/_test_store__gw0..gw7 behind in the repo.
if not os.environ.get("DATA_DIR"):
    os.makedirs(_TEST_STORE, exist_ok=True)
os.environ.setdefault("DATA_DIR", _TEST_STORE)
os.environ.setdefault("WORKSTATION_DATA_DIR", _TEST_STORE)
os.environ.setdefault("WORKSTATION_UEG_PATH", os.path.join(_TEST_STORE, "ueg.jsonl"))
os.environ.setdefault("LISTINGS_DIR", os.path.join(_TEST_STORE, "marketplace"))
#  W676 - the suite never opens the Owner's matter folder. A guard that needs a folder names its own.
os.environ["LEGAL_BUNDLE_DIR"] = os.path.join(_TEST_STORE, "legal_bundle_of_no_one")

# AN EXPLICIT ROOT IS SUBDIVIDED, NOT SHARED. `setdefault` above means an explicit DATA_DIR wins, and the
# isolated-run recipe used for every verification run sets one — so without this, `-n 8` with that recipe
# would have pointed all eight workers at the SAME directory and corrupted them while looking isolated.
# An explicit value defeating the isolation is W394's original defect one layer over.
#  P2.17 ACCEPT (b) — the subdivided set, named so a guard can assert EVERY one of them. A sample would
#  pass while one path stayed shared, and one shared path is the whole corruption mode.
SUBDIVIDED = (("DATA_DIR", None), ("WORKSTATION_DATA_DIR", None),
              ("PROJECTS_DIR", None), ("LISTINGS_DIR", None),
              ("SYNTHESIS_OUTPUT_DIR", None), ("PROPOSALS_DIR", None),
              ("WORKSTATION_UEG_PATH", "file"))

if _XDIST_WORKER:
    for _var, _leaf in SUBDIVIDED:
        _val = os.environ.get(_var)
        if not _val or _val.endswith(f"__{_XDIST_WORKER}") or f"__{_XDIST_WORKER}" in _val:
            continue
        os.environ[_var] = _per_worker(_val)
        if _leaf != "file":
            os.makedirs(os.environ[_var], exist_ok=True)
        else:
            os.makedirs(os.path.dirname(os.environ[_var]) or ".", exist_ok=True)
    # re-derive the ones computed from the store root, so a UEG path inside an explicit root follows it
    _TEST_STORE = os.environ["DATA_DIR"]

# Setting the env is NOT sufficient on its own. agentic_core.config captures the directory ONCE, when
# its `settings` object is constructed at import time:
#     data_dir: str = field(default_factory=lambda: os.getenv("DATA_DIR", "data"))
# So if anything imports agentic_core before this file runs, the env change arrives too late and the
# suite writes to the real store anyway — silently. That is exactly what happened in CI: the same
# commit that isolated DATA_DIR locally left CI resolving to plain "data", which is why a test
# asserting the default kept passing there while failing locally.
#
# Isolation that depends on import order is not isolation. If config is already loaded, correct it.
import sys as _sys

if "agentic_core.config" in _sys.modules:
    _cfg = _sys.modules["agentic_core.config"]
    _s = getattr(_cfg, "settings", None)
    if _s is not None and getattr(_s, "data_dir", None) != os.environ["DATA_DIR"]:
        # Settings is @dataclass(frozen=True), so a plain assignment raises FrozenInstanceError.
        # A first attempt did exactly that and wrapped it in `except Exception: pass`, so the
        # correction failed SILENTLY and the suite still pointed at the real store while looking
        # fixed. No bare except here: if this cannot work, it must say so.
        object.__setattr__(_s, "data_dir", os.environ["DATA_DIR"])


@pytest.fixture(scope="session", autouse=True)
def _the_spawn_door_is_open_for_the_tests_that_guard_its_kept_code():
    """W695 - the spawn route is RETIRED in the product (vsb.SPAWN_ROUTE_RETIRED is True in the source). Its code
    is kept, and the tests that create entities through it are what guard that code, so this process turns the
    switch off. The guard of the retirement itself reads the default from the SOURCE and turns the switch back
    on to drive the 410, so this fixture cannot hide a retirement that was undone."""
    from agentic_core.api import vsb as _vsb
    _vsb.SPAWN_ROUTE_RETIRED = False
    yield
    _vsb.SPAWN_ROUTE_RETIRED = True


@pytest.fixture(scope="session", autouse=True)
def _assert_store_is_isolated():
    """Fail loudly if the suite is about to write into the REAL data store.

    Without this the pollution is invisible: tests pass either way, and you only notice months later
    when an entity picker holds 1,552 rows.

    The check is "not the real store", NOT "equals _test_store". A first version demanded the latter
    and broke the documented isolated-run recipe (DATA_DIR=/tmp/... python -m pytest ...) - every
    test errored at setup. An explicitly chosen DATA_DIR is deliberate isolation by definition; the
    only thing worth rejecting is the default real store.
    """
    import os.path
    from agentic_core.config import data_path
    resolved = os.path.abspath(str(data_path("vsb_entities")))
    real = os.path.abspath(os.path.join("data", "vsb_entities"))
    assert resolved != real, (
        "integration tests are NOT isolated - they would write to the real store at "
        + resolved + ". agentic_core.config was probably imported before conftest ran."
    )
    yield


@pytest.fixture(scope="session", autouse=True)
def _the_app_is_loaded_under_this_workers_own_root(_assert_store_is_isolated):
    """THE APP IS LOADED ONCE, UNDER THIS WORKER'S OWN ROOT, BEFORE ANY TEST MOVES IT (PR 486's CI, 15 and 16 red).
    Many modules take their paths when first imported: `_STORE_DIR = data_path("user_workspace")`, or
    `from agentic_core.config import data_path`, which keeps whatever data_path was at that moment. When a worker's
    first import of the app happened inside a test whose fixture had moved the data root (test_g35_the_routes_...,
    `from agentic_core.app_mvp import app`), every later test in that worker read and wrote that test's tmp: the
    profile (w748), the entity records (w753, w1672), the compliance screen's records (w421, w647, w650, w663...).
    Which tests went red moved between runs with the worker's draw. In the product the app is imported at boot,
    under the one root; this does the same, once per process."""
    import agentic_core.app_mvp  # noqa: F401
    #  G57 landing: a module the app imports lazily, and which binds data_path when imported, was first imported inside
    #  a test that had replaced data_path (w818: economy.usage; w1671: auth.sign_in_days), and kept it. Every such module
    #  is imported here too, once, under the worker's own root, as the product's boot would; one that cannot import
    #  here is left to its own tests.
    import importlib as _il
    import re as _re
    from pathlib import Path as _Path
    _root = _Path(__file__).resolve().parents[1]
    _binds = _re.compile(r"^from agentic_core\.config import [^\n]*\bdata_path\b", _re.M)
    for _f in sorted((_root / "agentic_core").rglob("*.py")):
        try:
            if not _binds.search(_f.read_text(encoding="utf-8", errors="replace")):
                continue
            _name = ".".join(_f.relative_to(_root).with_suffix("").parts)
            if _name.endswith(".__init__"):
                _name = _name[: -len(".__init__")]
            _il.import_module(_name)
        except Exception:  # noqa: BLE001
            continue
    yield


def _bound_to_a_moved_root() -> list:
    """Every agentic_core module that holds a data_path or a settings other than the config module's own: a module
    first imported while a test had replaced them keeps the replacement after the test is undone."""
    cfg = _sys.modules.get("agentic_core.config")
    if cfg is None:
        return []
    out = []
    for name, mod in list(_sys.modules.items()):
        if not name.startswith("agentic_core") or mod is None or mod is cfg:
            continue
        d = getattr(mod, "__dict__", {})
        dp = d.get("data_path")
        if callable(dp) and getattr(dp, "__module__", None) != "agentic_core.config" and dp is not cfg.data_path:
            out.append((name, "data_path", getattr(dp, "__qualname__", repr(dp))))
        st = d.get("settings")
        if isinstance(st, cfg.Settings) and st is not cfg.settings:
            out.append((name, "settings", getattr(st, "data_dir", None)))
    return out


def _paths_under(mods, base: str) -> list:
    """Each module-level path (a str or a PurePath) of these modules that lies under this run's pytest tmp folder."""
    import pathlib as _pl
    out = []
    for name in mods:
        mod = _sys.modules.get(name)
        for k, v in list((getattr(mod, "__dict__", None) or {}).items()):
            if isinstance(v, (str, _pl.PurePath)) and not k.startswith("__"):
                s = str(v)
                if len(s) < 4096 and os.path.abspath(s).startswith(base + os.sep):
                    out.append((name, k, s))
    return out


@pytest.fixture(autouse=True)
def _no_module_keeps_a_test_s_data_root(request):
    """PR 486's CI: test_w2015_ read the suspension record under test_w3323_'s tmp, because agentic_core.ops.mode was
    first imported while G34's fixture had replaced config.data_path, and kept the replacement; w421 read the
    compliance history under a G34 test's tmp, because economy.living_vsbs was first imported there and took
    `_HISTORY = data_path(...)` from the moved root. A test that leaves any module holding a replaced data_path or
    settings, or a module first imported during the test holding a path under the tmp folder, fails HERE, naming
    the module, instead of a later test in the same worker failing somewhere else. (Torn down last: after the
    test's own monkeypatch has been undone.) The cure is in the fixture that moves the root: import the module first."""
    before = set(_bound_to_a_moved_root())
    loaded = {k for k in _sys.modules if k.startswith("agentic_core")}
    yield
    left = [b for b in _bound_to_a_moved_root() if b not in before]
    assert not left, ("this test left a module holding a replaced data_path or settings: a fixture that moves the "
                      "data root must move settings.data_dir in place and put it back", left)
    base = os.path.abspath(str(request.config._tmp_path_factory.getbasetemp()))
    kept = _paths_under({k for k in _sys.modules if k.startswith("agentic_core")} - loaded, base)
    assert not kept, ("a module first imported during this test took a path under the test's tmp and keeps it for "
                      "every later test in this process: import it before the fixture moves the data root", kept)


@pytest.fixture(autouse=True)
def _w899_a_legal_matter_mark_ends_with_its_test():
    """W899 (FU-610) - reading a document from the legal folder marks the context that read it, and nothing that
    context sends leaves the platform. A request runs in its own context, so in the product the mark ends with the
    request. A test that calls the folder's reader directly marks the worker's own context, which every later test
    in that worker shares, so the mark is cleared around each test."""
    from agentic_core.ai import data_class as _dc899
    _dc899._LEGAL_READ.set(None)
    yield
    _dc899._LEGAL_READ.set(None)


@pytest.fixture(autouse=True)
def _g95_no_test_leaves_remote_access_on():
    """G95 (P14.10 ACCEPT 1): in a full test run no remote MCP listener exists but one a test itself started and stopped.
    MCP_HTTP is off before every test and after it (a test sets it by monkeypatch only), and no listener of
    agentic_core/mcp/remote.py is still serving when a test ends. Read from sys.modules, so it imports nothing."""
    def _off(when):
        remote = _sys.modules.get("agentic_core.mcp.remote")
        assert os.environ.get("MCP_HTTP", "") != "true", f"the remote-access switch is on {when}"
        assert not getattr(remote, "LIVE", None), f"a remote MCP listener is still serving {when}: {remote.LIVE}"
    _off("before this test")
    yield
    _off("after this test")


@pytest.fixture(autouse=True)
def _w1900_older_guards_sign_in_as_an_administrator_with_no_second_factor(request):
    """W1900 (P6.1 clause 1) - an administrator's or a scholar's account with no second factor reaches only its
    enrolment (agentic_core/auth/second_factor.py REQUIRED_ENFORCED). The suite's older guards, written before it,
    sign in as an administrator made by hand with no factor; for them the requirement is turned off by monkeypatch,
    for the length of the test only. test_w1900_ runs with it on, as the product does: nothing in the tree turns it off.
    Its own MonkeyPatch (review 2, 5 Dec 2026): a test that calls monkeypatch.undo() part way (test_w2005_ does) undoes
    only its own patches, so the requirement stays off for it to the end, and is restored after it.
    G189: it asks for no `monkeypatch`. It named one it did not use, so that one was made before the fixtures here and
    undone after them: a test that set what they set (the hazard screen's pin) put THEIR value back when it ended, and the
    worker's later tests, test_w2307_ among them, ran with the suite's placeholder as if it were the product."""
    mp = pytest.MonkeyPatch()
    if not request.node.name.startswith("test_w1900_"):
        from agentic_core.auth import second_factor as _sf1900
        mp.setattr(_sf1900, "REQUIRED_ENFORCED", False)
    try:
        yield
    finally:
        mp.undo()


@pytest.fixture(autouse=True)
def _g123_older_guards_make_accounts_with_the_core_gate_off(request):
    """G123 (P18.14 clause 4) - making an account for someone other than the Owner, and self-serve sign-up, read the
    release gate and are refused while the core's rows are open (agentic_core/holds.py CORE_GATE_ENFORCED, True in the
    product). The suite's older guards make ordinary accounts to test other things; for them the gate is turned off
    by monkeypatch, for the length of the test only, as W1900's fixture does. test_g123_ (and G136a's guard of the
    Owner's own accounts, test_g136a_fu3135_) runs with it on, as the product does: nothing in the tree outside this fixture turns it off (test_g123_gate_matrix.py holds that)."""
    mp = pytest.MonkeyPatch()
    if not request.node.name.startswith(("test_g123_", "test_g136a_fu3135_", "test_g146_fu3134_")):     # G136a - the Owner's own accounts
        from agentic_core import holds as _h123
        mp.setattr(_h123, "CORE_GATE_ENFORCED", False)
    try:
        yield
    finally:
        mp.undo()


@pytest.fixture(autouse=True)
def _w2307_older_guards_run_with_a_test_only_hazard_pattern_file(request):
    """W2307 (G05; P10.8) - the hazardous-research screen FAILS CLOSED: with no pattern file installed and pinned by the
    Owner (none is, in the tree or the data root), every Science draft, search, retrieval and model run answers
    hazard.NOT_CONFIGURED. The suite's older guards drive those doors for what they themselves hold, so for them the
    screen reads the TEST-ONLY placeholder file integration_tests/fixtures/hazard_screen_test_patterns.json (inert
    tokens, no real pattern) by monkeypatch, for the length of the test only. test_w2307_ runs without it, as the
    product does: nothing in the tree configures the screen, and its guard drives the closed default."""
    def _the_products_own(when):                    # G189: a pin left by a test configured the screen for the tests after it
        from agentic_core.science import hazard as hz
        left = [n for n in ("pattern_path", "pinned") if getattr(hz, n).__code__.co_filename != hz.__file__]
        assert not left, f"the hazard screen's {left} is not the product's own {when}"
    _the_products_own("before this test: an earlier test in this worker left it set")
    mp = pytest.MonkeyPatch()
    if not request.node.name.startswith("test_w2307_"):
        import hashlib as _hl2307
        import pathlib as _pl2307
        from agentic_core.science import hazard as _hz2307
        fx = _pl2307.Path(__file__).resolve().parent / "fixtures" / "hazard_screen_test_patterns.json"
        pin = {"sha256": _hl2307.sha256(fx.read_bytes()).hexdigest(), "version": "test-0"}
        mp.setattr(_hz2307, "pattern_path", lambda: fx)
        mp.setattr(_hz2307, "pinned", lambda: dict(pin))
    try:
        yield
    finally:
        mp.undo()
        _the_products_own("after this test")


#  THE SUITE CALLS NO OUTSIDE SERVICE (fix of int-base, 2026-12-12). With an empty cache in the suite's own data root,
#  the religion routes' Qur'an provider (agentic_core/religious_domain/api.py fetch_ayah_arabic and its siblings, which
#  read api.alquran.cloud cache-first) went out to the provider from the tafsir, QEP and domain-tool guards; a sandbox's
#  proxy refused it and a machine with a network would have been answered by the provider, so the same test read two
#  ways. Here every request the app makes through httpx to a host that is not this machine is refused BEFORE any
#  connection is opened, as httpx's own ConnectError (what an unreachable source raises), so the provider's callers take
#  the path they already take with the source down: the cache, or "unreachable", never a generated text. The product is
#  unchanged; `python scripts/demo_backend.py prepare` and the fetch-rendering command still fetch on the Owner's
#  machine. A test that serves its own answers does so on loopback or through its own transport, which this leaves alone;
#  and a test that stands its own dial in place of socket.create_connection (test_w2304's pinned-address leg, whose dial
#  raises before any connection) drives httpx's own sync transport down to that dial, which cannot leave the machine.
SUITE_LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1", "[::1]", "testserver")
SUITE_REFUSED_OUTBOUND = []          # (host, url) of each refused request, for a guard to read


@pytest.fixture(scope="session", autouse=True)
def _the_suite_calls_no_outside_service():
    import socket as _so
    import httpx as _hx
    mp = pytest.MonkeyPatch()
    system_dial = _so.create_connection

    def _refuse(request, dial_stood_in=False):
        host = (request.url.host or "").lower()
        if host in SUITE_LOCAL_HOSTS or dial_stood_in:
            return
        SUITE_REFUSED_OUTBOUND.append((host, str(request.url)))
        raise _hx.ConnectError(f"the test suite calls no outside service: {host} was refused before any connection",
                               request=request)
    sync_send, async_send = _hx.HTTPTransport.handle_request, _hx.AsyncHTTPTransport.handle_async_request

    def handle_request(self, request):
        _refuse(request, dial_stood_in=_so.create_connection is not system_dial)
        return sync_send(self, request)

    async def handle_async_request(self, request):
        _refuse(request)
        return await async_send(self, request)
    mp.setattr(_hx.HTTPTransport, "handle_request", handle_request)
    mp.setattr(_hx.AsyncHTTPTransport, "handle_async_request", handle_async_request)
    try:
        yield
    finally:
        mp.undo()


#  W-OUT (FU-3360) - NO TEST OPENS A SOCKET TO ANOTHER MACHINE, BY ANY LIBRARY, AND ONE THAT TRIES FAILS. The httpx
#  guard above refuses before any connection, but only for httpx: a proxy log still showed four requests to the Qur'an
#  text provider from a suite run. So every socket this process opens is checked where it connects
#  (socket.socket.connect, connect_ex and sendto, where every library's dial ends, asyncio's included) and where it
#  looks a name up first (socket.getaddrinfo, gethostbyname): this machine's own addresses and names (the loopback
#  range, ::1, localhost, its own host name) and local Unix sockets pass; any other address is refused as
#  ConnectionRefusedError, and any other name as unresolvable (what an unreachable source raises, so a caller takes its
#  source-down path), and recorded; the test that made the attempt then FAILS at its teardown, naming the address, even
#  when the code under test swallowed the error. A proxy is a way out though it listens on loopback: the proxy
#  addresses in this process's environment are refused too, and the environment's proxy settings point at a closed
#  loopback port (SUITE_DEAD_PROXY) for the session, so a child process a test starts that would go through a proxy
#  reaches nothing. socket.socketpair builds its own loopback pair (Windows asyncio's self-pipe), which passes as
#  loopback. A test that stands its own connect in place of this one (test_g19_peers.py) is unaffected, and this one is
#  back when its patch is undone.
#  G149 (FU-3006) - and underneath all of it, on Linux, the whole run (this process and every child it starts, of any kind)
#  is moved onto a network that holds the loopback alone, before anything is started (integration_tests/_net_seal.py)
import sys as _sys3006
if os.path.dirname(os.path.abspath(__file__)) not in _sys3006.path:
    _sys3006.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _net_seal                                                                                        # noqa: E402
_net_seal.seal()
#  Batch M landing (W3495) - a commit a test makes, in a repository of its own, is not signed by this machine's key: a
#  signer that asks a service cannot answer from the sealed network, and the commit would silently not be made
#  (test_w936_ on a machine whose git signs every commit). Only the run's own processes read this; no setting is changed.
_GIT_N = int(os.environ.get("GIT_CONFIG_COUNT") or 0)
if "commit.gpgsign" not in [os.environ.get(f"GIT_CONFIG_KEY_{_i}") for _i in range(_GIT_N)]:
    os.environ.update({"GIT_CONFIG_COUNT": str(_GIT_N + 1), f"GIT_CONFIG_KEY_{_GIT_N}": "commit.gpgsign",
                       f"GIT_CONFIG_VALUE_{_GIT_N}": "false"})
SUITE_DEAD_PROXY = "http://127.0.0.1:47"           # a port nothing serves and no test names
CHILD_GUARD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_child_socket_guard")   # G80 (FU-3006)
CHILD_RECORD = {"path": None}        # the file a test's Python child writes each refused attempt to (G80, FU-3006)
SESSION_PROXIES = set()              # the proxies refused in this session, for a guard to read (G171)
SUITE_REFUSED_SOCKETS = []           # (test id, address) of each refused socket attempt, for a guard to read
_SOCKET_TEST = {"id": "(outside any test)"}
_PROXY_KEYS = ("HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY", "https_proxy", "http_proxy", "all_proxy")


def _endpoint(host, port):
    #  W-OUT review 1: every spelling of this machine is one endpoint (127.0.0.2, ::ffff:127.0.0.1), so a proxy that
    #  listens here is refused however its address is written, not only as the environment wrote it
    import ipaddress
    host = str(host).lower().strip("[]")
    try:
        ip = ipaddress.ip_address(host.split("%")[0])
        mapped = getattr(ip, "ipv4_mapped", None)
        here = ip.is_loopback or (mapped is not None and mapped.is_loopback)
    except ValueError:
        here = host == "localhost"
    return ("this machine" if here else host), port


def _proxy_addresses(env):
    import urllib.parse
    out = set()
    for k in _PROXY_KEYS:
        v = env.get(k) or ""
        try:
            u = urllib.parse.urlsplit(v if "://" in v else f"http://{v}")
            if u.hostname and u.port:
                out.add(_endpoint(u.hostname, u.port))
        except ValueError:
            continue
    return out


def hold_proxy_ports(proxies):
    """G171 - a socket bound, never listening, to each proxy port of this machine that nothing else holds; the caller
    keeps them. The run's own network (_net_seal) does not show it the environment's proxy, so the port was free here:
    a server a test started on "any free port" was once given that number, and the guard then refused the test's own
    server as the proxy. A port that is taken or may not be bound cannot be given to a test either."""
    import socket as _so
    held = []
    for host, port in sorted(proxies, key=str):
        if host != "this machine" or not port:
            continue
        for family, at in ((_so.AF_INET, "127.0.0.1"), (_so.AF_INET6, "::1")):
            try:
                s = _so.socket(family, _so.SOCK_STREAM)
            except OSError:
                continue
            try:
                s.bind((at, port))
                held.append(s)
            except OSError:
                s.close()
    return held


def socket_address_is_this_machine(family, address, proxies=()):
    """True when a connect to `address` stays on this machine and is not a proxy's address."""
    import ipaddress
    import socket as _so
    if getattr(_so, "AF_UNIX", None) is not None and family == _so.AF_UNIX:
        return True
    if not isinstance(address, tuple) or not address:
        return False
    if _endpoint(address[0], address[1] if len(address) > 1 else None) in proxies:
        return False
    host = str(address[0]).lower().strip("[]")
    if host == "localhost":
        return True
    try:
        ip = ipaddress.ip_address(host.split("%")[0])
    except ValueError:
        return False
    mapped = getattr(ip, "ipv4_mapped", None)
    return bool(ip.is_loopback or (mapped is not None and mapped.is_loopback))


@pytest.fixture(scope="session", autouse=True)
def _no_test_opens_a_socket_to_another_machine():
    import ipaddress
    import socket as _so
    proxies = _proxy_addresses(os.environ) | _proxy_addresses({"HTTPS_PROXY": SUITE_DEAD_PROXY})
    SESSION_PROXIES.update(proxies)
    #  G171: held until the session ends; on a machine whose run is not sealed, the proxy itself holds its port
    held_ports = hold_proxy_ports(proxies) if _net_seal.state()["sealed"] else []
    mp = pytest.MonkeyPatch()
    for k in _PROXY_KEYS:
        mp.setenv(k, SUITE_DEAD_PROXY)
    #  PR 495: a machine whose environment names no NO_PROXY (the CI runners) would send a test's request to its own
    #  loopback server through the dead proxy, which the guard then refuses; this machine's own addresses never go
    #  through a proxy, so they are added to NO_PROXY beside whatever it already names
    for k in ("NO_PROXY", "no_proxy"):
        have = [h for h in (os.environ.get(k) or "").split(",") if h.strip()]
        mp.setenv(k, ",".join(have + [h for h in ("localhost", "127.0.0.1", "::1") if h not in have]))
    #  G80 (FU-3006) - A PYTHON CHILD A TEST STARTS IS INSIDE THIS GUARD TOO: the folder of a sitecustomize that checks
    #  the child's own sockets the same way (integration_tests/_child_socket_guard/sitecustomize.py) goes first on
    #  PYTHONPATH, with the proxies refused here and a record file the child writes each refusal to; the test running
    #  when a child wrote one fails at its teardown (_this_test_opened_no_socket_to_another_machine)
    import tempfile as _tf
    rec_dir = _tf.mkdtemp(prefix="ws-child-sockets-")
    CHILD_RECORD["path"] = os.path.join(rec_dir, "refused.jsonl")
    open(CHILD_RECORD["path"], "w", encoding="utf-8").close()
    mp.setenv("WORKSTATION_SUITE_CHILD_RECORD", CHILD_RECORD["path"])
    mp.setenv("WORKSTATION_SUITE_CHILD_PROXIES", ";".join(f"{h}|{p}" for h, p in sorted(proxies, key=str) if p))
    have_path = [x for x in (os.environ.get("PYTHONPATH") or "").split(os.pathsep) if x]
    mp.setenv("PYTHONPATH", os.pathsep.join([CHILD_GUARD_DIR] + [x for x in have_path if x != CHILD_GUARD_DIR]))
    real_connect, real_connect_ex, real_sendto = _so.socket.connect, _so.socket.connect_ex, _so.socket.sendto
    session_pid = os.getpid()

    #  G149 (FU-3006) - where the run could not be sealed, a program whose business is the network is not started toward
    #  another machine, and the attempt is the test's own (an audit hook cannot be taken out: it reads the switch)
    _started = {"on": not _net_seal.state()["sealed"]}

    def _starts(event, args):
        if event == "subprocess.Popen" and _started["on"]:
            why = _net_seal.net_program_refusal(
                args[1], lambda h: socket_address_is_this_machine(_so.AF_INET6 if ":" in h else _so.AF_INET,
                                                                  (h.strip("[]"), 0)))
            if why:
                _refused("a child process: " + why)
                raise ConnectionRefusedError(f"the test suite starts no program toward another machine: {why}")
    _sys3006.addaudithook(_starts)

    #  G80 review 1 - A FORKED CHILD carries this guard (its refusal stands) but appends to its own copy of the list, so a
    #  multiprocessing 'fork' child's swallowed attempt failed no test: a refusal in another process is written to the
    #  children's record file too, as the sitecustomize writes one
    def _refused(what):
        SUITE_REFUSED_SOCKETS.append((_SOCKET_TEST["id"], what))
        if os.getpid() != session_pid and CHILD_RECORD["path"]:
            try:
                with open(CHILD_RECORD["path"], "a", encoding="utf-8") as f:
                    f.write(json.dumps({"pid": os.getpid(), "address": what}) + "\n")
            except OSError:
                pass

    #  before refusing, the call's own audit event is raised, as the C call would raise it first: an in-process block a
    #  test is driving (the preview's outbound block, w3400) then refuses with its own answer, and this guard records
    #  only what nothing else stopped
    def _check(sock, address, event="socket.connect"):
        if socket_address_is_this_machine(sock.family, address, proxies):
            return
        _sys.audit(event, sock, address)
        _refused(repr(address))
        raise ConnectionRefusedError(f"the test suite opens no socket to another machine: {address!r} was refused "
                                     f"(test {_SOCKET_TEST['id']})")

    def connect(self, address):
        _check(self, address)
        return real_connect(self, address)

    def connect_ex(self, address):
        _check(self, address)
        return real_connect_ex(self, address)

    def sendto(self, data, *rest):
        if rest:
            _check(self, rest[-1], "socket.sendto")
        return real_sendto(self, data, *rest)

    #  W-OUT review 1: sendmsg carries its own address (a UDP datagram out with no connect), as sendto does
    real_sendmsg = getattr(_so.socket, "sendmsg", None)

    def sendmsg(self, buffers, *rest):
        if len(rest) >= 3 and rest[2] is not None:
            _check(self, rest[2], "socket.sendmsg")
        return real_sendmsg(self, buffers, *rest)
    real_getaddrinfo, real_gethostbyname = _so.getaddrinfo, _so.gethostbyname
    own_names = {"localhost", "", (_so.gethostname() or "").lower()}

    def _name_check(host, port=None, audit=()):
        #  a name lookup is the first packet out: a name that is not this machine's is refused as unresolvable
        if host is None or isinstance(host, (bytes, bytearray)) and not host:
            return
        name = (host.decode("ascii", "replace") if isinstance(host, (bytes, bytearray)) else str(host)).lower()
        if name in own_names or name.endswith(".localhost"):
            return
        try:
            ipaddress.ip_address(name.strip("[]").split("%")[0])
            return                                   # a numeric address: no lookup; its connect is checked
        except ValueError:
            pass
        if audit:
            _sys.audit(*audit)
        _refused(repr((name, port)))
        raise _so.gaierror(_so.EAI_NONAME, f"the test suite looks up no other machine's name: {name!r} was refused "
                                           f"(test {_SOCKET_TEST['id']})")

    def getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
        _name_check(host, port, ("socket.getaddrinfo", host, port, family, type, proto))
        return real_getaddrinfo(host, port, family, type, proto, flags)

    def gethostbyname(host):
        _name_check(host, None, ("socket.gethostbyname", host))
        return real_gethostbyname(host)

    #  W-OUT review 1: the other lookups ask the resolver too (a DNS query is a packet out): a forward lookup of
    #  another machine's name, and a reverse lookup of another machine's address, are refused like getaddrinfo's
    real_gethostbyname_ex, real_gethostbyaddr, real_getnameinfo = _so.gethostbyname_ex, _so.gethostbyaddr, _so.getnameinfo

    def _reverse_check(addr, audit):
        name = str(addr).lower().strip("[]")
        try:
            ip = ipaddress.ip_address(name.split("%")[0])
        except ValueError:
            return _name_check(addr, None, audit)
        if socket_address_is_this_machine(_so.AF_INET6 if ip.version == 6 else _so.AF_INET, (name, 0)):
            return
        _sys.audit(*audit)
        _refused(repr((name, None)))
        raise _so.herror(1, f"the test suite looks up no other machine's address: {name!r} was refused "
                            f"(test {_SOCKET_TEST['id']})")

    def gethostbyname_ex(host):
        _name_check(host, None, ("socket.gethostbyname", host))
        return real_gethostbyname_ex(host)

    def gethostbyaddr(addr):
        _reverse_check(addr, ("socket.gethostbyaddr", addr))
        return real_gethostbyaddr(addr)

    def getnameinfo(sockaddr, flags):
        if not flags & _so.NI_NUMERICHOST:
            _reverse_check(sockaddr[0], ("socket.getnameinfo", sockaddr))
        return real_getnameinfo(sockaddr, flags)
    mp.setattr(_so.socket, "connect", connect)
    mp.setattr(_so.socket, "connect_ex", connect_ex)
    mp.setattr(_so.socket, "sendto", sendto)
    mp.setattr(_so, "getaddrinfo", getaddrinfo)
    mp.setattr(_so, "gethostbyname", gethostbyname)
    mp.setattr(_so, "gethostbyname_ex", gethostbyname_ex)
    mp.setattr(_so, "gethostbyaddr", gethostbyaddr)
    mp.setattr(_so, "getnameinfo", getnameinfo)
    if real_sendmsg is not None:
        mp.setattr(_so.socket, "sendmsg", sendmsg)
    #  W-OUT review 2 - WINDOWS' EVENT LOOP DIALS WITHOUT socket.connect: asyncio's proactor loop (the Windows default,
    #  which the Windows CI job runs) connects through the I/O completion port's ConnectEx and sends a datagram through
    #  WSASendTo, so neither patch above sees a numeric address it is handed. Its two entry points are checked too.
    import asyncio.proactor_events as _pe
    real_sock_connect, real_sock_sendto = _pe.BaseProactorEventLoop.sock_connect, _pe.BaseProactorEventLoop.sock_sendto

    async def sock_connect(self, sock, address):
        _check(sock, address)
        return await real_sock_connect(self, sock, address)

    async def sock_sendto(self, sock, data, address):
        _check(sock, address, "socket.sendto")
        return await real_sock_sendto(self, sock, data, address)
    mp.setattr(_pe.BaseProactorEventLoop, "sock_connect", sock_connect)
    mp.setattr(_pe.BaseProactorEventLoop, "sock_sendto", sock_sendto)
    try:
        yield
    finally:
        mp.undo()
        for held in held_ports:
            held.close()
        _started["on"] = False
        CHILD_RECORD["path"] = None
        import shutil as _sh
        _sh.rmtree(rec_dir, ignore_errors=True)


def child_refusals_since(offset):
    """G80 (FU-3006): the refused attempts a test's Python children wrote from byte `offset` on, and the end offset."""
    path = CHILD_RECORD["path"]
    if not path:
        return [], offset
    try:
        with open(path, "rb") as f:
            f.seek(offset)
            data = f.read()
    except OSError:
        return [], offset
    whole = data[:data.rfind(b"\n") + 1]               # a line still being written is read at the next look
    out = []
    for line in whole.decode("utf-8", "replace").splitlines():
        try:
            out.append("child: " + str(json.loads(line).get("address")))
        except ValueError:
            out.append("child: (an unreadable record)")
    return out, offset + len(whole)


def child_record_end():
    path = CHILD_RECORD["path"]
    try:
        return os.path.getsize(path) if path else 0
    except OSError:
        return 0


def socket_refusal_verdict(test_id, since=0):
    """The failure a test earns for the refused socket attempts recorded under its id from `since` on, or None."""
    mine = [a for t, a in SUITE_REFUSED_SOCKETS[since:] if t == test_id]
    if not mine:
        return None
    return (f"this test tried to open a socket to another machine ({len(mine)} attempt(s)): "
            f"{', '.join(sorted(set(mine)))[:400]} - tests never connect outward; serve the answer from a recorded or "
            f"stub fixture")


@pytest.fixture(autouse=True)
def _this_test_opened_no_socket_to_another_machine(request, _no_test_opens_a_socket_to_another_machine):
    _SOCKET_TEST["id"] = request.node.nodeid
    before = len(SUITE_REFUSED_SOCKETS)
    child_from = child_record_end()
    yield
    #  G80 (FU-3006) - what this test's Python children were refused counts as this test's own attempts
    SUITE_REFUSED_SOCKETS.extend((request.node.nodeid, a) for a in child_refusals_since(child_from)[0])
    _SOCKET_TEST["id"] = "(outside any test)"
    verdict = socket_refusal_verdict(request.node.nodeid, before)
    if verdict:
        pytest.fail(verdict, pytrace=False)


# ── W537 (FU-301, P2.17 bar (b)2b) — A STALLED RUN MUST NOT READ AS A PASS ──────────────────────
# Three of six parallel runs stalled at 74%, 89% and 57% with every worker in flight, and NOTHING
# reported it: on a stall the session never finishes, so pytest_sessionfinish never fires and no summary
# is printed. A reader piping to `tail` sees a truncated log and no verdict, which is how those three were
# first read as runs still in progress. So progress is written AS IT HAPPENS here and scripts/run_verdict.py
# pronounces COMPLETE / INCOMPLETE / NOT KNOWN from the file afterwards.
#
# Opt-in on WORKSTATION_RUN_PROGRESS: with the variable unset nothing is written and no existing
# invocation changes behaviour, which is why this cannot slow or perturb the serial run a commit is
# trusted to.
_RUN_PROGRESS = os.environ.get("WORKSTATION_RUN_PROGRESS") or ""
_reported_nodes = set()
_collected_total = {"n": None}
_xdist_ids = set()          # W539 — the union of every worker's collected ids
#  W567 — AM I A WORKER? Only the controller may write the progress file. It is a dict rather than a bare
#  name so the hook that sets it needs no `global`, and it defaults to False so a SERIAL run writes
#  normally. The only way a process can know is the attribute xdist attaches to a worker's config.
_IS_WORKER = {"v": False}


#  W567 — THE STALL WATCHDOG. FU-301 has carried an unexplained parallel stall since W507: every worker
#  idle at once, no CPU, no slow test, and the row's stated next step was to get a stack from a live
#  stalled worker. MEASURED THIS ROUND: py-spy installs and CANNOT WORK against this Python — the Windows
#  Store (MSIX) install blocks process inspection ("A device attached to the system is not functioning",
#  os error 31) — so the external-profiler route is closed, not merely unattempted, and a later round
#  should not spend itself retrying it.
#
#  faulthandler works from INSIDE the process, so the sandbox is irrelevant, and it dumps EVERY thread
#  with full stacks. The timer is RE-ARMED on each terminal report, which turns a periodic dump into a
#  stall detector: it fires only when no test has finished for the whole timeout. The default is well
#  above the slowest test measured on this suite (158s), so a legitimately slow test cannot trip it.
#
#  OPT-IN, like the progress file, and it never breaks the run it is watching.
_STALL_DIR = os.environ.get("WORKSTATION_STALL_DUMP") or ""
_STALL_AFTER_S = float(os.environ.get("WORKSTATION_STALL_DUMP_S") or "300")
_STALL_FH = {"f": None}
_STALL_CLOCK = _time889.monotonic      # bound here, so a test that replaces time.monotonic cannot move the watchdog
#  G150 review (FU-1071, FU-1085) - THE WATCHDOG ITSELF WAS KILLING THE WORKERS. faulthandler.dump_traceback_later walks
#  every thread's frames from a native thread that does not hold the GIL. When what it calls a stall is only a slow
#  test (or a slow start), the frames move while it reads them, and it reads freed memory: an access violation on
#  Windows, and on Linux a death with no text at all (that thread blocks every signal). Measured: runs 1481 and 1503
#  died 302 s after the suite step began, with no test finished yet, and run 1599 300.1 s after its last finished line;
#  the threshold is 300 s. On Linux the same call crashed a loop that hashes files two times out of two, and the
#  same loop read from a Python thread did not crash.
#  So a Python thread, which holds the GIL while it reads, takes the one dump. The native timer stays only for the stall
#  that thread cannot see: native code that never gives the GIL up, when no frame can move. The thread puts it off each
#  time it wakes, so it fires only after a whole threshold in which no Python ran at all.
_STALL_WATCH = {"thread": None, "stop": None, "at": None}


def _dump_all_stacks(fh):
    """Every thread's stack, read while this thread holds the GIL."""
    import threading
    import time
    import traceback
    names = {t.ident: t.name for t in threading.enumerate()}
    out = [f"Timeout: no test finished for {_STALL_AFTER_S:.0f}s ({time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())})\n"]
    for ident, frame in _sys._current_frames().items():
        if ident == threading.get_ident():
            continue
        out.append(f"\nThread {ident:#x} ({names.get(ident, 'unnamed')}), most recent call last:\n")
        out.extend(traceback.format_list(traceback.StackSummary.extract(traceback.walk_stack(frame), lookup_lines=False)[::-1]))
    fh.write("".join(out))
    fh.flush()


def _put_off_the_native_dump():
    import faulthandler
    #  repeat=False, AND THAT IS A SAFETY DECISION RATHER THAN A PREFERENCE (W567): one stack at the moment of a stall
    #  is what FU-301 needs, and a watchdog that might take down the run it is watching is worse than none.
    faulthandler.dump_traceback_later(2 * _STALL_AFTER_S, repeat=False, file=_STALL_FH["f"])


def _watch_for_a_stall(stop, clock):
    every = max(0.05, min(30.0, _STALL_AFTER_S / 4))
    while not stop.wait(every):
        try:
            if _STALL_FH["f"] is None:
                return
            _put_off_the_native_dump()
            at = _STALL_WATCH["at"]
            if at is not None and clock() >= at:
                _STALL_WATCH["at"] = None              # one dump a stall: the next finished test arms it again
                _dump_all_stacks(_STALL_FH["f"])
        except Exception:      # noqa: BLE001 - a watchdog must never break the run it watches
            pass


def _arm_stall_dump():
    """(Re)start the countdown. Called at configure and after every terminal report."""
    if not _STALL_DIR or _STALL_FH["f"] is None:
        return
    try:
        import threading
        _STALL_WATCH["at"] = _STALL_CLOCK() + _STALL_AFTER_S
        if _STALL_WATCH["thread"] is None:
            _STALL_WATCH["stop"] = threading.Event()
            _STALL_WATCH["thread"] = threading.Thread(target=_watch_for_a_stall, name="stall-watchdog", daemon=True,
                                                      args=(_STALL_WATCH["stop"], _STALL_CLOCK))
            _STALL_WATCH["thread"].start()
            _put_off_the_native_dump()
    except Exception:          # noqa: BLE001 — a watchdog must never break the run it watches
        pass


#  fix482m - THE SPINE IS REWRITTEN ONCE, BEFORE THE WORKERS START, NOT ONCE IN EACH. test_mvp_spine.py is about
#  14 MB of source (195,000 lines). pytest's assertion rewrite parses and rewrites it into a cached pyc when no fresh
#  one exists, as on every fresh CI checkout; measured on Linux (8bd14775) that rewrite peaks at 2.8 GB RSS, and the
#  process keeps 1.9 GB of it for the rest of its life (freed, but fragmented: malloc_trim gives back only 0.45 GB).
#  Under -n 4 every worker did it at once, so four workers each held about 1.9 GB before their first test, and on
#  PR 482's Linux run one of them was killed mid-test (gw3, test_w1975_a_reserved_..., no assertion failed). That
#  test's own body adds about 70 MB. A worker that loads the pyc instead starts at about 140 MB.
#  So the xdist CONTROLLER, before any worker exists, has a short-lived child pytest collect the spine once (which
#  writes the rewritten pyc and then exits, its memory with it); each worker then loads that pyc. It is skipped when
#  the pyc for this Python and pytest is already newer than the source, and any failure only leaves the workers to
#  rewrite as before: every assertion is still rewritten, exactly as it was.
_PYC_WARM_CHILD = "WORKSTATION_SPINE_PYC_WARM_CHILD"


def _warm_the_spine_pyc(config):
    if hasattr(config, "workerinput") or os.environ.get(_PYC_WARM_CHILD):
        return
    opt = getattr(config, "option", None)
    if not getattr(opt, "numprocesses", None) or getattr(opt, "assertmode", "rewrite") != "rewrite":
        return
    try:
        import subprocess
        spine = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_mvp_spine.py")
        pyc = os.path.join(os.path.dirname(spine), "__pycache__",
                           f"test_mvp_spine.{_sys.implementation.cache_tag}-pytest-{pytest.__version__}.pyc")
        if os.path.exists(pyc) and os.path.getmtime(pyc) >= os.path.getmtime(spine):
            return
        env = {k: v for k, v in os.environ.items()
               if k not in ("WORKSTATION_STALL_DUMP", "WORKSTATION_RUN_PROGRESS", "PYTEST_ADDOPTS")}
        env[_PYC_WARM_CHILD] = "1"
        subprocess.run([_sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:xdist",
                        "-p", "no:cacheprovider", spine], cwd=str(config.invocation_params.dir), env=env,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
    except Exception:          # noqa: BLE001 - the workers then rewrite it themselves, as before
        pass


#  G192 (W3537) - THE SUITE IN PARTS THAT ARE COMPLEMENTS BY CONSTRUCTION. CI runs the suite of each system in two jobs at
#  the same time, `--suite-part 1/2` and `--suite-part 2/2`. There is no list of tests: the part of a test is one number,
#  a hash of its name modulo the number of parts, so a test (also one written tomorrow) is in exactly one part. The name is
#  the FILE, so a file's fixtures and order stay together, but for the spine: that one file is 1,800 of 4,600 tests and
#  60 to 67% of the time of eleven runs of 26 and 27 December 2026, so its tests are parted by their own names (without
#  the parameters). sha256, not hash(): Python salts hash() anew in every process, and each worker must find the same.
#  An OPTION and not an environment variable: a test here starts pytest itself, and a child that inherited a part would
#  drop the tests it was asked for and say nothing. Without the option every test runs; a part that makes no sense stops
#  the run (exit 4) before a test starts.
_PARTED_BY_TEST = "test_mvp_spine.py"


def suite_part_of(nodeid: str, of: int) -> int:
    """The one part, 1 to `of`, that holds this test."""
    import hashlib
    file, _, test = nodeid.partition("::")
    name = file.replace("\\", "/").rsplit("/", 1)[-1]
    if name == _PARTED_BY_TEST:
        name += "::" + test.split("[", 1)[0]
    return int(hashlib.sha256(name.encode("utf-8")).hexdigest(), 16) % of + 1


def suite_part_asked(config):
    """(part, of), or None when the whole suite is asked for."""
    import re
    said = getattr(getattr(config, "option", None), "suite_part", None)
    if said is None:
        return None
    m = re.fullmatch(r"([1-9][0-9]?)/([1-9][0-9]?)", said, re.ASCII)
    if not m or int(m[1]) > int(m[2]):
        raise pytest.UsageError(f"--suite-part takes N/OF, as in 1/2, with N from 1 to OF; it was given {said!r}")
    return int(m[1]), int(m[2])


def pytest_addoption(parser):
    parser.addoption("--suite-part", action="store", default=None, metavar="N/OF",
                     help="run part N of OF of the suite; the parts together are the whole and share no test")


def pytest_collection_modifyitems(config, items):
    asked = suite_part_asked(config)
    if asked is None:
        return
    part, of = asked
    others = [i for i in items if suite_part_of(i.nodeid, of) != part]
    if others:
        config.hook.pytest_deselected(items=others)          # said as deselected, as -k's are
        items[:] = [i for i in items if suite_part_of(i.nodeid, of) == part]


def pytest_configure(config):
    #  RUNS IN EVERY PROCESS, controller and workers alike — which is exactly what is needed, because each
    #  one must decide for itself whether it may write the shared progress file, and each must arm its own
    #  watchdog: a stalled WORKER is the thing FU-301 needs a stack from, and only that worker can take it.
    _IS_WORKER["v"] = hasattr(config, "workerinput")
    suite_part_asked(config)                    # G192 - a part that makes no sense stops the run here, before a worker starts
    if not _IS_WORKER["v"] and hasattr(config, "pluginmanager"):
        config.pluginmanager.register(_NamesEachFailureAsItHappens(config), "g192_names_each_failure")
    _warm_the_spine_pyc(config)
    if _STALL_DIR:
        try:
            os.makedirs(_STALL_DIR, exist_ok=True)
            _who = "controller"
            if _IS_WORKER["v"]:
                _who = str(config.workerinput.get("workerid") or "worker")
            #  ONE FILE PER PROCESS. Six workers sharing one file would interleave six tracebacks into
            #  something nobody could read, which is the shape of defect this round is already fixing in
            #  the progress file one layer along.
            _STALL_FH["f"] = open(os.path.join(_STALL_DIR, f"stall-{_who}.txt"),
                                  "w", encoding="utf-8", buffering=1)
            _STALL_FH["f"].write(f"# {_who}: armed, dumps every thread if no test finishes for "
                                 f"{_STALL_AFTER_S:.0f}s\n")
            _arm_stall_dump()
        except Exception:      # noqa: BLE001
            _STALL_FH["f"] = None


def _write_progress():
    if not _RUN_PROGRESS:
        return
    try:
        tmp = _RUN_PROGRESS + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"collected": _collected_total["n"], "reported": len(_reported_nodes)}, fh)
        os.replace(tmp, _RUN_PROGRESS)
    except OSError:
        # A progress file that cannot be written must never break the run it is observing.
        pass


#  OPTIONAL, BECAUSE THE PLUGIN THAT DEFINES THIS HOOK IS OPTIONAL (W590). pluggy validates hook
#  NAMES against the registered plugins, so with pytest-xdist absent an undeclared xdist hook makes
#  check_pending() raise PluginValidationError - an INTERNALERROR, exit 3, no tests run at all. That
#  is what CI hit the moment it stopped skipping this file, and it is also the unexplained exit 3
#  test_w537 had been reporting since W577: the child pytest it spawns loads this conftest. A hook
#  name is a dependency surface just as an import is. Declaring it optional is the mechanism pluggy
#  provides for a hook belonging to a plugin that may not be installed; under xdist nothing changes.
@pytest.hookimpl(optionalhook=True)
def pytest_xdist_node_collection_finished(node, ids):
    # W539 — THE PARALLEL DENOMINATOR. Under xdist each WORKER collects its own shard, so the
    # controller's pytest_collection_finish sees no items and `collected` stayed null: run_verdict
    # answered NOT KNOWN for a parallel run that finished perfectly. Measured on W539's proof run.
    # That is the mode this detector exists for — FU-301's stalls are PARALLEL stalls — so being blind
    # here made it blind where it matters. xdist fires this on the CONTROLLER once per worker with that
    # worker's ids; their union is the true total, and a union rather than a sum because a reruns or
    # re-collection must not double-count.
    if _RUN_PROGRESS:
        _xdist_ids.update(ids or ())
        _collected_total["n"] = len(_xdist_ids)
        _write_progress()


def pytest_collection_finish(session):
    # THE CONTROLLER OWNS THE TOTAL. Each xdist worker collects only its own shard, so a worker writing
    # here would report its shard as the whole run and a stall would read as a complete short run.
    #
    # AND IT MUST BE THE SELECTED SET, NOT THE COLLECTED ONE. This first used
    # pytest_collection_modifyitems, which runs BEFORE -k deselection: a filtered run then reported 532
    # collected against 1 reported, so every selector read as INCOMPLETE. That is a false positive on
    # exactly the runs each round depends on, and it would have made this detector useless while
    # appearing to work. pytest_collection_finish runs after every modifyitems hook, so session.items
    # is what will actually RUN.
    if _RUN_PROGRESS and not hasattr(session.config, "workerinput"):
        # W539 — do not overwrite a total the xdist hook already established from the workers'
        # ids. On the controller of a parallel run session.items is empty, and writing 0 here
        # would turn a correct denominator back into a wrong one.
        if not _xdist_ids:
            _collected_total["n"] = len(session.items)
        _write_progress()


def pytest_runtest_logreport(report):
    """One terminal outcome per test: the call phase, or a setup that skipped or failed without one.

    THE CONTROLLER OWNS THIS FILE, and W567 measured what it cost that this hook did not say so. It had
    no controller guard, so under xdist it fired in every worker too and all seven processes wrote the
    same path. A worker never sets the collected total — both hooks that do are controller-only — so a
    worker writes `collected: null`, and it counts only its OWN shard. WHOSE WRITE IS LAST IS A RACE, and
    on a run that never finishes there is no `pytest_sessionfinish` to settle it.

    DRIVEN, BEFORE AND AFTER. A parallel run sampled mid-flight read {collected: 564, reported: 70} —
    correct, because a controller write happened to be last. The same run, once its processes were gone,
    left {collected: null, reported: 10} on disk: a worker's shard count, at a multiple of ten from the
    gate below, with no total. That is FU-362's live-stall measurement reproduced exactly, and the
    consequence is the row's own words: run_verdict then answers NOT KNOWN *because no collected count
    exists*, rather than INCOMPLETE *because a short reported count was compared against a known total*,
    which is the route it was designed to detect a stall by. A gate that reaches the right answer by the
    wrong route gives the wrong answer when the route changes.

    xdist forwards every worker's report to the controller, so the controller sees them all: guarding the
    write loses no counts and makes the numerator and the denominator come from one process.
    """
    _terminal = (report.when == "call"
                 or (report.when == "setup" and report.outcome in ("skipped", "failed")))
    #  THE WATCHDOG IS RE-ARMED IN EVERY PROCESS, before the controller guard below. A stalled WORKER is
    #  what FU-301 needs a stack from and only that worker can take one, so this must not be behind a
    #  guard that silences workers.
    if _terminal:
        _arm_stall_dump()
    if getattr(report, "start", None) and not _IS_WORKER["v"]:
        _node = getattr(report, "node", None)
        _SPANS.append((_node.gateway.id if _node is not None else "", report.start, report.stop, report.nodeid))
    if not _RUN_PROGRESS or _IS_WORKER["v"]:
        return
    if _terminal:
        _reported_nodes.add(report.nodeid)
        if len(_reported_nodes) % 10 == 0:
            _write_progress()


class _NamesEachFailureAsItHappens:
    """G192 (W3537) - A RUN CUT SHORT STILL SAYS WHICH TESTS FAILED. pytest names the failed tests after the last one has
    ended, so when a time limit stopped run 52085239714 at 97% its 12 failures were 12 letters F and no name. Registered
    on the controller only (xdist brings it every worker's report, a dead worker's test too) and flushed, since what ends
    a run gives no time to. The test's name and nothing else, spelled as the names at the end of a finished run spell it (those
    stay as they were): no assertion text and no captured output."""

    def __init__(self, config):
        self._config = config

    def pytest_runtest_logreport(self, report):
        if not report.failed:
            return
        try:
            tr = self._config.pluginmanager.get_plugin("terminalreporter")
            if tr is not None:
                where = "" if report.when == "call" else f" (in its {report.when})"
                tr.write(f"\nFAILED NOW {report.nodeid}{where}\n", flush=True)
        except Exception:          # noqa: BLE001 - an instrument never breaks the run it reports on
            pass


def pytest_sessionfinish(session, exitstatus):
    #  W889 (FU-1141) - a worker hands what the gateway's rate limiter cost it to the controller, which says it
    if hasattr(session.config, "workerinput") and isinstance(getattr(session.config, "workeroutput", None), dict):
        session.config.workeroutput["w889_limiter"] = _limiter_figures()
    # Writes the final count when the run DOES finish. Its ABSENCE is what the verdict reader detects.
    _write_progress()
    #  AND DISARM THE WATCHDOG, in every process. A run that finished must leave no pending timer: with
    #  repeat=True an un-cancelled one would dump tracebacks into a file after the session was over,
    #  which reads as a stall that never happened. An instrument that reports a defect it did not observe
    #  is worse than one that is silent.
    if _STALL_FH["f"] is not None:
        try:
            import faulthandler
            if _STALL_WATCH["stop"] is not None:
                _STALL_WATCH["stop"].set()
                _STALL_WATCH["thread"].join(10)      # so it cannot arm the native timer again after this
            faulthandler.cancel_dump_traceback_later()
            _STALL_FH["f"].write(f"# disarmed: the session finished with exit status {exitstatus}\n")
            _STALL_FH["f"].flush()
        except Exception:      # noqa: BLE001
            pass
    _look_through_the_folders_left(session, exitstatus)


# ── W889 (FU-1141) — WHAT THE GATEWAY'S RATE LIMITER COST THIS RUN ─────────────────────────────────────────────
#  Every model call the suite makes goes through the gateway's rate limiter, at the default 20 calls a minute per
#  process, and nothing said how long the calls waited in it. The row asks for that share to be measured before a
#  default is chosen. So each process reads the limiter's own counters at the end of its session. It never imports
#  the gateway to do it: a process that never imported it never used it. An xdist worker hands its figures to the
#  controller, and the controller says them in one line before the summary. A serial run says its own.
_LIMITER_T0 = {"t": None}
_LIMITER_BY_WORKER: dict = {}


def pytest_sessionstart(session):
    _LIMITER_T0["t"] = _time889.monotonic()


def _limiter_figures() -> dict:
    """This process's figures, read from the limiter's counters. Never raises."""
    t0 = _LIMITER_T0["t"]
    process_s = round(_time889.monotonic() - t0, 1) if t0 is not None else None
    gw = _sys.modules.get("agentic_core.ai.gateway")
    if gw is None:
        return {"imported": False, "process_s": process_s}
    try:
        figures = dict(gw.limiter_stats())
    except Exception as e:     # noqa: BLE001 - said in the line; an instrument never breaks the run it reports on
        return {"imported": True, "problem": type(e).__name__, "process_s": process_s}
    figures.update(imported=True, process_s=process_s)
    return figures


def limiter_line(figures: dict) -> str:
    """The one line a run ends with. `figures` maps a process to what _limiter_figures read there (None when nothing
    came back). The line sums the processes that used the gateway, then gives each process's own figures."""
    used = {k: v for k, v in figures.items() if isinstance(v, dict) and v.get("imported") and "calls" in v}
    parts = []
    for k in sorted(figures):
        v = figures[k]
        if not isinstance(v, dict):
            parts.append(f"{k}: no figures came back")
        elif not v.get("imported"):
            parts.append(f"{k}: the gateway was not imported")
        elif "calls" not in v:
            parts.append(f"{k}: not read ({v.get('problem')})")
        else:
            parts.append(f"{k}: {v['calls']} calls, {v['waited']} waited, {v['slept_s']:.1f}s slept")
    head = "gateway rate limiter (FU-1141):"
    if not used:
        return f"{head} no process used it [{'; '.join(parts)}]"
    calls = sum(v["calls"] for v in used.values())
    waited = sum(v["waited"] for v in used.values())
    slept = sum(v["slept_s"] for v in used.values())
    inside = sum(v["in_limiter_s"] for v in used.values())
    process_s = sum(v.get("process_s") or 0 for v in used.values())
    #  the share is of the sleep: callers' time inside the limiter overlaps when they wait together, so it is said
    #  per caller and never as a share of the process's time
    share = f"{slept / process_s:.1%} of {process_s:.0f} process-seconds" if process_s else "a share not known"
    limits = "/".join(str(r) for r in sorted({v["rpm"] for v in used.values()}))
    return (f"{head} {calls} calls in {len(used)} process(es), {waited} waited; it slept {slept:.1f}s, {share}, "
            f"and callers spent {inside:.1f}s inside it, counted per caller; at {limits} a minute "
            f"[{'; '.join(parts)}]")


@pytest.hookimpl(optionalhook=True)
def pytest_testnodedown(node, error):
    #  W889 - the controller keeps what each worker handed over. A worker that went down handed nothing, and says so.
    try:
        _LIMITER_BY_WORKER[str(node.gateway.id)] = (getattr(node, "workeroutput", None) or {}).get("w889_limiter")
    except Exception:          # noqa: BLE001 - an instrument never breaks the run it reports on
        pass


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    if hasattr(config, "workerinput"):
        return
    #  G169 (FU-3006) - the run says whether it was sealed: a passing suite looks the same either way
    terminalreporter.write_line(_net_seal.line())
    #  G192 - half a suite that passed looks like a whole one
    asked = suite_part_asked(config)
    if asked:
        terminalreporter.write_line(f"this run was part {asked[0]} of {asked[1]} of the suite, not the whole of it")
    if _LIMITER_BY_WORKER:
        figures = dict(_LIMITER_BY_WORKER)
    elif config.pluginmanager.has_plugin("dsession"):
        figures = {"the workers": None}          # a parallel run whose workers handed nothing back
    else:
        figures = {"this process": _limiter_figures()}
    try:
        terminalreporter.write_line(limiter_line(figures))
    except Exception:          # noqa: BLE001 - an instrument never breaks the run it reports on
        pass


#  FU-9906 (G188) - EVERY RUN ENDS WITH A LOOK THROUGH THE DATA FOLDERS IT LEFT: each test's own and each worker's. A file the
#  platform wrote there that no row of docs/RETENTION_REGISTER.json names is in no snapshot, no erasure and no bundle, and
#  nobody was told. No list foresees such a store, so the folders are read (integration_tests/stores_copied.py look).
HOW_TO_NAME_ONE = (
    "To mend one: if the platform writes it, add a row to `stores` in docs/RETENTION_REGISTER.json (copy the row capital_fund_created.json): "
    "`lives` is its path under the data folder, with * for an id; `writer` and `kind` are what python -c \"from agentic_core import "
    "retention as r; print(r.enumerate_stores())\" says of it; `holds` what it keeps of a person; `erasure` or `kept`. Then name it in "
    "agentic_core/migration/bundle.py (a rule, or LEFT_OUT with why) and, if a later record in it is somebody's no, in "
    "agentic_core/older_copies.py. If only a test makes it, add its path to TESTS_OWN in integration_tests/stores_copied.py.")
_SPANS = []                  # (worker or "", start, stop, test) of each test's phases, as the controller hears them


def _who_wrote(path, base, spans):
    """The test that wrote a file, as far as it can be told: by its own folder under the run's base, else by the worker whose
    folder it is in and the time the file was last written."""
    import re
    rel = os.path.relpath(path, base).replace(os.sep, "/")
    if not rel.startswith(".."):
        first = [p for p in rel.split("/") if not p.startswith("popen-")][0]
        return f"{first} (its own folder)"
    w = re.search(r"__(gw\d+)", path)
    at = os.path.getmtime(path)
    names = [t for g, a, b, t in spans if g == (w.group(1) if w else "") and a <= at <= b + 0.5]
    return names[-1] if names else "a test that is not known"


def _workers_folders(root):
    """The data folder of each worker beside ROOT, as _per_worker names it: before an extension (mktemp's tmp.AbC has one)."""
    import glob
    base, ext = os.path.splitext(root)
    return glob.glob(f"{glob.escape(base)}__gw*{glob.escape(ext)}")


def _look_through_the_folders_left(session, exitstatus):
    if hasattr(session.config, "workerinput") or session.config.getoption("collectonly", False):
        return                                          # a worker: the run that started it looks through all of them
    import stores_copied
    factory = getattr(session.config, "_tmp_path_factory", None)
    root = os.environ["DATA_DIR"]
    tops = [str(factory.getbasetemp())] if factory is not None else []
    try:
        bare, looked = stores_copied.look([*tops, root, *_workers_folders(root)])
    except Exception as exc:                             # noqa: BLE001 - a look that could not be made is no clean look
        bare, looked = {f"the look could not be made ({type(exc).__name__}: {str(exc)[:200]})": []}, 0
    tr = session.config.pluginmanager.get_plugin("terminalreporter")
    if bare:
        if tr is not None:
            tr.write_line("")
            tr.write_line(f"STORES NOBODY NAMED (FU-9906): looked in {looked} data folders. " + HOW_TO_NAME_ONE, red=True)
            for k, paths in bare.items():
                by = sorted({_who_wrote(p, tops[0] if tops else root, _SPANS) for p in paths[:50]})
                tr.write_line(f"  {k}  in {len(paths)} place(s), written by: {', '.join(by[:5]) or 'not known'}")
        if int(exitstatus) == 0:
            session.exitstatus = 1
