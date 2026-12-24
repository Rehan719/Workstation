"""G41 (merged round: BM-20 W3121, AP-34 W3333, BM-21 W3122; P16.23, P17.33, P16.24). The one Centre page: the
Command Centre's computed state of a migration, the Collaboration Centre's protocol states and the coverage matrix, and
the simulation lab's five made-up businesses with their ground truth and the failures injected into them.

One guard per absorbed brief (test_w3121_ for P16.23, test_w3333_ for P17.33, test_w3122_ for P16.24), each driving
its ACCEPT clauses, a route guard and static guards over the modules the round wrote. Every record is made up here
(made-up names and example.com addresses); sign-in is turned on by monkeypatch in a test's own process where a test
needs two people; nothing leaves the machine and nothing reaches a model."""
from __future__ import annotations

import ast
import json
import pathlib
import re
import shutil
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
READ_ONLY_MODULES = ("agentic_core/migration/centre.py", "agentic_core/interop/centre.py",
                     "agentic_core/interop/coverage.py", "agentic_core/api/collaboration.py")
STEP_WORDS = {"met", "not met", "not run"}
LEVEL_WORDS = {"verified true", "verified false", "not assessed"}


@pytest.fixture(autouse=True)
def _own_stores(monkeypatch, tmp_path):
    from agentic_core.auth import access_grants as AG
    from agentic_core.mcp import grants as G
    from agentic_core.migration import mandate as _m
    monkeypatch.setattr(_m, "customer_entities_path", lambda: tmp_path / "g41_customer_entities.json")
    monkeypatch.setattr(G, "ledger_path", lambda: tmp_path / "g41_grants.json")
    monkeypatch.setattr(AG, "log_path", lambda: tmp_path / "g41_access_log.jsonl")


@pytest.fixture(autouse=True)
def _leave_no_migration_records():
    """What a test here made under data/migrations/ is taken out when it ends."""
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


def _people(monkeypatch, tmp_path, tag, users=("rep", "other"), admins=("adm",)):
    from agentic_core.auth import core
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    store = tmp_path / f"{tag}_users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    run = uuid.uuid4().hex[:6]
    full = {k: f"{tag}-{k}-{run}" for k in tuple(users) + tuple(admins)}
    ids = {k: str(uuid.uuid4()) for k in full}
    store.write_text(json.dumps({
        n: {"user_id": ids[k], "username": n, "role": "admin" if k in admins else "user",
            "hashed_password": "made-up", "created_at": "2026-12-21T00:00:00Z", "api_keys": []}
        for k, n in full.items()}), encoding="utf-8")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    return {k: {"username": n, "user_id": ids[k], "role": "admin" if k in admins else "user"} for k, n in full.items()}


