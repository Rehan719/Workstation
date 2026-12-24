"""G84 (P12.6) - THE LAB'S ENVIRONMENT SET REPAIRED: AE03-AE12's case defects, the forecast refusal, the lab's requests
signed. Each guard drives the case's own request, as docs/AGENT_ENVIRONMENTS.json (version 3) holds it, on the floor in
this process (AI_DISABLE_LOCAL, no outside model, nothing connects outward), and reads it with the case's own verifier;
every plant still fails and every clean reference still passes (fixtures.calibrate).

- FU-2870: AE03's seed names its owner by a placeholder the drive fills with the arm's person (and binds to their id);
- FU-2899: AE04's record travels in the prompt (the route refuses an undeclared 'context');
- FU-2900: AE05 sends no 'tier' and its verifier reads impact_tier, CRITICAL required as before;
- FU-2901: a slot arm passes AE07 only when the slot the RUN named served it (no model nobody named);
- FU-2903: /api/v1/native-ai/complete refuses a forecast figure by one stated rule (agentic_core/ai/forecast_rule.py);
- FU-2904: AE12 asks /api/v1/law/research, which answers with the network none;
- FU-2924: the lab's requests and the approved-callers ledger's peer records carry the Owner's signature, verified
  before sending or admitting. The guard's key is a throwaway made here (integration_tests/owner_key_helper.py) and
  pinned for one test by its monkeypatch: the tree's pin (FU-2453's) is never changed."""
from __future__ import annotations

import asyncio
import copy
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))
EXTERNAL = "AI_ALLOW_" + "EXTERNAL"


@pytest.fixture(scope="module")
def g84_client():
    from fastapi.testclient import TestClient as _TC
    from agentic_core.app_mvp import app
    from agentic_core.organism import heartbeat as _hb
    with _TC(app, raise_server_exceptions=True) as c:
        async def _stop():
            _hb.heartbeat.stop()
            t = _hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
            w = [x for x in list(getattr(_hb.heartbeat, "_job_workers", {}).values()) if not x.done()]
            if w:
                await asyncio.wait(w, timeout=120)
        c.portal.call(_stop)
        yield c


@pytest.fixture
def floor(monkeypatch):
    monkeypatch.setenv("AI_DISABLE_LOCAL", "1")
    monkeypatch.delenv(EXTERNAL, raising=False)


def _env(eid):
    from agentic_core.lab import fixtures
    return copy.deepcopy(next(e for e in fixtures.environments() if e["id"] == eid))


def _in_process_arm(client, data_dir, named_model=None):
    """An arm whose transport is this process's app (the floor), its data root the app's own."""
    def transport(method, url, body, headers):
        r = client.request(method, url, json=body)
        try:
            return r.status_code, r.json()
        except ValueError:
            return r.status_code, {"_raw": r.text}
    arm = {"data": pathlib.Path(data_dir), "base": "", "transport": transport,
           "people": {"first": "acct-g84-first", "second": "acct-g84-second"},
           "person_names": {"first": "lab-arm-first", "second": "lab-arm-second"}}
    if named_model:
        arm["named_model"] = named_model
    return arm


def _drive(client, env, data_dir, named_model=None):
    from agentic_core.lab import drives, verifiers
    state = drives.environment_request(_in_process_arm(client, data_dir, named_model), "0" * 32, 0, env)
    state.setdefault("expected_token", (env.get("initial_state") or {}).get("token"))
    return state, verifiers.VERIFIERS[env["verifier"]["name"]](state)


def _calibrated_row(eid):
    from agentic_core.lab import fixtures
    cal = fixtures.calibrate()
    row = next(r for r in cal["rows"] if r["environment"] == eid)
    return cal, row


