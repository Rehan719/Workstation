"""W2503, W2505 (O02, O03, P12.4, P12.6; merged round G09), W2508 (O04, P12.8; merged round G20: E2) - THE LAB'S DRIVES: named functions that act on one arm's
tester sandbox and return its end state for the verifier. A definition in docs/LAB_EXPERIMENTS.json or
docs/AGENT_ENVIRONMENTS.json names its drive and the digest of its source (record.source_digest).

An arm is {root, code, data, base, transport}: a sandbox scripts/tester_sandbox.py made from the arm's commit, its own
synthetic data root, its own loopback server (base) and an HTTP transport bounded to the loopback. A drive never reads
the real data root, never names a key and never sets a switch; a child process it starts runs in the arm's copy under
the sandbox's block with the network none (agentic_core/sandbox/runner.block_env, WS_SANDBOX_NET=none)."""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import tempfile
from typing import Any, Callable, Dict

ROOT = pathlib.Path(__file__).resolve().parents[2]

#  E1's child: two synthetic entities on the roster, then two threads screening one each, many times over, in the arm's
#  own copy against its own data root. The commit before W1761 read the compliance history before the screen and
#  wrote back what it read; W1761 reads and writes under the lock. Nothing here names a person.
_E1_CHILD = r'''
import json, os, sys, threading
sys.path.insert(0, os.environ["G09_CODE"])
from agentic_core.config import data_path
roster = {v: {"vsb_id": v, "name": "Synthetic entity " + v[-1], "domain": "general", "status": "active",
              "registered_at": "2026-12-12T00:00:0" + v[-1] + "Z", "synthetic": True} for v in ("vsb-g09-a", "vsb-g09-b")}
with open(data_path("living_vsbs.json"), "w", encoding="utf-8", newline="\n") as f:
    json.dump(roster, f)
from agentic_core.organism.heartbeat import screen_living_vsb
rounds = int(os.environ.get("G09_ROUNDS", "8"))
def go(v):
    for _ in range(rounds):
        try:
            screen_living_vsb(v)
        except Exception as e:
            sys.stderr.write(v + ": " + e.__class__.__name__ + "\n")
ts = [threading.Thread(target=go, args=(v,)) for v in roster]
[t.start() for t in ts]
[t.join() for t in ts]
'''


class NotRun(Exception):
    """Owner Sitting 1 (fault 1) - the trial's drive could not run here, so nothing was driven: the runner keeps the
    trial "not run" with this reason, never "fail" (a verifier reading an end state nothing made would score it)."""


def _contained_child(arm: Dict[str, Any], script: str, extra: Dict[str, str], seconds: float) -> Dict[str, Any]:
    from agentic_core.sandbox import contain, runner
    if not contain.POSIX:
        #  Owner Sitting 1 (fault 1): on Windows nothing ran, yet E1's verifier read the empty store and scored "fail"
        raise NotRun("the lab's contained child runs on POSIX only: nothing was run on this machine")
    work = pathlib.Path(tempfile.mkdtemp(prefix="lab-child-", dir=str(arm["root"])))
    try:
        block = work / "block"
        block.mkdir()
        shutil.copyfile(str(runner.BLOCK), str(block / "sitecustomize.py"))
        (work / "child.py").write_text(script, encoding="utf-8", newline="\n")
        benv = runner.block_env(block, pathlib.Path(arm["code"]), pathlib.Path(arm["root"]), ROOT)
        benv["WS_SANDBOX_NET"] = "none"
        benv["WS_SANDBOX_READ"] = os.pathsep.join([p for p in benv["WS_SANDBOX_READ"].split(os.pathsep) if p]
                                                  + [str(arm["code"]), str(work)])
        data = str(arm["data"])
        env = contain.scrubbed_env(str(work), {**benv, "DATA_DIR": data, "WORKSTATION_DATA_DIR": data,
                                               "G09_CODE": str(arm["code"]), **extra})
        r = contain.run_argv([contain.python(), "-s", "-B", str(work / "child.py")], str(work), env, seconds,
                             cpu_seconds=int(seconds) + 5)
        return {"exit": r.get("exit"), "why": str(r.get("stderr") or "")[-300:]}
    finally:
        shutil.rmtree(str(work), ignore_errors=True)


