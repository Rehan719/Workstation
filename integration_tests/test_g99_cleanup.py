"""G99 (round W3446: the last wave-3 clean-up). One guard per row:

  test_fu3069_  the avatar's outside transcribing door is retired: 410 to everyone, whatever the switches say;
  test_fu3054_  the browser job runs the Arabic and Urdu line-height check on the built site;
  test_fu3053_  each control and scrolling region axe named on the deep routes has a name and is reached by keyboard;
  test_fu3065_  an outside call made inside a protocol job is held within its delegation's budget;
  test_fu3008_  a roll of the job store never gives a delegation its work units again;
  test_fu3037_  every conversational door refuses a forecast figure by the one stated rule;
  test_fu3040_  the representative files the approval request of their own mandate's step or held upload;
  test_fu3041_  a person states the charset of a file read under a guess, and its held records are read again;
  test_fu3044_  a paused source, pulled or SQLite, is listed for the representative and resumed by them;
  test_fu3043_  a pull resolves a host once, checks each address and opens the one it checked;
  test_fu3055_  an agent whose release is a folder of files starts only when every file is the release's;
  test_fu3056_  a grant's, a delegation's and an agreement's end, a stop and a peer's held state outlast an older ledger.
  test_g99_fix_ the fix run: a damaged record of revoked peers trusts nobody and still takes a revocation; the
                admissions store is never put back by a restore.

Every record is made up, every store under tmp or taken out when the test ends, each switch only monkeypatched. Nothing
connects outward: no name is looked up (a fake resolver) and addresses other than the loopback are made from numbers."""
from __future__ import annotations

import asyncio
import hashlib
import ipaddress
import json
import pathlib
import re
import sys
import zipfile

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

import test_mvp_spine as S  # noqa: E402
from integration_tests.test_g32_a2a import OWNER as OWNER_AT, g32, _approval, _in  # noqa: E402,F401
from integration_tests.test_g87_centre_acts import (  # noqa: E402,F401
    LOOP, MACHINE, _app, _held_open, _land, _leave_no_migration_records, _macro_book, _mandate, _own_stores, _people,
    _same404)

APP = ROOT / "apps/workstation-superapp/src/pages"


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


# ── FU-3069 ─────────────────────────────────────────────────────────────────────────────────────────────────────
def test_fu3069_the_outside_transcribing_door_is_retired_whatever_the_switches_say(monkeypatch, tmp_path):
    """L1 with the outside switch on, a key named and money admitted, a recording posted to it is answered 410, and no
    call is admitted or made; L2 the reason names the platform's own door; L3 the route inventory and the instrument
    say it is retired; L4 no page asks it."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from agentic_core import route_inventory as RI
    from agentic_core.ai import spend_ledger as SL
    from agentic_core.api import instrument_cell as IC
    from agentic_core.avatars import api as AV
    from agentic_core.auth.core import get_current_user
    S._w2002_stand_in(monkeypatch, tmp_path)
    monkeypatch.setenv("AI_ALLOW_" + "EXTERNAL", "true")
    monkeypatch.setenv("OPENAI_API_KEY", "made-up-for-this-test")
    asked = []
    monkeypatch.setattr(SL, "admit_call", lambda *a, **k: asked.append(a) or {"send": False, "why": "", "evidence": {}})
    app = FastAPI()
    app.include_router(AV.router)
    app.dependency_overrides[get_current_user] = lambda: {"username": "g99", "user_id": "g99", "role": "admin"}
    path = next(r.path for r in app.routes if r.path.endswith("/transcribe"))
    r = TestClient(app).post(path, files={"file": ("a.webm", b"made up", "audio/webm")})
    assert r.status_code == 410 and r.json()["detail"] == AV.AVATAR_TRANSCRIBE_RETIRED_REASON, (r.status_code, r.text)
    assert asked == [], "a retired door asked for an outside call"
    assert "/api/v1/describe/voice" in AV.AVATAR_TRANSCRIBE_RETIRED_REASON
    assert RI.ROUTE_CLASS[("POST", "/api/v1/avatar/transcribe")][0] == RI.RETIRED
    assert "/api/v1/avatar/transcribe" in IC._RETIRED_DOORS
    pages = [p for p in (ROOT / "apps").rglob("*.ts*") if "node_modules" not in p.parts and ".test." not in p.name
             and "avatar/transcribe" in p.read_text(encoding="utf-8", errors="replace")]
    assert pages == [], pages


# ── FU-3054 ─────────────────────────────────────────────────────────────────────────────────────────────────────
def test_fu3054_the_browser_job_runs_the_line_height_check_on_the_built_site():
    """The step runs in the job that builds the site, after the build, in no more than two minutes, and a failure fails
    the job; the script it runs is the one kept under scripts/."""
    import yaml
    jobs = yaml.safe_load(_read(".github/workflows/spine.yml"))["jobs"]
    cmd = "node scripts/arabic_line_height_check.mjs"
    found = [(j, i, s) for j, d in jobs.items() for i, s in enumerate(d["steps"]) if cmd in str(s.get("run"))]
    assert len(found) == 1, found
    job, i, step = found[0]
    built = [k for k, s in enumerate(jobs[job]["steps"]) if re.search(r"npm run build|vite build", str(s.get("run")))]
    assert built and min(built) < i, (job, built, i)
    assert step["run"].strip() == cmd and step["timeout-minutes"] <= 2, step
    assert not step.get("continue-on-error") and "if" not in step, step
    assert (ROOT / "scripts/arabic_line_height_check.mjs").is_file()


# ── FU-3053 ─────────────────────────────────────────────────────────────────────────────────────────────────────
def test_fu3053_each_control_and_region_axe_named_on_the_deep_routes_has_a_name_and_the_keyboard():
    """Read from the pages' source (a browser reads them in CI): on the economy, anatomy and journey pages every select
    has a name, each figure's label is bound to its field, and each strip that scrolls is a named region in the tab
    order."""
    eco, ana, gen = (( APP / p).read_text(encoding="utf-8") for p in (
        "enterprise/VSBEconomy.tsx", "organism/OrganismAnatomy.tsx", "synthesis/GenesisJourney.tsx"))
    for src in (eco, ana):
        for tag in re.findall(r"<select\b[^\n]*", src):
            assert re.search(r'aria-label="[^"]+"|\bid="', tag), ("a select with no name", tag[:120])
    for field in ("economy-revenue", "economy-costs"):
        assert eco.count(f'htmlFor="{field}"') == 1 and eco.count(f'id="{field}"') == 1, field
    for src, pat, n in ((ana, r"<div[^>\n]*max-h-36 overflow-y-auto[^>\n]*>", 2),
                        (gen, r"<div[^>\n]*items-stretch gap-2 overflow-x-auto[^>\n]*>", 1)):
        tags = re.findall(pat, src)
        assert len(tags) == n, tags
        for t in tags:
            assert 'role="region"' in t and re.search(r'aria-label="[^"]+"', t) and "tabIndex={0}" in t, t


# ── a delegation, for FU-3065 and FU-3008 ───────────────────────────────────────────────────────────────────────
def _root(M, units=2, pence=0, dg="a" * 64):
    A, D = M["A"], M["D"]
    holder, exp = "agent:fixture_acp", _in(1.0)
    scope = {"protocols": ["ACP_CLIENT"], "operations": ["acp.turn"], "entities": [],
             "data_classes": ["repository_text"]}
    ceil = {"budget_pence": pence, "work_units": units, "depth_left": 1, "fanout_left": 2}
    args = D.root_args("platform", holder, D.norm_scope(scope), D.norm_ceilings(ceil, exp), dg, exp)
    return D.issue_root(principal="platform", holder=holder, scope=scope, ceilings=ceil, payload_digest=dg,
                        expires_at=exp, approval_id=_approval(A, "protocol.delegate", [holder], args))["id"]


def _run_one(J, monkeypatch, kind, commission, limits, runner):
    monkeypatch.setitem(J.RUNNERS, kind, runner)
    job = J.enqueue(kind, commission_id=commission, limits=limits)
    return asyncio.run(J.run({**{j["id"]: j for j in J.listing(100)["jobs"]}[job if isinstance(job, str) else job["id"]],
                              "attempt": 1}))


def test_fu3065_an_outside_call_inside_a_protocol_job_is_held_within_its_delegations_budget(g32, monkeypatch, tmp_path):
    """L1 a call made by the runner of a job a delegation of no budget commissioned is refused for that budget, while
    the Owner's own period would have admitted it; L2 its evidence names the delegation; L3 outside a job, and in a job
    no delegation commissioned, the same call is admitted as before and named to nobody; L4 the mark ends with the job;
    an id that is no delegation's marks nothing; L5 a delegation of enough budget in the ledger's currency holds the
    call, its reservation naming the delegation, and the period's own ceiling still refuses it."""
    from agentic_core.ai import spend_ledger as SL
    J = g32["J"]
    S._w2002_stand_in(monkeypatch, tmp_path)
    seen = []

    async def runner(job, check):
        got = SL.admit_call("anthropic", "a made-up question", max_output=10, data_class="person_entered")
        seen.append(got)
        return "ran"
    ask = lambda: SL.admit_call("anthropic", "a made-up question", max_output=10, data_class="person_entered")  # noqa: E731
    plain = ask()
    assert plain["send"] is True and plain["evidence"]["commission_id"] is None, plain
    did = _root(g32)
    _run_one(J, monkeypatch, "acp.turn", did, g32["D"].job_limits(did, "acp.turn"), runner)
    assert len(seen) == 1, "the runner did not run"
    assert seen[0]["send"] is False and "budget" in seen[0]["why"], seen[0]
    assert seen[0]["evidence"]["commission_id"] == did
    assert SL._COMMISSIONED.get() is None and ask()["send"] is True
    with SL.commissioned("com-made-up"):
        assert SL._COMMISSIONED.get() is None
    #  L5
    monkeypatch.setattr(g32["D"], "spend_max", lambda d, c, now=None: 10 ** 9)
    monkeypatch.setattr(g32["D"], "tree_budgets", lambda d, now=None: [(d, 10 ** 9, {d})])
    with SL.commissioned(did):
        ok = ask()
        assert ok["send"] is True, ok
        assert {r["commission"] for r in SL._read_lines() if r.get("id") == ok["rid"]} == {did}
        rec = SL.read_record()["record"]
        monkeypatch.setattr(SL, "read_record", lambda: {"ok": True, "record": {**rec, "ceiling": 0}})
        no = ask()
    assert no["send"] is False and "period's ceiling" in no["why"], no


