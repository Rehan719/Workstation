"""merged round G186 (FU-3517, P4.2), review 1 - ONE PERSON'S WORDS IN ANOTHER'S PROMPT, ANSWER, LOG, RECALL OR FILE.

Made-up people drive the application in a process of its own (the marks drive's world: bundle_marks_drive.py). A made-up
model stands in for the served one in the cascades alone, because what the floor writes hides what a model would carry.
Nothing leaves the machine; sign-in is on in that process only.

    python integration_tests/test_g186_review1.py OUT.json        (the drive, by hand, on a fresh data root)"""
from __future__ import annotations

import json
import os
import pathlib
import sqlite3
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TYPED = "how should I price the honey this winter?"
RECALLED = "the heather hives give the darkest honey of all"
TEMPLATE = "You are the AI CEO of this Workstation IDBO enterprise"


def main(to):
    sys.path.insert(0, str(ROOT / "integration_tests"))
    import io
    import zipfile
    import bundle_marks_drive as M
    data = pathlib.Path(os.environ["DATA_DIR"])
    d = M.start(data)
    M.world(d, data)
    from agentic_core.ai.gateway import gateway
    out, asked, at = {"prompts": {}, "codes": {}, "answers": {}}, [], {"step": ""}
    meta = gateway.query_meta

    def marks(t):
        return sorted(p for p, m in M.MARK.items() if m in str(t or ""))

    async def query_meta(prompt, *a, **k):
        agent = str(k.get("agent") or "")
        asked.append((at["step"], agent, marks(prompt)))
        if agent.startswith(("cascade_", "appraise_")) and at["step"].startswith("tier"):
            return {"output": "## Appraisal\nread\n## Development Action\nBuild on "
                              + " ".join(M.MARK[p] for p in marks(prompt)) + " and what it was handed next cycle",
                    "served_by": "a made-up model", "is_external": False}
        return await meta(prompt, *a, **k)
    gateway.query_meta = query_meta
    stream = gateway.stream_meta

    async def stream_meta(prompt, *a, **k):
        asked.append((at["step"], str(k.get("agent") or ""), marks(prompt)))
        async for ev in stream(prompt, *a, **k):
            yield ev
    gateway.stream_meta = stream_meta

    def ask(step, who, method, url, body=None):
        at["step"] = f"{step} {who}"
        r = d.c.request(method, url, headers=d.H[who], json=body)
        out["codes"][at["step"]], out["answers"][at["step"]] = r.status_code, marks(r.text)
        return r
    ea, eb = d.biz["alice"], d.biz["bobby"]
    one = {"csuite_roles": ["CTO"]}
    #  the platform's Board and plan; then a cascade each, on no entity, one after the other
    ask("instruct", "adama", "POST", "/api/v1/board/chief/instruct", {"instruction": "Sell tea zqadamazq", "cascade_to_ceo": False})
    ask("plan", "adama", "POST", "/api/v1/business-plan/set", {"mission": d.word("adama", "platform mission for the whole year")})
    for n, who in enumerate(("alice", "bobby", "adama", "bobby")):
        ask(f"tier{n}", who, "POST", "/api/v1/swarm/cascade", {"mission": d.word(who, "mission"), **one})
    for n in (4, 5):
        r = ask(f"tier{n}", "bobby", "POST", "/api/v1/swarm/cascade", {"mission": d.word("bobby", "own mission"), "scope": eb, **one})
        out[f"applied{n}"] = sorted(k for k in r.json()["development_applied"])
    for who in ("alice", "bobby", "carol", "adama"):
        ask("runs", who, "GET", "/api/v1/swarm/cascade/runs?limit=50")
        ask("proposed", who, "GET", "/api/v1/swarm/catalogue/proposed?limit=50")
    #  an administrator composes over what other people wrote
    r = ask("change", "alice", "POST", "/api/v1/cca/submit", {
        "title": d.word("alice", "till change"), "description": d.word("alice", "the till is to be counted twice each day"),
        "change_type": "config_minor", "rationale": "made up", "affected_systems": ["till"]})
    cid = r.json().get("cca_id")
    for step, url, body in (("review", f"/api/v1/cca/{cid}/review", {}), ("impact", f"/api/v1/cca/{cid}/impact", {}),
                            ("twin", f"/api/v1/cca/{cid}/twin-prevalidate", {})):
        ask(step, "adama", "POST", url, body)
    ask("impact", "alice", "POST", f"/api/v1/cca/{cid}/impact", {})
    ask("avatar", "adama", "POST", "/api/v1/avatar/chat", {"message": d.word("adama", "how is it doing?"), "vsb_id": ea})
    ask("evolve", "adama", "POST", f"/api/v1/vsb/{ea}/evolve", {"trigger": "made up"})
    ask("evolve", "alice", "POST", f"/api/v1/vsb/{ea}/evolve", {"trigger": "made up"})
    ask("ceo", "adama", "POST", "/api/v138/ceo/chat", {"message": d.word("adama", "and theirs?"), "scope": ea})
    ask("after", "adama", "POST", "/api/v1/avatar/chat", {"message": d.word("adama", "a question of my own")})
    ask("child", "kiddo", "POST", "/api/v1/avatar/chat", {"message": d.word("kiddo", "question")})
    for step, agent, got in asked:
        out["prompts"][step] = sorted({*out["prompts"].get(step, []), *got})
    names = {v: k for k, v in d.names.items()}
    db = data / "interactions.db"
    con = sqlite3.connect(str(db))
    out["log"] = [[a, names.get(o, o), marks(f"{q} {r}"), marks(s), str(q)[:40]] for a, q, r, o, s in con.execute(
        "SELECT agent, user_query, ai_response, owner_id, said FROM logs")]
    out["recall"] = [[names.get(m["metadata"].get("owner_id"), m["metadata"].get("owner_id")), marks(m["text"])]
                     for m in json.loads((data / "memory.json").read_text(encoding="utf-8"))]
    #  rows an earlier version kept as bobby's, holding the Owner's directive and the platform's plan; and nobody's old row
    now = __import__("datetime").datetime.now(__import__("datetime").timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    n = d.names["bobby"]
    rows = [("ai-ceo", "OLD-1 Board directives (most recent first):\n- Sell tea zqadamazq\n\nQuestion: x", "x", n, None),
            ("ai-ceo", "OLD-2 x", "What the CEO was handed\n- Latest Board instruction: \"Sell tea zqadamazq\"", n, None),
            ("cascade_chief", "OLD-3 THE LIVING BUSINESS PLAN\n- mission: " + d.word("adama", "platform mission for the whole year"),
             "x", n, None),
            ("ai-ceo", f"KEPT-4 {TEMPLATE}. Question: {TYPED}", "KEPT-5 an answer", n, TYPED),
            ("ai-ceo", "OLD-7 Board directives (most recent first):\n- Sell tea zqadamazq\n\nQuestion: e", "x", n, "e"),
            ("nobody_old", "KEPT-6 an old row under no name", "x", None, None)]
    con.executemany("INSERT INTO logs (agent, user_query, ai_response, owner_id, said, timestamp) VALUES (?,?,?,?,?,?)",
                    [(*r, now if r[3] else "2020-01-01T00:00:00Z") for r in rows])
    con.commit()
    #  bobby's recall: what bobby typed, which the log knows bobby typed; and a row whose only words are in carol's record too
    held = json.loads((data / "memory.json").read_text(encoding="utf-8"))
    mine = {"owner_id": n, "owner_account_id": d.uid["bobby"], "made_at": now, "agent": "avatar:general"}
    held += [{"text": f"RECALL-8 {TYPED}", "metadata": {**mine, "row_id": "rc-8"}},
             {"text": RECALLED, "metadata": {**mine, "row_id": "rc-9", "agent": "RECALL-9"}}]
    (data / "memory.json").write_text(json.dumps(held), encoding="utf-8")
    #  carol, who knows how the platform's prompt begins and what bobby asks, writes both into a record of hers
    for t in (TEMPLATE, TYPED, RECALLED):
        ask("craft", "carol", "POST", "/api/v1/cca/submit", {"title": t, "description": t, "change_type": "config_minor",
                                                             "rationale": t, "affected_systems": ["x"]})
    raw = ask("bundle", "bobby", "POST", "/api/v1/migrations/bundles/me").content
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        whole = "\n".join(z.read(x).decode("utf-8") for x in z.namelist())
        man = next(j for x in z.namelist() if x.endswith(".json") for j in [json.loads(z.read(x))]
                   if isinstance(j, dict) and "omitted" in j)
    from agentic_core.migration import bundle as B
    out["file"] = {k: k in whole for k in ("OLD-1", "OLD-2", "OLD-3", "OLD-7", "KEPT-4", "KEPT-5", TYPED, "zqadamazq",
                                           "RECALL-8", "RECALL-9")}
    left = [json.loads(x)["record"] for x in whole.splitlines() if x.startswith("{") and "[LEFT OUT: these words" in x and '"record"' in x]
    out["file"].update({"left out": len(left), "said": sum(o["count"] for o in man["omitted"] if o["why"] == B.ASKS_SAID),
                        "old runs": sum(str(o["why"]).startswith("runs of the AI organisation") for o in man["omitted"])})
    #  the sweep runs as a call is kept: an old row under no name stays while the register's figure is not given
    from agentic_core import retention
    retention._SWEPT["at"] = 0.0
    ask("sweep", "bobby", "POST", "/api/v1/avatar/chat", {"message": d.word("bobby", "one more")})
    out["swept"] = [retention._SWEPT["at"] > 0, con.execute("SELECT COUNT(*) FROM logs WHERE agent = 'nobody_old'").fetchone()[0]]
    con.close()
    pathlib.Path(to).write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
    os._exit(0)


@pytest.fixture(scope="module")
def drove(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("g186r1")
    data = tmp / "data"
    data.mkdir()
    env = {**os.environ, "DATA_DIR": str(data), "WORKSTATION_DATA_DIR": str(data), "WORKSTATION_UEG_PATH": str(data / "ueg.json"),
           "LISTINGS_DIR": str(data / "marketplace"), "PROJECTS_DIR": str(data / "projects"), "AI_DISABLE_LOCAL": "1",
           "AUTH_ENABLED": "true", "GATEWAY_RPM": "6000", "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, str(pathlib.Path(__file__).resolve()), str(tmp / "out.json")], cwd=str(ROOT), env=env,
                       capture_output=True, text=True, encoding="utf-8", timeout=900)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads((tmp / "out.json").read_text(encoding="utf-8"))


def test_g186_review1_a_cascades_tiers_carry_no_other_persons_cascade(drove):
    """The tiers' development actions and identities were one record for everyone: alice's mission stood in bobby's prompt."""
    P = drove["prompts"]
    assert {k: v for k, v in drove["codes"].items() if k.startswith("tier") and v != 200} == {}
    assert P["tier0 alice"] == ["alice"] and P["tier1 bobby"] == ["bobby"] == P["tier3 bobby"]
    assert P["tier2 adama"] == ["adama"], "nor in an administrator's"
    #  a business's own cascades still develop its tiers, from its own runs alone
    assert drove["applied4"] == [] and len(drove["applied5"]) == 6
    assert P["tier4 bobby"] == P["tier5 bobby"] == ["bobby"]


def test_g186_review1_a_run_for_no_entity_is_read_by_its_asker_and_an_administrator(drove):
    A = drove["answers"]
    for page in ("runs", "proposed"):
        assert (A[f"{page} alice"], A[f"{page} bobby"], A[f"{page} carol"]) == (["alice"], ["bobby"], []), page
        assert A[f"{page} adama"] == ["adama", "alice", "bobby"], page


def test_g186_review1_what_an_administrator_composes_over_anothers_record_is_not_kept_as_theirs(drove):
    P = drove["prompts"]
    for step in ("review adama", "impact adama", "twin adama", "avatar adama", "evolve adama", "ceo adama"):
        assert drove["codes"][step] == 200 and "alice" in P[step], (step, "the call holds alice's words, as it may")
    theirs = [r for r in drove["log"] if r[1] == "adama"]
    assert [r for r in theirs if set(r[2] + r[3]) - {"adama"}] == []
    assert {"cca_review", "cca_impact", "cca_twin_prevalidation"} <= {r[0] for r in theirs if r[4].startswith("[NOT KEPT HERE: ")}
    assert ["adama"] in [r[3] for r in theirs if r[0].startswith("avatar:")], "what the administrator typed is kept"
    assert [r for r in drove["recall"] if r[0] == "adama" and set(r[1]) - {"adama"}] == []
    #  the record's own person keeps theirs, and so does the administrator's next question about nobody's record
    assert ["alice"] in [r[2] for r in drove["log"] if r[0] == "cca_impact" and r[1] == "alice"]
    assert ["alice"] in [r[2] for r in drove["log"] if r[0].startswith("vsb_evolution_") and r[1] == "alice"]
    assert [r for r in theirs if r[0].startswith("avatar:") and r[2] == ["adama"]]
    #  a child reaches none of these composers, and nothing of theirs is kept by one
    assert drove["codes"]["child kiddo"] == 403 and not [r for r in drove["log"] if "kiddo" in r[2] + r[3]]


def test_g186_review1_a_file_leaves_out_the_boards_words_however_short_and_no_one_can_take_a_row_out_of_it(drove):
    F = drove["file"]
    assert drove["codes"]["bundle bobby"] == 200 and drove["codes"]["craft carol"] == 200
    assert (F["OLD-1"], F["OLD-3"], F["OLD-7"], F["zqadamazq"]) == (False,) * 4
    assert F["OLD-2"], "the row stands: its answer held the platform's words, its prompt did not"
    #  carol's record holds a question bobby typed: bobby's recall rows stand, and one that cannot be told to be bobby's says so
    assert F["RECALL-8"] and F["RECALL-9"] and F["left out"] >= 5 and F["said"] == F["left out"]
    assert F["KEPT-4"] and F["KEPT-5"] and F[TYPED]


def test_g186_review1_nothing_goes_by_age_while_the_register_gives_no_figure(drove):
    from agentic_core import retention as R
    assert {e["store"]: e["unowned_days"] for e in R.load_register()["stores"] if "unowned_days" in e} == {
        s: None for s in R.UNOWNED_STORES}
    assert drove["swept"] == [True, 1]


def test_g186_review1_a_call_nobody_is_known_to_have_made_is_handed_nothing_of_the_platforms(monkeypatch):
    from agentic_core.ai import words_owner as W
    monkeypatch.setenv("AUTH_ENABLED", "true")
    assert not W.platform_records_open()
    with W.platform_work("the heartbeat"):
        assert W.platform_records_open()
    monkeypatch.setenv("AUTH_ENABLED", "false")
    assert W.platform_records_open()


def test_g186_review1_what_is_said_at_a_door_is_the_askers_request_alone(monkeypatch):
    """Two requests at once, the platform's own work inside one, an exception inside that, a worker thread: each keeps its own."""
    import asyncio
    from agentic_core.ai import words_owner as W
    from agentic_core.api import _ai_provenance as P
    monkeypatch.setenv("AUTH_ENABLED", "true")
    theirs = "the till is to be counted twice each day"

    async def request(name, mine, words):
        P.set_request_user(name)
        W.reads_anothers({"username": name}, lambda: mine, "the change c1", "Till", words)
        await asyncio.sleep(0)
        got = [W.material(), W.typed(f"Till\n{words}\nmy notes"), await asyncio.to_thread(W.material)]
        try:
            with W.platform_work("the heartbeat", owner="somebody"):
                inside = W.material()                     # the business owner's own words, in work that is theirs
                with W.others_material("a pack of three"):
                    with W.platform_work("a nested step"):
                        nested = W.material()
                raise ValueError("made up")
        except ValueError:
            pass
        return got + [inside, nested, W.material(), P.request_user()]

    async def both():
        return await asyncio.gather(request("adama", False, theirs), request("alice", True, theirs))
    a, b = asyncio.run(both())
    kept = W.ANOTHERS.format(what="the change c1")
    assert a[0] == a[2] == a[5] == kept and a[1].strip() == "my notes" and a[3] is None and a[6] == "adama"
    assert a[4] == b[4] == "a pack of three"
    assert b[0] is b[2] is b[3] is b[5] is None and theirs in b[1] and b[6] == "alice"

    async def unknown():                                  # whether it is theirs cannot be read: not kept as theirs
        P.set_request_user("adama")
        W.reads_anothers({"username": "adama"}, lambda: 1 / 0, "x")
        return W.material()
    assert asyncio.run(unknown()) == W.ANOTHERS.format(what="x")


if __name__ == "__main__":
    main(sys.argv[1])