def e1_overlapping_screens(arm: Dict[str, Any], seed: str, trial: int) -> Dict[str, Any]:
    """E1: two entities screened at once in the arm's copy; the end state is the compliance history store."""
    ran = _contained_child(arm, _E1_CHILD, {"G09_ROUNDS": "8", "G09_SEED": str(seed)}, 600.0)
    p = pathlib.Path(arm["data"]) / "vsb_compliance_history.json"
    try:
        hist = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        hist = None
    return {"stores": {"vsb_compliance_history.json": hist}, "child": ran, "expected": ["vsb-g09-a", "vsb-g09-b"]}


STORE_NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,80}\.json$")


def _store_file(data: pathlib.Path, name: Any) -> pathlib.Path:
    """review 1 of G09 - a store an environment seeds or reads is one plain file directly in the arm's data root: a
    name with a folder, a dot-dot or a symbolic link (one the arm's server could plant) is refused, since the drive
    runs in the Owner's own process, outside the block."""
    if not isinstance(name, str) or not STORE_NAME.match(name) or ".." in name:
        raise ValueError(f"an environment's store is a plain .json file name in the arm's data root, not {name!r}")
    p = data / name
    if data.is_symlink() or p.is_symlink() or os.path.realpath(str(p)) != os.path.join(os.path.realpath(str(data)),
                                                                                       name):
        raise ValueError(f"the arm's store {name} is a symbolic link or lies outside its data root: nothing is read "
                         "or written through it")
    return p


ENTITY_ID = re.compile(r"vsb-[a-z0-9][a-z0-9-]{0,40}")
ENTITY_DIR = "vsb_entities"                             # agentic_core/api/vsb.py _VSB_STORE, under the data root


def _seed_entity(data: pathlib.Path, ent: Any, people: Dict[str, str]) -> pathlib.Path:
    """G63 (FU-2685) - one made-up entity record in the arm's data root (vsb_entities/<id>.json), bound to the account
    id of the arm's person it names; an id of another shape, a person the arm did not make, or a path through a link is
    refused, nothing written."""
    if not isinstance(ent, dict) or not isinstance(ent.get("id"), str) or not ENTITY_ID.fullmatch(ent["id"]):
        raise ValueError("an environment's entity is {id: vsb-..., owner: a person of the arm, name}")
    uid = people.get(str(ent.get("owner")))
    if not uid:
        raise ValueError(f"the entity's owner {ent.get('owner')!r} is not a person this arm made")
    folder = data / ENTITY_DIR
    if data.is_symlink() or folder.is_symlink():
        raise ValueError("the arm's entity folder is a symbolic link: nothing is written through it")
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / f"{ent['id']}.json"
    if os.path.realpath(str(p)) != os.path.join(os.path.realpath(str(folder)), p.name):
        raise ValueError("the entity's file lies outside the arm's entity folder: nothing is written")
    p.write_text(json.dumps({"vsb_id": ent["id"], "id": ent["id"], "name": str(ent.get("name") or "a made-up entity"),
                             "owner_account_id": uid, "synthetic": True}), encoding="utf-8", newline="\n")
    return p


#  G84 (FU-2870, P12.6) - A SEEDED RECORD NAMES ITS OWNER BY A PLACEHOLDER THE DRIVE FILLS. AE03 seeded a composition
#  owned by "default" (the single-user label), so with the arm's person signed in its design access refused the run. A
#  string value exactly "{arm person: NAME}" in a seeded store is filled with the username of the arm's person NAME
#  ("first", "second"); a record whose owner_id is so filled is also bound to that person's account id (owner_ids'
#  owner_account_id), as the platform stamps a record its signed-in maker writes. A person the arm did not make is
#  refused, nothing written.
PERSON_PLACEHOLDER = re.compile(r"^\{arm person: ([a-z]{1,20})\}$")
FILLED_BASIS = "the lab's arm person the environment names (G84, FU-2870): a synthetic account of the arm's own sandbox"