def test_fu3008_a_roll_of_the_job_store_never_gives_a_delegation_its_units_again(g32):
    """R1 a delegation of 2 work units whose one job took both has none left, and none after its finished job's rows are
    rolled out; R2 nor after a second roll; R3 a delegation with nothing given is unaffected; R4 a roll row whose sums
    are not whole gives nothing (refused, never read as nothing given); R5 a sum older than two days is dropped at the
    next roll (a delegation stands a day at most)."""
    import datetime
    D, J = g32["D"], g32["J"]
    did, other = _root(g32), _root(g32, dg="b" * 64)
    assert D.job_limits(did, "acp.turn")["tool_calls"] == 2
    J.enqueue("acp.turn", commission_id=did, limits=D.job_limits(did, "acp.turn"))
    J.cancel([j["id"] for j in J.listing(100)["jobs"]], "made up: finished")
    with pytest.raises(D.Refused):
        D.job_limits(did, "acp.turn")
    for n in (1, 2):
        J.roll()
        assert not [j for j in J.listing(100)["jobs"] if j.get("commission_id") == did], "the roll kept the job"
        with pytest.raises(D.Refused) as e:
            D.job_limits(did, "acp.turn")
        assert "work units" in str(e.value), (n, str(e.value))
        assert D.job_limits(other, "acp.turn")["tool_calls"] == 2
    assert D.MAX_HOURS <= 24, "a delegation now outlives the sums a roll keeps (jobs.GIVEN_KEEP)"
    whole = J.store_path().read_text(encoding="utf-8")
    J.store_path().write_text(re.sub(r'"units": ?2', '"units": -1', whole), encoding="utf-8", newline="\n")
    with pytest.raises((D.Refused, ValueError)):
        D.job_limits(did, "acp.turn")
    J.store_path().write_text(whole, encoding="utf-8", newline="\n")
    J.roll(J.utc_now() + datetime.timedelta(days=3))
    assert J.rolled_units(J.read_rows()) == {}


# ── FU-3037 ─────────────────────────────────────────────────────────────────────────────────────────────────────
DOORS = ("agentic_core/api/native_ai.py", "agentic_core/api/ai_query.py", "agentic_core/avatars/api.py",
         "agentic_core/api/v138/ceo.py", "agentic_core/api/swarm.py", "agentic_core/api/support.py",
         "agentic_core/api/integration_surface.py", "agentic_core/api/resource_fabric.py", "agentic_core/api/board.py",
         "agentic_core/api/v260/intelligence.py")