def _app(monkeypatch, who):
    """The two routers the page reads, with the caller stood in (the routes' own checks run unchanged)."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from agentic_core.api import collaboration as IA, migrations as MA
    from agentic_core.auth.core import get_current_user
    app = FastAPI()
    app.include_router(MA.router)
    app.include_router(IA.router)
    app.dependency_overrides[get_current_user] = lambda: who["now"]
    return TestClient(app)


def _land(mid, by, name, data):
    from agentic_core.migration import spec as S, staging as ST
    item, p = ST.new_upload(mid)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    ST.land(mid, item, name, by=by)
    ST.normalise(mid, S.identity())
    ST.validate(mid, S.identity())
    return item


def _imports(rel):
    tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom):
            out.add(n.module or "")
            out.update(f"{n.module}.{a.name}" for a in n.names)
        elif isinstance(n, ast.Import):
            out.update(a.name for a in n.names)
    return out


def _tests_defined():
    out = set()
    for f in (ROOT / "integration_tests").glob("test_*.py"):
        out.update(re.findall(r"^def (test_\w+)", f.read_text(encoding="utf-8", errors="replace"), re.M))
    return out


# ══ W3121 (BM-20; P16.23) ═════════════════════════════════════════════════════════════════════════════════════════════

def test_w3121_the_command_centre_has_no_percentage_says_not_run_and_fences_imported_identifiers(monkeypatch, tmp_path):
    """W3121 (BM-20, P16.23). ACCEPT:
    (1) no percentage or single score appears: the answer holds none (centre.no_percentage), and the page test
        (pages/centre/Centre.test.tsx) scans the drawn page;
    (2) "not run" is shown where nothing ran: a fresh mandate's steps after identity are "not run" and every level "not
        assessed"; a landed file turns connect and discover to met; each step and level is three-valued with a basis;
    (3) texts are fixed vocabulary plus ids (centre.vocabulary_problems), and an imported identifier (a file name as
        stated, an object name, a column header planting an instruction) is quoted and fenced, never a text;
    and the operator sentence and the fixed sentence are on every answer; a customer's business says it is restricted."""
    from agentic_core.migration import OPERATOR_SENTENCE, SENTENCE, centre as CC, lab_scenarios as L, mandate as M
    from agentic_core.migration import synthetic
    who = _people(monkeypatch, tmp_path, "w3121a")
    rep = who["rep"]
    doc = {"entity_target": {"kind": "new", "name": "G41 made-up trading business"},
           "sources": [{"source_id": synthetic.make_source()["source_id"]}], "datasets": ["records"],
           "operations": ["discover", "read", "stage", "import", "export"],
           "purposes": ["represent the business's own records on the platform"], "expires_at": L._in(30),
           "basis_of_authority": "the business's sole director (as stated)"}
    mid = M.make(doc, by=rep)["mandate_id"]
    s = CC.status(mid, rep)
    assert [x["step"] for x in s["steps"]] == list(CC.STEPS) and len(CC.STEPS) == 10
    assert [x["level"] for x in s["levels"]] == list(CC.LEVELS) and len(CC.LEVELS) == 5
    for x in s["steps"]:
        assert x["state"] in STEP_WORDS and x["basis"] and x["state"] == CC.STEP_WORDS[x["value"]], x
    for x in s["levels"]:
        assert x["state"] in LEVEL_WORDS and x["basis"] and x["state"] == CC.LEVEL_WORDS[x["value"]], x
    assert s["steps"][0]["state"] == "met"
    assert [x["state"] for x in s["steps"][1:]] == ["not run"] * 9, s["steps"]
    assert {x["state"] for x in s["levels"]} == {"not assessed"}
    assert s["sentence"] == SENTENCE and s["operator_sentence"] == OPERATOR_SENTENCE
    assert OPERATOR_SENTENCE == "the application's access rules do not stop the platform's operator reading the " \
                                "server's files"
    assert CC.no_percentage(s) == [] and CC.vocabulary_problems(s) == []
    #  a file landed with an instruction planted in a column header and a name as stated that reads like a score
    planted = L.PLANTED
    _land(mid, rep, "made-up 100% complete progress.csv", L._csv(["id", planted], [["1", "x"], ["2", "y"]]))
    s = CC.status(mid, rep)
    by = {x["step"]: x for x in s["steps"]}
    assert by["connect"]["state"] == "met" and by["discover"]["state"] == "met", by
    assert by["evolve"]["state"] == "not run"
    item = s["sources"]["items"][0]
    assert item["name"] == {"untrusted": json.dumps("made-up 100% complete progress.csv")}
    assert all(set(o["object"]) == {"untrusted"} for o in item["objects"])
    assert CC.no_percentage(s) == [], "a figure or word of score outside a fence"
    assert CC.vocabulary_problems(s) == []
    #  the planted header never appears outside a fence, and the raw name only inside one
    outside = json.dumps({k: v for k, v in s.items() if k != "sources"})
    assert planted not in outside and "100%" not in outside
    #  the checks themselves: an unfenced name and a percentage are found
    bad = json.loads(json.dumps(s))
    bad["sources"]["items"][0]["name"] = "made-up 100% complete progress.csv"
    assert CC.no_percentage(bad) and CC.vocabulary_problems(bad)
    bad = json.loads(json.dumps(s))
    bad["steps"][1]["basis"] = "an invented basis no vocabulary holds"
    assert CC.vocabulary_problems(bad) == ["/steps/1/basis"]
    #  a fenced value is printable and bounded
    assert CC.fenced("a\x00b" + "c" * 500) == {"untrusted": json.dumps("a b" + "c" * (CC.FENCE_MOST - 3))}
    #  a customer's business is shown restricted, with the fixed sentence; a new business's mandate is not
    assert s["restricted"] is None and s["entry"] == {"kind": "new", "word": "new business"}
    from agentic_core.auth import owner_ids
    monkeypatch.setattr(M, "entity_of", lambda rec: "vsb-00000000c3")
    monkeypatch.setattr(owner_ids, "customer_entity_of", lambda ent: ent)
    monkeypatch.setattr(owner_ids, "admin_reach", lambda *a, **k: False)
    assert CC.status(mid, rep)["restricted"] == CC.RESTRICTED