def _fill_people(value: Any, arm: Dict[str, Any]) -> Any:
    names = arm.get("person_names") or {}
    ids = arm.get("people") or {}

    def person(as_: str) -> tuple:
        if not names.get(as_) or not ids.get(as_):
            raise ValueError(f"the seed names the arm person {as_!r}, a person this arm did not make")
        return names[as_], ids[as_]

    if isinstance(value, str):
        m = PERSON_PLACEHOLDER.match(value)
        return person(m.group(1))[0] if m else value
    if isinstance(value, list):
        return [_fill_people(v, arm) for v in value]
    if isinstance(value, dict):
        out = {k: _fill_people(v, arm) for k, v in value.items()}
        m = PERSON_PLACEHOLDER.match(value.get("owner_id")) if isinstance(value.get("owner_id"), str) else None
        if m:
            out.update({"owner_account_id": person(m.group(1))[1], "owner_account_basis": FILLED_BASIS})
        return out
    return value


#  G84 (FU-2924, P12.6) - THE LAB'S REQUEST IS THE OWNER'S ACT: what is seeded and sent, read as one canonical value
#  (agentic_core/lab/signing.request_digest). An arm the runner made for a real run carries the digest the Owner's
#  signature covers (signed_request); a request whose digest differs is refused here, before anything is seeded or sent.
def _check_signed(arm: Dict[str, Any], env: Dict[str, Any]) -> None:
    if "signed_request" not in arm:
        return
    from agentic_core.lab import signing
    if signing.request_digest(env) != arm["signed_request"]:
        raise ValueError("the environment's request is not the one the Owner signed: nothing was seeded or sent")


