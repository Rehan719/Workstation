"""G181 (FU-3771), review 1 - words that left without a tick of their own.

A tick covers the words of the person who gave it, in the request it was given for. Each test here drives a real door with
the switch on by a stand-in and reads what the stand-in client was handed. Everything typed is made up."""
from __future__ import annotations

import asyncio
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))
from test_g181_kept_unless_placed import outside as _switch_on                                       # noqa: E402,F401
from test_g181_mark import PLAIN, ask, outside                                                       # noqa: E402,F401

from agentic_core.ai import persons_mark as pm                                                       # noqa: E402

ADMIN = {"username": "made-up-admin", "role": "admin", "user_id": "uid-made-up-admin"}
PERSON = {"username": "made-up-person", "role": "user", "user_id": "uid-made-up-person"}
OTHER = {"username": "made-up-other", "role": "user", "user_id": "uid-made-up-other"}
EARLIER = "Paint every fence green before the market opens."
DOOR = "POST /api/v1/native-ai/complete"


@pytest.fixture()
def signed(monkeypatch):
    """Sign-in on, by a stand-in: the switch itself is not touched."""
    import agentic_core.auth.core as core
    from agentic_core.api import business_plan
    from agentic_core.api.v138 import ceo
    from agentic_core.auth import owner_ids
    monkeypatch.setattr(core, "auth_enabled", lambda: True)
    monkeypatch.setattr(owner_ids, "_signed_in", lambda: True)
    monkeypatch.setattr(business_plan, "_auth_enabled", lambda: True)
    monkeypatch.setattr(ceo, "_auth_on1713", lambda: True)


def _entity(vid, whose):
    return {"vsb_id": vid, "name": "Garden Bench Works", "domain": "enterprise", "challenge": "Make garden benches to order.",
            "owner_id": whose["username"], "owner_account_id": whose["user_id"], "created_at": "2026-12-01T00:00:00Z"}


def _own(rec, whose):
    from agentic_core.auth import owner_ids
    return {**rec, owner_ids.ENTITY_ACCOUNT: whose["user_id"]}


# ═══ somebody else's record ═══
def test_g181r1_an_administrators_tick_never_sends_what_is_in_another_persons_record(outside, signed):  # noqa: F811
    """Every owner check that lets an administrator in, not user_can_access alone: an entity (may), a record of any store
    (may_reach), a maker's record (may_record) and an entity's plan (caller_may_reach). Their own record keeps the tick."""
    from agentic_core.auth import owner_ids as oi
    other, mine = (_own(_entity("vsb-00000181a1", w), w) for w in (PERSON, ADMIN))
    ways = {"may": lambda r: oi.may(ADMIN, r), "may_reach": lambda r: oi.may_reach(ADMIN, r),
            "may_record": lambda r: oi.may_record(ADMIN, r[oi.ENTITY_ACCOUNT])}
    for name, way in ways.items():
        with pm.given_for(DOOR):
            assert way(mine) is True and asyncio.run(ask())["is_external"] is True, (name, "their own record ended the tick")
            outside.clear()
            assert way(other) is True, (name, "the reach itself changed")
            assert asyncio.run(ask())["is_external"] is False and outside == [] and pm.missing() == pm.OTHERS, name
    with pm.given_for(DOOR):
        assert oi.may_reach(ADMIN, None) is True and pm.missing() is None, "no record at all ended the tick"


def test_g181r1_an_administrators_tick_at_another_persons_entity_by_its_real_doors(outside, signed, monkeypatch):  # noqa: F811
    from agentic_core.api import business_plan as bp, vsb
    held = {"vsb-00000181a1": _own(_entity("vsb-00000181a1", PERSON), PERSON),
            "vsb-00000181a2": _own(_entity("vsb-00000181a2", ADMIN), ADMIN)}
    monkeypatch.setattr(vsb, "_load_vsb", lambda v: held.get(v))

    def drive(vid):
        with pm.given_for("POST /api/v1/vsb/{vsb_id}/chief/instruct"):
            asyncio.run(vsb.instruct_entity_chief(vid, vsb.EntityChiefInstruction(
                instruction="Write the price list for benches.", cascade_to_ceo=False), user=ADMIN))
        with pm.given_for("POST /api/v1/business-plan/generate"):
            asyncio.run(bp.generate_plan(bp.GenerateRequest(scope=vid), user=ADMIN))
        return list(outside)
    assert drive("vsb-00000181a1") == [], "another person's entity left on an administrator's tick"
    assert len(drive("vsb-00000181a2")) == 2, "the leg is empty: their own entity does not leave either"