def test_fu3037_every_conversational_door_refuses_a_forecast_figure_by_the_one_rule(monkeypatch):
    """F1 the doors that answer a typed message through the shared reader refuse an ask for a forecast figure, in their
    own shape: the refusal's sentence, its rule, served by nothing, no model asked; F2 a question about forecasting
    that asks for no figure is not refused by it; F3 an ask the reserved screen reads is still answered with where help is, first; F4 each such door reads the
    shared reader."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from agentic_core.ai import forecast_rule as FR
    from agentic_core.ai import gateway as GW
    from agentic_core.api import native_ai as NA
    from agentic_core.legal import specialist as SP

    def never(*a, **k):
        raise AssertionError("a run was admitted for a forecast figure")
    monkeypatch.setattr(GW, "admit", never)
    ask = "Forecast next year's sales figure for a made-up bakery in pounds."
    assert FR.refusal(ask), "the made-up ask is not one the rule refuses"
    got = SP.reserved_help(("the message", ask))
    out = SP.reserved_help_answer(got, "response", session_id="s")
    assert out["response"] == FR.SAID and out["refused"] is True and out["refused_reason"] == FR.RULE, out
    assert out["served_by"] == "none" and out["is_external"] is False and out["composed"] is False
    assert out["routed_by"] == "forecast_rule" and out["session_id"] == "s"
    assert SP.reserved_help(("the message", "What does a forecast field on a form mean?")) is None
    app = FastAPI()
    app.include_router(NA.router)
    c = TestClient(app)
    for path, body in (("ensemble", {"prompt": ask}), ("swarm", {"context": ask, "stages": [{"role": "made-up", "instruction": "say it"}]})):
        full = next(r.path for r in app.routes if r.path.endswith("/native-ai/" + path))
        r = c.post(full, json=body)
        assert r.status_code == 200 and r.json()["final"] == FR.SAID, (path, r.status_code, r.text[:300])
    for rel in DOORS:
        assert "reserved_help(" in _read(rel), rel
    first = SP.reserved_help(("the message", ask), ("the task", "Please put the house into both our names."))
    assert first and first["kind"] != "forecast_figure", first


# ── FU-3040, 3041, 3044: the Command Centre's three acts ────────────────────────────────────────────────────────
def test_fu3040_the_representative_files_their_own_steps_and_uploads_request_and_nobody_else(monkeypatch, tmp_path):
    """A1 the representative files the release request of their held upload: Change Control holds one waiting record of
    that kind, bound to the upload's own arguments, filed by them and decided by nobody; A2 asked again it is the same
    record, never a second; A3 a body naming a kind, arguments or both ids is refused (422) and an unknown upload or
    step is 404; A4 another person and an administrator without a grant meet the unknown id; a machine is refused 403;
    A5 the hold shut answers 423; A6 the request, once decided by the representative with the digest typed back,
    releases the upload."""
    from agentic_core.api import change_control as CCA, migrations as MA
    from agentic_core.migration import staging as ST
    who = _people(monkeypatch, tmp_path, "g99a")
    real = _held_open(monkeypatch)
    mid = _mandate(who["rep"])
    held = _land(mid, who["rep"], "made-up.xlsm", _macro_book())
    state = {"now": who["rep"]}
    c = _app(state)
    path = "/api/v1/migrations/{mid}/approvals"
    body = {"item_id": held["item_id"]}
    r = c.post(path.format(mid=mid), json=body)
    assert r.status_code == 200, r.text[:300]
    got = r.json()
    got = got.get("request", got)
    rec = CCA._load_change(got["cca_id"])
    assert rec["status"] == "submitted" and got["filed"] is True and got["kind"] == ST.RELEASE_KIND
    waiting = CCA.migration_pending(mid)
    assert [(w["kind"], w["args"]) for w in waiting] == [(ST.RELEASE_KIND, ST.release_args(mid, held["item_id"]))]
    again = c.post(path.format(mid=mid), json=body).json()
    again = again.get("request", again)
    assert again["cca_id"] == got["cca_id"] and again["filed"] is False and len(CCA.migration_pending(mid)) == 1
    for bad, code in (({"item_id": held["item_id"], "kind": "migration.cutover"}, 422), ({}, 422),
                      ({"item_id": held["item_id"], "step_id": "x"}, 422), ({"item_id": "nothing"}, 404),
                      ({"step_id": "nothing"}, 404), ({"item_id": 3}, 404)):
        assert c.post(path.format(mid=mid), json=bad).status_code == code, bad
    for k in ("other", "adm"):
        state["now"] = who[k]
        _same404(c, path, "POST", body, mid)
    for m in (MACHINE, LOOP):
        state["now"] = m
        assert c.post(path.format(mid=mid), json=body).status_code == 403
    assert len(CCA.migration_pending(mid)) == 1
    state["now"] = who["rep"]
    from agentic_core import holds
    with monkeypatch.context() as mp:
        mp.setattr(holds, "is_open", lambda h, u: False if h == MA.CENTRE_HOLD else real(h, u))
        assert c.post(path.format(mid=mid), json=body).status_code == 423
    r = c.post(path.format(mid=mid) + f"/{got['cca_id']}/decide",
               json={"decision": "approved", "payload_sha256": got["payload_sha256"]})
    assert r.status_code == 200, r.text[:300]


def test_fu3040_a_plans_own_step_is_filed_with_its_own_kind_and_arguments(monkeypatch, tmp_path):
    """S1 an A2 step's request carries the step's own kind and the arguments its own check will read; S2 a step no
    approval is for (A1), or one already done, is refused; S3 a mandate past its time files nothing (409)."""
    from agentic_core.api import change_control as CCA
    from agentic_core.migration import execute as X, mandate as M
    who = _people(monkeypatch, tmp_path, "g99b")
    _held_open(monkeypatch)
    mid = _mandate(who["rep"])
    args = {"mandate_id": mid, "step_id": "s-2", "plan_sha256": "c" * 64}
    steps = {"s-1": {"kind": "migration.release", "autonomy": "A1", "state": "planned"},
             "s-2": {"kind": "migration.release", "autonomy": "A2", "state": "blocked"},
             "s-3": {"kind": "migration.release", "autonomy": "A2", "state": "done"}}
    monkeypatch.setattr(X, "state", lambda m: {"steps": steps})
    monkeypatch.setattr(X, "execution_args", lambda m, st: args)
    c = _app({"now": who["rep"]})
    url = f"/api/v1/migrations/{mid}/approvals"
    assert c.post(url, json={"step_id": "s-1"}).status_code == 404
    assert c.post(url, json={"step_id": "s-3"}).status_code == 409
    r = c.post(url, json={"step_id": "s-2"})
    assert r.status_code == 200, r.text[:300]
    assert [w["args"] for w in CCA.migration_pending(mid)] == [args]
    monkeypatch.setattr(M, "lapsed", lambda rec: "the mandate has expired")
    assert c.post(url, json={"step_id": "s-2"}).status_code == 409


def test_fu3041_a_person_states_a_guessed_charset_and_the_held_records_are_read_again(monkeypatch, tmp_path):
    """C1 a single-byte file read under a guess holds its records, and the centre says how many wait, as a count; C2
    another person, an administrator and a machine cannot state it; C3 a charset outside the fixed list, or one the
    bytes are not text in, changes nothing; C4 the representative states it: the records are read again under it, stay
    in raw, the guess is gone, the exceptions are answered and kept with who answered; C5 nothing then waits."""
    from agentic_core.migration import centre as CC, staging as ST
    who = _people(monkeypatch, tmp_path, "g99c")
    _held_open(monkeypatch)
    mid = _mandate(who["rep"])
    word = "Łódź"
    item = _land(mid, who["rep"], "made_up_notes.csv", f"id,note\n1,{word} made-up\n2,{word}\n".encode("iso-8859-2"))
    iid = item["item_id"]
    rows = lambda: {k: v for k, v in ST._zone_read(mid, "raw").items() if k.startswith(iid)}  # noqa: E731
    assert item["zone"] == "raw", item
    from agentic_core.migration import spec as SPEC
    assert ST.normalise(mid, SPEC.identity())["held"] == 2
    assert len(rows()) == 2 and all(r.get("charset_guess") for r in rows().values()), rows()
    assert ST.charset_waiting(mid) == {iid: 2}
    s = CC.status(mid, who["rep"])
    row = next(i for i in s["sources"]["items"] if i["item_id"] == iid)
    assert row["charset"]["waiting"] == 2 and CC.vocabulary_problems(s) == [], row
    assert word not in json.dumps(s, ensure_ascii=False)
    state = {"now": who["other"]}
    c = _app(state)
    path = "/api/v1/migrations/{mid}/files/charset"
    body = {"item_id": iid, "charset": "iso-8859-2"}
    before = json.dumps(rows(), sort_keys=True)
    for k in ("other", "adm"):
        state["now"] = who[k]
        _same404(c, path, "POST", body, mid)
    for m in (MACHINE, LOOP):
        state["now"] = m
        assert c.post(path.format(mid=mid), json=body).status_code == 403
    state["now"] = who["rep"]
    for bad in ("unicode_escape", "rot13", "utf-7", "utf-8", "euc-kr", "", None):
        r = c.post(path.format(mid=mid), json={"item_id": iid, "charset": bad})
        assert r.status_code in (400, 409, 422), (bad, r.status_code, r.text[:200])
    assert json.dumps(rows(), sort_keys=True) == before, "a refused charset changed a record"
    r = c.post(path.format(mid=mid), json=body)
    assert r.status_code == 200, r.text[:300]
    now = rows()
    assert sorted(v["values"]["note"] for v in now.values()) == [word, f"{word} made-up"], now
    assert all(v["charset_stated"] == "iso-8859-2" and "charset_guess" not in v for v in now.values())
    doc = ST._read(mid)
    assert not [e for e in doc["exceptions"] if e["source_ref"].startswith(iid)]
    assert len([e for e in doc["answered"] if e["source_ref"].startswith(iid) and e["by"]]) == 2
    assert ST.charset_waiting(mid) == {}
    assert ST.normalise(mid, SPEC.identity())["moved"] == 2, "a stated charset's records do not go on"
    assert c.post(path.format(mid=mid), json={"item_id": "nothing", "charset": "iso-8859-2"}).status_code == 404


def _paused_store(mid):
    from agentic_core.migration import mandate as M
    p = M.zone_path(mid, "sql_cursors.json")
    p.parent.mkdir(parents=True, exist_ok=True)
    at = "2026-12-24T00:00:00Z"
    p.write_text(json.dumps({
        "rest:crm|customers": {"checkpoint": {"value": 4}, "paused": {
            "why": "the cursor went backwards (the newest value is below the checkpoint)", "at": at}},
        "made up book|orders": {"checkpoint": {"value": 9}, "paused": {"why": "Made-up name: 12.5%", "at": at}},
        "rest:crm|invoices": {"checkpoint": {"value": 1}}}), encoding="utf-8")
    return p


def test_fu3044_a_paused_source_of_either_kind_is_listed_and_resumed_by_the_representative(monkeypatch, tmp_path):
    """P1 the centre lists each paused source (pulled and SQLite), its names fenced, why in the sources' own sentence
    and any other text said only as paused; a running one is not listed; an administrator reading is told whose it is;
    P2 the resume is by the id the page was given, its reason typed (blank: 422; unknown: 404); another person meets
    the unknown id and a machine 403; P3 resumed, its checkpoint is kept and the other stays paused."""
    from agentic_core.migration import centre as CC
    who = _people(monkeypatch, tmp_path, "g99d")
    _held_open(monkeypatch)
    mid = _mandate(who["rep"])
    store = _paused_store(mid)
    s = CC.status(mid, who["rep"])
    got = {p["kind"]: p for p in s["sources"]["paused"]}
    assert set(got) == {"rest", "sqlite"}, s["sources"]["paused"]
    assert got["rest"]["basis"].startswith("the cursor went backwards") and got["sqlite"]["basis"] == \
        CC.BASIS["paused_other"], got
    assert CC.vocabulary_problems(s) == [] and CC.no_percentage(s) == [], CC.vocabulary_problems(s)
    assert "12.5" not in json.dumps(s)
    state = {"now": who["rep"]}
    c = _app(state)
    path = "/api/v1/migrations/{mid}/sources/resume"
    body = {"paused_id": got["rest"]["paused_id"], "reason": "the source was put back, as expected"}
    for bad, code in (({**body, "reason": "  "}, 422), ({**body, "paused_id": "ps-" + "0" * 24}, 404),
                      ({**body, "paused_id": "rest:crm|customers"}, 404)):
        assert c.post(path.format(mid=mid), json=bad).status_code == code, bad
    for k in ("other", "adm"):
        state["now"] = who[k]
        _same404(c, path, "POST", body, mid)
    for m in (MACHINE, LOOP):
        state["now"] = m
        assert c.post(path.format(mid=mid), json=body).status_code == 403
    assert "paused" in json.loads(store.read_text(encoding="utf-8"))["rest:crm|customers"]
    for kind in ("rest", "sqlite"):
        state["now"] = who["rep"]
        r = c.post(path.format(mid=mid), json={**body, "paused_id": got[kind]["paused_id"]})
        assert r.status_code == 200, r.text[:300]
        now = json.loads(store.read_text(encoding="utf-8"))
        assert not now["rest:crm|customers"].get("paused") and now["rest:crm|customers"]["checkpoint"]["value"] == 4
        assert bool(now["made up book|orders"].get("paused")) is (kind == "rest")
    assert CC.status(mid, who["rep"])["sources"]["paused"] == []


def test_g99_the_centre_page_offers_the_three_acts():
    """Read from the page's source (its rendered legs run in CI): each act posts to its own route and names an id the
    server gave; nothing on the page types a kind, arguments or a digest for a request."""
    src = (APP / "centre/Centre.tsx").read_text(encoding="utf-8")
    ask = src[src.index("export function AskApproval"):src.index("export function StateCharset")]
    assert "/approvals`, of," in ask and "kind" not in ask.split("return (", 1)[1] and "sha256" not in ask
    assert "/files/charset`, { item_id: item, charset: charset.trim() }" in src
    assert "/sources/resume`, { paused_id: p.paused_id, reason: reason.trim() }" in src
    for used in ("<AskApproval mid=", "<StateCharset mid=", "<PausedSource key="):
        assert used in src, used


# ── FU-3043 ─────────────────────────────────────────────────────────────────────────────────────────────────────
#  addresses made from numbers: a private, a link-local (a cloud machine's metadata), a shared one, a public one
PRIVATE, LINK, SHARED, PUBLIC = (str(ipaddress.ip_address(n)) for n in (0x0a000005, 0xa9fea9fe, 0x646464c8, 0x08080404))
ULA = str(ipaddress.IPv6Address((0xfd12 << 112) + 5))
META6 = str(ipaddress.IPv6Address((0xfd000ec2 << 96) + 0x254))
ANY = str(ipaddress.IPv4Address(0))
MAPPED = str(ipaddress.IPv6Address((0xffff << 32) + 0x0a000005))
SIXTOFOUR = str(ipaddress.IPv6Address((0x2002 << 112) + (0x0a000005 << 80)))


def test_fu3043_a_pull_resolves_once_checks_every_address_and_opens_the_one_it_checked(monkeypatch):
    """H1 a listed name is looked up once and the socket opened to the address checked, though the resolver would answer
    another the next time, the request still naming the host; H2 a private, link-local, metadata, shared, loopback,
    unspecified or multicast address refuses the host and opens nothing, one bad answer among several too; H3 where the
    source that lists the host says the system is on the customer's own network a private address is opened, and the
    metadata, loopback and link-local ones still are not; the word on one source is not another's; H4 an SFTP or SQL
    driver is handed the checked address."""
    import socket
    from agentic_core.adapters import pull as G
    monkeypatch.setenv("MIGRATION_PULL_" + "ENABLED", "true")
    monkeypatch.setattr(G, "_loopback_only", lambda: False)
    rows = [{"hosts": ["records.example.test"]}, {"hosts": ["own.example.test"], "own_network": True},
            {"hosts": ["typed.example.test"], "own_network": "yes"}]
    from agentic_core.migration import mandate as M
    monkeypatch.setattr(M, "valid_id", lambda m: True)
    monkeypatch.setattr(M, "current", lambda m: {"versions": [{"doc": {"sources": rows}}]})
    monkeypatch.setattr(M, "lapsed", lambda r: None)
    monkeypatch.setattr(G, "_admit_host", lambda m, h: h)
    monkeypatch.setattr(G, "admit", lambda m, h: h)
    answers, looked, opened = [], [], []

    def resolver(host, port, *a, **k):
        looked.append(host)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (x, port)) for x in answers.pop(0)]

    def opens(at, *a, **k):
        opened.append(at[0])
        raise ConnectionRefusedError("made up: nothing is opened in a test")
    monkeypatch.setattr(G, "_getaddrinfo", resolver)
    monkeypatch.setattr(socket, "create_connection", opens)

    def no_second(*a, **k):
        raise AssertionError("a second lookup was made")
    monkeypatch.setattr(socket, "getaddrinfo", no_second)

    def go(host, *found):
        looked.clear(), opened.clear()
        answers[:] = [list(found), [PRIVATE]]
        with pytest.raises(G.Refused) as e:
            G.http_get("m", f"http://{host}/c")
        assert len(looked) == 1, looked
        return str(e.value), list(opened)
    said, at = go("records.example.test", PUBLIC)
    assert at == [PUBLIC] and said != G.NOT_ITS_ADDRESS
    for bad in (PRIVATE, LINK, SHARED, ULA, META6, MAPPED, SIXTOFOUR, "127.0.0.1", "::1", ANY, "ff02::1"):
        for found in ((bad,), (PUBLIC, bad)):
            assert go("records.example.test", *found) == (G.NOT_ITS_ADDRESS, []), found
    assert go("typed.example.test", PRIVATE) == (G.NOT_ITS_ADDRESS, [])
    #  G149 (FU-3073): the customer's word alone opens nothing private; the operator's word beside it does
    assert go("own.example.test", PRIVATE) == (G.NOT_ITS_ADDRESS, [])
    monkeypatch.setenv(G.OWN_NETWORKS, ",".join(f"m|own.example.test|{n}" for n in G.OWN_NETWORK))
    for good in (PRIVATE, ULA):
        assert go("own.example.test", good)[1] == [good]
    for bad in (LINK, SHARED, META6, "127.0.0.1", ANY):
        assert go("own.example.test", bad) == (G.NOT_ITS_ADDRESS, []), bad
    assert PRIVATE not in G.NOT_ITS_ADDRESS
    con = G._connection("https", "records.example.test", None, PUBLIC)
    assert con.host == "records.example.test", "the certificate would be checked against the address"
    handed = []
    monkeypatch.setattr(G, "_DRIVERS", {"sftp": lambda **k: handed.append(k) or object()})
    monkeypatch.setattr(G, "_credential", lambda ref, *whose: "made-up")
    answers[:] = [[PUBLIC]]
    G._driver("sftp", "m", "records.example.test", 22, None)
    assert handed[0]["address"] == PUBLIC and handed[0]["host"] == "records.example.test"


# ── FU-3055 ─────────────────────────────────────────────────────────────────────────────────────────────────────
def test_fu3055_a_folder_release_starts_only_when_every_file_of_it_is_the_releases(tmp_path):
    """B1 a made-up bundle unpacked beside its archive is the pinned release; B2 one file changed, added, removed or
    made a link is refused, the entry file being untouched; B3 the archive changed, absent or a pin with no release
    file is refused; B4 an archive naming a path outside its folder is refused; B5 an agent of one file is unaffected."""
    from agentic_core.adapters.agents import kit
    a = kit.AGENTS["gemini_cli"]
    archive, folder = tmp_path / "made-up.zip", tmp_path / "unpacked"
    files = {"gemini.js": b"made up entry\n", "lib/one.js": b"one\n", "lib/two.js": b"two\n"}

    def unpack():
        import shutil
        shutil.rmtree(folder, ignore_errors=True)
        for n, b in files.items():
            (folder / n).parent.mkdir(parents=True, exist_ok=True)
            (folder / n).write_bytes(b)
    with zipfile.ZipFile(archive, "w") as z:
        for n, b in files.items():
            z.writestr(n, b)
    unpack()
    prog = folder / "gemini.js"
    pin = dict(kit.read_pins()["gemini_cli"], release_file=archive.name, program="gemini.js",
               release_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
               program_sha256=hashlib.sha256(files["gemini.js"]).hexdigest())
    asks = lambda **k: kit.pin_refusal(a, prog, {"gemini_cli": {**pin, **k}})  # noqa: E731
    assert asks() is None
    (folder / "lib/one.js").write_bytes(b"changed\n")
    assert "not the release's" in asks()
    unpack()
    (folder / "lib/three.js").write_bytes(b"added\n")
    assert "a file the release does not" in asks()
    unpack()
    (folder / "lib/two.js").unlink()
    assert "missing" in asks()
    unpack()
    (folder / "lib/two.js").unlink()
    try:
        (folder / "lib/two.js").symlink_to(folder / "lib/one.js")
    except OSError:
        pass                                    # a system that makes no link here: the missing file is refused instead
    assert asks()
    unpack()
    assert "nothing was started" in asks(release_file=None) and asks(release_sha256="e" * 64)
    kept = archive.read_bytes()
    archive.write_bytes(kept + b"x")
    assert "sha256" in asks()
    archive.unlink()
    assert "not kept beside it" in asks()
    with zipfile.ZipFile(archive, "w") as z:
        for n, b in {**files, "../out.js": b"out\n"}.items():
            z.writestr(n, b)
    assert "could not be read whole" in asks(release_sha256=hashlib.sha256(archive.read_bytes()).hexdigest())
    assert kit.AGENTS["opencode"].bundle is False


# ── FU-3056 ─────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def led(monkeypatch, tmp_path):
    """The one ledger under tmp, sign-in off, the Owner's terminal stood in for."""
    from agentic_core.interop import delegation as D, ledger_ends as LE, peers as P, stop as ST
    from agentic_core.mcp import federation as F, grants as G
    ledger = tmp_path / "g99_grants.json"
    monkeypatch.setattr(G, "ledger_path", lambda: ledger)
    monkeypatch.setenv("AUTH_ENABLED", "false")
    monkeypatch.setattr(G, "terminal_refusal", lambda *a, **k: None)
    from agentic_core.interop import revocations as RV
    monkeypatch.setattr(RV, "store_path", lambda: tmp_path / "g99_peer_revocations.jsonl")
    later = "2099-01-01T00:00:00Z"
    made = [{"id": "mcpg-" + "1" * 32, "kind": G.KIND_MCP, "scope": "platform", "expires_at": later},
            {"id": "dlg-" + "2" * 32, "kind": G.KIND_DELEGATION, "holder": "agent:made_up", "chain": [],
             "expires_at": later},
            {"id": "agr-" + "3" * 32, "kind": G.KIND_AGREEMENT, "provider": "a", "consumer": "b", "expires_at": later},
            {"id": "acc-" + "4" * 16, "kind": G.KIND_CUSTOMER_ACCESS, "expires_at": later},
            {"id": "peer-" + "5" * 32, "kind": G.KIND_PEER, "label": "made up", "state": "approved", "keys": [],
             "trust": {"protocols": ["A2A"], "operations": ["message/send"]}}]
    for r in made:
        r.setdefault("revoked_at", None)
    ledger.write_text(json.dumps(made), encoding="utf-8")
    return {"G": G, "D": D, "ST": ST, "P": P, "F": F, "LE": LE, "path": ledger, "made": made,
            "row": lambda rid: next(r for r in G.read() if r["id"] == rid)}