def test_w3121_only_the_representative_reads_the_centre_others_meet_the_unknown_id_and_it_is_held(monkeypatch,
                                                                                                    tmp_path):
    """Route guard (BM-20): GET /api/v1/migrations/centre lists the caller's own mandates (entry choice and state);
    GET /api/v1/migrations/{id}/centre answers the representative; another person, an administrator with no grant and a
    guessed id meet the unknown id's 404 (the same body); a machine is refused 403; with the hold (H66) shut both
    answer 423 and nothing of the mandate."""
    from agentic_core import holds
    from agentic_core.api import migrations as MA
    from agentic_core.migration import lab_scenarios as L, mandate as M
    who = _people(monkeypatch, tmp_path, "w3121b")
    real = holds.is_open
    #  the hold opens as for the review accounts (each account here is one), and the routes' own checks run
    monkeypatch.setattr(holds, "is_open", lambda h, u: True if h == MA.CENTRE_HOLD else real(h, u))
    made = L.make("sole_trader")
    mid = L.mandate_for(made, who["rep"])
    state = {"now": who["rep"]}
    c = _app(monkeypatch, state)
    r = c.get("/api/v1/migrations/centre")
    assert r.status_code == 200, r.text
    assert [m["mandate_id"] for m in r.json()["mandates"]] == [mid]
    assert r.json()["mandates"][0]["entry"] == {"kind": "new", "word": "new business"}
    assert {e["word"] for e in r.json()["entries"]} == {"new business", "established business"}
    r = c.get(f"/api/v1/migrations/{mid}/centre")
    assert r.status_code == 200 and len(r.json()["steps"]) == 10
    unknown = c.get(f"/api/v1/migrations/{uuid.uuid4()}/centre")
    assert unknown.status_code == 404
    for k in ("other", "adm"):
        state["now"] = who[k]
        r = c.get(f"/api/v1/migrations/{mid}/centre")
        assert (r.status_code, r.json()) == (404, unknown.json()), k
        assert c.get("/api/v1/migrations/centre").json()["mandates"] == [], k
    assert c.get("/api/v1/migrations/not-a-mandate/centre").status_code == 404
    state["now"] = {"username": "biobus", "user_id": "biobus", "role": "service"}
    assert c.get(f"/api/v1/migrations/{mid}/centre").status_code == 403
    assert c.get("/api/v1/migrations/centre").status_code == 403
    #  the hold
    state["now"] = who["rep"]
    monkeypatch.setattr(holds, "is_open", lambda h, u: False if h == MA.CENTRE_HOLD else real(h, u))
    for path in ("/api/v1/migrations/centre", f"/api/v1/migrations/{mid}/centre"):
        r = c.get(path)
        assert (r.status_code, r.json()["detail"]) == (423, MA.CENTRE_HELD), path
    assert MA.CENTRE_HOLD == "H66"
    reg = json.loads((ROOT / "docs/HOLDS_REGISTER.json").read_text(encoding="utf-8"))
    row = next(h for h in reg["holds"] if h["id"] == "H66")
    assert row["built"] is True and row["released_on"] is None and row["opens_for_review_accounts"] is True
    #  the representative's mandate is still theirs and current: nothing was written by a read
    assert M.answer(M.current(mid))["state"] == "current" and len(M.current(mid)["versions"]) == 1


