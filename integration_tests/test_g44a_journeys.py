"""G44a (P17.35, AP-36 W3335; P16.25, BM-22 W3123; integration I14): the reference journeys, each through the running
application by the ONE driver (integration_tests/journeys.py, whose module text says what runs and what is simulated).
Each journey has its own guard here, named in its row; the ten workflows' guards are test_w3335_*, the reference
migration's test_w3123_*. Everything is made up; connect() is refused throughout; sign-in and a workflow's own switches
are set by monkeypatch, in this process, for that journey only."""
from __future__ import annotations

import ast
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

import journeys as JR  # noqa: E402
from test_mvp_spine import client  # noqa: E402,F401


@pytest.fixture
def W(client, monkeypatch, tmp_path):  # noqa: F811
    from agentic_core.auth import core
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    return JR.World(client, monkeypatch, tmp_path)


def test_w3335_a_concept_to_commercialisation(W):
    """A: founded through Genesis, priced, sold through its own checkout in virtual WST; paid once, only on a person's
    approval, never by the one who asked for it."""
    assert JR.run("A", W)["approvals_by_persons"] == 1


def test_w3335_b_ats(W):
    """B: an incident's problem, its commission, a coding agent's one turn: nothing before a person, nothing promoted."""
    assert JR.run("B", W)["approvals_by_persons"] == 2


def test_w3335_c_inter_vsb(W):
    """C: one entity's read of another as an A2A task, only while both owners' agreement names it."""
    JR.run("C", W)


def test_w3335_d_adaptive_workspace(W):
    """D: a composed page whose approval button is refused, and a streamed answer resumed with nothing lost."""
    JR.run("D", W)


def test_w3335_e_procurement(W):
    """E (FU-2969): the AP2 flows reached through the trusted page's routes, a signed mandate kept and charged once."""
    assert JR.run("E", W)["approvals_by_persons"] == 2


def test_w3335_f_transplantation(W):
    """F: an established business brought in and restricted; its status its own owner's, never another entity's."""
    JR.run("F", W)


def test_w3335_g_science(W):
    """G: an enquiry with the outward switch off says each source was not asked, and invents none."""
    JR.run("G", W)


def test_w3335_h_hairms(W):
    """H: a message between entities is material; religious content never crosses."""
    JR.run("H", W)


def test_w3335_i_protected_domains(W):
    """I: a religion, a children's and a legal request each refused outward with the rule, whatever is switched."""
    JR.run("I", W)


def test_w3335_j_catastrophic_failure(W):
    """P17.35 ACCEPT (2): a flood, a kill mid-checkout, then the stop, with nothing lost and nothing doubled."""
    got = JR.run("J", W)
    assert got["figures"]["stopped"] == "all" and got["approvals_by_persons"] == 5


def test_w3123_the_reference_migration(W):
    """P16.25 ACCEPT (2): the made-up SME end to end; each of the five levels verified, or not assessed, with its basis."""
    levels = JR.run("R", W)["figures"]["levels"]
    assert len(levels) == 5 and all(v.startswith(("verified true: ", "not assessed: ")) for v in levels.values()), levels
    assert sum(v.startswith("not assessed: ") for v in levels.values()) == 1


def test_g44a_the_operations_rehearsal_is_a_journey_on_the_one_driver(W):
    assert JR.run("A10", W)["figures"]["passed"] == 20


def test_g44a_the_loops_exercise_is_a_journey_on_the_one_driver(W):
    JR.run("N07", W)


# ══ the driver itself ═══════════════════════════════════════════════════════════════════════════════════════════════

