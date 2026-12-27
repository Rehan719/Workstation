"""W1737 (P5.10 clause 1; FU-1870; V44's W1220 and W1221) - THE READ CENSUS: every mounted GET and every declared
preview is called on a fresh data root, and nothing it calls may write what docs/READ_CENSUS.json does not declare
with its reason.

    python scripts/read_census.py --json [--pass nobody|reader] [--plant] [--doc docs/READ_CENSUS.json]

Run it with the isolation variables (DATA_DIR, WORKSTATION_DATA_DIR, WORKSTATION_UEG_PATH, PROJECTS_DIR,
SYNTHESIS_OUTPUT_DIR, PROPOSALS_DIR, LISTINGS_DIR; test_w601's list) set under one fresh, EMPTY directory and
AI_DISABLE_LOCAL=1. It refuses a root that is not empty (so it can never walk a real store), a variable outside the
root, and any outbound socket. It seeds one entity, one change and one deliverable, stops the heartbeat, then calls
every mounted GET (streams skipped by path, as test_w1075 does) and every declared preview. Around each call it
snapshots every file under the root and the event chain's file (size, mtime_ns) and six in-memory meters: the energy
simulator's advance (biobus._update_atp), the signals fired (biobus.fire_signal), the gateway's completions
(query_meta), the immune system's events (record and observe), and the document-control registry's commits. A
change is confirmed by one re-call before it is a finding; a change the re-call does not repeat is a FIRST-TOUCH
creation (a read that creates a store the first time), and is a finding unless declared on first_touch.

The reader pass (--pass reader) needs sign-in on in ITS OWN environment, as the test passes it (this script never
sets it): it files one reader account (the read-only role) and calls every GET again as that reader.

--plant mounts, in this process only, a router of seven GETs that each write through one meter (a file under the root,
an event on the chain, the simulator, a completion, an immune event, a document-control commit) or create a store on
their first call only: a census that is blind to any of them says so. Nothing here is a certification (P5.10's boundary): it says what was called and what
changed."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import pathlib
import re
import signal
import socket
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
ISOLATION = ("DATA_DIR", "WORKSTATION_DATA_DIR", "WORKSTATION_UEG_PATH", "PROJECTS_DIR", "SYNTHESIS_OUTPUT_DIR",
             "PROPOSALS_DIR", "LISTINGS_DIR")
STREAMS = ("stream", "/events", "/sse", "/ws")                     # skipped by path, as test_w1075 does
NOTHING_SAVED = re.compile(r"nothing is saved|saves nothing|stores nothing|nothing is stored|read-only",
                           re.IGNORECASE)
METERS = ("atp", "signal", "completion", "immune", "document_control")
EFFECTS = ("file", "first_touch") + METERS
PASSES = ("nobody", "reader")
MIN_REASON = 30
CALL_SECONDS = 30
PLANT_PREFIX = "/api/v1/w1737-plant"


#  W1975 (F05; the Qur'an reads' cache) - every reach outward a call made (a name looked up, a socket refused). A read
#  that writes only what it fetched (a cache written after a fetch) writes nothing here, since every fetch is refused;
#  its declaration on first_touch carries "after_fetch" and is met by the reach itself, so it is never stale unseen.
REACHED: list = []


class Refused(SystemExit):
    pass


def refuse(why: str):
    raise Refused(f"read_census: REFUSED - {why}")


def fresh_root() -> pathlib.Path:
    """The root every isolation variable lies under: it must exist and be empty, so a real store is never walked."""
    data = os.environ.get("DATA_DIR")
    if not data:
        refuse("DATA_DIR is not set: the census runs only on a fresh data root")
    root = pathlib.Path(data).resolve()
    if not root.is_dir():
        refuse(f"the data root {root} is not a directory")
    if any(root.iterdir()):
        refuse(f"the data root {root} is not empty: the census walks only a fresh root, never a real store")
    for k in ISOLATION:
        v = os.environ.get(k)
        if not v:
            refuse(f"{k} is not set (test_w601's isolation variables are each set under the fresh root)")
        p = pathlib.Path(v).resolve()
        if p != root and root not in p.parents:
            refuse(f"{k} is {p}, outside the fresh root {root}")
    if os.environ.get("AI_DISABLE_LOCAL") != "1":
        refuse("AI_DISABLE_LOCAL is not 1: no model runs during the census")
    return root


def no_outbound():
    """Every socket connect refused: a read that reaches out is not allowed to, and says where. One is let through:
    Windows has no socketpair of its own, so socket.socketpair joins two loopback sockets of this process (asyncio's
    event loop makes its self-pipe that way each time one is made); that connect, from that function, to loopback."""
    _connect = socket.socket.connect
    #  G156 (FU-3447): with this process's every socket refused, the Qur'an reads are measured as they are where the Owner
    #  has the publisher's setting on: the reach outward is then seen and refused here. Set for this process alone.
    os.environ["QURAN_TEXT_FETCH"] = "true"

    def _refuse(self, address, *a, **k):
        REACHED.append(repr(address))                 # W1975 - every reach outward is recorded, then refused
        raise ConnectionRefusedError(f"read_census refuses an outbound socket to {address!r}")

    def _connect_or_refuse(self, address, *a, **k):
        caller = sys._getframe(1).f_code             # (named socketpair itself before Python 3.12.4)
        if (caller.co_name in ("_fallback_socketpair", "socketpair") and caller.co_filename == socket.__file__
                and isinstance(address, tuple) and str(address[0]) in ("127.0.0.1", "::1")):
            return _connect(self, address, *a, **k)
        return _refuse(self, address, *a, **k)
    socket.socket.connect = _connect_or_refuse
    socket.socket.connect_ex = _refuse
    socket.create_connection = lambda address, *a, **k: _refuse(None, address)
    #  W1975 (F05) - a name looked up outside this machine is a reach outward too, recorded and answered as before (a
    #  client that cannot resolve the name never reaches connect, and its reach would go unseen)
    _getaddrinfo = socket.getaddrinfo

    def _looked_up(host, *a, **k):
        if host not in (None, "localhost", "127.0.0.1", "::1", b"localhost", b"127.0.0.1", b"::1"):
            REACHED.append(repr(host))
        return _getaddrinfo(host, *a, **k)
    socket.getaddrinfo = _looked_up
    #  and an event loop's connect: on Windows the proactor connects with ConnectEx, never through socket.connect, so
    #  an async client's request (httpx, by anyio) went out there unrefused, and a read that fetches wrote what it got
    #  (GET /qep/suwar's cache, seen on the Windows job only). Every loop's sock_connect is refused the same way.
    import asyncio.base_events
    import asyncio.proactor_events
    import asyncio.selector_events

    async def _refuse_async(self, sock, address):
        _refuse(sock, address)
    for cls in (asyncio.base_events.BaseEventLoop, asyncio.proactor_events.BaseProactorEventLoop,
                asyncio.selector_events.BaseSelectorEventLoop):
        cls.sock_connect = _refuse_async


def snapshot(root: pathlib.Path, ueg: pathlib.Path) -> dict:
    """Every file under the root, and the event chain's own files ({relative path: (size, mtime_ns)}). The chain's
    files (the ledger WORKSTATION_UEG_PATH names, and what sits beside it with its name) are read by their own
    path, apart from the walk, so the chain is in the snapshot wherever the variable puts it."""
    out = {}
    chain = str(ueg)
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            p = pathlib.Path(dirpath) / f
            if str(p).startswith(chain):
                continue                                 # the chain's files: read below by their own path
            try:
                st = p.stat()
            except OSError:
                continue
            out[p.relative_to(root).as_posix()] = (st.st_size, st.st_mtime_ns)  # POSIX, as declared
    for p in sorted(ueg.parent.glob(ueg.name + "*")) if ueg.parent.is_dir() else []:
        try:
            st = p.stat()
        except OSError:
            continue
        out["chain:" + p.name] = (st.st_size, st.st_mtime_ns)          # W1737 - the event chain, by its path
    return out


def changed(a: dict, b: dict) -> list:
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


class Meters:
    """The in-memory meters, each a count of calls: wrapped on the process-wide singletons the app uses."""

    def __init__(self):
        self.n = dict.fromkeys(METERS, 0)
        from agentic_core.organism.biobus import biobus
        from agentic_core.organism.immune import immune
        from agentic_core.ai.gateway import gateway
        from agentic_core.vbs.dcms import DocumentControlManagementSystem as _DC
        self._wrap(biobus, "_update_atp", "atp")
        self._wrap(biobus, "fire_signal", "signal")
        self._wrap(gateway, "query_meta", "completion", is_async=True)
        self._wrap(immune, "record", "immune")
        self._wrap(immune, "observe", "immune")
        self._wrap(_DC, "commit_artifact", "document_control", is_async=True)

    def _wrap(self, obj, name, meter, is_async=False):
        real = getattr(obj, name)
        meters = self.n
        if is_async:
            async def counted(*a, **k):
                meters[meter] += 1
                return await real(*a, **k)
        else:
            def counted(*a, **k):
                meters[meter] += 1
                return real(*a, **k)
        if isinstance(obj, type):                     # a class: every instance is counted
            def method(self_, *a, **k):
                meters[meter] += 1
                return real(self_, *a, **k)
            setattr(obj, name, method)
        else:
            setattr(obj, name, counted)

    def read(self) -> dict:
        return dict(self.n)


def plant(app):
    """Seven GETs mounted only in this process: six each writing through one meter, one creating a store once."""
    from fastapi import APIRouter
    r = APIRouter(prefix=PLANT_PREFIX)

    @r.get("/file")
    async def _file():
        from agentic_core.config import data_path
        p = data_path("w1737_planted.json")
        p.write_text(json.dumps({"n": (json.loads(p.read_text()) if p.exists() else {"n": 0})["n"] + 1}),
                     newline="\n")                       # base-fix 2026-11-29 (test_w1189): LF on every machine
        return {"ok": True}

    @r.get("/chain")
    async def _chain():
        from agentic_core.gaas.v5.ueg import UEGLogger
        UEGLogger().log({"type": "w1737_planted_read", "level": "info"})
        return {"ok": True}

    @r.get("/simulator")
    async def _sim():
        from agentic_core.organism.biobus import biobus
        biobus._atp_last_update = 0.0
        biobus.organism_context()
        return {"ok": True}

    @r.get("/completion")
    async def _completion():
        from agentic_core.ai.gateway import gateway
        await gateway.query_meta("w1737 a planted read that runs a completion", agent="w1737_plant")
        return {"ok": True}

    @r.get("/immune")
    async def _immune():
        from agentic_core.organism.immune import immune
        immune.record("w1737_plant", "w1737_planted")
        return {"ok": True}

    @r.get("/document-control")
    async def _dc():
        from agentic_core.vbs.dcms import DocumentControlManagementSystem
        from agentic_core.config import data_path
        dc = DocumentControlManagementSystem(str(data_path("w1737_plant_dc")))
        await dc.commit_artifact("w1737-plant", {"n": 1}, "w1737")
        return {"ok": True}

    @r.get("/first-touch")
    async def _first():
        from agentic_core.config import data_path
        p = data_path("w1737_planted_store.json")
        if not p.exists():                                   # a store a read creates the first time only
            p.write_text("[]", newline="\n")               # base-fix 2026-11-29 (test_w1189): LF
        return {"ok": True}

    app.include_router(r)
    return {f"{PLANT_PREFIX}/{x}" for x in ("file", "chain", "simulator", "completion", "immune",
                                            "document-control", "first-touch")}


def entityish(n: str) -> bool:
    return n in {"vsb_id", "entity_id", "twin_id", "scope", "vid"} or "vsb" in n or n.endswith("entity_id")


def fill_value(field, seeds: dict, name: str):
    if entityish(name):
        return seeds["vsb_id"]
    if name in ("cca_id", "change_id"):
        return seeds["cca_id"]
    if name == "deliverable_id":
        return seeds["deliverable_id"]
    return _fill_for(param_type(field))


def param_type(field):
    """The parameter's declared type. FastAPI's ModelField carries it on field_info.annotation (G63, FU-2222: the
    census read field.annotation or field.type_, which the field no longer has, so a number was filled with a word
    and every GET with a numeric path parameter answered 422 and was never reached)."""
    for t in (getattr(field, "annotation", None), getattr(field, "type_", None),
              getattr(getattr(field, "field_info", None), "annotation", None)):
        if t is not None:
            return t
    return None


def _fill_for(t):
    import enum
    import typing
    origin = typing.get_origin(t)
    if origin is typing.Annotated:
        return _fill_for(typing.get_args(t)[0])
    if origin is typing.Union or type(t).__name__ == "UnionType":
        args = [a for a in typing.get_args(t) if a is not type(None)]
        return _fill_for(args[0]) if args else "w1737-none"
    if origin is typing.Literal:
        return typing.get_args(t)[0]
    if origin in (list, set, tuple):
        return []
    if origin is dict:
        return {}
    if t is bool:
        return False
    if t in (int, float):
        return 1
    if isinstance(t, type) and issubclass(t, enum.Enum):
        return next(iter(t)).value
    if t in (list, set, tuple):
        return []
    if t is dict:
        return {}
    return "w1737-none"


def _required(p) -> bool:
    r = getattr(p, "required", None)
    if r is None:
        fi = getattr(p, "field_info", None)
        r = fi.is_required() if fi is not None and hasattr(fi, "is_required") else False
    return bool(r)


def asks_who(route) -> bool:
    """A route whose dependencies read who is calling (get_current_user, or any dependency named for the user)."""
    seen, stack = set(), [route.dependant]
    while stack:
        d = stack.pop()
        call = getattr(d, "call", None)
        name = getattr(call, "__name__", "")
        if "user" in name or "admin" in name or "principal" in name:
            return True
        for sub in d.dependencies:
            if id(sub) not in seen:
                seen.add(id(sub))
                stack.append(sub)
    return False


class _Timeout(Exception):
    pass


def _alarm(*_a):
    raise _Timeout()


def load_doc(path: pathlib.Path) -> dict:
    doc = json.loads(path.read_text(encoding="utf-8"))
    for k in ("previews", "not_previews", "entries", "first_touch"):
        doc.setdefault(k, [])
    return doc


def open_rows() -> dict:
    reg = json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))
    return {r.get("id"): r.get("status") for r in reg.get("items", []) if isinstance(r, dict)}


def entry_faults(doc: dict) -> list:
    """Each entry and each first-touch declaration carries a reason of at least 30 characters, or a defect naming an
    OPEN row (a closed row excuses nothing, as scripts/literal_outcomes.py's rule); each preview and not-preview its
    why."""
    rows, faults = open_rows(), []
    for kind in ("entries", "first_touch"):
        for e in doc[kind]:
            where = f"{kind}: {e.get('method')} {e.get('path')} {e.get('effect', '')}".strip()
            if e.get("effect") not in EFFECTS and kind == "entries":
                faults.append(f"{where}: effect is not one of {EFFECTS}")
            if e.get("pass") not in PASSES + ("both",):
                faults.append(f"{where}: pass is not nobody, reader or both")
            defect = str(e.get("defect") or "")
            if defect:
                ids = re.findall(r"FU-\d{3,}", defect)
                if not ids or any(rows.get(i) != "open" for i in ids):
                    faults.append(f"{where}: its defect names no open row ({defect[:80]})")
            elif len(str(e.get("reason") or "").strip()) < MIN_REASON:
                faults.append(f"{where}: its reason is under {MIN_REASON} characters and it names no defect")
    for kind in ("previews", "not_previews"):
        for e in doc[kind]:
            if len(str(e.get("why") or "").strip()) < MIN_REASON:
                faults.append(f"{kind}: {e.get('method')} {e.get('path')}: its why is under {MIN_REASON} characters")
    return faults


def covers(e: dict, method: str, path: str, effect: str, pas: str) -> bool:
    return (e.get("method"), e.get("path"), e.get("effect")) == (method, path, effect) and e.get("pass") in (pas, "both")


def git_status() -> str:
    try:
        return subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=ROOT,
                              capture_output=True, text=True, timeout=120).stdout
    except Exception as e:                                   # noqa: BLE001 - said, never read as clean
        return f"git status could not be read: {type(e).__name__}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--pass", dest="pas", choices=PASSES, default="nobody")
    ap.add_argument("--plant", action="store_true")
    ap.add_argument("--doc", default=str(ROOT / "docs" / "READ_CENSUS.json"))
    ap.add_argument("--only", default="", help="a path prefix: walk only the GETs under it (a probe, never a pass)")
    args = ap.parse_args(argv)
    root = fresh_root()
    ueg = pathlib.Path(os.environ["WORKSTATION_UEG_PATH"]).resolve()
    no_outbound()
    git_before = git_status()
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)
    doc = load_doc(pathlib.Path(args.doc))
    from fastapi.routing import APIRoute
    from fastapi.testclient import TestClient
    from agentic_core.app_mvp import app
    from agentic_core.organism import heartbeat as hb
    from agentic_core.auth import core as ac
    if args.pas == "reader" and not ac.auth_enabled():
        refuse("the reader pass needs sign-in on in this process's own environment, as the test passes it")
    if args.pas == "nobody" and ac.auth_enabled():
        refuse("the nobody pass runs with sign-in off")
    planted = plant(app) if args.plant else set()
    out = {"pass": args.pas, "planted": sorted(planted), "examined": 0, "answered_2xx": 0, "not_reached": [],
           "findings": [], "first_touch": [], "allowed": [], "stale": [], "previews_called": [],
           "asking_examined": 0, "asking_2xx": 0, "undeclared_nothing_saved": [], "entry_faults": entry_faults(doc)}
    with TestClient(app) as c:
        async def _stop():
            hb.heartbeat.stop()
            t = hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
        c.portal.call(_stop)
        headers = {}
        if args.pas == "reader":
            import time as _time
            import uuid as _uuid

            def account(name, role):
                """one made-up account in the shape the store keeps (as _ensure_admin writes one), and its token"""
                users = ac._load_users()
                users[name] = {"user_id": str(_uuid.uuid4()), "username": name,
                               "hashed_password": ac._pwd_ctx.hash("w1737-pw-12345"), "role": role,
                               "created_at": _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime()), "api_keys": []}
                #  G146 (FU-3134) - this census's own throwaway store: its made-up accounts stand for ones a gated route
                #  made, or the core's gate refuses every read of them and the census measures nothing
                from agentic_core.auth import account_origin
                account_origin.stamp(users[name], "register", gate_asked=True)
                ac._save_users(users)
                tok = c.post("/api/v1/auth/token", data={"username": name, "password": "w1737-pw-12345"})
                if tok.status_code != 200:
                    refuse(f"the made-up {role} account could not sign in ({tok.status_code})")
                return {"Authorization": "Bearer " + tok.json()["access_token"]}
            headers = account("w1737-reader", ac.READ_ONLY_ROLE)      # the read-only role every GET is called as
            seed_h = account("w1737-seeder", "user")                  # the person whose entity, change and work
        else:
            seed_h = {}
        est = c.post("/api/v1/genesis/establish", headers=seed_h, json={
            "problem": "w1737 a made-up mission for the read census", "ship_output": False, "name": "W1737 Census"})
        vid = (est.json() or {}).get("vsb_id") if est.status_code == 200 else None
        cca = c.post("/api/v1/cca/submit", headers=seed_h, json={"title": "w1737 a made-up change",
                                                                "description": "w1737 the census's seeded change",
                                                                "vsb_id": vid})
        dlv = c.post("/api/v1/deliverables/produce", headers=seed_h, json={
            "type": "report", "title": "w1737 a made-up report", "brief": "w1737 the census's seeded deliverable"})
        seeds = {"vsb_id": vid or "w1737-none",
                 "cca_id": ((cca.json() or {}).get("cca_id") or (cca.json() or {}).get("id")) if cca.status_code == 200
                 else "w1737-none",
                 "deliverable_id": (dlv.json() or {}).get("id") if dlv.status_code == 200 else "w1737-none"}
        out["seeds"] = {k: bool(v and v != "w1737-none") for k, v in seeds.items()}
        meters = Meters()
        if hasattr(signal, "SIGALRM"):
            signal.signal(signal.SIGALRM, _alarm)

            def call(method, path, params=None, body=None):
                signal.alarm(CALL_SECONDS)
                try:
                    return c.request(method, path, headers=headers, params=params, json=body).status_code
                except _Timeout:
                    return "timeout"
                except Exception as e:                       # noqa: BLE001 - a route that raises is said, not hidden
                    return f"raised {type(e).__name__}"
                finally:
                    signal.alarm(0)
        else:
            #  Windows has no SIGALRM: the call runs in a thread of its own and is waited for CALL_SECONDS; one that
            #  has not answered by then is said as a timeout (its thread is a daemon, left to end with the process)
            import threading

            def call(method, path, params=None, body=None):
                got = []

                def _one():
                    try:
                        got.append(c.request(method, path, headers=headers, params=params, json=body).status_code)
                    except Exception as e:                   # noqa: BLE001 - a route that raises is said, not hidden
                        got.append(f"raised {type(e).__name__}")
                t = threading.Thread(target=_one, daemon=True)
                t.start()
                t.join(CALL_SECONDS)
                return got[0] if got else "timeout"

        def measured(method, path, params=None, body=None):
            f0, m0, r0 = snapshot(root, ueg), meters.read(), len(REACHED)
            status = call(method, path, params, body)
            f1, m1 = snapshot(root, ueg), meters.read()
            measured.reached = REACHED[r0:]
            return status, changed(f0, f1), {k: m1[k] - m0[k] for k in METERS if m1[k] != m0[k]}

        targets = []
        prev_paths = {(p.get("method"), p.get("path")) for p in doc["previews"]}
        declared_posts = prev_paths | {(p.get("method"), p.get("path")) for p in doc["not_previews"]}
        mounted = set()
        for route in app.routes:
            if not isinstance(route, APIRoute):
                continue
            for m in route.methods or ():
                mounted.add((m, route.path))
            if "POST" in (route.methods or ()) and NOTHING_SAVED.search(route.endpoint.__doc__ or ""):
                if ("POST", route.path) not in declared_posts:
                    out["undeclared_nothing_saved"].append(route.path)
            if "GET" not in (route.methods or ()) or any(s in route.path for s in STREAMS):
                continue
            if args.only and not route.path.startswith(args.only) and route.path not in planted:
                continue
            dep = route.dependant
            path = route.path
            for p in dep.path_params:
                path = path.replace("{" + p.name + "}", str(fill_value(p, seeds, p.name)))
                path = re.sub(r"\{" + p.name + r":[^}]+\}", str(fill_value(p, seeds, p.name)), path)
            q = {p.name: fill_value(p, seeds, p.name) for p in dep.query_params if _required(p)}
            targets.append(("GET", route.path, path, q or None, None, asks_who(route)))
        for p in doc["previews"]:
            if not args.only:
                targets.append((p["method"], p["path"], p["path"], None, p.get("body"), False))
        for method, template, path, q, body, asking in targets:
            status, files, mets = measured(method, path, q, body)
            if method == "GET":
                out["examined"] += 1
                ok = isinstance(status, int) and 200 <= status < 300
                out["answered_2xx"] += ok
                if not ok:
                    out["not_reached"].append({"path": template, "status": status})
                if asking:
                    out["asking_examined"] += 1
                    out["asking_2xx"] += ok
            else:
                out["previews_called"].append({"path": template, "status": status})
            if measured.reached and any(covers({**e, "effect": "first_touch"}, method, template, "first_touch", args.pas)
                                        and e.get("after_fetch") for e in doc["first_touch"]):
                #  W1975 - a declared write after a fetch: the fetch reached outward and was refused, so it is seen
                out["allowed"].append({"method": method, "path": template, "effect": "first_touch",
                                       "what": [f"reached outward and refused: {measured.reached[0]}"]})
            if not files and not mets:
                continue
            _s2, files2, mets2 = measured(method, path, q, body)          # a change is confirmed by one re-call
            effects = []
            if files2:
                effects.append(("file", files2))
            if set(files) - set(files2):
                effects.append(("first_touch", sorted(set(files) - set(files2))))
            for k in METERS:
                if k in mets2:
                    effects.append((k, mets2[k]))
                elif k in mets:
                    effects.append(("first_touch", [f"{k} meter: {mets[k]}"]))
            for effect, what in effects:
                rec = {"method": method, "path": template, "effect": effect, "what": what}
                book = doc["first_touch"] if effect == "first_touch" else doc["entries"]
                if any(covers(e, method, template, effect, args.pas) for e in book):
                    out["allowed"].append(rec)
                else:
                    (out["first_touch"] if effect == "first_touch" else out["findings"]).append(rec)
        hit = {(a["method"], a["path"], a["effect"]) for a in out["allowed"]}
        for kind in ("entries", "first_touch"):
            for e in doc[kind]:
                key = (e.get("method"), e.get("path"), e.get("effect") if kind == "entries" else "first_touch")
                if e.get("pass") not in (args.pas, "both") or args.only:
                    continue
                if (e.get("method"), e.get("path")) not in mounted:
                    out["stale"].append({**{k: e.get(k) for k in ("method", "path", "effect")},
                                         "why": "names a route that is not mounted"})
                elif key not in hit:
                    out["stale"].append({**{k: e.get(k) for k in ("method", "path", "effect")},
                                         "why": "the route no longer makes the change this entry declares"})
    out["repository_changed"] = git_status() != git_before
    if out["examined"] == 0:
        refuse("it examined nothing")
    if args.json:
        print(json.dumps(out, default=str))      # one line, the last: an import may print before it
    else:
        print(f"read census ({args.pas}): {out['examined']} GETs examined, {out['answered_2xx']} answered 2xx; "
              f"{len(out['findings'])} finding(s), {len(out['first_touch'])} undeclared first-touch creation(s), "
              f"{len(out['stale'])} stale entr(ies), {len(out['entry_faults'])} entry fault(s)")
    bad = (out["findings"] or out["first_touch"] or out["stale"] or out["entry_faults"]
           or out["undeclared_nothing_saved"] or out["repository_changed"])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