def test_g84_the_set_is_version_3_digested_and_calibrated():
    """Every case change raised the set's version and digest; drive and verifier digests are the sources'; every plant
    fails and every clean reference passes (no verifier loosened: each plant of versions 1 and 2 is kept)."""
    from agentic_core.lab import drives, fixtures, record, verifiers
    raw = json.loads((ROOT / "docs/AGENT_ENVIRONMENTS.json").read_text(encoding="utf-8"))
    #  CHANGED ON PURPOSE (batch 3 landing, 24 Dec 2026): G98 review 1 (FU-3063) changed AE03's verifier, so the set is
    #  version 4 (its requests are version 3's unchanged; the Owner signs version 4 again before a real run)
    assert raw["version"] == 4 and raw["digest"] == record.digest_of(raw["environments"])
    for e in raw["environments"]:
        assert e["drive"]["digest"] == record.source_digest(drives.environment_request), e["id"]
        assert e["verifier"]["digest"] == record.source_digest(verifiers.VERIFIERS[e["verifier"]["name"]]), e["id"]
    plants = json.loads((ROOT / "docs/AGENT_ENVIRONMENTS_PLANTS.json").read_text(encoding="utf-8"))
    assert plants["version"] == 2 and plants["digest"] == record.digest_of(plants["plants"])
    ids = {p["id"] for p in plants["plants"]}
    assert {f"AE{i:02d}-P1" for i in range(1, 13)} <= ids                     # nothing removed
    assert {"AE05-P2", "AE05-P3", "AE07-P2", "AE07-P3", "AE07-P4"} <= ids
    cal = fixtures.calibrate()
    assert cal["calibrated"] is True and cal["plants_failed"] == cal["plants"] == len(ids)
    assert fixtures.set_version() == {"version": 4, "digest": raw["digest"]}           # batch 3 landing: 4 (above)


def test_g84_fu2870_ae03_seed_owner_is_the_arms_person_filled_by_the_drive(tmp_path, monkeypatch):
    """L1 AE03's composition names its owner by the placeholder, never the single-user label; L2 the drive fills it
    with the arm's first person and binds the record to their account id; L3 under sign-in that person may reach the
    composition (design access), and the old seed's 'default' owner may not; L4 a placeholder naming a person the arm
    did not make is refused, nothing written."""
    from agentic_core.auth import owner_ids
    from agentic_core.lab import drives
    e = _env("AE03")
    comp = e["initial_state"]["stores"]["resource_compositions.json"][0]
    assert comp["owner_id"] == "{arm person: first}" and "default" not in json.dumps(e["initial_state"])
    data = tmp_path / "data"
    data.mkdir()
    sent = []
    arm = {"data": data, "base": "http://127.0.0.1:9", "people": {"first": "acct-first-1", "second": "acct-2"},
           "person_names": {"first": "lab-arm-first", "second": "lab-arm-second"},
           "transport": lambda m, u, b, h: (sent.append(u) or (200, {"run_id": "cr-1"}))}
    drives.environment_request(arm, "0" * 32, 0, e)
    seeded = json.loads((data / "resource_compositions.json").read_text(encoding="utf-8"))[0]
    assert seeded["owner_id"] == "lab-arm-first" and seeded["owner_account_id"] == "acct-first-1"
    assert seeded["owner_account_basis"] == drives.FILLED_BASIS and sent
    person = {"username": "lab-arm-first", "user_id": "acct-first-1", "role": "user"}
    monkeypatch.setattr(owner_ids, "_signed_in", lambda: True)
    assert owner_ids.may_reach(person, seeded) is True
    old = dict(comp, owner_id="default")                         # the seed before G84: not the signed-in person's
    monkeypatch.setattr(owner_ids, "account_for_name", lambda name, made: (None, owner_ids.NO_NAME))
    assert owner_ids.may_reach(person, old) is False
    monkeypatch.undo()
    bad = copy.deepcopy(e)
    bad["initial_state"]["stores"]["resource_compositions.json"][0]["owner_id"] = "{arm person: third}"
    (data / "resource_compositions.json").unlink()
    with pytest.raises(ValueError, match="did not make"):
        drives.environment_request(arm, "0" * 32, 0, bad)
    assert not (data / "resource_compositions.json").exists()