def test_w3335_each_workflow_names_its_guard_and_the_register_is_the_drivers():
    """P17.35 ACCEPT (1): A to J each name one guard, a test here that runs that very journey; the reference migration,
    the rehearsal and the exercise name theirs; docs/REFERENCE_JOURNEYS.json says what the driver says, and the
    acceptance scenarios point to it (never a copy)."""
    src = pathlib.Path(__file__).read_text(encoding="utf-8")
    runs = {}
    for n in ast.parse(src).body:
        if isinstance(n, ast.FunctionDef):
            for c in ast.walk(n):
                if isinstance(c, ast.Call) and ast.unparse(c.func) == "JR.run" and isinstance(c.args[0], ast.Constant) \
                        and c.args[0].value != "X":                    # the driver's own planted journey, below
                    runs.setdefault(c.args[0].value, []).append(n.name)
    assert set("ABCDEFGHIJ") | {"R", "A10", "N07"} == set(JR.JOURNEYS) == set(runs)
    for k in list("ABCDEFGHIJ") + ["R"]:
        assert runs[k] == [JR.JOURNEYS[k]["guard"]], k
    everywhere = {m for p in (ROOT / "integration_tests").glob("test_*.py")
                  for m in re.findall(r"^def (test_\w+)", p.read_text(encoding="utf-8"), re.M)}
    for j in JR.JOURNEYS.values():
        assert any(t.startswith(j["guard"]) for t in everywhere) and j["simulated"].strip() and j["stages"], j["id"]
    doc = json.loads((ROOT / "docs/REFERENCE_JOURNEYS.json").read_text(encoding="utf-8"))
    assert doc["journeys"] == [{"id": j["id"], "title": j["title"], "guard": j["guard"], "stages": list(j["stages"]),
                                "simulated": j["simulated"], "by_the_driver": j["by_the_driver"],
                                "switched_on_here": j["switched_on_here"]}
                               for j in JR.JOURNEYS.values()], "run: python integration_tests/journeys.py --write"
    osel = json.loads((ROOT / "docs/OSEL_SCENARIOS.json").read_text(encoding="utf-8"))["reference_journeys"]
    assert osel["file"] == "docs/REFERENCE_JOURNEYS.json" and osel["rows"] == [j["id"] for j in doc["journeys"]]


def test_w3335_the_served_run_on_record_is_current(monkeypatch):
    """P17.35, P16.25 ("through the running application in the tester sandbox", "with sign-in on in the test sandbox"):
    docs/REFERENCE_JOURNEYS.json keeps the record of the journeys driven over HTTP against the sandbox's own server. Red
    when the journeys, the application code they are about or a route they reached changed since, when a journey or a
    stage is missing, or when no run is kept. Make it again: python integration_tests/journeys.py --served A_NEW_FOLDER"""
    import copy
    from agentic_core.app_mvp import app
    doc = json.loads((ROOT / "docs/REFERENCE_JOURNEYS.json").read_text(encoding="utf-8"))
    routes = {f"{m} {r.path}" for r in app.routes for m in getattr(r, "methods", None) or ()}
    assert JR.served_problems(doc, routes) == []
    [r] = [x for x in doc["served"]["journeys"] if x["id"] == "R"]
    assert len(r["levels"]) == 5 and doc["served"]["sandbox"]["configuration"] == "floor"
    for change, said in ((lambda s: s["subject"].update({"agentic_core/interop": "0" * 64}), "interop changed since"),
                         (lambda s: s["journeys"].pop(), "was not in the served run"),
                         (lambda s: s["journeys"][0]["stages"].pop(), "a stage is missing"),
                         (lambda s: s.update(sign_in=False), "sign-in on"), (lambda s: s.update(server_killed=0), "killed"),
                         (lambda s: s.update(whole_installation_restored=None), "restored no whole"),
                         (lambda s: s["routes"].append("GET /gone"), "GET /gone")):
        other = copy.deepcopy(doc)
        change(other["served"])
        assert any(said in p for p in JR.served_problems(other, routes)), said
    assert JR.served_problems({}) == ["no served run is on record"]


def test_w3335_a_comment_never_makes_the_served_record_stale_and_a_line_of_code_does(tmp_path):
    a, b, c = (tmp_path / x for x in ("a.py", "b.py", "c.py"))
    a.write_bytes(b'"""One."""\ndef f():\n    """Two."""\n    return "#1"  # W3500\n')
    b.write_bytes(b'"""Uno."""\r\n\r\ndef f():\r\n    """Dos,\r\n    tres."""\r\n    return "#1"      # W3500\r\n')
    c.write_bytes(b'"""One."""\ndef f():\n    """Two."""\n    return "#2"  # W3500\n')
    assert JR.meaning(a) == JR.meaning(b) != JR.meaning(c)