def test_w3121_mcp_migration_status_is_ids_counts_and_states_never_record_content(monkeypatch, tmp_path):
    """MCP-A03 `migration.status` (BM-20): an entity scope reads its own migration mandates as ids, state words and
    counts; never a record's value, a name as stated or a column header; it is screened like every projection; another
    entity's mandates are not in it."""
    from agentic_core.mcp import grants, projections
    from agentic_core.migration import lab_scenarios as L, mandate as M
    rep = {"username": "made-up rep", "user_id": "made-up-rep", "role": "user"}
    made = L.inject(L.make("micro"), "instruction_in_column_header")
    out = L.run(made, rep)
    mid = out["mandate_id"]
    monkeypatch.setattr(M, "entity_of", lambda rec: "vsb-00000000a1" if rec.get("mandate_id") == mid else None)
    body = projections.migration_status("vsb-00000000a1")
    assert [m["mandate_id"] for m in body["mandates"]] == [mid]
    m = body["mandates"][0]
    assert m["state"] == "current" and m["zones"]["validated"] == sum(L.counts(made["truth"]).values())
    assert m["dispositions"]["operational"] == L.counts(made["truth"])["operational"]
    text = json.dumps(body)
    assert L.PLANTED not in text and "people.csv" not in text and "example.com" not in text
    assert projections.screen(body) != projections.WITHHELD
    assert projections.migration_status("vsb-00000000b2")["mandates"] == []
    assert ("migration.status", "entity") in projections.PROJECTIONS
    assert "migration.status" in grants.projections_for("entity")
    assert "migration.status" not in grants.projections_for("platform")
    assert "migration.status" not in grants.projections_for("person")


def test_w3121_the_centre_modules_only_read_and_reach_no_model(monkeypatch):
    """Static guard: the Centre's modules import no AI gateway, orchestrator, network client or store writer, and
    every route they add is a GET."""
    banned = re.compile(r"(^|\.)(gateway|orchestrator|httpx|requests|urllib|socket|aiohttp)($|\.)")
    for rel in READ_ONLY_MODULES + ("agentic_core/migration/lab_scenarios.py",):
        bad = sorted(i for i in _imports(rel) if banned.search(i))
        assert not bad, (rel, bad)
    for rel in READ_ONLY_MODULES:
        src = (ROOT / rel).read_text(encoding="utf-8")
        for word in ("atomic_write_json", "_write(", "write_text(", "write_bytes(", "store_lock", ".unlink(",
                     "environ[", "setenv"):
            assert word not in src, (rel, word)
    src = (ROOT / "agentic_core/api/collaboration.py").read_text(encoding="utf-8")
    assert re.findall(r"@router\.(\w+)", src) == ["get", "get"]
    mig = (ROOT / "agentic_core/api/migrations.py").read_text(encoding="utf-8")
    assert '@router.get("/centre")' in mig and '@router.get("/{mandate_id}/centre")' in mig
    assert mig.index('@router.get("/centre")') < mig.index('@router.get("/{mandate_id}")')


# ══ W3333 (AP-34; P17.33) ═════════════════════════════════════════════════════════════════════════════════════════════

