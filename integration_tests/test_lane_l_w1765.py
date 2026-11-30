"""LANE-L W1765 (P2.41, P3.30) - the work budget's energy figure says whose figure it is everywhere it is read, and with
the throttle on, admission and every reader read the platform's total until a second person runs work and then each
run's own chain, as the Owner ruled on 2026-11-22 (S18.1).

Built in lane L (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_l_w1765.py -q
The throttle (WORKSTATION_WORK_BUDGET) is set only inside this test's own process, by monkeypatch, and never in the
tree. Every person here is made up. The work budget's store is the test's own. The pages' half is
pages/EnergyScope.test.tsx, run with vitest.
"""
import asyncio
import os
import pathlib

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("AI_DISABLE_LOCAL", "1")
ROOT = pathlib.Path(__file__).resolve().parents[1]
PAGES = ROOT / "apps" / "workstation-superapp" / "src" / "pages"


def _refuse_an_unisolated_run(env=os.environ):
    """As the spine's (W748): never against the repository's own data/."""
    real = os.path.normcase(os.path.realpath(ROOT / "data"))
    roots = [env.get("DATA_DIR") or "", env.get("WORKSTATION_DATA_DIR") or ""]
    if not all(roots) or any(os.path.normcase(os.path.realpath(r)) == real for r in roots):
        raise RuntimeError("DATA_DIR or WORKSTATION_DATA_DIR is not set, or names the repository's own data/: run this "
                           "file with integration_tests/conftest.py loaded.")


_refuse_an_unisolated_run()


@pytest.fixture(scope="module")
def client():
    """The spine's fixture (W748): the startup heartbeat loop is stopped, and none is left running."""
    from agentic_core.app_mvp import app
    with TestClient(app, raise_server_exceptions=True) as c:
        from agentic_core.organism import heartbeat as hb

        async def _stop():
            hb.heartbeat.stop()
            t = hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
        c.portal.call(_stop)
        yield c
        import gc
        alive = [id(o) for o in gc.get_objects() if type(o).__name__ == "OrganismHeartbeat"
                 and callable(getattr(getattr(o, "_task", None), "done", None)) and not o._task.done()]
        assert not alive, "a test started the heartbeat loop again and left it running"


#  the pages that draw the energy figure (test_w902's six) and the cockpit's cycle figures, and what each reads
PAGE_READS = {
    "developers/NativeAI.tsx": "homeo.organism.energy_scope_said",
    "cognitive/Introspection.tsx": "bio.metabolic.energy_scope_said",
    "organism/OrganismDashboard.tsx": "systems.metabolic.energy_scope_said",
    "Deliverables.tsx": "organism?.energy_scope_said",
    "synthesis/ResourceFabric.tsx": "organism?.energy_scope_said",
    "enterprise/VSBEconomy.tsx": "organism_posture?.energy_scope_said",
    "enterprise/VSBCockpit.tsx": "lastCycle.metabolic_energy_scope_said",
}
A, A1, A2, B, B1 = "w1765-person-a", "vsb-w1765-a1", "vsb-w1765-a2", "w1765-person-b", "vsb-w1765-b1"