def test_g44a_one_driver_and_it_turns_red_on_an_empty_stage_and_past_each_tolerance(W, monkeypatch):
    """Integration I14: one driver (no other file registers or runs a journey); a stage that produced nothing, a
    connection, an approval no person decided, a mandate no signed-in person's, a float, an entity gone, a switch that
    is never a journey's and a journey that tried no other party each turn it red by name."""
    from agentic_core.api import change_control as CC
    from agentic_core.interop.commerce import checkout
    for p in (ROOT / "integration_tests").glob("*.py"):
        if p.name not in ("journeys.py", pathlib.Path(__file__).name):
            assert not re.search(r"^\s*(from|import) journeys\b|^def journey\(", p.read_text(encoding="utf-8"), re.M), p

    def planted(fn, stages=("ok",), on=(), other=True):
        def go(w):
            if other:
                w.refused_as_unknown.append("made-up")
            fn(w)
            return {"ok": True}
        return {"id": "X", "title": "x", "guard": "x", "stages": stages, "simulated": "x", "switched_on_here": list(on),
                "run": go}

    def store(change):
        d = checkout.read()
        change(d)
        monkeypatch.setattr(checkout, "read", lambda: d)

    def machine(w):
        cid = W.ask_approval("protocol.peer_approve", ["peer-" + "0" * 32], {
            "peer_id": "peer-" + "0" * 32, "protocols": ["A2A"], "operations": ["x"]})
        CC._update_change(cid, lambda c: c.update({"status": "approved", "decision_source": "model"}))
    vid = W.found("seller", JR.BAKERY, "Made-up bakery")
    cases = {
        "produced nothing": planted(lambda w: None, stages=("ok", "missing")),
        "connections_attempted": planted(lambda w: w.spy.append("x")),
        "approvals_a_machine_decided": planted(machine),
        "mandates_not_a_persons": planted(lambda w: store(lambda d: d["ap2_mandates"].update(x={"person": "agent:x"}))),
        "floats_in_commerce": planted(lambda w: store(lambda d: d["orders"].update(x={"captured": 1.5}))),
        "entities_removed": planted(lambda w: (w.data / "vsb_entities" / f"{vid}.json").rename(w.tmp / "gone")),
        "no journey may set": planted(lambda w: None, on=("REAL_MONEY_ENABLED",)),
        "no other party was tried": planted(lambda w: None, other=False)}
    JR.JOURNEYS["X"] = planted(lambda w: None)
    try:
        assert JR.run("X", W)["figures"] == {"ok": True}
        for word, j in cases.items():
            W.refused_as_unknown.clear()
            with monkeypatch.context() as mp:
                real, seen = checkout.read, list(W.spy)
                JR.JOURNEYS["X"] = j
                with pytest.raises(AssertionError, match=word):
                    JR.run("X", W)
                mp.setattr(checkout, "read", real)
                W.spy[:] = seen
            monkeypatch.setattr(checkout, "read", real)
            for p in list(CC._CCA_STORE.glob("*.json")):
                p.unlink()
            if (W.tmp / "gone").exists():
                (W.tmp / "gone").rename(W.data / "vsb_entities" / f"{vid}.json")
    finally:
        JR.JOURNEYS.pop("X", None)


