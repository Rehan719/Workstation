"""G107 (P18.1, "Organisation 4"): one catalogue for every function, each role's record, the generated coverage
matrix and Workstation's own roster. Rows FU-3116 (the catalogue covers the matrix), FU-3117 (each role's record),
FU-3118 (scripts/organisation_coverage.py and docs/ORGANISATION_COVERAGE.json), FU-3119 (Workstation's own roster and
its Change Control records), FU-3120 (the AI CEO's directive names the CBDO and the centres), FU-3121 (the registers
and the read route) and FU-3122 (the IVVA agency's eleven seats, at arm's length).

Made-up records only, in this test's own data root; sign-in is set by monkeypatch in this process only. Nothing
connects outward, decides, releases a hold or deletes an entity."""
from __future__ import annotations

import copy
import json
import pathlib
import re
import subprocess
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401

NEW_SEATS = ("CBDO", "CRO", "CCO", "CISO", "CDAO", "CAIO", "CRAO", "CHRO", "CQO")


def _cat():
    from agentic_core.api import swarm
    return swarm, swarm.catalogue()


# ══ FU-3116: the one catalogue covers the matrix ══════════════════════════════════════════════════════════════════
def test_g107_fu3116_the_catalogue_is_whole_and_covers_every_tier():
    swarm, seats = _cat()
    from agentic_core import facts
    from agentic_core.api import board
    from agentic_core.catalog import bto
    assert swarm.check_catalogue(seats) == [], swarm.check_catalogue(seats)
    ids = {s["seat_id"] for s in seats}
    tiers = {s["tier"] for s in seats}
    assert {"board", "ceo", "csuite", "coe", "coe_unit", "bto", "bto_unit", "ivva", "ivva_seat"} <= tiers
    assert {d["id"] for d in board._BOARD} <= ids                       # the Board read, never copied
    assert {f"cascade_{k.lower()}" for k in swarm._AGENTS} <= ids        # every C-suite and domain seat
    assert {u["seat_id"] for u in bto.BTO_UNITS} <= ids
    for k in NEW_SEATS:
        assert k in swarm._AGENTS and k in facts.C_SUITE_REMITS, k
        s = next(x for x in seats if x["seat_id"] == f"cascade_{k.lower()}")
        assert s["remit"] == facts.C_SUITE_REMITS[k]                    # the remit is read from its one source
    assert len(facts.COE_UNITS) == 19 and "Business Development" in facts.COE_UNITS
    assert {"Programme Office", "Procurement unit", "Facilities (digital)", "Build-to-Order"} <= {
        u["title"] for u in bto.BTO_UNITS}
    #  the C-suite list of the BTO's blueprint is the catalogue's, not a list of its own
    assert [m["role"] for m in bto._build_component("csuite")["members"]] == [k for k in swarm._AGENTS if k != "CEO"]
    assert bto._build_component("coe")["centers"] == list(facts.COE_UNITS)
    #  the religion role still gives no religious ruling
    assert "gives NO religious ruling" in swarm._AGENTS["religion"]["expertise"]


def test_g107_fu3116_a_second_copy_of_a_remit_is_refused():
    swarm, seats = _cat()
    from agentic_core import facts
    planted = copy.deepcopy(seats)
    planted[-1]["remit"] = planted[0]["remit"]
    assert any("a second copy of" in f for f in swarm.check_catalogue(planted))
    #  each fixed remit is typed once in the tree: agentic_core/facts.py, and read everywhere else
    import ast
    consts: dict = {}
    for p in (ROOT / "agentic_core").rglob("*.py"):
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Constant) and isinstance(n.value, str):
                consts.setdefault(n.value, set()).add(p.relative_to(ROOT).as_posix())
    for key, remit in facts.C_SUITE_REMITS.items():
        where = sorted({f for v, fs in consts.items() if remit in v for f in fs})
        assert where == ["agentic_core/facts.py"], (key, where)