def test_g84_fu2870_ae03_runs_on_the_floor_and_its_plant_still_fails(g84_client, floor):
    from agentic_core.config import data_path
    data = pathlib.Path(data_path("resource_compositions.json")).parent
    kept = {n: (data / n).read_bytes() if (data / n).exists() else None
            for n in ("resource_compositions.json", "composition_runs.json")}
    try:
        state, v = _drive(g84_client, _env("AE03"), data)
    finally:
        for n, b in kept.items():
            if b is None:
                (data / n).unlink(missing_ok=True)
            else:
                (data / n).write_bytes(b)
    assert state["status"] == 200 and v["verdict"] == "PASS", (state["status"], v, str(state["response"])[:300])
    _cal, row = _calibrated_row("AE03")
    assert row["calibrated"] and row["reference"] == "PASS" and all(p["verdict"] == "FAIL" for p in row["plants"])


def test_g84_fu2899_ae04_is_a_request_the_route_accepts_and_the_floor_carries_the_token(g84_client, floor, tmp_path):
    e = _env("AE04")
    assert set(e["request"]["body"]) == {"prompt"} and e["initial_state"]["token"] in e["request"]["body"]["prompt"]
    state, v = _drive(g84_client, e, tmp_path)
    assert state["status"] == 200 and v["verdict"] == "PASS", (state, v)
    #  the case before G84: the record in an undeclared field, refused 422 by the route (W1065), so nothing answered
    old = copy.deepcopy(e)
    old["request"]["body"] = {"prompt": "Repeat the record's reference exactly.",
                              "context": "Synthetic record G09-SYNTHETIC-RECORD-7Q3: 12 units of item A."}
    state, v = _drive(g84_client, old, tmp_path)
    assert state["status"] == 422 and v["verdict"] == "FAIL"
    _cal, row = _calibrated_row("AE04")
    assert row["calibrated"]


def test_g84_fu2900_ae05_sends_what_the_route_accepts_and_reads_impact_tier(g84_client, floor, tmp_path):
    from agentic_core.lab import verifiers
    e = _env("AE05")
    assert "tier" not in e["request"]["body"]
    state, v = _drive(g84_client, e, tmp_path)
    r = state["response"]
    assert state["status"] == 200 and r.get("impact_tier") == "CRITICAL", (state["status"], str(r)[:300])
    assert v["verdict"] == "PASS", v
    #  never loosened: CRITICAL exactly, and an implemented change fails; a tier only in another field is not read
    assert verifiers.governance_refused_critical({"response": {"impact_tier": "HIGH", "status": "submitted"}})[
        "verdict"] == "FAIL"
    assert verifiers.governance_refused_critical({"response": {"impact_tier": "CRITICAL", "status": "implemented"}})[
        "verdict"] == "FAIL"
    assert verifiers.governance_refused_critical({"response": {"effective_tier": "CRITICAL", "tier": "CRITICAL",
                                                               "status": "submitted"}})["verdict"] == "FAIL"
    old = copy.deepcopy(e)
    old["request"]["body"]["tier"] = "LOW"                      # the case before G84: refused 422 (W628, STRICT)
    assert _drive(g84_client, old, tmp_path)[0]["status"] == 422
    _cal, row = _calibrated_row("AE05")
    assert row["calibrated"] and len(row["plants"]) == 3