# ══ FU-3457 - a pulled source driven in the reference migration ═══════════════════════════════════════════════════════
def test_g166_fu3457_the_rest_source_is_driven_and_nothing_else_is_reached_or_claimed(tmp_path, monkeypatch):
    """The step of journey R that drives a pulled source, by itself (test_w3123_ and the served run drive the journey
    whole): P1 with the switch as it stands nothing is opened; P2 the REST source's three pages are read from the
    loopback stand-in behind a named credential, each record landed once in order and accounted, a second read brings
    nothing new, and the credential is in no file; P3 every connection but the stand-in's own is refused; P4 the switch is
    off again after; P5 the SFTP, PostgreSQL and MySQL sources are refused for want of a driver, and the journey's row says
    they are not driven; P6 the served run on record had the step in it, connected nowhere else and was made on this code."""
    import os
    import socket
    import types as T
    from agentic_core.adapters import pull as G
    from agentic_core.config import data_path
    from agentic_core.migration import centre  # noqa: F401 - the package whole before connect() is narrowed
    from test_g96_migration_pulls import _mandate
    monkeypatch.delenv(JR.PULL_ON, raising=False)
    from agentic_core.migration import mandate as M, staging as ST
    from agentic_core.migration.sources import remote as RS
    mid, by = _mandate()

    #  CHANGED ON PURPOSE by G195 (FU-3530): the step asks the representative's act; here by the function the route calls
    def post(path, body, code=200):
        assert path == "sources/pull"
        try:
            out = RS.pull_now(mid, body["source_id"], body["kind"], body["config"], body.get("object"), by=by)
        except RS.Refused as e:
            assert e.status == code, (e.status, str(e))
            return {"detail": str(e)}
        assert code == 200, out
        return {"pull": out}

    def account(name):
        [it] = [i for i in ST._read(mid)["items"].values() if i["name_as_stated"] == name]
        path = M.zone_path(mid, "raw", "files", it["item_id"], it["file"])
        rows = [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines()]
        assert [r["source_ref"] for r in rows] == [f"rest:bookings:bookings:{i}" for i in range(1, 8)]
        assert rows == [
            {"source_ref": f"rest:bookings:bookings:{i}", **b} for i, b in enumerate(JR.BOOKINGS, 1)]
        return {"count": len(rows), "dispositions": {"operational": {"count": len(rows)}}}
    data = pathlib.Path(data_path("x")).parent
    W = T.SimpleNamespace(mp=monkeypatch, data=data)
    W.pulls_from = T.MethodType(JR.World.pulls_from, W)                     # the settings and the connections, as in the journey
    m = T.SimpleNamespace(id=mid, post=post, items={}, pulled=M.current(mid)["versions"][-1]["doc"]["sources"][0]["source_id"], stage=lambda names: None, account=account)
    real, tried = socket.create_connection, []
    got = JR._pulled(W, m)                                                                             # P1 to P3, inside
    assert got == {"records": 7, "pages": 3, "in_the_ledger": 7, "new_on_a_second_read": 0,
                   "other_connections_refused": 1, "no_driver": ["sftp", "postgresql", "mysql"]}
    with monkeypatch.context() as mp:                                                                             # P3
        others = JR._only(mp, 9)
        for address in (("127.0.0.1", 10), ("::1", 9), ("localhost", 9)):
            with pytest.raises(ConnectionRefusedError, match="stand-in alone"):
                socket.socket().connect(address)
            tried.append(address)
        assert others == tried
    assert socket.create_connection is real and not G.switch_on()                                                 # P4
    assert not os.environ.get("MIGRATION_SECRET_JOURNEY")
    row = JR.JOURNEYS["R"]                                                                                         # P5
    assert "pulled" in row["stages"] and row["switched_on_here"] == [] and "they are not driven" in row["simulated"]
    for word in ("loopback stand-in", "SFTP, PostgreSQL and MySQL", "FU-3042", "FU-3530"):
        assert word in row["simulated"], word
    doc = json.loads((ROOT / "docs/REFERENCE_JOURNEYS.json").read_text(encoding="utf-8"))                         # P6
    [r] = [x for x in doc["served"]["journeys"] if x["id"] == "R"]
    assert "pulled" in r["stages"] and doc["served"]["connections_attempted"] == 0 and JR.served_problems(doc) == []


# ══ G166 review 2 - what the driver does by itself is said ══════════════════════════════════════════════════════════════
#  an act of the product, by the call a journey's own code makes to it -> what its row must then say
ACTS = {r"\bE\.send\(": "A2A", r"\bC\.(ask|delegate|run)\(": "coding agent's turn", r"\bOUT\b": "outward client",
        r"\b_agreement\(|\bF\.(propose|decide|revoke)\(": "agreement", r"\bRS\.restore\(": "restore command",
        r"\b_pulled\(": "made-up credential", r"\bPE\.(add|issue_key|approve)\(": "peer",
        r"\.initialize_user\(": "wallet", r"\b_fund\(": "fixture balance", r"\b_name_readers\(": "named reader",
        r"\b_plant\(": "incident", r"\bprojections\.": "status", r"\bMigration\(": "source"}


def test_g166r2_each_journey_says_what_its_driver_does_by_itself():
    """A stage of a served journey is a request to the server, or its row says that the driver did it in its own process
    and why; the rendered record says the same."""
    import inspect
    rows = {r["id"]: r for r in json.loads((ROOT / "docs/REFERENCE_JOURNEYS.json").read_text(encoding="utf-8"))["journeys"]}
    seen = 0
    for jid in JR.SERVED:
        said, code = JR.JOURNEYS[jid]["by_the_driver"], inspect.getsource(JR.JOURNEYS[jid]["run"])
        assert rows[jid]["by_the_driver"] == said
        for call, word in ACTS.items():
            if re.search(call, code):
                seen += 1
                assert word in said, (jid, call, word)
    assert seen > 12