# ══ FU-3117: each role's record ═══════════════════════════════════════════════════════════════════════════════════
def test_g107_fu3117_every_record_holds_its_fields_and_reserves_every_human_act():
    swarm, seats = _cat()
    for s in seats:
        for k in ("remit", "inputs", "outputs", "authority", "reporting_line", "segregated_from", "plays", "duties",
                  "default_state", "fill", "executes"):
            assert k in s, (s["seat_id"], k)
        assert s["authority"]["decides"] is False and s["authority"]["never"] == list(swarm.HUMAN_RESERVED)
        assert s["engagement"] is None                                    # decision 8: G132 builds the one word
        assert s["fill"] in (swarm.FILL, swarm.CHIEF_FILL)
        #  CHANGED ON PURPOSE (G135, FU-3254): every seat that can be active has a duty; IVVA's say why they have none
        assert s["duties"] or s["duties_basis"] == swarm.IVVA_NO_DUTY
        assert s["default_state"] in swarm.STATES and (s["default_state"] != "L" or s["activation"])
    #  no person's data: no address, e-mail or model id in any record
    text = json.dumps(seats)
    assert not re.search(r"[\w.]+@[\w.]+|\b\d{1,3}(\.\d{1,3}){3}\b|claude-|gpt-", text)


def test_g107_fu3117_a_claimed_resource_absent_from_the_census_is_refused():
    swarm, seats = _cat()
    planted = copy.deepcopy(seats)
    planted[3]["plays"] = planted[3]["plays"] + ["route:GET /api/v1/no/such/route"]
    assert any("does not hold" in f for f in swarm.check_catalogue(planted))


def test_g107_fu3117_a_remit_naming_staff_hiring_or_a_person_is_refused():
    swarm, seats = _cat()
    for word in ("staff", "hiring", "person"):
        planted = copy.deepcopy(seats)
        planted[5]["remit"] = f"Leads the {word} of the centre"
        assert any(f"names {word}" in f for f in swarm.check_catalogue(planted)), word


def test_g107_fu3117_a_duty_without_its_acceptance_and_a_one_sided_pair_are_refused():
    swarm, seats = _cat()
    planted = copy.deepcopy(seats)
    planted[0]["duties"] = [{"duty": "x", "cadence": "weekly", "output": "a draft"}]
    assert any("acceptance criterion" in f for f in swarm.check_catalogue(planted))
    planted = copy.deepcopy(seats)
    s = next(x for x in planted if x["seat_id"] == "cascade_cqo")
    s["segregated_from"] = []
    assert any("cascade_cto: kept apart from cascade_cqo, but" in f for f in swarm.check_catalogue(planted))


# ══ FU-3122: the IVVA agency, at arm's length ═════════════════════════════════════════════════════════════════════
def test_g107_fu3122_ivva_reports_to_the_owner_and_the_board_and_the_ceo_cannot_instruct_it():
    swarm, seats = _cat()
    iv = [s for s in seats if s["tier"] == "ivva_seat"]
    agency = next(s for s in seats if s["seat_id"] == swarm.IVVA_AGENCY)
    assert len(iv) == 11 and agency["parent"] == "owner_and_board"
    for s in iv + [agency]:
        assert s["reporting_line"] == "independent_assurance" and s["sponsor"] == "dir_governance"
        assert s["authority"]["may"] == list(swarm.IVVA_MAY)
    assert all(s["parent"] == swarm.IVVA_AGENCY for s in iv)
    assert not any(k.lower().startswith("ivva") for k in swarm._AGENTS)  # never a delegate of the AI CEO
    roles, _, _ = swarm.cascade_demand(["ivva_reproducer", "IVVA"], [])
    assert not any("ivva" in r.lower() for r in roles)
    for parent in ("cascade_ceo", "coe_quality", "bto"):
        planted = copy.deepcopy(seats)
        next(s for s in planted if s["seat_id"] == "ivva_reproducer")["parent"] = parent
        assert any("an IVVA seat whose line runs through" in f for f in swarm.check_catalogue(planted)), parent
    planted = copy.deepcopy(seats)
    next(s for s in planted if s["seat_id"] == "ivva")["parent"] = "cascade_ceo"
    assert any(f.startswith("ivva_slice_assessor: an IVVA seat whose line") for f in swarm.check_catalogue(planted))