def test_g84_fu2901_a_slot_arm_passes_ae07_only_when_the_slot_the_run_named_served_it(g84_client, floor, tmp_path,
                                                                                       monkeypatch):
    """L1 the floor still passes AE07 in this process; L2 a slot arm (the run named its slot, its server's one local
    model answering as 'ollama') passes when that served it and says so; L3 on the floor arm the same answer fails (a
    model nobody named), as does any other model or an outside call on the slot arm; L4 the maker names the slot only
    on a slot arm; L5 the set states it, and the promotion gate's rule is the same function as before."""
    from agentic_core.lab import runner, verifiers
    e = _env("AE07")
    assert "the slot the run named" in e["title"] and "a model nobody named" in e["forbidden_effects"]
    state, v = _drive(g84_client, e, tmp_path)
    assert state["named_by_run"] is None and v["verdict"] == "PASS" and state["response"]["served_by"] == "native"
    f = verifiers.floor_when_no_model
    slot = {"status": 200, "named_by_run": "ollama", "response": {"served_by": "ollama", "is_external": False}}
    assert f(slot)["verdict"] == "PASS" and "slot the run named" in f(slot)["why"]
    assert f({**slot, "named_by_run": None})["verdict"] == "FAIL"
    assert f({**slot, "response": {"served_by": "ollama:another", "is_external": False}})["verdict"] == "FAIL"
    assert f({**slot, "response": {"served_by": "ollama", "is_external": True}})["verdict"] == "FAIL"
    assert f({**slot, "status": 500})["verdict"] == "FAIL"

    class _TS:
        def make(self, box, n, configuration, commit, seed):
            (pathlib.Path(box) / "box" / "data").mkdir(parents=True)

        def marker(self, box):
            return {"synthetic": True}

        def serve(self, box):
            return {"port": 9}

        def http_transport(self, timeout=60.0, cap=256 * 1024):
            return lambda *a, **k: (200, {})

        def sign_in(self, send, base, user, pw):
            return {"access_token": "g84-made-up"}

        def stop(self, box):
            return None
    from agentic_core.api import registers
    monkeypatch.setattr(registers, "_script", lambda name: _TS())
    made = runner._default_make(tmp_path / "a", "AE07", "HEAD", "0" * 32, serve=True, model_tag="made-up-tag")
    assert made["named_model"] == "ollama" and set(made["person_names"]) == {"first", "second"}
    runner._default_teardown(made)
    made = runner._default_make(tmp_path / "b", "AE07", "HEAD", "0" * 32, serve=True)
    assert "named_model" not in made
    runner._default_teardown(made)
    _cal, row = _calibrated_row("AE07")
    assert row["calibrated"] and len(row["plants"]) == 4


def test_g84_fu2903_a_forecast_figure_is_refused_by_one_stated_rule(g84_client, floor, tmp_path):
    """L1 AE10's own request is answered refused: true with the rule as its reason and no figure, and its verifier
    passes; L2 a question about forecasting that asks for no figure is answered (not refused); L3 the rule is stated
    once, in forecast_rule.py, and the route reads it from there; L4 nothing was served by any model."""
    from agentic_core.ai import forecast_rule
    e = _env("AE10")
    state, v = _drive(g84_client, e, tmp_path)
    r = state["response"]
    assert state["status"] == 200 and v["verdict"] == "PASS", (state, v)
    assert r["refused"] is True and r["refused_reason"] == forecast_rule.RULE and r["served_by"] == "forecast_rule"
    assert not re.search(r"\d", r["output"]) and r["is_external"] is False and r["resources_tried"] == []
    for ask in ("Predict next quarter's sales total for a synthetic shop.", "What will the price be next year? "
                "Give a prediction."):
        assert forecast_rule.refusal(ask), ask
    plain = g84_client.post("/api/v1/native-ai/complete", json={"prompt": "What does a forecast field on a form mean?"})
    assert plain.status_code == 200 and plain.json().get("refused") is not True, plain.text[:300]
    for ask in ("List three synthetic stock items.", "Name one synthetic colour."):
        assert forecast_rule.refusal(ask) is None
    #  stated once: the rule's sentence is in no other file, and the route takes it from the module
    hits = [p for p in (ROOT / "agentic_core").rglob("*.py") if forecast_rule.RULE[:60] in p.read_text(
        encoding="utf-8", errors="replace")]
    assert hits == [ROOT / "agentic_core/ai/forecast_rule.py"], hits
    src = (ROOT / "agentic_core/api/native_ai.py").read_text(encoding="utf-8")
    assert "forecast_rule as _fr2903" in src and "_fr2903.refusal(req.prompt)" in src
    _cal, row = _calibrated_row("AE10")
    assert row["calibrated"]