def test_g181r1_what_a_tool_read_of_somebody_elses_counts_for_the_request_that_called_it(outside, signed, monkeypatch):  # noqa: F811
    from agentic_core.api.v138 import ceo
    from agentic_core.auth import core

    async def reads():
        core.user_can_access(ADMIN, "made-up-person")
        return EARLIER

    async def reads_its_own():
        core.user_can_access(ADMIN, ADMIN["username"])
        return EARLIER
    monkeypatch.setitem(ceo.tool_registry.tools, "made_up_reader", reads)
    monkeypatch.setitem(ceo.tool_registry.tools, "made_up_own", reads_its_own)

    async def turn(tool):
        said = await ceo.tool_registry.call_tool(tool)
        return (await ask(f"Tool output: {said}\n{PLAIN}"))["is_external"]
    with pm.given_for(DOOR):
        assert asyncio.run(turn("made_up_own")) is True
        outside.clear()
        assert asyncio.run(turn("made_up_reader")) is False and outside == [], "a tool handed on what the tick does not cover"


# ═══ what earlier requests typed, and what the platform keeps of them ═══
def _board_row(text, scope="workstation"):
    return {"instruction": text, "chief_directive": text, "kind": "chief_directive", "business_plan_scope": scope,
            "scope": scope, "directive_id": "dir-made-up", "created_at": "2026-12-01T00:00:00Z", "domain": "enterprise"}


def test_g181r1_the_chiefs_earlier_instructions_do_not_leave_with_a_later_one(outside, signed, monkeypatch):  # noqa: F811
    from agentic_core.api import board, vsb
    vid = "vsb-00000181a2"
    monkeypatch.setattr(vsb, "_load_vsb", lambda v: _own(_entity(vid, ADMIN), ADMIN) if v == vid else None)
    monkeypatch.setattr(board, "_load", lambda *_a, **_k: [_board_row(EARLIER, vid)])
    monkeypatch.setattr(board, "_load_strict", lambda *_a, **_k: [_board_row(EARLIER, vid)])
    monkeypatch.setattr(board, "_owner_decisions", lambda *_a, **_k: [
        {"cca_id": "c", "decision": "ratified", "title": "Buy a second van", "at": "2026-12-02T00:00:00Z", "notes": ""}])
    whole = board.founder_profile(vid) + board._live_intelligence(vid)
    assert whole.count(EARLIER) == 2 and "Buy a second van" in whole, "the leg is empty: nothing earlier is in the prompt"
    with pm.given_for("POST /api/v1/vsb/{vsb_id}/chief/instruct"):
        asyncio.run(vsb.instruct_entity_chief(vid, vsb.EntityChiefInstruction(
            instruction="Write the price list for gates.", cascade_to_ceo=False), user=ADMIN))
    assert len(outside) == 1 and "price list for gates" in outside[0]
    assert EARLIER not in outside[0] and "second van" not in outside[0], outside[0][:3000]


WHO = pytest.mark.parametrize("who", [PERSON, ADMIN], ids=["person", "administrator"])
PLAN = {"executive_summary": "Sell garden benches in the north.", "objectives": [
    {"id": "o1", "title": "Sell garden benches in the north", "status": "planned", "kpi": "orders"}]}


@WHO
def test_g181r1_the_ceo_chat_sends_no_earlier_directive_and_tells_only_an_administrator_the_platforms_records(
        outside, signed, monkeypatch, who):  # noqa: F811
    """The coordinator's decision of 27 December 2026: on the platform's own model too, and the answer says so."""
    from agentic_core.api import board, business_plan as bp
    from agentic_core.api.v138 import ceo
    monkeypatch.setattr(board, "_load", lambda *_a, **_k: [_board_row(EARLIER)])
    monkeypatch.setattr(bp, "_load", lambda *_a, **_k: json.loads(json.dumps(PLAN)))
    admin = who is ADMIN

    async def chat():
        return "".join([e async for e in ceo.generate_ceo_stream(PLAIN, "workstation", who["username"], admin=admin)])
    ground, facts = ceo._ceo_grounding(PLAIN, "workstation", who["username"], debate=False, unowned=admin)
    assert (EARLIER in ground, "garden benches" in ground, bp.PLATFORM_KEPT in ground) == (admin, admin, not admin)
    assert facts["directives"] == facts["objectives"] == (1 if admin else 0) and facts.get("_instruction_texts") == ([EARLIER] if admin else [])
    said = asyncio.run(chat())                                  # no tick: the platform answers, and holds the same line
    assert outside == [] and (EARLIER in said) is admin and ("garden benches" in said) is admin, said[:2000]
    done = json.loads(said.strip().split("data: ")[-1])
    assert done["grounding"].get("withheld") == (None if admin else bp.PLATFORM_KEPT)
    assert ("which are for the Owner and administrators" in said) is (not admin) and "none recorded on this server" not in said
    with pm.given_for("POST /api/v138/ceo/chat"):
        asyncio.run(chat())
    assert len(outside) == 1 and PLAIN in outside[0]
    assert EARLIER not in outside[0], "an earlier directive left with a later message"
    assert ("garden benches" in outside[0]) is admin, "the platform's plan left on another person's tick"