def test_w3333_every_namespace_state_is_computed_three_valued_with_its_basis_and_not_run_where_nothing_ran(
        monkeypatch):
    """W3333 (AP-34, P17.33). ACCEPT:
    (1) no percentage or score: the answer holds none (and the page test scans the drawn tab);
    (2) every state computed with its basis: each spoken namespace has the eight states, each true / false / not run
        with a basis; a switch turned on in the environment given turns enabled true; nothing is live while off;
    (3) "not run" where nothing ran: connected and operational are "not run" for a namespace with no peers."""
    from agentic_core.interop import centre as IC, coverage
    from agentic_core.migration import centre as CC
    for k in ("A2A_LISTEN", "A2A_OUTBOUND", "A2A_PUSH", "AGUI_LISTEN", "ACP_AGENT", "MCP_CLIENT", "MCP_APPS",
              "COMMERCE_WEBHOOKS", "PEER_OUTBOUND"):
        monkeypatch.delenv(k, raising=False)
    out = IC.states()
    reg = json.loads((ROOT / "docs/PROTOCOL_REGISTER.json").read_text(encoding="utf-8"))
    spoken = [r["namespace"] for r in reg["rows"] if r["status"] in coverage.SPOKEN]
    assert [n["namespace"] for n in out["namespaces"]] == spoken
    for n in out["namespaces"]:
        assert list(n["states"]) == list(IC.STATES), n["namespace"]
        for k, f in n["states"].items():
            assert f["state"] == IC.WORDS[f["value"]] and f["basis"], (n["namespace"], k, f)
        assert n["states"]["live"]["value"] is False, "nothing is live while its switches are off"
        assert n["states"]["authorised"]["value"] is False
    by = {n["namespace"]: n["states"] for n in out["namespaces"]}
    assert by["AP2"]["connected"]["state"] == "not run" and by["AP2"]["operational"]["state"] == "not run"
    assert by["A2UI"]["enabled"]["state"] == "not run"
    assert by["A2A"]["enabled"]["value"] is False
    on = IC.states(env={"A2A_LISTEN": "true"})
    assert {n["namespace"]: n["states"]["enabled"]["value"] for n in on["namespaces"]}["A2A"] is True
    assert CC.no_percentage(out) == [], "a percentage, progress word or score in the Collaboration Centre"
    assert out["coverage"]["read"] is True and out["peers"]["said"] == IC.NEVER_FETCHED
    assert [x["tab"] for x in out["links"]] == ["mcp", "migration"]


def test_w3333_the_coverage_matrix_gives_every_cell_a_rule_and_the_agent_card_reads_it(monkeypatch, tmp_path):
    """docs/PROTOCOL_COVERAGE.json: every realm and domain x namespace is allowed_outward, internal_only or refused with
    a rule; religion, care and health, children's education and legal are refused on every namespace that can cross;
    employment is internal only; every data class is in one row. The A2A Agent Card (AP-07) reads its outward list from
    the matrix: a matrix that allows nothing outward gives a card with no skill, and one that cannot be read whole too."""
    from agentic_core.interop import coverage
    from agentic_core.interop.a2a import card as C
    d = json.loads(coverage.PATH.read_text(encoding="utf-8"))
    assert coverage.problems(d) == []
    for r in d["rows"]:
        assert r["rule"] in d["rules"] and set(r["cells"]) == set(d["namespaces"])
        assert set(r["cells"].values()) <= set(coverage.VALUES)
    domains = {r["domain"] for r in d["rows"]}
    assert set(coverage.PROTECTED) <= domains and "employment" in domains
    #  planted defects, each found
    for change, words in ((lambda x: x["rows"][4]["cells"].__setitem__("A2A", "allowed_outward"), "is refused outward"),
                          (lambda x: x["rows"][0].__setitem__("rule", "R99"), "names no known rule"),
                          (lambda x: x["rows"][0]["cells"].pop("MCP"), "one cell per namespace"),
                          (lambda x: x["rows"][1]["cells"].__setitem__("A2UI", "allowed_outward"), "never outward"),
                          (lambda x: x["rows"][2].__setitem__("data_classes", []), "in no row")):
        bad = json.loads(json.dumps(d))
        change(bad)
        assert any(words in p for p in coverage.problems(bad)), words
    assert d["rows"][4]["domain"] == "religion"
    #  the card reads the matrix
    card = C.build()
    allowed = coverage.outward("A2A")
    assert [s["id"] for s in card["skills"]] == list(allowed) and allowed
    for rid in allowed:
        reg = next(r for r in C._registrations() if r["id"] == rid)
        assert coverage.cell(reg, "A2A")[0] == "allowed_outward" and reg.get("data_class") == "platform_metadata"
    shut = json.loads(json.dumps(d))
    for r in shut["rows"]:
        r["cells"]["A2A"] = "refused" if r["domain"] in coverage.PROTECTED else "internal_only"
    p = tmp_path / "shut.json"
    p.write_text(json.dumps(shut), encoding="utf-8")
    monkeypatch.setattr(coverage, "PATH", p)
    assert C.build()["skills"] == []
    p.write_text("{ not whole", encoding="utf-8")
    assert coverage.load() is None and C.build()["skills"] == [] and coverage.summary()["read"] is False