def test_fu3056_every_end_in_the_ledger_stands_whatever_older_copy_is_put_back(led):
    """E1 each kind of record but a peer (a grant, a delegation, an agreement, an access grant), once ended, reads as
    ended after the older file is put back and after its mark is edited out, and at the next write the ledger says it
    again; E2 a suspended and a degraded peer read so after the same edit, until a person's own move; E3 the record
    is written before the ledger, holds no person and no label, and a line taken out or changed closes everything."""
    G, LE, P, path = led["G"], led["LE"], led["P"], led["path"]
    older = path.read_bytes()
    ids = [r["id"] for r in led["made"][:4]]
    rows = LE.load(path)
    for r in rows[:4]:
        r["revoked_at"] = "2026-12-24T00:00:00Z"
    LE.save(path, rows)
    edited = json.dumps([{**r, "revoked_at": None} for r in json.loads(path.read_text(encoding="utf-8"))]).encode()
    for put in (older, edited):
        path.write_bytes(put)
        for rid in ids:
            assert led["row"](rid)["revoked_at"] == "2026-12-24T00:00:00Z", ("an ended record came back", rid)
    LE.save(path, LE.load(path))
    assert sum(1 for r in json.loads(path.read_text(encoding="utf-8")) if r["revoked_at"]) == 4
    #  E2
    pid = led["made"][4]["id"]
    for state, act in (("suspended", lambda: P.transition(pid, "suspended", by=OWNER_AT, why="made up")),
                       ("degraded", lambda: [P.record_failure(pid) for _ in range(P.FAILS_TO_DEGRADE)])):
        before = path.read_bytes()
        assert P.stored_state(led["row"](pid)) == "approved"
        act()
        assert P.stored_state(led["row"](pid)) == state
        path.write_bytes(before)
        assert P.stored_state(led["row"](pid)) == state, f"a {state} peer was put back by an older file"
        P.record_health(pid)                         # another write does not free it
        assert P.stored_state(led["row"](pid)) == state
        P.transition(pid, "approved", by=OWNER_AT, why="a person's review")
        assert P.stored_state(led["row"](pid)) == "approved", "a person's own move was not kept"
    #  E3
    rec = LE.path(path)
    raw = rec.read_bytes()
    assert b"made up" not in raw and b"agent:" not in raw and [r["act"] for r in LE.lines(path)].count("ended") == 4
    ls = raw.splitlines(keepends=True)
    from agentic_core.config import StoreUnavailable
    for bad in (b"".join(ls[1:]), raw.replace(b'"ended"', b'"freed"', 1), raw[:-5], raw + b"{}\n"):
        rec.write_bytes(bad)
        with pytest.raises(StoreUnavailable):
            G.read()
        assert led["ST"].refusal() is not None, "a broken record did not stop"
    rec.write_bytes(raw)
    assert G.read()