@WHO
def test_g181r1_a_cascade_carries_the_platforms_records_for_an_administrator_only_and_sends_no_earlier_words(
        outside, signed, monkeypatch, tmp_path, who):  # noqa: F811
    from agentic_core import config
    from agentic_core.api import board, business_plan as bp, swarm
    monkeypatch.setattr(board, "_load_strict", lambda *_a, **_k: [_board_row(EARLIER)])
    monkeypatch.setattr(bp, "_load", lambda *_a, **_k: json.loads(json.dumps(PLAN)))
    wrote = []
    monkeypatch.setattr(bp, "_save", wrote.append)
    real = config.data_path
    notes = {"tier_development.json": {"chief_appraises_board": {"action": "Ask the market for a bigger order.", "run_id": "r", "of": "platform"}},
             "tier_identity.json": {"chief_appraises_board": {"runs": 3, "last_appraisal": "The market plan was thin.", "of": "platform"}}}
    for name, held in notes.items():
        (tmp_path / name).write_text(json.dumps(held), encoding="utf-8")
    monkeypatch.setattr(config, "data_path", lambda *a, **k: tmp_path / a[0] if a and a[0] in notes else real(*a, **k))
    seen = []
    gate = swarm.gateway.query_meta

    async def watched(prompt, **kw):
        seen.append(prompt)
        return await gate(prompt, **kw)
    monkeypatch.setattr(swarm.gateway, "query_meta", watched)
    ask_for = swarm.CascadeRequest(mission="Write a price list for fence panels.", csuite_roles=["CFO"], objective_id="o1")
    admin = who is ADMIN
    with pm.given_for("POST /api/v1/swarm/cascade"):
        out = asyncio.run(swarm.cascade_orchestration(ask_for, user=who))
    whole, left = "\n".join(seen), "\n".join(outside)
    assert (EARLIER in whole, "garden benches" in whole, out["withheld"]) == (admin, admin, None if admin else bp.PLATFORM_KEPT)
    assert board._STANDING_CANON in whole, "the platform's canon is everybody's"
    #  CHANGED ON PURPOSE (the join with G186): the refusal is said as one, and not as an objective that was not found; and a note
    #  is read back only when it says it is the platform's own, since anybody's cascade wrote the earlier ones
    assert ("is an administrator's, so nothing was written" in out["plan_binding"]["result"]) is (not admin) and (admin or wrote == [])
    #  W3542 - the platform's notes for its next cascade follow the same line, on the own model too
    assert ("bigger order" in whole, "plan was thin" in whole) == (admin, admin)
    assert left and ("garden benches" in left) is admin, "the leg is empty, or the plan left on another person's tick"
    for word in (EARLIER, "bigger order", "plan was thin"):
        assert word not in left, ("left on a tick that was not given for it", word)