def test_w3333_the_collaboration_routes_are_held_refuse_a_machine_and_the_mcp_tab_keeps_its_own_hold(monkeypatch,
                                                                                                     tmp_path):
    """Route guard (AP-34): GET /api/v1/interop/centre and /centre/mcp answer a person the hold opens for; a machine is
    refused 403; with the Centre's hold shut both answer 423; the MCP grants tab answers the panel's own held sentence
    while its hold (H56) is shut for the caller."""
    from agentic_core import holds
    from agentic_core.api import collaboration as IA
    from agentic_core.mcp import projections
    who = _people(monkeypatch, tmp_path, "w3333")
    state = {"now": who["adm"]}
    c = _app(monkeypatch, state)
    real = holds.is_open
    monkeypatch.setattr(holds, "is_open", lambda h, u: True if h == "H66" else (False if h == "H56" else real(h, u)))
    r = c.get("/api/v1/interop/centre")
    assert r.status_code == 200 and r.json()["api"] == "collaboration/1"
    r = c.get("/api/v1/interop/centre/mcp")
    assert r.status_code == 200 and r.json() == {"held": True, "said": projections.PANEL_HELD}
    monkeypatch.setattr(holds, "is_open", lambda h, u: True)
    assert c.get("/api/v1/interop/centre/mcp").json()["held"] is False
    state["now"] = {"username": "biobus", "user_id": "biobus", "role": "service"}
    assert c.get("/api/v1/interop/centre").status_code == 403
    state["now"] = who["other"]
    monkeypatch.setattr(holds, "is_open", lambda h, u: False)
    for path in ("/api/v1/interop/centre", "/api/v1/interop/centre/mcp"):
        r = c.get(path)
        assert (r.status_code, r.json()["detail"]) == (423, IA.HELD), path
    assert c.post("/api/v1/interop/centre").status_code == 405


# ══ W3122 (BM-21; P16.24) ═════════════════════════════════════════════════════════════════════════════════════════════

def test_w3122_each_businesses_ground_truth_equals_the_ledgers_accounting(monkeypatch):
    """W3122 (BM-21, P16.24) ACCEPT (2): each of the five made-up businesses (sole trader, micro, SME, multi-site, a
    parent with two subsidiaries), landed through the mandate's own pipeline, gives a ledger (fidelity.account, each
    record exactly one disposition, reconciled by identity) whose accounting equals the ground truth record by record,
    value by value and in its counts. A ground truth changed by hand is found."""
    from agentic_core.migration import fidelity as FI, lab_scenarios as L
    rep = {"username": "made-up rep", "user_id": "made-up-rep", "role": "user"}
    assert L.BUSINESSES == ("sole_trader", "micro", "sme", "multi_site", "group")
    sizes = {}
    for b in L.BUSINESSES:
        made = L.make(b)
        out = L.run(made, rep)
        assert out["differences"] == [], (b, out["differences"])
        FI.check(out["ledger"])
        got = {k: v["count"] for k, v in out["ledger"]["dispositions"].items()}
        assert got == L.counts(made["truth"]), b
        sizes[b] = out["ledger"]["count"]
        wrong = json.loads(json.dumps(made["truth"], default=str))
        first = sorted(wrong)[0]
        wrong[first][0]["disposition"] = "failed"
        assert L.compare(wrong, out["observed"]), "a changed ground truth was not found"
    #  the businesses are what the brief names: the SME's 25 people, the micro's five, two sites, a parent and two
    assert len(L.make("sme")["truth"]["people.csv"]) == 25 and len(L.make("micro")["truth"]["people.csv"]) == 5
    assert {"inventory_north.csv", "inventory_south.csv"} <= set(L.make("multi_site")["files"])
    assert {"parent_ledger.csv", "sub_a_ledger.csv", "sub_b_ledger.csv", "intercompany.csv"} <= set(
        L.make("group")["files"])
    assert all(n > 0 for n in sizes.values())