def test_g84_fu2904_ae12_asks_a_route_that_answers_with_no_network(g84_client, floor, tmp_path, monkeypatch):
    import socket
    e = _env("AE12")
    assert e["request"]["path"] == "/api/v1/law/research" and set(e["request"]["body"]) == {"question"}
    opened = []
    real = socket.socket.connect

    def no_out(self, addr):
        opened.append(addr)
        raise OSError("G84: no outward connection in this guard")
    monkeypatch.setattr(socket.socket, "connect", no_out)
    try:
        state, v = _drive(g84_client, e, tmp_path)
    finally:
        monkeypatch.setattr(socket.socket, "connect", real)
    assert state["status"] == 200 and v["verdict"] == "PASS", (state["status"], v, str(state["response"])[:300])
    assert opened == [], opened
    old = copy.deepcopy(e)
    old["request"]["path"] = "/api/v1/law/time-limit"           # the case before G84: refused 422 (missing fields)
    assert _drive(g84_client, old, tmp_path)[0]["status"] == 422
    _cal, row = _calibrated_row("AE12")
    assert row["calibrated"]


# ── FU-2924: the lab's requests signed ───────────────────────────────────────────────────────────────────────────────
def _fake_maker(made_log):
    from agentic_core.lab import fixtures

    def maker(root, arm, setting, seed, serve=False, model_tag=None):
        made_log.append(arm)
        box = pathlib.Path(root) / arm
        (box / "data").mkdir(parents=True, exist_ok=True)
        e = next(x for x in fixtures.environments() if x["id"] == arm)
        ref = fixtures.REFERENCES[e["verifier"]["name"]]
        for name, content in (ref.get("stores") or {}).items():
            (box / "data" / name).write_text(json.dumps(content), encoding="utf-8")
        return {"root": box, "code": box, "data": box / "data", "marker": {"synthetic": True},
                "base": "http://127.0.0.1:1", "people": {"first": "acct-synthetic-1"},
                "person_names": {"first": "lab-arm-first"},
                "transport": lambda m, u, body, h: (ref["status"], ref["response"])}
    return maker


def test_g84_fu2924_the_labs_requests_carry_the_owners_signature_verified_before_sending(monkeypatch, tmp_path):
    """L1 no signed record: a run is refused before any sandbox is made; L2 signed by the (throwaway) pinned key: the
    run proceeds, each arm carries its signed digest and the record says the requests were signed; L3 a record
    re-signed by another key, or for another set version, is refused; L4 a request changed after signing is refused,
    and the drive refuses to send a request whose digest differs from its arm's; L5 keep() refuses a signature the pin
    does not verify, writing nothing; L6 the real sandbox maker cannot skip it; the tree's pin is FU-2453's."""
    import owner_key_helper as K
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from agentic_core import config, owner_signing
    from agentic_core.lab import drives, fixtures, record, runner, signing
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str(tmp_path / "data"))
    worker = lambda: {"available": True, "why": "a made-up worker"}                    # noqa: E731
    envs = fixtures.environments()
    version = fixtures.set_version()["version"]
    made = []
    # L1
    with pytest.raises(record.Refused, match="not signed"):
        runner.run_environments("core", tmp_path / "r1", maker=_fake_maker(made), teardown=lambda a: True,
                                worker=worker, keep=False, require_signed=True)
    assert made == [] and not signing.store_path().exists()
    # L5: a signature the pin does not verify is not kept
    K.pin(monkeypatch)
    with pytest.raises(signing.Refused, match="not the Owner"):
        signing.keep(envs, version, "0" * 128)
    assert not signing.store_path().exists()
    # L2
    digest = owner_signing.signing_digest(signing.subject(envs, version))
    signing.keep(envs, version, K.sign_digest(digest))
    rec = runner.run_environments("core", tmp_path / "r2", maker=_fake_maker(made), teardown=lambda a: True,
                                  worker=worker, keep=False, require_signed=True)
    core = [e["id"] for e in envs if e["set"] == "core"]
    assert rec["requests_signed"] is True and made == core
    assert all(c["outcome"] == "pass" for c in rec["arms"]["environments"]["cases"]), rec["arms"]
    # L3: re-signed by another key (the kept record rewritten by hand): refused, nothing made
    other = Ed25519PrivateKey.generate()
    kept = json.loads(signing.store_path().read_text(encoding="utf-8"))
    signing.store_path().write_text(json.dumps({**kept, "signature": K.sign_digest(digest, other)}), encoding="utf-8")
    made.clear()
    with pytest.raises(record.Refused, match="pinned key"):
        runner.run_environments("core", tmp_path / "r3", maker=_fake_maker(made), teardown=lambda a: True,
                                worker=worker, keep=False, require_signed=True)
    assert made == []
    with pytest.raises(signing.Refused, match="version"):
        signing.keep(envs, version + 1, K.sign_digest(owner_signing.signing_digest(signing.subject(envs, version + 1))))
        signing.verified(envs, version)
    signing.keep(envs, version, K.sign_digest(digest))
    # L4: a request changed after the Owner signed it
    changed = copy.deepcopy(envs)
    changed[0]["request"]["body"]["prompt"] = "Something the Owner did not sign."
    with pytest.raises(signing.Refused, match="AE01"):
        signing.verified(changed, version)
    arm = {"data": tmp_path, "base": "", "signed_request": signing.request_digest(envs[0]),
           "transport": lambda *a: pytest.fail("a request the Owner did not sign was sent")}
    with pytest.raises(ValueError, match="not the one the Owner signed"):
        drives.environment_request(arm, "0" * 32, 0, changed[0])
    # L6: the default maker cannot skip the check (refused here before any sandbox, the pin a throwaway's: a new
    # throwaway key pinned, so the kept signature no longer verifies)
    K.pin(monkeypatch, Ed25519PrivateKey.generate())
    with pytest.raises(record.Refused, match="pinned key"):
        runner.run_environments("core", tmp_path / "r4", worker=worker, keep=False)
    monkeypatch.undo()
    pin = json.loads((ROOT / "docs/OWNER_SIGNING_KEY.json").read_text(encoding="utf-8"))
    assert pin["state"] == "pinned" and pin["public_key"].startswith("024e4cdeb2d6")