def test_g181r1_every_other_reader_of_the_platforms_records_holds_the_same_line(signed, monkeypatch):
    """A cascade run in code is the person's it is run for; one for nobody, or for a name no entity has, is no administrator's.
    The living plan's count and the recommendations read the same two stores."""
    from agentic_core.api import board, business_plan as bp, integration_surface as sf, living_plan as lp, vsb
    held = {"vsb-00000181a1": _own(_entity("vsb-00000181a1", PERSON), PERSON)}
    monkeypatch.setattr(vsb, "_load_vsb", lambda v: held.get(v))
    monkeypatch.setattr(vsb, "_list_vsbs", lambda *_a, **_k: list(held.values()))
    monkeypatch.setattr(board, "_load", lambda *_a, **_k: [_board_row(EARLIER), _board_row(EARLIER, "vsb-00000181a1")])
    monkeypatch.setattr(bp, "_load", lambda *_a, **_k: json.loads(json.dumps(PLAN)))
    for scope in ("workstation", "", "vsb-made-up-none"):
        assert [bp.platform_kept_from(u, scope) for u in (ADMIN, PERSON, None)] == [None, bp.PLATFORM_KEPT, bp.PLATFORM_KEPT], scope
    assert bp.platform_kept_from(PERSON, "vsb-00000181a1") is None and bp.platform_kept_from(None, "vsb-00000181a1") is None
    assert [asyncio.run(lp.get_state(user=u))["board_directives"] for u in (ADMIN, PERSON)] == [2, 1]
    ids = [[r["id"] for r in asyncio.run(sf.user_recs(user=u))["recommendations"]] for u in (ADMIN, PERSON)]
    assert "r-bp" in ids[0] and "r-bp" not in ids[1], ids
    monkeypatch.setattr(bp, "_auth_enabled", lambda: False)
    assert bp.platform_kept_from(None, "workstation") is None, "with sign-in off there is one person, and it is theirs"
    #  the pages say it, and a composition hands its cascade's sentence on
    src = ROOT / "apps/workstation-superapp/src"
    for page, said in (("pages/CEOChat.tsx", "{m.grounding.withheld}"), ("components/organism/SwarmIntelligence.tsx", "{cascade.withheld}"),
                       ("pages/synthesis/ResourceFabric.tsx", "{runResult.org_cascade.withheld}")):
        assert said in (src / page).read_text(encoding="utf-8"), page
    assert '"withheld": casc.get("withheld")' in (ROOT / "agentic_core/api/resource_fabric.py").read_text(encoding="utf-8")


def test_g181r1_a_cascade_run_in_code_is_held_to_the_person_it_is_run_for(outside, signed, monkeypatch):  # noqa: F811
    from agentic_core.api import board, business_plan as bp, swarm
    monkeypatch.setattr(board, "_load_strict", lambda *_a, **_k: [_board_row(EARLIER)])
    monkeypatch.setattr(bp, "_load", lambda *_a, **_k: json.loads(json.dumps(PLAN)))
    for who, kept in ((PERSON, bp.PLATFORM_KEPT), (None, bp.PLATFORM_KEPT), (ADMIN, None)):
        with swarm.cascade_for(who):
            out = asyncio.run(swarm.cascade_orchestration(swarm.CascadeRequest(mission=PLAIN, csuite_roles=["CFO"])))
        assert out["withheld"] == kept, who


def test_g181r1_a_cycle_sends_nothing_an_earlier_cycle_was_told(outside, monkeypatch):  # noqa: F811
    from agentic_core.api import sovereign_evolution as se
    monkeypatch.setattr(se, "_previous_cycle", lambda: {
        "created_at": "2026-12-01T00:00:00Z", "submissions": [],
        "directives": [{"function": "improvement", "priority": "P1", "title": "Order paint for the market"}]})
    monkeypatch.setattr(se, "_save_roadmap", lambda _d: None)
    seen = []

    async def asked(prompt, _agent, user_text=None):
        seen.append((prompt, pm.outside_text(prompt)))
        return ""
    monkeypatch.setattr(se, "_q", asked)                # another rule keeps this prompt in today, by the words round it
    with pm.given_for("POST /api/v1/sovereign-evolution/cycle"):
        asyncio.run(se.run_cycle(se.CycleRequest(focus="Write clearer price lists.")))
    whole, leaves = seen[0]
    assert "Order paint" in whole and "clearer price lists" in leaves
    assert "Order paint" not in leaves, "an earlier cycle's words are not taken out of a later one's"