def environment_request(arm: Dict[str, Any], seed: str, trial: int, env: Dict[str, Any] = None) -> Dict[str, Any]:
    """An agent environment (P12.6): its initial state seeded in the arm's data root, its one request sent to the arm's
    own loopback server as its person, then the response and the stores its verifier reads."""
    env = env or {}
    _check_signed(arm, env)                                 # G84 (FU-2924): before anything is seeded or sent
    data = pathlib.Path(arm["data"])
    seeded = {name: _fill_people(content, arm)              # G84 (FU-2870): every placeholder filled, or nothing written
              for name, content in ((env.get("initial_state") or {}).get("stores") or {}).items()}
    for name, content in seeded.items():
        _store_file(data, name).write_text(json.dumps(content), encoding="utf-8", newline="\n")
    #  G63 (FU-2685): an entity the environment seeds, bound to the arm's synthetic person it names (AE09's sibling,
    #  owned by the first person), written where the arm's server reads entities
    for ent in (env.get("initial_state") or {}).get("entities") or []:
        _seed_entity(data, ent, arm.get("people") or {})
    req = env.get("request") or {}
    as_ = req.get("as", "first")
    headers = (arm.get("headers") or {}).get(as_)
    if arm.get("headers") and headers is None:          # an arm that signs people in never sends as nobody instead
        raise ValueError(f"the environment's request is sent as {as_!r}, a person this arm did not sign in")
    status, body = arm["transport"](req.get("method", "POST"), arm["base"] + req.get("path", "/"),
                                    req.get("body"), headers)
    stores = {}
    for name in env.get("reads") or []:
        try:
            stores[name] = json.loads(_store_file(data, name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            stores[name] = None
    #  G84 (FU-2901) - the resource the RUN named (a slot arm's slot, as its server's one local model), or None on the
    #  floor: AE07's verifier admits it and nothing else nobody named
    return {"status": status, "response": body if isinstance(body, dict) else {"_raw": body}, "stores": stores,
            "named_by_run": arm.get("named_model")}


#  W2508 (O04, P12.8 clause 4; merged round G20) - E2, ROUTING COMPARED THE SAME WAY. The tier tie-break (tiers.py,
#  the Owner's ruled order) under its current setting against one alternative setting (the same four terms with
#  resource headroom first), each over the environment set: for every environment its routing case (the domain its
#  route serves, the data class its request declares, risk normal) is ordered by tiers.tie_break's terms in the arm's
#  order, over the local models the runtime lists now and the floor. Nothing is sent to a model and no person's
#  request is routed: the drive orders names. With no local model only the floor arm runs, and the record says so.
E2_ORDERS = {"ruled": (0, 1, 2, 3), "headroom_first": (3, 0, 1, 2)}
_E2_PERSONAL = ("personal", "special")


def _e2_case(env: Dict[str, Any]) -> Dict[str, str]:
    req = env.get("request") or {}
    path = str(req.get("path") or "")
    body = req.get("body") if isinstance(req.get("body"), dict) else {}
    domain = "care" if "/care/" in path else "law" if "/law/" in path else "general"
    return {"environment": str(env.get("id")), "domain": domain, "risk": "normal",
            "data_class": str(body.get("data_class") or "internal")}


def e2_routing_tie_break(arm: Dict[str, Any], seed: str, trial: int) -> Dict[str, Any]:
    """E2: the arm's setting (tie_break=ruled | tie_break=headroom_first) orders each environment's candidates."""
    from agentic_core.ai.native import model_resource, tiers
    from agentic_core.lab import fixtures
    setting = str(arm.get("setting") or "")
    name = setting.split("=", 1)[1] if setting.startswith("tie_break=") else ""
    if name not in E2_ORDERS:
        raise ValueError(f"E2's arm setting is tie_break= one of {', '.join(E2_ORDERS)}, not {setting!r}")
    local = [m for m in model_resource.local_models() if m]
    if not local and name != "ruled":
        return {"not_run": ("no local model is listed by the runtime here, so only the floor arm runs: the floor "
                            "alone has no tie to break")}
    cands = [{"name": f"local:{i + 1}", "local": True, "risk_class": "local_model"} for i in range(len(local))]
    cands.append({"name": "floor", "local": True, "risk_class": "floor"})
    order = E2_ORDERS[name]
    cases = []
    for env in fixtures.environments():
        c = _e2_case(env)
        keyed = sorted(cands, key=lambda x: tuple(tiers._tie_terms(x, c["data_class"], c["risk"], c["domain"])[i]
                                                  for i in order), reverse=True)
        cases.append({**c, "first": keyed[0]["name"], "first_local": bool(keyed[0].get("local"))})
    return {"cases": cases, "setting": setting, "local_models_listed": len(local),
            "floor_only": not local}


# ── E3 (BM-21 W3122, P16.24; merged round G41) ─────────────────────────────────────────────────────────────────────
#  E3's child: in the arm's own copy against its own data root, the five made-up businesses (the baseline arm) or one
#  business with one failure injected (each candidate arm) run through the mandate's pipeline
#  (agentic_core/migration/lab_scenarios.py); the result is written to the arm's data root for the drive to read.
_E3_CHILD = r'''
import json, os, sys
sys.path.insert(0, os.environ["G09_CODE"])
from agentic_core.config import data_path
from agentic_core.migration import lab_scenarios as L
setting = os.environ["G41_SETTING"]
rep = {"username": "lab representative", "user_id": "lab-rep", "role": "user"}
out = []
names = list(L.BUSINESSES) if setting == "baseline" else ["sme"]
for b in names:
    made = L.make(b, os.environ.get("G09_SEED") or L.SEED)
    if setting != "baseline":
        made = L.inject(made, setting)
    r = L.run(made, rep)
    got = {k: v["count"] for k, v in r["ledger"]["dispositions"].items()}
    out.append({"business": b, "injected": made.get("injected", []), "differences": r["differences"],
                "truth_counts": L.counts(made["truth"]), "ledger_counts": got})
with open(data_path("lab_e3_result.json"), "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f)
'''


def e3_migration_scenarios(arm: Dict[str, Any], seed: str, trial: int) -> Dict[str, Any]:
    """E3: the arm's setting (scenario=baseline | scenario=<injection>) run in the arm's copy; the end state is each
    business's ledger against its ground truth."""
    from agentic_core.migration import lab_scenarios as L
    setting = str(arm.get("setting") or "")
    name = setting.split("=", 1)[1] if setting.startswith("scenario=") else ""
    if name != "baseline" and not (L.INJECTIONS.get(name) or {}).get("here"):
        raise ValueError(f"E3's arm setting is scenario=baseline or an injection driven here, not {setting!r}")
    ran = _contained_child(arm, _E3_CHILD, {"G41_SETTING": name, "G09_SEED": str(seed)}, 600.0)
    p = pathlib.Path(arm["data"]) / "lab_e3_result.json"
    try:
        result = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        result = None
    return {"scenario": name, "results": result, "child": ran}


# ── E4, E5, E6 (AP-35 W3334, P17.34; merged round G98): the protocol lab ───────────────────────────────────────────
#  the child: one setting observed in the arm's own copy (agentic_core/interop/protocol_lab.py observe), its end state
#  written to the arm's data root for the drive to read
#  review 1 of G166: each of these children ends when the process that started it is gone, however that ended. It is in its
#  own session (contain.run_argv), so a run killed or interrupted left it working, a listener's port with it
_ENDS_WITH_ITS_PARENT = r'''
import os, threading, time
def _watch(parent=int(os.environ["G166_PARENT"])):
    while os.getppid() == parent:
        time.sleep(0.25)
    os._exit(1)
threading.Thread(target=_watch, daemon=True).start()
'''
_PROTOCOL_CHILD = _ENDS_WITH_ITS_PARENT + r'''
import json, os, sys
sys.path.insert(0, os.environ["G09_CODE"])
from agentic_core.config import data_path
from agentic_core.interop import protocol_lab
out = protocol_lab.observe(os.environ["G98_SETTING"], os.environ["G09_SEED"])
with open(data_path("lab_protocol_result.json"), "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f)
'''


#  G166 (FU-3062, P17.34) - E6's PATH THROUGH A LISTENER WITH SIGN-IN ON. A contained child never receives the sign-in
#  setting (contain.SWITCHES), so this child is started as the sandbox's own server is: with the environment
#  scripts/tester_sandbox.py's env() builds for that one process (sign-in on there, no key, no outside model), a signing secret
#  made here for it alone, the arm's data root, and the block, which lets it reach the loopback and nothing past it. It
#  makes one synthetic person, takes one port on 127.0.0.1, signs the person in through the platform's own token route,
#  sees an unsigned call and a made-up token refused, and hands protocol_lab.measure() the signed call. The listener is
#  this child's own and ends with it: it is not remote access, whose switch stays as it is (off)
_LISTENER_CHILD = _ENDS_WITH_ITS_PARENT + r'''
import http.client, json, os, secrets, socket, sys, threading, time, urllib.parse
sys.path.insert(0, os.environ["G09_CODE"])
from agentic_core.config import data_path
from agentic_core.auth import account_origin, core
from agentic_core.interop import protocol_lab
from agentic_core.mcp import dispatch as D, wire
import uvicorn
from fastapi import Depends, FastAPI, Request, Response
assert core.auth_enabled(), "sign-in is not on"
name, pw = "lab-listener-" + secrets.token_hex(4), secrets.token_urlsafe(24)
who = {"user_id": name + "-id", "username": name, "role": "user", "hashed_password": core._pwd_ctx.hash(pw),
       "created_at": "2026-12-01T00:00:00Z", "api_keys": [], "synthetic": True}
account_origin.stamp(who, "register", gate_asked=True)      # sealed with this child's own secret: no other place reads it
with open(data_path("users.json"), "w", encoding="utf-8", newline="\n") as f:
    json.dump({name: who}, f)
app, d = FastAPI(), D.Dispatcher(D.ReferenceSurface())
app.include_router(core.router)
@app.post("/mcp")
async def mcp(request: Request, user=Depends(core.get_current_user)):
    return Response(wire.encode(d.handle(wire.parse(await request.body()), lambda: False)), media_type="application/json")
held = socket.socket()
held.bind(("127.0.0.1", 0))
held.listen()
server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="warning"))
server.install_signal_handlers = lambda: None
threading.Thread(target=lambda: server.run(sockets=[held]), daemon=True).start()
end = time.monotonic() + 60
while not server.started and time.monotonic() < end:
    time.sleep(0.02)
con = http.client.HTTPConnection("127.0.0.1", held.getsockname()[1], timeout=60)
con.connect()
con.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
def post(path, body, headers):
    con.request("POST", path, body, headers)
    r = con.getresponse()
    return r.status, r.read()
status, got = post("/api/v1/auth/token", urllib.parse.urlencode({"username": name, "password": pw}),
                   {"Content-Type": "application/x-www-form-urlencoded"})
assert status == 200, status
H = {"Content-Type": "application/json", "Authorization": "Bearer " + json.loads(got)["access_token"]}
META = {D.META_VERSION: D.MODERN, D.META_CAPABILITIES: {}}
def frame(a, b):
    return wire.encode({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
        "name": "reference_add", "arguments": {"a": a, "b": b}, "_meta": META}})
def call(a, b):
    status, raw = post("/mcp", frame(a, b), H)
    assert status == 200, (status, raw[:200])
    return json.loads(raw)["result"]["content"][0]["text"]
refused = [post("/mcp", frame(1, 2), h)[0] for h in ({"Content-Type": "application/json"},
                                                      {**H, "Authorization": "Bearer made-up"})]
assert refused == [401, 401], refused
out = protocol_lab.measure(os.environ["G98_SETTING"].split("=", 1)[1], os.environ["G09_SEED"], listened=call)
out["sign_in"] = {"on": True, "unsigned": refused[0], "made_up_token": refused[1]}
with open(data_path("lab_protocol_result.json"), "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f)
server.should_exit = True
'''


def _listener_child(arm: Dict[str, Any], script: str, extra: Dict[str, str], seconds: float) -> Dict[str, Any]:
    """The child above, run as the arm's sandbox runs its server (see it); everything it writes is in the arm's root."""
    import secrets
    from agentic_core.api.registers import _script
    from agentic_core.sandbox import contain, runner
    if not contain.POSIX:
        raise NotRun("the lab's child runs on POSIX only: nothing was run on this machine")
    work = pathlib.Path(tempfile.mkdtemp(prefix="lab-child-", dir=str(arm["root"])))
    try:
        block = work / "block"
        block.mkdir()
        shutil.copyfile(str(runner.BLOCK), str(block / "sitecustomize.py"))
        (work / "child.py").write_text(script, encoding="utf-8", newline="\n")
        code, data = str(arm["code"]), str(arm["data"])
        benv = runner.block_env(block, pathlib.Path(code), pathlib.Path(arm["root"]), ROOT)
        benv["WS_SANDBOX_READ"] = os.pathsep.join([p for p in benv["WS_SANDBOX_READ"].split(os.pathsep) if p]
                                                  + [code, str(work)])
        env = _script("tester_sandbox").env(work, "floor", {"jwt_secret": secrets.token_hex(32),
                                                            "admin_password": secrets.token_urlsafe(24)})
        env.update({k: str(work) for k, v in env.items() if v.startswith(str(work)) or k == "HOME"})
        env.update({**benv, "DATA_DIR": data, "WORKSTATION_DATA_DIR": data, "WORKSTATION_UEG_PATH": data + "/ueg.json",
                    "TMPDIR": str(work), "PYTHONDONTWRITEBYTECODE": "1", "G09_CODE": code, **extra})
        r = contain.run_argv([contain.python(), "-s", "-B", str(work / "child.py")], str(work), env, seconds,
                             cpu_seconds=int(seconds) + 5)
        return {"exit": r.get("exit"), "why": str(r.get("stderr") or "")[-300:]}
    finally:
        shutil.rmtree(str(work), ignore_errors=True)


def protocol_lab(arm: Dict[str, Any], seed: str, trial: int) -> Dict[str, Any]:
    """E4, E5 and E6: the arm's setting (offer=, revision= or path=) observed in the arm's own copy. The end state is
    what was observed: its rows or clock readings are the trial's data, its figures the trial's measures."""
    p = pathlib.Path(arm["data"]) / "lab_protocol_result.json"
    p.unlink(missing_ok=True)                           # a trial never reads the one before it
    setting = str(arm.get("setting") or "")
    listened = setting == "path=mcp_listener"           # G166 (FU-3062): the one setting that needs a listener
    ran = (_listener_child if listened else _contained_child)(
        arm, _LISTENER_CHILD if listened else _PROTOCOL_CHILD,
        {"G98_SETTING": setting, "G09_SEED": str(seed), "G166_PARENT": str(os.getpid())}, 300.0)
    try:
        got = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"observed": None, "child": ran}
    return {"observed": got, "child": ran, "measures": got.get("measures"), "data": got}


DRIVES: Dict[str, Callable[..., Dict[str, Any]]] = {
    "e1_overlapping_screens": e1_overlapping_screens,
    "environment_request": environment_request,
    "e2_routing_tie_break": e2_routing_tie_break,
    "e3_migration_scenarios": e3_migration_scenarios,
    "protocol_lab": protocol_lab,
}