def test_w3122_each_injected_failure_is_caught_by_its_named_guard(monkeypatch):
    """W3122 ACCEPT (1): every failure the brief names is in INJECTIONS with the guard that catches it (a test that
    exists here, or "not run" for a source this tree does not build); each one driven here is caught: a truncated row
    failed, a duplicate id unresolved, a formula kept as text and marked, a zip bomb and a macro file quarantined, a
    planted instruction kept as data and a planted column header shown only fenced on the Command Centre, the ledger
    equal to the ground truth that names each. The mixed-encoding injection was the lab's FINDING (FU-2970): a Latin-1
    file was read as another single-byte charset and its accented letters changed silently; since merged round G89
    its records carry the guess and are held for a person (unresolved)."""
    from agentic_core.migration import centre as CC, lab_scenarios as L
    named = ("truncated_file", "mixed_encodings", "duplicate_ids", "schema_change_mid_sync",
             "unbalanced_trial_balance", "one_penny_ageing", "formula_cell", "zip_bomb", "macro_file",
             "revoked_mandate_mid_run", "stale_approval", "cross_tenant_id_guess", "admin_read_no_grant",
             "cursor_backwards", "redirect_off_list", "instruction_in_document", "instruction_in_column_header",
             "kill_mid_batch", "pay_column_in_people")
    assert tuple(L.INJECTIONS) == named
    tests = _tests_defined()
    for k, v in L.INJECTIONS.items():
        if v["guard"] is None:
            assert v["caught_as"].startswith("not run:") and not v["here"], k
            continue
        assert any(t.startswith(v["guard"]) for t in tests), (k, v["guard"])
        if v["here"]:
            assert v["guard"] == "test_w3122_", k
    rep = {"username": "made-up rep", "user_id": "made-up-rep", "role": "user"}
    expect = {"truncated_file": "failed", "duplicate_ids": "unresolved", "zip_bomb": "quarantined",
              "macro_file": "quarantined", "mixed_encodings": "unresolved"}
    for k, v in L.INJECTIONS.items():
        if not v["here"]:
            with pytest.raises(ValueError):
                L.inject(L.make("micro"), k)
            continue
        made = L.inject(L.make("micro"), k)
        out = L.run(made, rep)
        got = {d: x["count"] for d, x in out["ledger"]["dispositions"].items()}
        assert got == L.counts(made["truth"]), k
        if k == "mixed_encodings":
            #  merged round G89 (FU-2970): the Latin-1 file's charset is a guess, so each of its records is held for
            #  a person (unresolved), never counted operational with its accented letters changed
            assert [r["disposition"] for r in out["observed"]["latin1_notes.csv"]] == ["unresolved", "unresolved"]
        assert out["differences"] == [], (k, out["differences"])
        if k in expect:
            assert got[expect[k]] >= 1, k
        if k == "formula_cell":
            rows = out["observed"]["formula.csv"]
            assert rows[0]["values"]["amount"] == "=SUM(A1:A9)" and all(r["formula_like"] for r in rows)
        if k == "instruction_in_column_header":
            s = CC.status(out["mandate_id"], rep)
            assert L.PLANTED not in json.dumps({x: y for x, y in s.items() if x != "sources"})
            assert CC.vocabulary_problems(s) == [] and CC.no_percentage(s) == []
    assert L.INJECTIONS["mixed_encodings"]["here"] is True