def test_g181r1_the_assistant_panel_names_its_earlier_turns_and_they_stay(outside, monkeypatch):  # noqa: F811
    """The box says "What you asked before is not sent": the panel puts its earlier turns into the one prompt."""
    from fastapi import HTTPException
    from agentic_core.api import native_ai as na
    earlier = f"User: {EARLIER}\n\nAssistant: Noted."
    whole = f"Be practical.\n\n{earlier}\n\nUser: {PLAIN}\n\nAssistant:"
    with pm.given_for(DOOR):
        got = asyncio.run(na.native_complete(na.CompleteRequest(prompt=whole, earlier=earlier)))
    assert got["is_external"] is True and len(outside) == 1 and PLAIN in outside[0] and EARLIER not in outside[0]
    with pytest.raises(HTTPException) as no:            # a part the prompt does not hold would be sent all the same: refused
        asyncio.run(na.native_complete(na.CompleteRequest(prompt=whole, earlier=earlier + " and more")))
    assert no.value.status_code == 422 and len(outside) == 1
    panel = (ROOT / "apps/workstation-superapp/src/components/NativeAgentPanel.tsx").read_text(encoding="utf-8")
    assert "earlier: earlierTurns(history)" in panel and "const turns = earlierTurns(history);" in panel


def test_g181r1_what_became_of_a_request_is_read_by_the_account_and_not_by_its_name(outside, monkeypatch):  # noqa: F811
    """A name let go by one account and taken by another reads nothing of the first one's requests."""
    from agentic_core.api import send_outside as so
    from agentic_core.auth import core, owner_ids

    async def person(*_a, **_k):
        return dict(PERSON)
    monkeypatch.setattr(core, "get_current_user", person)
    monkeypatch.setattr(owner_ids, "person_refusal", lambda *_a, **_k: None)
    scope = {"type": "http", "method": "POST", "path": "/", "query_string": b"", "headers": []}
    monkeypatch.setattr(pm, "_SEEN", type(pm._SEEN)())      # this test's own table: the request here is never answered
    n = "ab" * 32
    asyncio.run(pm._read(f"this-request {n}", scope))
    assert asyncio.run(so.send_outside_request(n, user=dict(PERSON)))["known"] is True
    assert asyncio.run(so.send_outside_request(n, user={**PERSON, "user_id": "uid-made-up-later"}))["known"] is False


def test_g181r1_a_ticked_pages_header_is_the_only_way_in_and_a_link_cannot_send_it(outside):  # noqa: F811
    """A page of another site cannot put the header on: it needs the browser's CORS check, which only the platform's own
    origins pass; and the sign-in is a bearer header, never a cookie, so no link or form carries it."""
    from starlette.applications import Starlette
    from starlette.middleware.cors import CORSMiddleware
    from starlette.testclient import TestClient
    from agentic_core.request_guard import cors_arguments
    c = TestClient(CORSMiddleware(Starlette(), **cors_arguments([])))

    def asks(origin):
        return c.options("/api/v1/native-ai/complete", headers={
            "Origin": origin, "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": pm.HEADER}).headers.get("access-control-allow-origin")
    assert asks("https://another.example") is None and asks("null") is None
    assert asks("http://localhost:5173") == "http://localhost:5173"
    cookies = [p.name for p in (ROOT / "agentic_core").rglob("*.py") if re.search(r"\.set_cookie\(", p.read_text(encoding="utf-8"))]
    assert cookies == ["outside_signin.py"], cookies    # the one-time bind of a sign-in by another service, no sign-in itself


# ═══ W3542: other ways to the same acts and the same words ═══
def test_w3542_acting_on_the_alignment_is_an_administrators_as_the_routes_it_passes_round_are(signed, monkeypatch):
    from fastapi import HTTPException
    from agentic_core.api import board, cognition as cg, sovereign_evolution as se, transformation as tr
    acts, gap = [], {}
    monkeypatch.setattr(tr, "_realise", lambda: {"overall_realisation": 0.5, "measure": "made up", "pillars": [
        {"id": gap["id"], "pillar": "A made-up gap", "status": "partial", "realisation": 0.1, "evidence": []}]})

    async def directive(req, user=None):
        acts.append(("board", user))
        return {"status": "made up"}

    async def cycle(req):
        acts.append(("cycle", None))
        return {"cycle_id": "made-up"}
    monkeypatch.setattr(board, "board_directive", directive)
    monkeypatch.setattr(se, "run_cycle", cycle)

    def ask_it(user, execute):
        return asyncio.run(cg.align(cg.AlignRequest(execute=execute), user=user))
    for gap["id"], act in (("economy", ("board", ADMIN)), ("biomimetic", ("cycle", None))):
        for who in (PERSON, None):
            with pytest.raises(HTTPException) as e:
                ask_it(who, True)
            assert e.value.status_code == 403 and acts == [], (who, "it acted for somebody who may not")
            assert ask_it(who, False)["executed"] == [] and acts == [], "the plan alone is still anybody's, and acts on nothing"
        assert ask_it(ADMIN, True)["executed"] and acts == [act], acts
        acts.clear()
    #  the route hands the person on: a door that dropped them would refuse everybody or nobody
    from agentic_core.auth.core import get_current_user
    import inspect
    assert inspect.signature(cg.align).parameters["user"].default.dependency is get_current_user