def test_w1765_the_energy_figure_says_whose_it_is_and_admission_reads_each_runs_own_chain_once_a_second_person_runs_work(
        client, monkeypatch, tmp_path):
    """W1765 (lane L):
    L1 throttle off: energy()'s answer and every reader's answer carry the scope "the platform's total" (the biobus
       context, the organism status, the biometrics status, the economy board pack, the homeostasis answer, the capital
       fund's posture, the economy cycle, the switch's report and the gate); nothing reads differently with two people;
       the six pages and the cockpit draw the server's scope sentence (vitest: pages/EnergyScope.test.tsx);
    L2 throttle on, one made-up person's runs, one of that person's entities with its own share spent: gate() and
       energy() read the platform's total, say so, and hold nothing;
    L3 throttle on, a second made-up person runs work: gate() and energy() read the run's own chain and say which level
       is least; the first person's spent entity is held at admission while the second's run is not; a run that names
       no one reads the platform level alone; the signed-in person is the run's owner when the reader names none;
    L4 no birth or division is refused on L3's reading."""
    from agentic_core.molecular import work_budget as wb
    from agentic_core.ai.native.homeostasis import homeostasis
    from agentic_core.organism.biobus import biobus
    from agentic_core.api import capital_fund as cf
    from agentic_core.api import _ai_provenance as ap
    from agentic_core.economy.metabolism import EconomicMetabolism
    monkeypatch.setattr(wb, "_store", lambda: tmp_path / "w1765_budget.json")
    monkeypatch.setattr(wb, "CAPACITY_SECONDS", 100.0)
    monkeypatch.delenv("WORKSTATION_WORK_BUDGET", raising=False)
    ap.set_request_user("")

    #  L1 - THROTTLE OFF: WHOSE FIGURE, AT EVERY READER
    wb.spend(seconds=55.0, owner_id=A, vsb_id=A1)
    wb.spend(seconds=1.0, owner_id=A, vsb_id=A2)
    e = wb.energy()
    assert e["scope"] == wb.SCOPE_PLATFORM == "the platform's total" and e["ratio"] == 0.44, e
    assert e["scope_said"].startswith(wb.SCOPE_PLATFORM) and "switched off" in e["scope_said"], e["scope_said"]
    met = biobus.organism_context(advance_atp=False)["metabolic"]
    assert (met["energy_scope"], met["energy_scope_said"]) == (wb.SCOPE_PLATFORM, e["scope_said"]), met
    readers = {
        "organism status": client.get("/api/v1/organism/status").json()["systems"]["metabolic"],
        "biometrics status": client.get("/api/v1/biometrics/status").json()["metabolic"],
        "economy board pack": client.get("/api/v1/economy/board-pack").json()["organism_posture"],
        "homeostasis": homeostasis.assess(demand_nodes=2, requested_parallel=2, read_only=True)["organism"],
        "capital fund posture": cf._organism_posture(advance_atp=False),
    }
    for name, got in readers.items():
        assert got.get("energy_scope") == wb.SCOPE_PLATFORM and got.get("energy_scope_said") == e["scope_said"], (
            "L1: a reader does not pass through whose figure it is", name, got.get("energy_scope"))
    cyc = EconomicMetabolism(A1, owner=A)
    assert cyc._atp_ratio(A, A1) is None or cyc._atp_ratio(A, A1) >= 0.0
    st = wb.state()
    assert (st["scope"], st["admission_reads"]) == (wb.SCOPE_PLATFORM, wb.SCOPE_PLATFORM), st
    g = wb.gate(owner_id=A, vsb_id=A1)
    assert g["scope"] == wb.SCOPE_PLATFORM and g["holds"] is False, g
    wb.spend(seconds=1.0, owner_id=B, vsb_id=B1)           # a second person, with the throttle still off
    assert wb.energy(A, A1)["ratio"] == wb.energy()["ratio"] == 0.43 and wb.energy(A, A1)["scope"] == wb.SCOPE_PLATFORM
    assert wb.gate(owner_id=A, vsb_id=A1)["holds"] is False, "L1: with the throttle off a run was held"
    assert wb.entity_gate() == {"enforced": False, "note": wb._ENTITY_GATE_NOTE}
    for rel, needle in PAGE_READS.items():
        code = (PAGES / rel).read_text(encoding="utf-8")
        assert needle in code, ("L1: the page does not draw the server's scope sentence", rel, needle)
        assert "the platform's total" not in code and "this run's chain" not in code, ("L1: the page types it", rel)

    #  L2 - THROTTLE ON, ONE PERSON: the platform's total, said
    monkeypatch.setattr(wb, "_store", lambda: tmp_path / "w1765_budget_on.json")
    wb.spend(seconds=55.0, owner_id=A, vsb_id=A1)
    wb.spend(seconds=1.0, owner_id=A, vsb_id=A2)
    monkeypatch.setenv("WORKSTATION_WORK_BUDGET", "true")
    assert wb.entity_state(A, A1)["least_headroom_seconds"] == 0.0, "L2: the first entity's own share is not spent"
    for g in (wb.gate(owner_id=A, vsb_id=A1), wb.gate()):
        assert g["scope"] == wb.SCOPE_PLATFORM and g["holds"] is False and g["persons_measured"] == 1, g
        assert "one person has run work" in g["scope_said"] and "until a second person does" in g["scope_said"], g
    e = wb.energy(A, A1)
    assert e["scope"] == wb.SCOPE_PLATFORM and e["ratio"] == 0.44 and e["acts"] is True, e
    assert homeostasis.assess(demand_nodes=3, requested_parallel=4, read_only=True, owner_id=A, vsb_id=A1)[
        "work_budget"]["holds"] is False
    assert wb.entity_gate()["enforced"] is False and wb.entity_gate()["note"].startswith("reported, not enforced")

    #  L3 - THROTTLE ON, A SECOND PERSON: each run's own chain, and which level binds
    wb.spend(seconds=1.0, owner_id=B, vsb_id=B1)
    ga = wb.gate(owner_id=A, vsb_id=A1)
    assert ga["scope"] == wb.SCOPE_CHAIN == "this run's chain: platform, owner, entity" and ga["persons_measured"] == 2
    assert ga["holds"] is True and ga["bound_by"] == ["owner", "vsb"] and ga["chain_fraction_spent"] == 1.0, ga
    assert "owner and vsb level of this run's chain is recorded spent" in ga["reason"], ga["reason"]
    assert ga["fraction_spent"] == 0.57, ("L3: the platform total moved", ga["fraction_spent"])
    gb = wb.gate(owner_id=B, vsb_id=B1)
    assert gb["scope"] == wb.SCOPE_CHAIN and gb["holds"] is False and gb["bound_by"] == ["platform"], gb
    ea, eb = wb.energy(A, A1), wb.energy(B, B1)
    assert (ea["scope"], ea["ratio"], ea["bound_by"]) == (wb.SCOPE_CHAIN, 0.0, ["owner", "vsb"]), ea
    assert (eb["scope"], eb["ratio"], eb["bound_by"]) == (wb.SCOPE_CHAIN, 0.43, ["platform"]), eb
    assert "the level that binds is owner and vsb" in ea["scope_said"], ea["scope_said"]
    nobody = wb.gate()
    assert nobody["scope"] == wb.SCOPE_CHAIN and nobody["holds"] is False and "platform level alone" in nobody[
        "scope_said"], nobody
    ap.set_request_user(A)
    try:
        signed = wb.gate()
        assert signed["holds"] is True and signed["bound_by"] == ["owner"], ("L3: the signed-in person's chain", signed)
    finally:
        ap.set_request_user("")
    held = homeostasis.assess(demand_nodes=3, requested_parallel=4, read_only=True, owner_id=A, vsb_id=A1)
    assert held["max_parallel"] == 1 and held["work_budget"]["scope"] == wb.SCOPE_CHAIN, held["work_budget"]
    free = homeostasis.assess(demand_nodes=3, requested_parallel=4, read_only=True, owner_id=B, vsb_id=B1)
    assert free["work_budget"]["holds"] is False, free["work_budget"]
    assert EconomicMetabolism._atp_ratio(A, A1) == 0.0 and EconomicMetabolism._atp_ratio(B, B1) == 0.43, (
        "L3: the economy cycle does not read its own entity's chain")
    st = wb.state()
    assert st["admission_reads"] == wb.SCOPE_CHAIN and st["scope"] == wb.SCOPE_PLATFORM, st
    assert "admission reads each run's own chain" in st["gate_basis"], st["gate_basis"]
    assert wb.entity_gate()["enforced"] is True and wb.entity_gate()["note"].startswith("enforced at admission")

    #  L4 - NO BIRTH OR DIVISION IS REFUSED ON L3'S READING, even with every level spent, so that the gate holds for
    #  every run whatever its owner (a request's own signed-in person is set by the app's middleware, not here)
    wb.spend(seconds=50.0, owner_id=B, vsb_id=B1)
    assert wb.gate()["holds"] is True and wb.gate(owner_id=B, vsb_id=B1)["holds"] is True, wb.gate()
    reading = wb.birth_reading()
    assert reading["consulted"] is True and reading["enforced"] is False, reading
    ap.set_request_user(A)
    try:
        est = client.post("/api/v1/genesis/establish", json={
            "problem": "W1765 a made-up village bakery", "name": "W1765 Bakery", "domain": "enterprise",
            "ship_output": False})
    finally:
        ap.set_request_user("")
    assert est.status_code == 200, ("L4: a birth was refused on the chain's reading", est.text[:300])
    assert est.json()["birth_vitals"]["capacity_at_birth"]["enforced"] is False
    from agentic_core.economy import turnover as tv
    res = asyncio.run(tv.propose_mitosis("vsb-w1765-not-on-roster", "W1765 child", 1.0, "w1765 probe", "w1765"))
    assert res["refused"] == "not_on_roster" and res["capacity_at_birth"]["enforced"] is False, res