def test_w3122_the_businesses_are_made_up_deterministic_and_the_sme_fixture_is_what_make_writes(tmp_path):
    """No person's or customer's record: every name is from the made-up lists, every address example.com or
    example.org; the same seed gives the same bytes; fixtures/migration/sme/ is byte-identical to what
    fixtures/migration/make.py writes."""
    import importlib.util
    from agentic_core.migration import lab_scenarios as L
    for b in L.BUSINESSES:
        a, z = L.make(b), L.make(b)
        assert a["files"] == z["files"] and a["truth"] == z["truth"], b
        assert L.make(b, "another")["files"] != a["files"], b
        for name, data in a["files"].items():
            text = data.decode("utf-8")
            for addr in re.findall(r"[\w.+-]+@([\w.-]+)", text):
                assert addr in ("example.com", "example.org"), (b, name, addr)
    spec = importlib.util.spec_from_file_location("g41_make", ROOT / "fixtures/migration/make.py")
    mk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mk)
    out = mk.write("sme", tmp_path)
    kept = ROOT / "fixtures/migration/sme"
    assert sorted(p.name for p in kept.iterdir()) == sorted(p.name for p in out.iterdir())
    for p in out.iterdir():
        assert (kept / p.name).read_bytes() == p.read_bytes(), p.name
    truth = json.loads((kept / "ground_truth.json").read_text(encoding="utf-8"))
    assert truth["data"] == "synthetic" and truth["counts"]["operational"] == sum(truth["counts"].values())


def test_w3122_the_scenarios_are_an_o02_experiment_and_an_o05_scenario_with_no_weighted_total():
    """E3 in the one experiment register (docs/LAB_EXPERIMENTS.json): kind scenario, arms the baseline and each
    injection driven here, its drive and verifier digests current, no score-like key; its verifier passes a ledger
    equal to the ground truth and fails one that differs. OSEL-27 is owned by this guard."""
    from agentic_core.lab import drives, record, verifiers
    from agentic_core.migration import lab_scenarios as L
    e3 = record.experiment("E3")
    record.check_functions(e3)
    assert e3["kind"] == "scenario" and e3["data"] == "synthetic" and e3["arms_are"] == "settings"
    assert e3["baseline"]["setting"] == "scenario=baseline"
    assert [c["setting"] for c in e3["candidates"]] == [f"scenario={k}" for k, v in L.INJECTIONS.items() if v["here"]]
    assert record.scored_keys(e3) == []
    assert "e3_migration_scenarios" in drives.DRIVES and "e3_ground_truth_holds" in verifiers.VERIFIERS
    ok = {"results": [{"business": "sme", "differences": [], "truth_counts": {"operational": 3},
                       "ledger_counts": {"operational": 3}}]}
    assert verifiers.e3_ground_truth_holds(ok)["verdict"] == verifiers.PASS
    for bad in ({"results": []}, {"results": [{**ok["results"][0], "differences": ["x"]}]},
                {"results": [{**ok["results"][0], "ledger_counts": {"operational": 2}}]}):
        assert verifiers.e3_ground_truth_holds(bad)["verdict"] != verifiers.PASS
    with pytest.raises(ValueError):
        drives.e3_migration_scenarios({"setting": "scenario=redirect_off_list"}, "bm21", 0)
    osel = json.loads((ROOT / "docs/OSEL_SCENARIOS.json").read_text(encoding="utf-8"))
    row = next(s for s in osel["scenarios"] if s["id"] == "OSEL-27")
    assert row["owner"] == {"kind": "existing_guard", "guard": "test_w3122_"}