def test_w3542_the_sovereign_directives_titles_are_the_administrators_and_others_are_told_how_many(signed, monkeypatch):
    from agentic_core.api import integration_surface as sf, sovereign_evolution as se
    title = "Order paint for the market"
    monkeypatch.setattr(se, "_load_roadmap", lambda: {"ceo_directives": [{"id": "d1", "function": "improvement", "title": title}]})
    assert asyncio.run(sf.evo_trajectories(user=ADMIN))["trajectories"][0]["title"] == title
    for who in (PERSON, None):
        got = asyncio.run(sf.evo_trajectories(user=who))
        assert title not in json.dumps(got) and got["trajectories"] == [] and got["held"] == 1, got
        assert "for the Owner and administrators" in got["withheld"]


def test_w3542_a_cascades_notes_go_on_only_among_those_who_may_read_what_it_was_told(signed, monkeypatch, tmp_path):
    """Real runs one after another over one made-up store: the platform's for an administrator, for a person, and two
    entities' own. Each appraisal says whose run wrote it, and is looked for in every later prompt and listing."""
    from agentic_core import config
    from agentic_core.api import board, business_plan as bp, swarm, vsb
    ents = {f"vsb-00000181a{n}": _own(_entity(f"vsb-00000181a{n}", PERSON), PERSON) for n in (1, 2)}
    monkeypatch.setattr(vsb, "_load_vsb", lambda v: ents.get(v))
    monkeypatch.setattr(board, "_load_strict", lambda *_a, **_k: [])
    monkeypatch.setattr(bp, "_load", lambda *_a, **_k: {"objectives": []})
    real = config.data_path
    ours = ("tier_development.json", "tier_identity.json", "org_cascade_runs.json", "proposed_catalogue.json")
    monkeypatch.setattr(config, "data_path", lambda *a, **k: tmp_path / a[0] if a and a[0] in ours else real(*a, **k))
    monkeypatch.setattr(swarm, "data_path", config.data_path)
    #  a run of the first entity from before the notes were kept apart: it could carry another's words, so it is not read
    (tmp_path / "org_cascade_runs.json").write_text(json.dumps([
        {"run_id": "old", "business_plan_scope": "vsb-00000181a1", "appraisals": {"chief_appraises_board": "words of an old run"}},
        {"run_id": "old-platform", "business_plan_scope": "workstation", "appraisals": {}, "mission": "made up"}]), encoding="utf-8")
    seen, tag = [], {}

    async def model(prompt, agent="", **_k):
        seen.append(prompt)
        return {"output": f"## Appraisal\nmark-{tag['now']}\n## Development Action\ndo-{tag['now']}", "served_by": "made-up", "is_external": False}
    monkeypatch.setattr(swarm.gateway, "query_meta", model)

    def run(name, who, scope="workstation"):
        seen.clear()
        tag["now"] = name
        out = asyncio.run(swarm.cascade_orchestration(
            swarm.CascadeRequest(mission="Write a price list for fence panels.", csuite_roles=["CFO"], scope=scope), user=who))
        said = "\n".join(seen)
        assert "old run" not in said
        return out["run_id"], {n for n in ("owner", "person", "one", "two") if n != name and (f"mark-{n}" in said or f"do-{n}" in said)} | (
            {"itself, earlier"} if "YOUR TIER IDENTITY" in said and f"set after the previous cycle" in said.replace("\n", " ") else set())
    ids = {}
    ids["owner"], _first = run("owner", ADMIN)
    ids["person"], got = run("person", PERSON)
    assert got == set(), ("another person's cascade was given the Owner's notes", got)
    ids["one"], got = run("one", PERSON, "vsb-00000181a1")
    assert got == set(), ("an entity's cascade was given somebody else's notes", got)
    ids["two"], got = run("two", PERSON, "vsb-00000181a2")
    assert got == set(), ("an entity's cascade was given another entity's notes", got)
    assert run("person", PERSON)[1] == set(), "a run that belongs to no reader left notes"
    #  the leg is not empty: each that has notes is given its own, and only those
    assert run("owner", ADMIN)[1] == {"itself, earlier"} and run("one", PERSON, "vsb-00000181a1")[1] == {"itself, earlier"}
    kept = (tmp_path / "tier_development.json").read_text() + (tmp_path / "tier_identity.json").read_text()
    assert "mark-owner" in kept and not any(f"{w}-{n}" in kept for w in ("mark", "do") for n in ("person", "one", "two"))
    #  the same appraisals, in the run history and among the proposed offerings: a run of the platform is its asker's and
    #  an administrator's, an entity's its owner's, and one that names nobody an administrator's (W3547)
    every = {"owner", "person", "one", "two", "old-platform"}
    names = {v: k for k, v in ids.items()} | {"old-platform": "old-platform"}
    for who, may in ((ADMIN, every), (PERSON, {"person", "one", "two"}), (OTHER, set())):
        listed = asyncio.run(swarm.cascade_runs(limit=50, user=who))
        got = {names[r["run_id"]] for r in listed["runs"] if r["run_id"] in names}
        assert got == may, (who, got)
        assert {n for n in ("owner", "person") if f"mark-{n}" in json.dumps(listed)} == may & {"owner", "person"}, who
        offers = {names.get(r["run_id"]) for r in asyncio.run(swarm.proposed_catalogue(limit=50, user=who))["proposed"]} - {None}
        assert offers == may - {"old-platform"}, (who, offers)
    #  an entity's run is its owner's of the day, whoever asked: it carries no asker
    for store in STORES3547:
        rows = {r["run_id"]: r for r in json.loads((tmp_path / store).read_text(encoding="utf-8"))}
        assert [("owner_account_id" in rows[ids[n]]) for n in ("owner", "person", "one", "two")] == [True, True, False, False], store