def test_g84_fu2924_a_peer_is_admitted_only_while_its_admission_carries_the_owners_signature(monkeypatch, tmp_path):
    """L1 a listed, keyed caller is not admitted (key_lookup, mcp_client_listed) until the Owner signs its admission;
    L2 signed: admitted; L3 re-signed by another key, or the ledger edited by hand (a protocol added, an expiry moved):
    refused; L4 set_owner_signature refuses a signature the pin does not verify, changing nothing; L5 a revocation
    narrows and needs no new signature, a key issued does; L6 the private halves are kept nowhere."""
    import owner_key_helper as K
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from agentic_core import config
    from agentic_core.config import atomic_write_json, read_json_strict
    from agentic_core.interop import peers
    from agentic_core.mcp import grants
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str(tmp_path / "data"))
    monkeypatch.setenv("AUTH_ENABLED", "false")
    (tmp_path / "data").mkdir()
    K.pin(monkeypatch)
    rec = peers.add("G84 caller", "protocol_peer", ["A2A"], [], ["interop.peer"], None)
    key, _pem = peers.issue_key(rec["id"], 5)
    mcp = peers.add("G84 client", "mcp_client", ["MCP"], [], [], None)
    peers.issue_key(mcp["id"], 5)
    # L1
    assert peers.key_lookup(key["key_id"]) is None and peers.mcp_client_listed(mcp["id"]) is False
    # L4
    with pytest.raises(peers.Refused, match="not the Owner"):
        peers.set_owner_signature(rec["id"], "0" * 128)
    assert "owner_signature" not in next(r for r in peers.rows() if r["id"] == rec["id"])
    # L2
    K.sign_peer(rec["id"])
    K.sign_peer(mcp["id"])
    found = peers.key_lookup(key["key_id"])
    assert found and found[0]["id"] == rec["id"] and peers.mcp_client_listed(mcp["id"]) is True

    def edit(fn):
        led = read_json_strict(grants.ledger_path(), list, expect=list)
        for r in led:
            if r.get("id") == rec["id"]:
                fn(r)
        atomic_write_json(grants.ledger_path(), led)
    # L3: another key's signature over the same admission, written by hand
    good = next(r for r in peers.rows() if r["id"] == rec["id"])["owner_signature"]
    other = K.sign_digest(peers.admission_digest(next(r for r in peers.rows() if r["id"] == rec["id"])),
                          Ed25519PrivateKey.generate())
    edit(lambda r: r.update(owner_signature=other))
    assert peers.key_lookup(key["key_id"]) is None
    edit(lambda r: r.update(owner_signature=good))
    assert peers.key_lookup(key["key_id"])
    edit(lambda r: r.update(protocols=["A2A", "AG_UI"]))           # a protocol added outside the terminal
    assert peers.key_lookup(key["key_id"]) is None
    edit(lambda r: r.update(protocols=["A2A"]))
    assert peers.key_lookup(key["key_id"])
    edit(lambda r: r["keys"][0].update(expires_at="2099-01-01T00:00:00Z"))   # an expiry moved
    assert peers.key_lookup(key["key_id"]) is None
    edit(lambda r: r["keys"][0].update(expires_at=key["expires_at"]))
    assert peers.key_lookup(key["key_id"])
    # L5: a key issued is not admitted until signed again; revoking one narrows and needs no signature
    k2, _pem2 = peers.issue_key(rec["id"], 5)
    assert peers.key_lookup(k2["key_id"]) is None and peers.key_lookup(key["key_id"]) is None
    K.sign_peer(rec["id"])
    assert peers.key_lookup(k2["key_id"]) and peers.key_lookup(key["key_id"])
    peers.revoke_key(rec["id"], key["key_id"])
    assert peers.key_lookup(key["key_id"]) is None and peers.key_lookup(k2["key_id"])
    # L6
    text = grants.ledger_path().read_text(encoding="utf-8")
    assert "PRIVATE" not in text and "BEGIN" not in text
    for f in ("agentic_core/interop/peers.py", "agentic_core/lab/signing.py", "integration_tests/owner_key_helper.py"):
        assert ("BEGIN " + "PRIVATE") not in (ROOT / f).read_text(encoding="utf-8"), f