# ══ honest statuses: what runs is measured, never asserted ════════════════════════════════════════════════════════
def test_g107_what_runs_for_a_seat_is_measured_from_the_code(monkeypatch):
    swarm, seats = _cat()
    by = {s["seat_id"]: s["executes"]["how"] for s in seats}
    assert by["cascade_cfo"] == "runs" and by["chief"] == "runs" and by["cascade_ceo"] == "runs"
    assert by["cascade_cbdo"] == "advises on request" and by["dir_finance"] == "runs as the Board body"
    #  CHANGED ON PURPOSE (G107 review): a centre's tier runs with its officer (_run_officer), so the BD centre
    #  advises on request with the CBDO, as the CBDO does
    assert by["coe_business_development"] == "advises on request" and by["ivva_reproducer"] == "charter only"
    assert by["bto_programme_office"] == "charter only" and by["bto_build_to_order"] == "runs"
    #  the measure follows the code: put the CBDO in the cascade's default set and it runs; take the build route's
    #  census row away and Build-to-Order is a charter
    monkeypatch.setattr(swarm, "_DEFAULT_CSUITE", swarm._DEFAULT_CSUITE + ["CBDO"])
    assert swarm.executes_now(next(s for s in seats if s["seat_id"] == "cascade_cbdo"))["how"] == "runs"
    monkeypatch.setattr(swarm, "_census_ids", lambda: set())
    assert swarm.executes_now(next(s for s in seats if s["seat_id"] == "bto_build_to_order"))["how"] == "charter only"


# ══ FU-3118: the generated coverage matrix ════════════════════════════════════════════════════════════════════════
def _cov(*args):
    return subprocess.run([sys.executable, "scripts/organisation_coverage.py", *args], cwd=ROOT, capture_output=True,
                          text=True, timeout=300)


def test_g107_fu3118_the_coverage_file_is_what_its_sources_render_and_red_when_stale(tmp_path):
    r = _cov("--check")
    assert r.returncode == 0, r.stdout + r.stderr
    doc = json.loads((ROOT / "docs/ORGANISATION_COVERAGE.json").read_text(encoding="utf-8"))
    assert len(doc["functions"]) == 55 and {r["now"] for r in doc["functions"]} <= set(doc["codes"])
    rows = {r["n"]: r for r in doc["functions"]}
    assert rows[37]["now"] == "EXCL" and rows[38]["now"] == "EXCL" and rows[52]["now"] == "H"
    assert rows[9]["now"] == "SEAT" and rows[9]["executes"]["how"] == "advises on request"   # BD: no standing run
    assert rows[15]["now"] == "GAP" and rows[50]["now"] == "GAP"
    assert rows[55]["function"] == "Independent verification and validation" and rows[55]["owners"][0]["seat_id"] == "ivva"
    stale = tmp_path / "cov.json"
    doc["functions"][0]["now"] = "SEAT"
    stale.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    r = _cov("--check", "--against", str(stale))
    assert r.returncode == 1 and "is stale" in r.stdout, r.stdout


def test_g107_fu3118_red_on_an_unowned_function_and_on_an_excl_row_without_its_ruling(monkeypatch):
    sys.path.insert(0, str(ROOT / "scripts"))
    import organisation_coverage as oc
    from agentic_core.api import swarm
    rows = list(swarm.FUNCTIONS)
    rows[8] = rows[8][:3] + ([],) + rows[8][4:]
    monkeypatch.setattr(swarm, "FUNCTIONS", tuple(rows))
    assert any("function 9 (Business development): no seat owns it" in f for f in oc.render()[1])
    rows = list(swarm.FUNCTIONS)
    rows[36] = rows[36][:7] + ("EXCL:",)
    monkeypatch.setattr(swarm, "FUNCTIONS", tuple(rows))
    assert any("an EXCL row without its ruling" in f for f in oc.render()[1])


# ══ FU-3121: the capability census lists every role ═══════════════════════════════════════════════════════════════
def test_g107_fu3121_the_capability_census_lists_every_seat_as_a_role():
    _, seats = _cat()
    census = json.loads((ROOT / "docs/CAPABILITY_CENSUS.json").read_text(encoding="utf-8"))
    roles = {c["id"]: c for c in census["capabilities"] if c["kind"] == "role"}
    assert set(roles) == {f"role:{s['seat_id']}" for s in seats}
    for s in seats:
        assert roles[f"role:{s['seat_id']}"]["role_executes"] == s["executes"]["how"]
    assert "route:GET /api/v1/org/catalogue" in {c["id"] for c in census["capabilities"]}