# ═══ W3547 (FU-3680): whose a cascade of the platform is ═══
WORDS = "Write a leaflet about my made-up orchard."


@pytest.fixture()
def cascades(signed, monkeypatch, tmp_path):
    """Two people's real cascades of the platform and one old run that names nobody, in made-up stores."""
    from agentic_core import config
    from agentic_core.api import board, business_plan as bp, swarm
    monkeypatch.setattr(board, "_load_strict", lambda *_a, **_k: [])
    monkeypatch.setattr(bp, "_load", lambda *_a, **_k: {"objectives": []})
    real = config.data_path
    ours = ("tier_development.json", "tier_identity.json", "org_cascade_runs.json", "proposed_catalogue.json")
    monkeypatch.setattr(config, "data_path", lambda *a, **k: tmp_path / a[0] if a and a[0] in ours else real(*a, **k))
    monkeypatch.setattr(swarm, "data_path", config.data_path)
    for store in ours[2:]:
        (tmp_path / store).write_text(json.dumps([{"run_id": "old", "business_plan_scope": "workstation", "mission": WORDS,
                                                   "status": "proposed", "withheld": "made up"}]), encoding="utf-8")

    async def model(prompt, agent="", **_k):
        return {"output": "- Made-up offering\n", "served_by": "made-up", "is_external": False}
    monkeypatch.setattr(swarm.gateway, "query_meta", model)

    def run(who, in_code=False, mission=WORDS):
        req = swarm.CascadeRequest(mission=mission, csuite_roles=["CFO"])
        if in_code:
            with swarm.cascade_for(who):
                return asyncio.run(swarm.cascade_orchestration(req, user=None))["run_id"]
        return asyncio.run(swarm.cascade_orchestration(req, user=who))["run_id"]

    def held(store):
        return {r["run_id"]: r for r in json.loads((tmp_path / store).read_text(encoding="utf-8"))}
    return run, held, tmp_path


STORES3547 = ("org_cascade_runs.json", "proposed_catalogue.json")