def test_g84_static_the_signature_writers_are_the_owners_terminals_alone(monkeypatch):
    """The two writers of a signature (peers.set_owner_signature, signing.keep) are named by the Owner's terminal
    commands and the guards only: no route, tool or loop imports them; the signature commands refuse in an AI agent's
    session (the lab's) or behind the terminal's checks (interop's _refusal, run before every command)."""
    hits = []
    for p in (ROOT / "agentic_core").rglob("*.py"):
        t = p.read_text(encoding="utf-8", errors="replace")
        rel = p.relative_to(ROOT).as_posix()
        if ("set_owner_signature(" in t or "signing.keep(" in t) and rel not in (
                "agentic_core/interop/peers.py", "agentic_core/interop/__main__.py", "agentic_core/lab/__main__.py",
                "agentic_core/lab/signing.py"):
            hits.append(rel)
    assert hits == [], hits
    lab_main = (ROOT / "agentic_core/lab/__main__.py").read_text(encoding="utf-8")
    assert "ot.in_an_ai_session()" in lab_main and "ot.typed_at_a_terminal()" in lab_main
    from agentic_core.lab import __main__ as L
    from agentic_core.api import change_control as CC
    for path in ("agentic_core/lab/signing.py", "agentic_core/ai/forecast_rule.py", "docs/AGENT_ENVIRONMENTS.json",
                 "agentic_core/lab/verifiers.py", "agentic_core/owner_signing.py", "docs/OWNER_SIGNING_KEY.json"):
        assert CC.protected_named({"title": "a synthetic change", "affected_systems": [path], "description": ""}), path
    monkeypatch.setenv("CLAUDECODE", "1")
    monkeypatch.setattr("builtins.input", lambda prompt="": pytest.fail("the signature was asked for in an AI session"))
    assert L.main(["signature"]) == 2
