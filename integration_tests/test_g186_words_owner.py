"""merged round G186 (FU-3517, P4.2) - WHOSE WORDS A MODEL CALL CARRIES, READ ONCE WHERE THE GATEWAY LOGS THEM.

Every person is made up; sign-in is on only in the drive's own process or by monkeypatch; nothing leaves the machine."""
from __future__ import annotations

import ast
import datetime
import json
import os
import pathlib
import sqlite3
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
CODE = ROOT / "agentic_core"


@pytest.fixture(scope="module")
def drove(tmp_path_factory):
    """words_owner_drive.py, once, in a process of its own on a fresh root."""
    tmp = tmp_path_factory.mktemp("g186")
    data = tmp / "data"
    data.mkdir()
    env = {**os.environ, "DATA_DIR": str(data), "WORKSTATION_DATA_DIR": str(data), "WORKSTATION_UEG_PATH": str(data / "ueg.json"),
           "LISTINGS_DIR": str(data / "marketplace"), "PROJECTS_DIR": str(data / "projects"), "AI_DISABLE_LOCAL": "1",
           "AUTH_ENABLED": "true", "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, str(ROOT / "integration_tests" / "words_owner_drive.py"), str(tmp / "out.json")],
                       cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8", timeout=600)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads((tmp / "out.json").read_text(encoding="utf-8"))


WAYS = ("query_meta", "query", "ai_text", "stream", "background", "task", "worker", "to_thread")


def test_g186_people_asking_at_once_each_keep_their_own_and_no_route_names_an_owner(drove):
    from agentic_core.ai import words_owner as W
    assert drove["codes"] == [200]
    rows = drove["rows"]
    for way in WAYS:
        for who in ("alice", "bobby", "carol"):
            got = [r for r in rows if r[0] == f"g186_{way}" and r[1] == who]
            assert len(got) == 6 and {(r[2], r[3], r[4]) for r in got} == {(who, W.BY_REQUEST, False)}, (way, who, got)
    assert not [r for r in rows if r[1] and r[1] != r[2]], "words under another name, or under none"
    assert not [m for m in drove["memory"] if m[1] and m[1] != m[2]]
    #  a caller that names someone else does not move the words to them
    assert [r[1:4] for r in rows if r[0] == "g186_named"] == [["alice", "alice", W.BY_REQUEST]]


def test_g186_words_nobody_owns_are_not_kept_and_an_ended_account_keeps_nothing_more(drove):
    from agentic_core.ai import words_owner as W
    nobody = [r for r in drove["rows"] if r[3] == W.NOBODY]
    assert {r[0] for r in nobody} == {f"g186_{w}" for w in (*WAYS, "pool")}       # a pool's thread carries no request
    assert all(r[4] and r[1] is None and r[2] is None and not r[5] for r in nobody)
    #  an erased asker, and one whose name is another account's now, with the answer still being written
    assert [(r[1], r[2], r[3], r[4]) for r in drove["rows"] if r[0] == "g186_slow"] == [(None, None, W.ENDED, True)] * 2
    assert not [m for m in drove["memory"] if m[0] in ("g186_slow", "g186_pool")]
    assert drove["recalled"] == [], "words whose caller named no owner are recalled into no later call"


def test_g186_a_beat_and_a_job_run_in_a_persons_request_are_the_platforms_and_the_person_comes_back_after(drove):
    from agentic_core.ai import words_owner as W
    jobs = [r for r in drove["rows"] if r[0] == "g186_job"]
    assert len(jobs) == 18 and {(r[2], r[3]) for r in jobs} == {(None, W.WORK + "a queued job (ops.observe)")}
    assert {(r[1], r[2]) for r in drove["rows"] if r[0] == "g186_after_the_job"} == {(p, p) for p in ("alice", "bobby", "carol")}
    assert drove["seen"]["beat"][1].startswith(W.WORK + "the heartbeat") and drove["seen"]["beat"][2] == "the heartbeat"


#  every place that starts work beside the request, and whose the work is. "carries": the task or thread is given the
#  request's own context, so its words keep their owner. "platform": it outlives requests and says so (words_owner). "none":
#  it asks no model (or is a thread with no context: what it asked would not be kept)
STARTS = {
    "ai/gateway.py": ("none", 1), "api/_client_left.py": ("carries", 2), "api/migrations.py": ("none", 1),
    "api/science.py": ("carries", 2), "api/v138/ceo.py": ("platform", 1), "app_mvp.py": ("none", 2),
    "avatars/output/multimodal_renderer.py": ("none", 2), "avatars/tools/event_bus.py": ("platform", 1),
    "interop/agui/adapter.py": ("carries", 3), "ivva/capacity.py": ("none", 4),
    "mcp/wire.py": ("none", 1), "organism/heartbeat.py": ("platform", 1), "organism/host_observation.py": ("none", 1),
    "organism/jobs.py": ("platform", 1), "off_loop.py": ("carries", 3), "overload.py": ("none", 2),       # G195
    "religious_domain/recitation_scoring/acoustic_runtime.py": ("none", 1),
    "sandbox/contain.py": ("none", 4), "sandbox/runner.py": ("none", 2), "sandbox/verifier.py": ("none", 1),
    "science/runs.py": ("none", 1), "swarm/signaling_protocol.py": ("none", 1)}
STARTERS = ("create_task", "ensure_future", "Thread", "ThreadPoolExecutor", "run_in_executor", "add_task", "Timer",
            "run_coroutine_threadsafe", "ProcessPoolExecutor", "TaskGroup")


def _calls(names):
    for f in sorted(CODE.rglob("*.py")):
        text = f.read_text(encoding="utf-8")
        if not any(n in text for n in names):
            continue
        for x in ast.walk(ast.parse(text)):
            if isinstance(x, ast.Call):
                n = x.func.attr if isinstance(x.func, ast.Attribute) else getattr(x.func, "id", None)
                if n in names:
                    yield f.relative_to(CODE).as_posix(), n, x


def test_g186_only_the_gateways_one_point_keeps_a_calls_words_and_every_start_of_other_work_is_read():
    """A new route is covered by the one point, whatever it passes. What could go round it goes red here: another writer of
    the two stores, or work started beside the request that nobody has read."""
    kept = {}
    for f, n, x in _calls(("log_interaction", "add_memory")):
        kept.setdefault((f, n), []).append(x)
    assert set(kept) == {("ai/gateway.py", "log_interaction"), ("ai/gateway.py", "add_memory")}, kept.keys()
    tree = ast.parse((CODE / "ai" / "gateway.py").read_text(encoding="utf-8"))
    one = next(x for x in ast.walk(tree) if isinstance(x, ast.FunctionDef) and x.name == "_keep_call")
    assert all(one.lineno <= x.lineno <= one.end_lineno for x in kept[("ai/gateway.py", "log_interaction")])
    for x in kept[("ai/gateway.py", "add_memory")]:
        assert ast.unparse(next(k.value for k in x.keywords if k.arg == "owner_id")) == "_who186.owner_id"
    found = {}
    for f, _n, _x in _calls(STARTERS):
        found[f] = found.get(f, 0) + 1
    assert found == {f: n for f, (_w, n) in STARTS.items()}, "work started beside the request: say whose it is (words_owner.py)"
    for f, (whose, _n) in STARTS.items():
        text = (CODE / ("ai/improvement_engine.py" if f == "api/v138/ceo.py" else f)).read_text(encoding="utf-8")
        assert (whose == "platform") == ("words_owner" in text and "platform_work" in text) or f == "ai/gateway.py", (f, whose)


def test_g186_with_sign_in_off_a_row_is_kept_as_it_was(monkeypatch):
    from agentic_core.ai import words_owner as W
    monkeypatch.setenv("AUTH_ENABLED", "false")
    assert W.of() == W.Owner(None, W.SIGN_IN_OFF, True) and W.of("default").owner_id == "default"
    with W.platform_work("the heartbeat"):
        assert W.of() == W.Owner(None, W.SIGN_IN_OFF, True)


def test_g186_what_an_earlier_version_kept_under_no_name_ages_out_by_the_registers_figure(monkeypatch, tmp_path):
    from agentic_core import retention as R
    from agentic_core import store_paths
    from agentic_core.ai import logger as L, words_owner as W
    from agentic_core.auth import core
    db, mem = tmp_path / "interactions.db", tmp_path / "memory.json"
    monkeypatch.setattr(L.interaction_logger, "db_path", str(db))
    monkeypatch.setattr(store_paths, "MEMORY_FILE", mem)
    L.interaction_logger._init_db()
    log = L.interaction_logger.log_interaction
    log("genesis_vsb_name", "zqold words", "an answer")
    log("cca_triage", "the platform's", "own", basis=W.WORK + "the heartbeat")
    log("law_researcher", "the one person's", "own", basis=W.SIGN_IN_OFF)
    log("law_researcher", "somebody's", "own", owner_id="somebody", basis=W.BY_REQUEST)
    log("law_researcher", "[NOT KEPT: 9 characters]", "[NOT KEPT: 9 characters]", basis=W.NOBODY)
    old = (datetime.datetime.now() - datetime.timedelta(days=40)).isoformat()
    con = sqlite3.connect(str(db))
    con.execute("UPDATE logs SET timestamp = ?", [old])
    con.commit()
    con.close()
    log("genesis_vsb_name", "zqnew words", "an answer")
    rows = [{"text": "User: zqundated", "metadata": {"owner_id": "unattributed", "agent": "x"}},
            {"text": "User: zqmine", "metadata": {"owner_id": "somebody", "agent": "x", "made_at": "2020-01-01T00:00:00Z"}},
            {"text": "User: zqdated", "metadata": {"owner_id": "unattributed", "agent": "x", "made_at": "2020-01-01T00:00:00Z"}}]
    mem.write_text(json.dumps(rows), encoding="utf-8")
    assert R.unowned() == {"interactions.db": 3, "memory.json": 2, "platform_rows": 1, "older_rows": 0}
    reg = {"stores": [{"store": s, "unowned_days": 30} for s in R.UNOWNED_STORES]}
    monkeypatch.setattr(core, "auth_enabled", lambda: False)
    assert set(R.age_out_unowned(reg=reg).values()) == {"sign-in is off: every record is the one person's"}
    monkeypatch.setattr(core, "auth_enabled", lambda: True)
    #  as the register stands the figure is the Owner's to give: nothing goes, and the erasure's report says so
    assert set(R.age_out_unowned().values()) == {R.NOT_DECIDED} and R.unowned()["interactions.db"] == 3
    said = R._unowned_said()
    assert "3 row(s) of the interaction log and 2 of the AI memory store are under nobody's name" in said
    assert R.NOT_DECIDED in said and "nothing ages them out" in said
    #  before a period is set: how many may be the one person's own, kept with sign-in off and no mark (review 2)
    assert "2 of those rows and 2 of those entries do not say whether sign-in was on when they were kept" in said
    assert "a period, once decided, takes it with the rest" in said and "G186" not in said
    assert R.age_out_unowned(reg=reg) == {"interactions.db": 2, "memory.json": 1}
    raw = db.read_bytes()
    assert b"zqold" not in raw and b"zqnew" in raw and b"the one person's" in raw and b"somebody's" in raw
    left = json.loads(mem.read_text(encoding="utf-8"))
    assert [m["text"] for m in left] == ["User: zqundated", "User: zqmine"] and left[0]["metadata"]["made_at"]
    later = datetime.datetime.now() + datetime.timedelta(days=31)
    assert R.age_out_unowned(now=later, reg=reg)["memory.json"] == 1


#  review 2 of G186
def test_g186_r2_a_log_older_than_its_owner_column_put_back_while_the_platform_runs_takes_rows_again(monkeypatch, tmp_path):
    from agentic_core.ai import logger as L, words_owner as W
    db = tmp_path / "interactions.db"
    con = sqlite3.connect(str(db))
    con.execute("CREATE TABLE logs (timestamp TEXT, agent TEXT, user_query TEXT, ai_response TEXT, feedback INTEGER)")
    con.execute("INSERT INTO logs VALUES ('2020-01-01T00:00:00', 'a', 'zqold', 'b', 0)")
    con.commit()
    con.close()
    monkeypatch.setattr(L.interaction_logger, "db_path", str(db))
    L.interaction_logger.log_interaction("law_researcher", "zqnew", "own", owner_id="somebody", basis=W.BY_REQUEST)
    assert [r["question"] for r in L.rows_for("somebody", ["law_researcher"])] == ["zqnew"]
    assert L.unowned_rows() == {"rows": 1, "oldest": "2020-01-01T00:00:00", "platform": 0, "older": 0}


def test_g186_r2_a_users_store_that_cannot_be_read_is_not_said_to_be_an_ended_account(monkeypatch, tmp_path):
    from agentic_core.ai import words_owner as W
    from agentic_core.api import _ai_provenance as A
    from agentic_core.auth import core
    users = tmp_path / "users.json"
    users.write_text('{"somebody": {"user', encoding="utf-8")
    monkeypatch.setattr(core, "_USER_STORE", users)
    monkeypatch.setenv("AUTH_ENABLED", "true")
    was = A.request_user()
    try:
        A.set_request_user("somebody")
        assert W.of() == W.Owner(None, W.UNREAD, False) and not W.platform_records_open()
        users.write_text("{}", encoding="utf-8")
        assert W.of() == W.Owner(None, W.ENDED, False)
    finally:
        A.set_request_user(was)


def test_g186_r2_what_was_kept_with_sign_in_off_is_never_aged_out_and_an_erasure_says_it_did_not_reach_it(monkeypatch, tmp_path):
    """The log's row said so and the memory entry beside it did not: turning sign-in on let the rule take the entry."""
    from agentic_core import retention as R
    from agentic_core import store_paths
    from agentic_core.ai import gateway as G, logger as L, memory as M, words_owner as W
    from agentic_core.auth import core
    db, mem = tmp_path / "interactions.db", tmp_path / "memory.json"
    monkeypatch.setattr(L.interaction_logger, "db_path", str(db))
    monkeypatch.setattr(store_paths, "MEMORY_FILE", mem)
    monkeypatch.setattr(M.memory, "storage_path", str(mem))
    L.interaction_logger._init_db()
    monkeypatch.setattr(core, "auth_enabled", lambda: False)
    who = G._keep_call("law_researcher", "zqmine words", "own", None)
    M.memory.add_memory("User: zqmine words", metadata={"agent": "law_researcher", **G._recall_note(who)}, owner_id=who.owner_id)
    assert M.memory.query_memory("zqmine words") == []
    later = datetime.datetime.now() + datetime.timedelta(days=400)
    reg = {"stores": [{"store": s, "unowned_days": 30} for s in R.UNOWNED_STORES]}
    assert "while sign-in is off nothing ages them out" in R._unowned_said()
    monkeypatch.setattr(core, "auth_enabled", lambda: True)
    assert R.unowned() == {"interactions.db": 0, "memory.json": 0, "platform_rows": 0, "older_rows": 0}
    assert R.age_out_unowned(now=later, reg=reg) == {"interactions.db": 0, "memory.json": 0}
    assert "zqmine" in mem.read_text(encoding="utf-8")
    assert "1 more row(s) of the log and 1 of the memory store were kept while sign-in was off" in R._unowned_said()
    #  each store's own figure: one decided does not speak for the other
    monkeypatch.setattr(R, "load_register", lambda: {"stores": [{"store": "interactions.db", "unowned_days": 30}]})
    said = R._unowned_said()
    assert "those of the log: aged out 30 days after they were kept" in said and "those of the memory store: how long" in said


def test_g186_r2_the_ceos_notice_withholds_what_it_withheld_and_not_everything():
    """The living plan's open items are still handed and quoted under the notice, which said "nothing it can hand you"."""
    from agentic_core.api.business_plan import PLATFORM_KEPT
    from agentic_core.api.v138 import ceo as C
    said = C._no_model_notice({"scope": "workstation", "withheld": PLATFORM_KEPT}, False)
    #  CHANGED ON PURPOSE (the join with W3542): one sentence for one rule
    assert "not the platform's own plan or the Owner's directives" in said and "for the Owner and administrators" in said


def test_g186_r2_a_download_is_not_refused_for_a_long_path_and_says_what_is_carried():
    from agentic_core.migration import bundle as B
    out = {}
    B.omit(out, "migrations/m/" + "x" * 250, "a reason")
    assert [len(o["path"]) for o in out.values()] == [200]
    with pytest.raises(B.Refused):
        B.omit(out, "a record", "y" * 301)
    assert "what you typed is carried where it was kept apart" in B.ASKS_SAID and len(B.ASKS_SAID) <= 300


def test_g186_r2_the_platforms_plan_is_no_other_persons_words_in_an_administrators_file(monkeypatch, tmp_path):
    """The plan bears no name, so the administrator who wrote it had every answer that quoted it taken out of their file."""
    from agentic_core.auth import owner_ids
    from agentic_core.migration import bundle as B
    (tmp_path / "business_plans").mkdir()
    (tmp_path / "business_plans" / "workstation.json").write_text(json.dumps({"mission": "Every trade honest and every ledger open"}),
                                                                 encoding="utf-8")
    (tmp_path / "board_directives.json").write_text(json.dumps([
        {"topic": "Should the platform open a second bakery", "business_plan_scope": "workstation"},
        {"owner": "adama", "instruction": "Raise the reserve to six months", "business_plan_scope": "workstation"}]), encoding="utf-8")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setattr(owner_ids, "account_by_id", lambda uid: {"id-adama": {"role": "admin"}, "id-hana": {"role": "admin"}}.get(
        uid, {"role": "user"}))
    asks = ("so: Every trade honest and every ledger open", "so: Should the platform open a second bakery",
            "so: Raise the reserve to six months")
    got = {w: [B._anothers_words(tmp_path, f"id-{w}", {w: None})(a) for a in asks] for w in ("adama", "hana", "alice")}
    assert got == {"adama": [False] * 3, "hana": [False, False, True], "alice": [True] * 3}


def test_g186_r2_what_a_persons_download_leaves_out_is_said_in_no_rounds_number():
    import re
    from agentic_core.migration import bundle as B
    out = {}
    B.person_said(out)
    said = [w for o in out.values() if "bundle" not in o["path"] for w in (o["path"], o["why"])]
    assert B.OLD_RUNS_SAID in said and not [w for w in said if re.search(r"\b(?:G\d{2,3}|W\d{3,4}|FU-\d+)\b", w)]


def test_g186_r2_who_changed_a_setting_and_why_is_an_administrators_to_read(monkeypatch, tmp_path):
    """Through the routes, sign-in on: an administrator reads the whole history; anyone else which setting changed, when and
    to what, with one line that says so, and no name, reason, value before or typed text by any way in."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from agentic_core.organism import reconfiguration as R
    monkeypatch.setattr(R, "_CONFIG_STORE", tmp_path / "organism_config.json")
    monkeypatch.setattr(R, "_CONFIG_HISTORY", tmp_path / "organism_config_history.json")
    monkeypatch.setattr(R, "_ueg_log", lambda e: None)
    for sec, key, val in (("gateway", "max_tokens", 4097), ("gateway", "preferred_provider", "ask for Marigold"),
                          ("domains", "care", {"enabled": False, "priority": "low"}),
                          ("domains", "law", {"enabled": True, "Marigold's note": "low"}),
                          ("features", "Marigold's own", True)):
        R.apply_config_change(sec, key, val, reason="Marigold asked for it", updated_by="made-up-changer")
    R.apply_config_reset(reason="Marigold again", updated_by="made-up-changer")
    app, who = FastAPI(), {}
    app.include_router(R.router)
    app.dependency_overrides[R.get_current_user] = lambda: who.get("user")
    c = TestClient(app)

    def read(user, signed="true"):
        monkeypatch.setenv("AUTH_ENABLED", signed)
        who["user"] = user
        return c.get("/api/v1/organism/config/history"), c.get("/api/v1/organism/config")
    for user, signed in (({"username": "made-up-admin", "role": "admin"}, "true"), (None, "false")):
        h, cfg = read(user, signed)
        rows = h.json()["history"]
        assert len(rows) == 6 and all(r["updated_by"] == "made-up-changer" and "Marigold" in r["reason"] for r in rows)
        assert "left_out" not in h.json() and cfg.json()["config"]["updated_by"] == "made-up-changer"
    for user in ({"username": "made-up-customer", "role": "user"}, None):
        h, cfg = read(user)
        rows = h.json()["history"]
        assert h.json()["left_out"] == R.HISTORY_SAID and h.json()["total"] == 6 and all(r["applied_at"] for r in rows)
        assert [(r["section"], r["key"], r["new_value"]) for r in reversed(rows)] == [
            ("gateway", "max_tokens", 4097), ("gateway", "preferred_provider", R.TYPED_VALUE),
            ("domains", "care", {"enabled": False, "priority": "low"}), ("domains", "law", R.TYPED_VALUE),
            ("features", R.TYPED_NAME, R.TYPED_VALUE), ("all", "reset", "defaults")]
        assert not any(k in r for r in rows for k in ("updated_by", "reason", "old_value"))
        assert "Marigold" not in h.text and "made-up-changer" not in h.text + cfg.text


def test_g186_r2_the_runs_in_no_download_stand_as_an_open_row():
    rows = {x["id"]: x for x in json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    row = rows["FU-3825"]
    assert row["status"] == "open" and "ACCEPT:" in row["why"] and "business" in row["title"]


def test_g186_r2_a_setting_is_an_administrators_to_change_by_every_door_and_a_typed_value_theirs_to_read(monkeypatch, tmp_path):
    import copy
    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient
    from agentic_core.api import change_control as CC
    from agentic_core.organism import reconfiguration as R
    monkeypatch.setattr(R, "_CONFIG_STORE", tmp_path / "organism_config.json")
    monkeypatch.setattr(R, "_CONFIG_HISTORY", tmp_path / "organism_config_history.json")
    monkeypatch.setattr(R, "_ueg_log", lambda e: None)
    app, who = FastAPI(), {}
    app.include_router(R.router)
    app.dependency_overrides[R.get_current_user] = lambda: who.get("user")
    c, URL = TestClient(app), "/api/v1/organism/config"
    admin, person = {"username": "made-up-admin", "role": "admin"}, {"username": "made-up-customer", "role": "user"}

    def change(user, section, key, value, signed="true"):
        monkeypatch.setenv("AUTH_ENABLED", signed)
        who["user"] = user
        return c.post(URL + "/update", json={"section": section, "key": key, "value": value}).status_code
    ungoverned = [(s, k, v) for s, held in R._DEFAULT_CONFIG.items() if isinstance(held, dict)
                  for k, v in held.items() if (s, k) not in R._GOVERNED_KEYS]
    assert len(ungoverned) > 10
    for user in (person, None):
        assert {change(user, *row) for row in (*ungoverned, ("features", "Marigold's own", True))} == {403}
        assert {change(user, s, k, 1) for s, k in R._GOVERNED_KEYS} == {409}
    assert not R._CONFIG_STORE.exists() and not R._CONFIG_HISTORY.exists(), "a refusal writes nothing"
    assert change(admin, "gateway", "max_tokens", 4097) == 200 and change(None, "gateway", "max_tokens", 4098, "false") == 200
    assert {change(admin, s, k, 1) for s, k in R._GOVERNED_KEYS} == {409}
    #  the other door: an approved change that carries a setting nothing reads
    monkeypatch.setenv("AUTH_ENABLED", "true")
    row = {"cca_id": "made-up", "title": "made up", "status": "approved", "change_type": "config_minor", "impact_tier": "LOW",
           "audit_trail": [], "config_change": {"section": "gateway", "key": "max_tokens", "value": 5000}}
    monkeypatch.setattr(CC, "_load_change", lambda _id: copy.deepcopy(row))
    monkeypatch.setattr(CC, "_save_change", lambda c: None)
    monkeypatch.setattr(CC, "awaiting_board_ratification", lambda c: False)
    monkeypatch.setattr(CC, "refuse_changed_body", lambda c, act: None)
    with pytest.raises(HTTPException) as refused:
        CC._implement_locked("made-up", False, "made-up-customer", True, False)
    assert refused.value.status_code == 403 and R._load_config()["gateway"]["max_tokens"] == 4098
    assert CC._implement_locked("made-up", False, "made-up-admin", True, True)["applied"]["new_value"] == 5000
    #  what a person typed into a setting: an administrator's to read; the rest stays everyone's
    for sec, key, val in (("gateway", "preferred_provider", "ask for Marigold"), ("features", "Marigold's own", True)):
        assert change(admin, sec, key, val) == 200
    asked = []

    async def answer(prompt, **k):
        asked.append(prompt)
        return {"output": "", "served_by": "native", "is_external": False}
    monkeypatch.setattr(R.gateway, "query_meta", answer)
    for user, signed, whole in ((admin, "true", True), (None, "false", True), (person, "true", False)):
        monkeypatch.setenv("AUTH_ENABLED", signed)
        who["user"] = user
        got = c.get(URL)
        body = got.json()
        assert body["may_change"] is whole and body["change_rule"].startswith(R.CHANGE_RULE)
        assert (R.OFF_RULE in body["change_rule"]) is (signed == "false")
        assert ("Marigold" in got.text) is whole and body["config"]["gateway"]["max_tokens"] == 5000
        assert body["config"]["domains"] == R._DEFAULT_CONFIG["domains"]
        assert {f"{w['section']}.{w['key']}" for w in body["key_wiring"]} >= {f"{s}.{k}" for s, k, _ in ungoverned}
        assert c.post(URL + "/ai-suggest", json={}).status_code == 200 and ("Marigold" in asked[-1]) is whole
    assert body["config"]["gateway"]["preferred_provider"] == body["config"]["features"][R.TYPED_NAME] == R.TYPED_VALUE
    #  and by no other page: the organism's status, and what a prompt is told of the organism
    from agentic_core.organism import biobus as BB
    assert "Marigold" not in json.dumps(BB._get_reconfig()) and BB._get_reconfig()["gateway"]["max_tokens"] == 5000