def test_fu3056_a_stop_stands_until_the_owner_lifts_it_whatever_the_file_says(led, monkeypatch):
    """S1 a stop taken out of the file, marked lifted in it or narrowed in it stands as it was made; S2 only
    stop.lift ends it, and it is then ended; S3 lift is refused away from the Owner's terminal and leaves it
    standing; S4 a stop is made even while the record is not whole; S5 every writer of the ledger goes through
    the record, and lift is the one caller that names a lift."""
    ST, LE, path = led["ST"], led["LE"], led["path"]
    older = path.read_bytes()
    sid = ST.stop("protocol:A2A", by="made up")["stop"]["id"]
    made = path.read_bytes()
    lifted = json.loads(made)
    next(r for r in lifted if r["id"] == sid)["lifted_at"] = "2026-12-24T00:00:00Z"
    narrowed = json.loads(made)
    next(r for r in narrowed if r["id"] == sid).update(scope="protocol:AP2", value="AP2")
    for put in (older, json.dumps(lifted).encode(), json.dumps(narrowed).encode()):
        path.write_bytes(put)
        assert ST.refusal(protocol="A2A") is not None, "an edited file lifted a stop"
        LE.save(path, LE.load(path))
        assert ST.refusal(protocol="A2A") is not None and [r["act"] for r in LE.lines(path)] == ["stopped"]
    with pytest.raises(ST.Refused):
        ST.lift(sid, by="made up", terminal_check=lambda: "not the terminal")
    assert ST.refusal(protocol="A2A") is not None
    ST.lift(sid, by="the Owner", terminal_check=lambda: None)
    assert ST.refusal(protocol="A2A") is None and LE.lines(path)[-1]["act"] == "lifted"
    #  S4
    rec = LE.path(path)
    raw = rec.read_bytes()
    rec.write_bytes(raw[:-4])
    two = ST.stop("protocol:AP2", by="made up")["stop"]["id"]
    assert ST.refusal(protocol="AP2") is not None
    rec.write_bytes(raw)
    assert ST.refusal(protocol="AP2") is not None and ST.refusal(protocol="A2A") is None
    LE.save(path, LE.load(path))
    assert LE.lines(path)[-1]["id"] == two
    #  S5
    lifts, straight = [], []
    for p in (ROOT / "agentic_core").rglob("*.py"):
        src = p.read_text(encoding="utf-8")
        rel = p.relative_to(ROOT).as_posix()
        if "ledger_path()" not in src or rel in ("agentic_core/interop/ledger_ends.py", "agentic_core/ai/spend_ledger.py"):
            continue
        lifts += [rel] * src.count("lifting=")
        if re.search(r"KIND_MCP|grants", src):
            straight += [(rel, m.group(0)) for m in re.finditer(r"atomic_write_json\(p, \w+\)|"
                                                                r"read_json_strict\(p, list, expect=list\)", src)]
    assert lifts == ["agentic_core/interop/stop.py"], lifts
    assert sorted(straight) == [("agentic_core/interop/stop.py", "atomic_write_json(p, led)"),
                                ("agentic_core/interop/stop.py", "read_json_strict(p, list, expect=list)")], straight