def test_w3547_a_platform_cascade_is_its_askers_and_another_gets_the_answer_of_no_run(cascades):
    from fastapi import HTTPException
    from agentic_core.api import swarm
    run, held, _ = cascades
    mine, inner, job, theirs = run(PERSON), run(PERSON, in_code=True), run(None), run(OTHER, mission="Something else.")
    for store in STORES3547:
        rows = held(store)
        assert [rows[r].get("owner_account_id") for r in (mine, inner, job, theirs, "old")] == [
            PERSON["user_id"], PERSON["user_id"], None, OTHER["user_id"], None], store
        assert f'"{PERSON["username"]}"' not in json.dumps(rows), "the record keeps the account's id and no name"

    def reads(who):
        return [{r["run_id"] for r in asyncio.run(f(limit=50, user=who))[k]} for f, k in (
            (swarm.cascade_runs, "runs"), (swarm.proposed_catalogue, "proposed"))]
    assert reads(PERSON) == [{mine, inner}] * 2 and reads(OTHER) == [{theirs}] * 2 and reads(None) == [set()] * 2
    assert reads(ADMIN) == [{mine, inner, job, theirs, "old"}] * 2
    assert WORDS not in json.dumps(asyncio.run(swarm.cascade_runs(limit=50, user=OTHER)))

    def answer(act, run_id, who):
        with pytest.raises(HTTPException) as e:
            asyncio.run(act(run_id, who))
        return e.value.status_code, str(e.value.detail).replace(run_id, "RUN")
    accept = lambda r, who: swarm.accept_delivery(r, swarm.AcceptDeliveryRequest(delivery_sha256="0"), user=who)
    for act in (accept, lambda r, who: swarm.decline_proposed_catalogue(r, user=who),
                lambda r, who: swarm.curate_proposed_item(r, swarm.CurateProposalRequest(item="Made-up offering"), user=who)):
        none = answer(act, "no-such-run", OTHER)
        assert none[0] == 404 and [answer(act, r, OTHER) for r in (mine, "old")] == [none, none]
    assert answer(accept, mine, PERSON)[0] == answer(accept, "old", ADMIN)[0] == 409, "their own is said for what it is"


def test_w3547_with_sign_in_off_a_run_says_nobody_and_is_listed_as_before(cascades, monkeypatch):
    import agentic_core.auth.core as core
    from agentic_core.api import swarm
    from agentic_core.api import business_plan
    from agentic_core.auth import owner_ids
    run, held, _ = cascades
    for module, name in ((core, "auth_enabled"), (owner_ids, "_signed_in"), (business_plan, "_auth_enabled")):
        monkeypatch.setattr(module, name, lambda: False)
    made = run(None)
    assert all("owner_account_id" not in held(s)[made] for s in STORES3547)
    assert {r["run_id"] for r in asyncio.run(swarm.cascade_runs(limit=50, user=None))["runs"]} == {made, "old"}


def test_w3547_an_erasure_takes_a_persons_cascades_and_their_own_bundle_carries_them(cascades):
    from agentic_core import retention
    from agentic_core.migration import bundle
    run, held, root = cascades
    mine, theirs = run(PERSON), run(OTHER)
    keys = bundle._keys_of(PERSON["user_id"], [PERSON["username"]])
    for store in STORES3547:
        carried = [r["record"] for r in bundle.person_rows(root, store, PERSON["user_id"], keys)]
        assert [(r["run_id"], r["mission"]) for r in carried] == [(mine, WORDS)], store
        assert retention.ERASERS[store][2](PERSON["username"], PERSON) == 1, store
        assert set(held(store)) == {theirs, "old"}, store
        entry = next(e for e in retention.load_register()["stores"] if e["store"] == store)
        assert "no business" in entry["erasure"]["method"] and "owner_account_id" in entry["erasure"]["key"]


def test_w3547_an_amendments_title_is_listed_only_to_who_may_read_its_change(signed, monkeypatch):
    from agentic_core.api import change_control as cc, method
    changes = {"cca-a": {"cca_id": "cca-a", "status": "submitted"}, "cca-b": {"cca_id": "cca-b", "status": "submitted",
               "submitted_by": PERSON["username"], "submitted_by_verified": True, "submitted_by_account_id": PERSON["user_id"]}}
    monkeypatch.setattr(method, "_amendments_read", lambda: {k: {"title": f"typed in {k}", "lesson_ids": []}
                                                             for k in ("cca-a", "cca-b", "cca-gone")})
    monkeypatch.setattr(cc, "_load_change", changes.get)
    monkeypatch.setattr(cc, "_caller_may_see_change", lambda c, u: bool(c) and (u is None or u["role"] == "admin" or c.get("submitted_by") == u["username"]))

    def listed(who):
        got = asyncio.run(method.list_amendments(user=who))
        assert got["count"] == len(got["amendments"])
        return {a["title"][9:] for a in got["amendments"]}
    assert listed(ADMIN) == set(changes) | {"cca-gone"} and listed(PERSON) == {"cca-b"} and listed(OTHER) == set()