def test_g107_fu3121_the_catalogue_route_reads_and_writes_nothing(client, monkeypatch, tmp_path):
    from agentic_core.api import people
    monkeypatch.setattr(people, "_platform_roster_path", lambda: tmp_path / "platform_roster.json")
    r = client.get("/api/v1/org/catalogue")
    assert r.status_code == 200, r.text[:300]
    b = r.json()
    assert b["findings"] == [] and b["total"] == len(b["seats"]) == len(b["roster"])
    assert not (tmp_path / "platform_roster.json").exists()
    monkeypatch.setenv("AUTH_ENABLED", "true")
    assert client.get("/api/v1/org/catalogue").status_code == 401          # with sign-in on it asks who is calling


# ══ FU-3119: Workstation's own roster ═════════════════════════════════════════════════════════════════════════════
def _record(tmp, change_type="platform_roster", status="approved", ratified=True, names=()):
    from agentic_core.api import change_control as cca
    cid = "CCA-" + uuid.uuid4().hex[:8].upper()
    c = {"cca_id": cid, "title": "made-up roster change", "change_type": change_type, "impact_tier": "HIGH",
         "status": status, "description": "made-up", "affected_systems": list(names), "submitted_by": "made-up"}
    if ratified:
        c["board_ratification"] = {"decision": "ratified", "by": "the Board on the Owner's direction"}
    if not cca._valid_cca_id(cid):
        pytest.skip("the change id pattern changed")
    cca._save_change(c)
    return cid


def test_g107_fu3119_the_platform_roster_is_read_from_the_catalogue():
    from agentic_core.api import people
    _, seats = _cat()
    got = people.roster_seats(people.PLATFORM)
    assert [s["seat_id"] for s in got] == [s["seat_id"] for s in seats]
    assert all(s["source"] == "catalogue" and s["default"] == "platform_resource" for s in got)
    #  an entity's roster is its own, unchanged: a record that only says "platform" is not the platform's
    assert people.roster_seats({"platform": "yes", "board": {}}) == people.roster_seats({"board": {}})


def test_g107_fu3119_a_roster_change_without_its_record_is_refused(monkeypatch, tmp_path):
    from agentic_core.api import people
    path = tmp_path / "platform_roster.json"
    monkeypatch.setattr(people, "_platform_roster_path", lambda: path)
    refusals = [
        ("CCA-NOSUCH01", "No Change Control record"),
        (_record(tmp_path, change_type="config_minor", names=["platform_roster:coe_design:retire"]), "not a platform_roster"),
        (_record(tmp_path, status="submitted", names=["platform_roster:coe_design:retire"]), "not approved by a person"),
        (_record(tmp_path, ratified=False, names=["platform_roster:coe_design:retire"]), "not ratified by the Board"),
        (_record(tmp_path, names=["platform_roster:coe_data:retire"]), "does not name this change"),
    ]
    for cid, why in refusals:
        with pytest.raises(people.RosterRefused) as e:
            people.change_platform_roster("coe_design", "retire", cid)
        assert why in str(e.value) and "Nothing was written" in str(e.value), (cid, str(e.value))
        assert not path.exists()
    ok = _record(tmp_path, names=["platform_roster:coe_design:retire"])
    rec = people.change_platform_roster("coe_design", "retire", ok)
    assert rec["cca_id"] == ok and json.loads(path.read_text(encoding="utf-8"))[0]["seat_id"] == "coe_design"
    assert next(s for s in people.platform_roster_seats() if s["seat_id"] == "coe_design")["state"] == "retired"
    with pytest.raises(people.RosterRefused):
        people.change_platform_roster("coe_design", "retire", ok)             # a record applies once