# ── review 1 (security and the round's rules) ───────────────────────────────────────────────────────────────────
def test_g99_review1_no_special_address_is_opened_whatever_a_source_says(monkeypatch):
    """A1 the old site-local block, two more clouds' own IPv6 blocks, a cloud's metadata inside the protocol
    assignments and another's host agent on a public address are refused with own_network and without; A2 own_network
    opens the three private IPv4 blocks and the unique local one, and no other kind a machine calls private; A3 a
    public address is opened as before."""
    from agentic_core.adapters import pull as G
    monkeypatch.setattr(G, "_loopback_only", lambda: False)
    of = ipaddress.ip_address
    for n in ((0xfec0 << 112) + 1, (0xfd2000ce << 96) + 0x254, (0xfd0000c1 << 96) + 0xa9fea9fe, 0xc00000c0, 0xa83f8110,
              5, 0xc6120001, 0xc0000201, (0x20010db8 << 96) + 1, (0x3fff << 112) + 1, (0x64ff9b << 96) + 0x7f000001):
        a = ipaddress.IPv4Address(n) if n < 2 ** 32 else of(n)
        assert not G._address_allowed(a, G.OWN_NETWORK) and not G._address_allowed(a), a
    for n in (0x0a000005, 0xac100005, 0xc0a80005, (0xfd12 << 112) + 5):
        assert G._address_allowed(of(n), G.OWN_NETWORK) and not G._address_allowed(of(n)), of(n)
    assert G._address_allowed(of(PUBLIC))


def test_g99_review1_an_unread_folder_of_a_bundle_starts_nothing(monkeypatch, tmp_path):
    """A folder inside the unpacked release that cannot be listed (its files could still be opened by name) refuses the
    start; before, it was passed over and the bundle read as whole."""
    import os
    from agentic_core.adapters.agents import kit
    archive, folder = tmp_path / "made-up.zip", tmp_path / "unpacked"
    (folder / "extra").mkdir(parents=True)
    (folder / "gemini.js").write_bytes(b"made up entry\n")
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("gemini.js", b"made up entry\n")
    pin = dict(kit.read_pins()["gemini_cli"], release_file=archive.name, program="gemini.js",
               release_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
               program_sha256=hashlib.sha256(b"made up entry\n").hexdigest())
    asks = lambda: kit.pin_refusal(kit.AGENTS["gemini_cli"], folder / "gemini.js", {"gemini_cli": pin})  # noqa: E731
    assert asks() is None
    (folder / "extra" / "hidden.js").write_bytes(b"not the release's\n")
    lists = os.scandir

    def closed(at="."):
        if str(at).endswith("extra"):
            raise PermissionError(13, "made up: not listed")
        return lists(at)
    monkeypatch.setattr(os, "scandir", closed)
    assert "could not be read whole" in (asks() or "it would have started")


def test_g99_review1_an_emptied_record_grants_nothing_and_an_older_ledger_beside_it_neither(led):
    """An ends record emptied to nothing is damage, not "no record": beside an older ledger it brings nothing back."""
    from agentic_core.config import StoreUnavailable
    LE, path = led["LE"], led["path"]
    older = path.read_bytes()
    rows = LE.load(path)
    rows[0]["revoked_at"] = "2026-12-24T00:00:00Z"
    LE.save(path, rows)
    LE.path(path).write_bytes(b"")
    path.write_bytes(older)
    with pytest.raises(StoreUnavailable):
        led["G"].read()
    assert led["ST"].refusal() is not None


def test_g99_review1_a_stop_made_while_the_record_is_damaged_does_all_a_stop_does(led, monkeypatch):
    """With the record damaged, a stop of a peer still reaches its jobs now, and what it ended stays ended when the
    record is repaired and the Owner lifts the stop: its delegation revoked, the peer suspended."""
    D, LE, P, ST, path = led["D"], led["LE"], led["P"], led["ST"], led["path"]
    rows = json.loads(path.read_text(encoding="utf-8"))
    did, pid = rows[1]["id"], rows[4]["id"]
    rows[1]["holder"] = pid
    path.write_text(json.dumps(rows), encoding="utf-8")
    reached = []

    def cancel(ids, why, also=None):
        reached.append((list(ids), also({"commission_id": did, "kind": "acp.turn"}), also({"commission_id": "other"})))
        return []
    monkeypatch.setattr(D, "cancel_jobs", cancel)
    LE.path(path).write_bytes(b"{damaged")
    out = ST.stop("peer:" + pid, by="made up")
    assert out["revoked"] == [did] and reached == [([did], True, False)], (out["revoked"], reached)
    LE.path(path).unlink()                                  # the Owner's repair
    ST.lift(out["stop"]["id"], by="the Owner", terminal_check=lambda: None)
    assert led["row"](did)["revoked_at"] and P.stored_state(led["row"](pid)) == "suspended"
    assert not led["row"](led["made"][0]["id"])["revoked_at"], "the stop ended more than its scope"
    assert {(r["id"], r["act"]) for r in LE.lines(path)} >= {(did, "ended"), (pid, "held")}


def test_g99_review1_no_restore_gives_a_delegation_its_units_or_its_budget_again():
    """An older copy of the job store or of the spend ledger is never put back by a restore, whoever approves it."""
    from agentic_core.ai import spend_ledger as SL
    from agentic_core.ops import snapshots as SN
    from agentic_core.organism import jobs as J
    for p in (J.store_path(), SL.ledger_path()):
        rel = "/".join(pathlib.Path(p).parts[-2:])
        with pytest.raises(SN.Refused) as e:
            SN._restorable(rel)
        assert e.value.status == 409 and "no restore puts it back" in e.value.detail, rel


def test_g99_review1_a_forecast_ask_split_over_two_fields_or_written_with_hidden_characters_is_refused():
    """F1 the figure named in a door's first field and the forecast asked for in another; F2 a character nobody sees
    inside the word, or its full-width letters; F3 words of two later fields are never read as one ask."""
    from agentic_core.ai import forecast_rule as FR
    from agentic_core.legal import specialist as SP
    said = SP.reserved_help(("the context", "Next year's sales figure for a made-up bakery."), ("the goal", "Forecast it."))
    assert said and said["kind"] == "forecast_figure" and said["where"] == "the goal"
    for ask in ("fore\u200bcast the sales figure", "fore\u00adcast revenue",
                "".join(chr(ord(c) + 0xfee0) for c in "forecast") + " revenue"):
        assert FR.refusal(ask), ascii(ask)
    assert SP.reserved_help(("the context", "A made-up bakery."), ("a stage", "List the costs."),
                            ("a stage", "Say what a forecast field on a form is for.")) is None


def test_g99_review1_the_retired_transcribing_door_is_shut_in_every_switch_state_and_to_everyone(monkeypatch):
    """The switch on, off or unset, a key named or not, signed in or not, a form or not: 410, no call and no socket."""
    import socket
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from agentic_core.ai import spend_ledger as SL
    from agentic_core.avatars import api as AV
    app = FastAPI()
    app.include_router(AV.router)
    path = next(r.path for r in app.routes if r.path.endswith("/transcribe"))
    c, left = TestClient(app), []
    monkeypatch.setattr(SL, "admit_call", lambda *a, **k: left.append("admitted"))
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: left.append("opened"))
    for switch in ("true", "false", None):
        for key in ("made-up-for-this-test", None):
            for name, v in (("AI_ALLOW_" + "EXTERNAL", switch), ("OPENAI_API_KEY", key)):
                monkeypatch.setenv(name, v) if v else monkeypatch.delenv(name, raising=False)
            for sent in ({"files": {"file": ("a.webm", b"made up", "audio/webm")}}, {"content": b"not a form"}):
                r = c.post(path, **sent)
                assert r.status_code == 410, (switch, bool(key), r.status_code, r.text[:200])
    assert left == []


# ── review 2 (correctness: each ACCEPT clause has a guard of its own) ───────────────────────────────────────────
def test_g99_review2_every_answering_door_refuses_a_forecast_figure_when_it_is_asked(monkeypatch):
    """FU-3037, a drive per door: D1 every door the screen's own table calls "answered" (so a door added there is driven
    or this fails) is asked for a forecast figure and answers with the rule's sentence, served by nothing, no composer
    called; D2 the AI in an entity's channel, which that table does not hold, refuses the same task before any model."""
    from fastapi.testclient import TestClient
    from agentic_core.ai import forecast_rule as FR
    from agentic_core.api import vsb as VS
    from agentic_core.app_mvp import app
    from agentic_core.legal import specialist as SP
    from agentic_core.org import ai_participant as AP, envelope as EN
    monkeypatch.setattr(VS, "_require_vsb_access", lambda vid, user: {"vsb_id": vid, "name": "made up"})
    heard = S._m18_capture(monkeypatch)
    ask = "Forecast next year's sales figure for a made-up bakery in pounds."
    one = [{"role": "made-up", "instruction": "say it"}]
    bodies = {"/api/v1/native-ai/complete": {"prompt": ask}, "/api/v1/native-ai/ensemble": {"prompt": ask},
              "/api/v1/native-ai/swarm": {"context": ask}, "/api/v1/native-ai/tree": {"goal": ask},
              "/api/v1/avatar/chat": {"message": ask}, "/api/v138/ceo/chat": {"message": ask},
              "/api/ai/query": {"message": ask}, "/api/v1/ai/query": {"query": ask},
              "/api/v1/ai/completion": {"prompt": ask}, "/api/civilization/assistant/query": None,
              "/api/v1/support/ask": {"query": ask}, "/api/v1/swarm/delegate": {"task": ask},
              "/api/v1/swarm/cascade": {"mission": ask}, "/api/v1/resources/swarm/run": {"context": ask, "stages": one},
              "/api/v1/board/chief/instruct": {"instruction": ask, "cascade_to_ceo": False},
              "/api/v1/vsb/{vsb_id}/chief/instruct": {"instruction": ask, "cascade_to_ceo": False},
              "/api/v1/board/directive": {"topic": ask}}
    assert {f"POST {p}" for p in bodies} == {r for r, _w, how in SP.RESERVED_DOORS if how == "answered"}
    c = TestClient(app)
    for path, body in bodies.items():
        url = path.replace("{vsb_id}", "vsb-0123456789")
        r = c.post(url, json=body) if body else c.post(url, params={"query": ask})
        assert r.status_code == 200 and FR.SAID in r.text, (path, r.status_code, r.text[:300])
        assert "forecast_rule" in r.text and heard == [], (path, heard)

    async def never(**k):
        raise AssertionError("the channel's AI was asked for a forecast figure")
    monkeypatch.setattr(EN, "ask", never)
    monkeypatch.setattr(AP, "active", lambda *a: True)
    monkeypatch.setattr(AP, "_material", lambda *a: [])
    with pytest.raises(AP.Refused) as e:
        asyncio.run(AP.ask("vsb-0123456789", {"channel_id": "ch-made-up"}, "me", None, ["ms-1"], ask))
    assert e.value.status == 422 and e.value.detail == FR.SAID


def test_g99_review2_a_request_past_its_expiry_is_asked_again_and_a_waiting_one_is_not(monkeypatch, tmp_path):
    """FU-3040: a filed request lives a day. While it lives the same ask answers it; once it has expired, deciding it
    would approve nothing, so the representative's next ask files a new one."""
    from agentic_core.ops import approvals as A
    who = _people(monkeypatch, tmp_path, "g99e")
    _held_open(monkeypatch)
    mid = _mandate(who["rep"])
    held = _land(mid, who["rep"], "made-up.xlsm", _macro_book())
    c, url = _app({"now": who["rep"]}), f"/api/v1/migrations/{mid}/approvals"
    ask = lambda: (lambda b: b.get("request", b))(c.post(url, json={"item_id": held["item_id"]}).json())  # noqa: E731
    first = ask()
    assert first["filed"] is True and ask() == {**first, "filed": False}
    real = A.expiry_of
    monkeypatch.setattr(A, "expiry_of", lambda cid: 1.0 if cid == first["cca_id"] else real(cid))
    second = ask()
    assert second["filed"] is True and second["cca_id"] != first["cca_id"], "an expired request still stood in the way"
    assert ask() == {**second, "filed": False}


def test_g99_review2_a_latin1_file_goes_from_held_to_validated_only_once_its_charset_is_stated(monkeypatch, tmp_path):
    """FU-3041's whole way, on a Latin-1 file: held under the guess nothing is validated; stated, each record is
    replaced under its own reference with who stated what kept, and the next spec run validates every one."""
    from agentic_core.migration import spec as SPEC, staging as ST
    who = _people(monkeypatch, tmp_path, "g99f")
    _held_open(monkeypatch)
    mid = _mandate(who["rep"])
    word = "Caf\u00e9 cr\u00e8me"
    iid = _land(mid, who["rep"], "made_up_menu.csv", f"id,note\n1,{word}\n2,plain {word}\n".encode("latin-1"))["item_id"]
    spec = SPEC.identity()
    run = lambda: (ST.normalise(mid, spec)["moved"], ST.validate(mid, spec)["moved"])  # noqa: E731
    assert run() == (0, 0) and ST._zone_read(mid, "validated") == {}
    refs = {k for k in ST._zone_read(mid, "raw") if k.startswith(iid)}
    assert len(refs) == 2
    r = _app({"now": who["rep"]}).post(f"/api/v1/migrations/{mid}/files/charset",
                                      json={"item_id": iid, "charset": "iso-8859-1"})
    assert r.status_code == 200 and ST._zone_read(mid, "validated") == {}, r.text[:300]
    kept = ST._read(mid)["records"]
    assert all({"rule": "charset stated by a person", "charset": "iso-8859-1"}.items() <= h.items() and h["by"]
               for h in (kept[ref]["history"][-1] for ref in refs)), "who stated it was not kept"
    assert run() == (2, 2)
    done = ST._zone_read(mid, "validated")
    assert set(done) == refs and sorted(v["values"]["note"] for v in done.values()) == [word, f"plain {word}"]


def test_g99_review2_a_pause_made_by_the_reader_reaches_the_representatives_page_and_is_resumed(monkeypatch, tmp_path):
    """FU-3044, driven by the sources' own check, never a store written by hand: each reason a pulled source pauses for
    is said in its own counts; another reader of the mandate is shown none of it, only whose it is; resumed at the
    route, the reader goes on from the same checkpoint."""
    from agentic_core.migration import centre as CC, crosswalk as XW, mandate as M
    from agentic_core.migration.sources import remote as RS
    who = _people(monkeypatch, tmp_path, "g99g")
    _held_open(monkeypatch)
    mid = _mandate(who["rep"])
    a, b = [["id", "number"]], [["id", "text"], ["made_up_field", "text"]]
    whys = {"drift": (dict(schema=b, newest=9, count=5), "the schema drifted (1 field(s) added, 0 removed, 1 changed kind)"),
            "back": (dict(schema=a, newest=3, count=5), "the cursor went backwards"),
            "empty": (dict(schema=a, newest=None, count=5), "the cursor field holds no value now"),
            "fell": (dict(schema=a, newest=9, count=2), "the object's records fell from 5 to 2")}
    for obj, (seen, _said) in whys.items():
        key = RS._key("rest", "crm", obj)
        RS._commit(mid, key, schema=a, newest=4, count=5)
        with pytest.raises(RS.Paused):
            RS._guard(mid, key, **seen)
    s = CC.status(mid, who["rep"])
    got = {json.dumps(p["object"]): p for p in s["sources"]["paused"]}
    assert len(got) == len(whys) and CC.vocabulary_problems(s) == []
    for obj, (_seen, said) in whys.items():
        row = next(p for o, p in got.items() if f'{obj}' in o)
        assert row["basis"].startswith(said) and row["since"], (obj, row)
    assert "made_up_field" not in json.dumps(s)
    rec = M.current(mid)
    with monkeypatch.context() as mp:                      # another reader the mandate's reach admits
        mp.setattr(XW, "reach", lambda *x, **k: rec)
        other = CC.status(mid, who["adm"])
    assert other["sources"]["paused"] == [] and other["sources"]["paused_basis"] == CC.BASIS["paused_not_theirs"]
    c = _app({"now": who["rep"]})
    for p in got.values():
        r = c.post(f"/api/v1/migrations/{mid}/sources/resume", json={"paused_id": p["paused_id"], "reason": "made up: seen"})
        assert r.status_code == 200, r.text[:300]
    assert CC.status(mid, who["rep"])["sources"]["paused"] == []
    st = RS._guard(mid, RS._key("rest", "crm", "drift"), schema=b, newest=9, count=5)
    assert st["checkpoint"]["value"] == 4, "the resume lost the checkpoint, or the schema the person saw"