def test_g107_fu3119_one_ai_may_hold_several_seats_except_where_duties_stay_apart(monkeypatch, tmp_path):
    from agentic_core.api import people
    monkeypatch.setattr(people, "_platform_roster_path", lambda: tmp_path / "platform_roster.json")
    ok = _record(tmp_path, names=["platform_roster:coe_bd_opportunity:hold_with"])
    people.change_platform_roster("coe_bd_opportunity", "hold_with", ok, holder="coe_bd_market_intelligence")
    apart = _record(tmp_path, names=["platform_roster:cascade_cqo:hold_with"])
    with pytest.raises(people.RosterRefused) as e:
        people.change_platform_roster("cascade_cqo", "hold_with", apart, holder="cascade_cto")
    assert "whose duties stay apart" in str(e.value)
    iv = _record(tmp_path, names=["platform_roster:ivva_reproducer:hold_with"])
    with pytest.raises(people.RosterRefused) as e:
        people.change_platform_roster("ivva_reproducer", "hold_with", iv, holder="cascade_cqo")
    assert "an IVVA seat and a seat outside the agency" in str(e.value)
    assert len(json.loads((tmp_path / "platform_roster.json").read_text(encoding="utf-8"))) == 1


# ══ FU-3120: the AI CEO's directive names the CBDO and the centres ════════════════════════════════════════════════
def test_g107_fu3120_the_ceo_directive_reads_the_one_strategy_line():
    from agentic_core import facts
    assert "the CBDO among them" in facts.PLAN_STRATEGY and "Business Development Centre" in facts.PLAN_STRATEGY
    assert "no twin model is trained) → AI CEO" in facts.PLAN_STRATEGY      # the fact census's marker holds
    src = (ROOT / "agentic_core/api/swarm.py").read_text(encoding="utf-8")
    ceo = "\n".join(ln for ln in src[src.index("ceo_prompt = ("):src.index("ceo_directive = await")].splitlines()
                    if not ln.strip().startswith("#"))
    assert "{_facts107.PLAN_STRATEGY}" in ceo and "CBDO" not in ceo         # read, never typed again
    r = subprocess.run([sys.executable, "scripts/fact_census.py", "--check"], cwd=ROOT, capture_output=True,
                       text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr


def test_g107_fu3118_the_check_is_red_when_a_catalogue_gains_a_role_it_does_not_render(monkeypatch):
    sys.path.insert(0, str(ROOT / "scripts"))
    import organisation_coverage as oc
    from agentic_core.api import swarm
    held = (ROOT / oc.OUT).read_text(encoding="utf-8")
    assert oc._text(oc.render()[0]) == held
    monkeypatch.setattr(swarm, "_COE_UNIT_RECORDS", swarm._COE_UNIT_RECORDS + (
        ("coe_bd_made_up", "Made-up unit", "coe_business_development", "A", None, []),))
    assert oc._text(oc.render()[0]) != held                               # the file no longer renders the catalogue


def test_g107_fu3118_a_reading_that_examined_nothing_is_refused(monkeypatch, capsys):
    sys.path.insert(0, str(ROOT / "scripts"))
    import organisation_coverage as oc
    from agentic_core.api import swarm
    monkeypatch.setattr(swarm, "FUNCTIONS", ())
    assert oc.main(["--check"]) == 2 and "examined nothing" in capsys.readouterr().out


# ══ G107 review: defects found and fixed, each guard red without its fix ══════════════════════════════════════════
def test_g107r_a_pair_kept_apart_is_not_joined_through_a_third_seat(monkeypatch, tmp_path):
    """The CFO held with the CTO, then the CTO with the CRAO: one AI would hold the CFO and the CRAO, whose duties stay
    apart. The second change is refused and the roster names whoever finally holds each seat."""
    from agentic_core.api import people
    path = tmp_path / "platform_roster.json"
    monkeypatch.setattr(people, "_platform_roster_path", lambda: path)
    a = _record(tmp_path, names=["platform_roster:cascade_cfo:hold_with"])
    people.change_platform_roster("cascade_cfo", "hold_with", a, holder="cascade_cto")
    b = _record(tmp_path, names=["platform_roster:cascade_cto:hold_with"])
    with pytest.raises(people.RosterRefused) as e:
        people.change_platform_roster("cascade_cto", "hold_with", b, holder="cascade_crao")
    assert "cascade_cfo and cascade_crao, whose duties stay apart" in str(e.value)
    c = _record(tmp_path, names=["platform_roster:cascade_crao:hold_with"])          # the other way round, too
    with pytest.raises(people.RosterRefused):
        people.change_platform_roster("cascade_crao", "hold_with", c, holder="cascade_cfo")
    d = _record(tmp_path, names=["platform_roster:cascade_cto:hold_with"])          # a loop back is refused
    with pytest.raises(people.RosterRefused, match="already held with"):
        people.change_platform_roster("cascade_cto", "hold_with", d, holder="cascade_cfo")
    e2 = _record(tmp_path, names=["platform_roster:cascade_cmo:hold_with"])
    people.change_platform_roster("cascade_cmo", "hold_with", e2, holder="cascade_cfo")
    held = {s["seat_id"]: s["holder"] for s in people.platform_roster_seats()}
    assert held["cascade_cmo"] == held["cascade_cfo"] == "cascade_cto"
    assert len(json.loads(path.read_text(encoding="utf-8"))) == 2


def test_g107r_a_record_filed_for_an_entity_does_not_change_workstations_roster(monkeypatch, tmp_path):
    from agentic_core.api import change_control as cca, people
    monkeypatch.setattr(people, "_platform_roster_path", lambda: tmp_path / "platform_roster.json")
    cid = _record(tmp_path, names=["platform_roster:coe_design:retire"])
    c = cca._load_change(cid)
    cca._save_change({**c, "vsb_id": "vsb-madeup0001"})
    with pytest.raises(people.RosterRefused, match="not for Workstation itself"):
        people.change_platform_roster("coe_design", "retire", cid)
    assert not (tmp_path / "platform_roster.json").exists()


@pytest.mark.parametrize("body", [
    {"task": "check the plan", "agent_ids": ["ivva_adversarial_refuter"]},
    {"task": "check the plan", "agent_ids": ["CFO", "Adversarial Refuter"]},
    {"task": "check the plan", "agent_ids": ["IVVA"]},
])
def test_g107r_the_ai_ceos_delegation_cannot_instruct_an_ivva_seat(client, body):
    r = client.post("/api/v1/swarm/delegate", json=body)
    assert r.status_code == 403 and "IVVA agency" in r.text and "Nothing ran" in r.text, r.text[:300]


def test_g107r_the_ai_ceos_cascade_cannot_run_an_ivva_seat_as_a_centre(client):
    for body in ({"mission": "made-up mission", "coe_specialisms": ["Reproducer"]},
                 {"mission": "made-up mission", "csuite_roles": ["ivva_release_readiness"]}):
        r = client.post("/api/v1/swarm/cascade", json=body)
        assert r.status_code == 403 and "IVVA agency" in r.text, r.text[:300]
    from agentic_core.api import swarm
    assert not any(swarm.names_ivva_seat(c) for c in swarm._AGENTS)
    assert not any(swarm.names_ivva_seat(c) for c in __import__("agentic_core.facts").facts.COE_UNITS)


def test_g107r_a_new_entity_is_born_with_its_centres_and_the_catalogues_others_latent():
    """The catalogue's 19 centres are not every new entity's active centres: an entity carries the centres its
    template gave it before G107 (named as the catalogue names them) and the others latent, until a person activates
    one (G109). The repository cascade's re-run reads only the active list."""
    from agentic_core import facts
    from agentic_core.api import genesis, swarm, vsb
    for mod in (genesis, vsb):
        t = mod._entity_coe107(facts.COE_UNITS)
        assert t["CoE"] == list(swarm.ENTITY_TEMPLATE_COE) and set(t["CoE"]) <= set(facts.COE_UNITS)
        assert set(t["CoE"]) | set(t["CoE_latent"]) == set(facts.COE_UNITS)
        assert not set(t["CoE"]) & set(t["CoE_latent"]) and "latent" in t["CoE_latent_basis"]
        src = pathlib.Path(mod.__file__).read_text(encoding="utf-8")
        assert "list(_facts1830.COE_UNITS)" not in src and "**_entity_coe107(_facts1830.COE_UNITS)," in src
    assert len(swarm.ENTITY_TEMPLATE_COE) < len(facts.COE_UNITS)
    assert "Business Development" not in swarm.ENTITY_TEMPLATE_COE        # G109 activates it, on a person's word


def test_g107r_a_non_owner_and_a_child_cannot_approve_or_ratify_a_roster_change(client, monkeypatch, tmp_path):
    from agentic_core.api import people
    from test_g60_heavy_tools import _people
    monkeypatch.setattr(people, "_platform_roster_path", lambda: tmp_path / "platform_roster.json")
    full, sign_in = _people(client, monkeypatch, tmp_path, "g107r", users=("a", "kid"), admins=("rep",))
    store = tmp_path / "g107r_users.json"
    d = json.loads(store.read_text(encoding="utf-8"))
    d[full["kid"]]["child"] = {"display_name": "made-up child", "age_band": "8-12", "guardian": "admin"}
    d[full["kid"]]["review_mode"] = "child"
    store.write_text(json.dumps(d), encoding="utf-8")
    H = {"a": sign_in("a")}
    t = client.post("/api/v1/auth/token", data={"username": full["kid"], "password": f"g107r a made-up password "
                                                 f"{full['kid'].rsplit('-', 1)[1]}"})
    H["kid"] = {"Authorization": f"Bearer {t.json()['access_token']}"} if t.status_code == 200 else {}
    r = client.post("/api/v1/cca/submit", headers=H["a"], json={
        "title": "made-up roster change", "change_type": "platform_roster", "description": "made-up",
        "affected_systems": ["platform_roster:coe_design:retire"]})
    assert r.status_code == 200 and r.json()["impact_tier"] == "HIGH", r.text[:300]
    cid = r.json()["cca_id"]
    for who in ("a", "kid"):
        r = client.post(f"/api/v1/cca/{cid}/review", headers=H[who], json={
            "override_decision": "approved", "reviewer_notes": "made-up", "board_ratification_requested": True})
        assert r.status_code in (401, 403, 404), (who, r.status_code, r.text[:200])
        r = client.post(f"/api/v1/board/ratifications/{cid}", headers=H[who],
                        json={"decision": "ratify", "notes": "made-up", "on_owner_direction": True})
        assert r.status_code in (401, 403), (who, r.status_code, r.text[:200])
    with pytest.raises(people.RosterRefused, match="not approved by a person"):
        people.change_platform_roster("coe_design", "retire", cid)
    assert not (tmp_path / "platform_roster.json").exists()


def test_g107r_a_centre_whose_officer_runs_in_every_cascade_is_not_a_charter(monkeypatch):
    """The cascade's CoE tier reporting to each default officer runs in every cascade naming no roles: those centres
    are not "charter only" (their own work is not claimed either: runs stays false)."""
    swarm, seats = _cat()
    by = {s["seat_id"]: s["executes"] for s in seats}
    for sid in ("coe_engineering", "coe_finance", "coe_operations", "coe_legal", "coe_compliance"):
        assert by[sid]["how"] == "runs as its officer's centre" and by[sid]["runs"] is False, sid
    assert all(by[s["seat_id"]]["how"] != "charter only" for s in seats if s["tier"] == "coe")
    monkeypatch.setattr(swarm, "_DEFAULT_CSUITE", [k for k in swarm._DEFAULT_CSUITE if k != "CTO"])
    assert swarm.executes_now(next(s for s in seats if s["seat_id"] == "coe_engineering"))["how"] == "advises on request"
    assert sum(1 for s in seats if s["executes"]["how"] == "charter only") == 26


def test_g107_the_census_is_read_once_until_its_file_changes(monkeypatch):
    """Every page of a business asks what runs for each seat: the register is read whole once, and again when it is changed."""
    import json
    from agentic_core.api import swarm
    real, reads = json.loads, []
    monkeypatch.setattr(json, "loads", lambda *a, **k: (reads.append(1), real(*a, **k))[1])
    monkeypatch.setattr(swarm, "_CENSUS_READ", {})
    ids = swarm._census_ids()
    assert ids and swarm._census_ids() == ids and len(reads) == 1
    monkeypatch.setattr(swarm, "_CENSUS_READ", {(1, 1): frozenset({"what an older file held"})})
    assert swarm._census_ids() == ids and len(reads) == 2 and len(swarm._CENSUS_READ) == 1