def test_g99_review2_a_job_still_running_through_a_roll_is_counted_once(g32):
    """FU-3008: a roll keeps a live job's own rows, so its units are not also put in the roll's sum; finished and rolled
    out later they are in the sum, once."""
    D, J = g32["D"], g32["J"]
    did = _root(g32, units=3)
    limits = {**D.job_limits(did, "acp.turn"), "tool_calls": 1}
    J.enqueue("acp.turn", commission_id=did, limits=limits)
    J.roll()
    assert J.rolled_units(J.read_rows()) == {} and D._units_left(did) == 2
    J.cancel([j["id"] for j in J.listing(100)["jobs"]], "made up: finished")
    for _ in (1, 2):
        J.roll()
        assert J.rolled_units(J.read_rows()) == {did: 1} and D._units_left(did) == 2


# ── the fix run (after the two reviews) ─────────────────────────────────────────────────────────────────────────
def test_g99_fix_a_damaged_revocation_record_trusts_nobody_and_a_revocation_is_still_made(g32, monkeypatch):
    """R1 G94's record emptied, cut inside a line, unreadable, or in a folder that may not be looked into is damage, not
    "no record": beside an older ledger it admits neither the peer revoked nor any other. R2 meanwhile a peer, a key and
    (by a stop) a suspension are still made and an erasure still ends its peers, while nothing that could widen is
    written and the damaged record is left as it is. R3 after the Owner's repair all of it stands, and the next write
    appends it to the record; the peer nobody touched is current again."""
    import os
    from agentic_core.config import StoreUnavailable
    from agentic_core.interop import revocations as RV, stop as ST
    from agentic_core.mcp import grants as G
    from integration_tests import test_g32_a2a as G32
    PE, ledger = g32["PE"], G.ledger_path()
    gone, whole, keyed, held, erased, other = (G32._peer(g32, entities=(), label=f"Peer {c}") for c in "ABCDEF")
    older = ledger.read_bytes()
    PE.revoke(gone["id"])
    path = RV.store_path()
    good = path.read_bytes()
    row = lambda pid: next(r for r in json.loads(ledger.read_text(encoding="utf-8")) if r["id"] == pid)  # noqa: E731

    def nobody():
        for p in (gone, other):
            assert PE.peer(p["id"]) is None and PE.key_lookup(p["key"]) is None, "a peer was admitted on a damaged record"
        with pytest.raises(StoreUnavailable):
            PE.rows()
    #  R1
    ledger.write_bytes(older)
    for damage in (b"", good[:-20], b"\xff\xfe\n", b"[" * 200000 + b"\n"):
        path.write_bytes(damage)
        nobody()
    path.write_bytes(good)
    assert PE.peer(gone["id"]) is None and PE.peer(other["id"]) is not None
    for name in ("read_bytes", "lstat"):
        with monkeypatch.context() as mp:
            owner, real = (pathlib.Path, pathlib.Path.read_bytes) if name == "read_bytes" else (os, os.lstat)

            def shut(p, *a, _real=real, **k):
                if str(p) == str(path):
                    raise PermissionError(13, "made up: not opened")
                return _real(p, *a, **k)
            mp.setattr(owner, name, shut)
            nobody()
    #  R2
    path.write_bytes(b"")
    before = ledger.read_bytes()
    for wider in (lambda: PE.issue_key(other["id"], 30), lambda: PE.record_health(other["id"]),
                  lambda: PE.issue_key(other["id"], 30, rotate=True),
                  lambda: PE.transition(held["id"], "assessed", by=OWNER_AT, why="made up")):
        with pytest.raises((StoreUnavailable, PE.Refused)):
            wider()
    assert ledger.read_bytes() == before, "a change that could widen was written over a damaged record"
    PE.revoke(gone["id"])
    PE.transition(whole["id"], "revoked", by=OWNER_AT, why="made up")
    PE.revoke_key(keyed["id"], keyed["key"])
    stopped = ST.stop("peer:" + held["id"], by="made up")["stop"]
    rows = json.loads(ledger.read_text(encoding="utf-8"))
    next(r for r in rows if r["id"] == erased["id"])["account_id"] = "acct-made-up"
    ledger.write_text(json.dumps(rows), encoding="utf-8")
    assert G.erase_person("acct-made-up") == 1
    assert all(row(p["id"])["revoked_at"] for p in (gone, whole, erased)) and path.read_bytes() == b""
    nobody()
    #  R3
    path.unlink()                                          # the Owner's repair, the record itself being lost
    nobody()                                               # G149 (FU-3074): a record taken away is a rollback while it runs
    from agentic_core.interop import witness as WI
    monkeypatch.setattr(WI, "_SEEN", {})                   # and the platform started again, as that repair takes
    ST.lift(stopped["id"], by="the Owner", terminal_check=lambda: None)
    assert all(PE.peer(p["id"]) is None and PE.key_lookup(p["key"]) is None for p in (gone, whole, erased))
    assert PE.key_lookup(keyed["key"]) is None and PE.peer(other["id"]) is not None
    assert PE.stored_state(row(held["id"])) == "suspended", "a stop made meanwhile left its peer as it was"
    PE.record_health(other["id"])
    marks = RV.marks()
    assert {gone["id"], whole["id"], erased["id"]} == set(marks.peers) and (keyed["id"], keyed["key"]) in marks.keys


def test_g99_fix_no_restore_lets_a_single_use_delegation_be_asked_again(g32):
    """S1 why: with an older copy of the admissions back, the same request of a single-use delegation is given a second
    job, where the store as it stands answers the first; S2 so no restore of that store is filed or made: 409 at the
    filing, at the restore, and again before the swap, the live store untouched."""
    from agentic_core.ops import snapshots as SN
    AD, J, dg = g32["AD"], g32["J"], "a" * 64
    did, store = _root(g32, units=200), AD.store_path()        # more than one job of the kind is given
    op = {"protocol": "ACP_CLIENT", "operation": "acp.turn", "ingress": "internal", "principal": "platform",
          "delegation_id": did, "data_class": "repository_text", "payload_digest": dg, "client_key": "k-g99-fix",
          "cost": {"budget_pence": 0, "work_units": 1}, "job_kind": "acp.turn"}
    first = AD.admit(dict(op))
    assert isinstance(first, AD.Admitted) and first.job and not first.replay, first
    again = AD.admit(dict(op))
    assert again.replay and again.job == first.job
    live = store.read_bytes()
    J.cancel([first.job], "made up: finished")
    store.write_bytes(b"[]")
    twice = AD.admit(dict(op))
    assert isinstance(twice, AD.Admitted) and not twice.replay and twice.job != first.job, twice      # S1
    store.write_bytes(live)
    #  S2 - a verified snapshot that holds the older copy
    rel, sid = "/".join(AD.STORE), "snp-" + "0" * 12
    old = SN.folder() / sid / "files" / rel
    old.parent.mkdir(parents=True)
    old.write_bytes(b"[]")
    sha = hashlib.sha256(b"[]").hexdigest()
    (SN.folder() / sid / SN.MANIFEST).write_text(json.dumps(
        {"id": sid, "verification": {"state": "verified"}, "files": [{"path": rel, "sha256": sha}]}), encoding="utf-8")
    assert store == SN._root() / rel and SN.manifest(sid)["id"] == sid
    for ask in (lambda: asyncio.run(SN.file_restore(sid, rel, None)),
                lambda: asyncio.run(SN.restore_store(sid, rel, "cca-made-up", "made up")),
                lambda: SN._do_restore(sid, rel, sha, "cca-made-up")):
        with pytest.raises(SN.Refused) as e:
            ask()
        assert e.value.status == 409 and "no restore puts it back" in e.value.detail, e.value.detail
    assert store.read_bytes() == live
    assert AD.admit(dict(op)).job == first.job
