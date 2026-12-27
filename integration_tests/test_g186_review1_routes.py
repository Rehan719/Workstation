"""merged round G186 (FU-3517, P4.2), review 1, second part - THE ROUTES THE FIRST PART DID NOT DRIVE. Made-up people, sign-in
on in a process of its own: a run and a pattern with nobody's name on them, an upload named by another person's id, an
administrator composing over a project, a deliverable, a twin, a Forge run, a business's plan, the fund and the forecast, a
member who left, a machine's account, a renamed account and a name used again. Nothing leaves the machine.

    python integration_tests/test_g186_review1_routes.py OUT.json        (the drive, by hand, on a fresh data root)"""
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


def main(to):
    sys.path.insert(0, str(ROOT / "integration_tests"))
    import io
    import zipfile
    import bundle_marks_drive as M
    data = pathlib.Path(os.environ["DATA_DIR"])
    d = M.start(data)
    M.world(d, data)
    from agentic_core.ai.gateway import gateway
    from agentic_core.auth import core, loop_principals as LP
    out, at = {"prompts": {}, "codes": {}, "answers": {}, "same": {}}, {"step": ""}

    def marks(t):
        return sorted(p for p, m in M.MARK.items() if m in str(t or ""))

    def note(prompt):
        out["prompts"][at["step"]] = sorted({*out["prompts"].get(at["step"], []), *marks(prompt)})
    meta, stream = gateway.query_meta, gateway.stream_meta

    async def query_meta(prompt, *a, **k):
        note(prompt)
        return await meta(prompt, *a, **k)

    async def stream_meta(prompt, *a, **k):
        note(prompt)
        async for ev in stream(prompt, *a, **k):
            yield ev
    gateway.query_meta, gateway.stream_meta = query_meta, stream_meta

    def ask(step, who, method, url, body=None, **kw):
        at["step"] = f"{step} {who}"
        r = d.c.request(method, url, headers=d.H[who], **({"json": body} if body is not None else {}), **kw)
        out["codes"][at["step"]], out["answers"][at["step"]] = r.status_code, marks(r.text)
        return r

    def write(name, change):
        f = data / name
        rows = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
        f.write_text(json.dumps(change(rows)), encoding="utf-8")
    ea, w = d.biz["alice"], d.word

    def file_of(who):
        r = ask("bundle", who, "POST", "/api/v1/migrations/bundles/me")
        assert r.status_code == 200, (who, r.text[:400])
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            return "".join(z.read(x).decode("utf-8") for x in z.namelist())
    #  1. a run and a pattern kept before anybody's name was put on them, and one of alice's own
    for f, row in (("org_cascade_runs.json", {"run_id": "run-old", "mission": w("alice", "old mission"), "delivery_sha256": "0",
                                              "business_plan_scope": "workstation", "created_at": "2026-12-02T00:00:00Z"}),
                   ("proposed_catalogue.json", {"run_id": "run-old", "mission": w("alice", "old mission"), "status": "proposed",
                                                "items": [w("alice", "old offering")], "created_at": "2026-12-02T00:00:00Z"})):
        write(f, lambda rows, row=row: rows + [row])
    ask("cascade", "alice", "POST", "/api/v1/swarm/cascade", {"mission": w("alice", "new mission"), "csuite_roles": ["CTO"],
                                                              "coe_specialisms": [w("alice", "coe")]})
    runs = json.loads((data / "org_cascade_runs.json").read_text(encoding="utf-8"))
    new = next(r["run_id"] for r in runs if r["run_id"] != "run-old")
    out["runs"] = {who: sorted({"run-old": "old", new: "new"}.get(r["run_id"], "?") for r in ask(
        "runs", who, "GET", "/api/v1/swarm/cascade/runs?limit=50").json()["runs"]) for who in ("alice", "paren", "adama")}
    out["proposed"] = {who: [r["run_id"] for r in ask("proposed", who, "GET", "/api/v1/swarm/catalogue/proposed").json()["proposed"]]
                       for who in ("alice", "paren", "adama")}
    for act, body in (("cascade/runs/{}/accept", {"delivery_sha256": "0"}), ("catalogue/proposed/{}/curate", {"item": "x"}),
                      ("catalogue/proposed/{}/decline", {})):
        got = [ask("by-id", "paren", "POST", "/api/v1/swarm/" + act.format(i), body) for i in ("run-old", new, "run-none")]
        out["same"][act] = [got[0].status_code, len({r.text.replace("run-old", "#").replace(new, "#").replace("run-none", "#")
                                                     for r in got})]
    ask("ranks", "paren", "GET", "/api/v1/operations/rankings")
    ask("outcomes", "paren", "GET", "/api/v1/operations/outcomes?limit=500")
    ask("adapt", "alice", "POST", "/api/v1/qep/adaptation/execute", {"pattern": w("alice", "pattern")})
    for who in ("alice", "paren", "adama"):
        r = ask("adapted", who, "GET", "/api/v1/qep/adaptation/registry")
        out["seeded"] = min(out.get("seeded", 9), sum(a["status"] == "pattern_seed" for a in r.json()["adaptations"]))
        out["bound"] = "owner_account_id" in r.text or d.uid["alice"] in r.text
    #  2. an upload named by its id
    up = d.c.post("/api/v1/ingest/", headers=d.H["alice"], files={"file": (
        f"cv-{M.MARK['alice']}.txt", w("alice", "ten years of keeping bees").encode(), "text/plain")})
    fid = up.json()["file_id"]
    for who in ("alice", "paren", "adama"):
        ask("career", who, "POST", "/api/v1/career/generate", {"file_ids": [fid], "output_types": ["cv"]})
        ask("jobs", who, "POST", "/api/v1/career/job-search", {"file_ids": [fid], "query": "a keeper of bees"})
    #  3. an administrator over what alice made; alice first
    pid = ask("project-new", "alice", "POST", "/api/v1/projects/", {"title": w("alice", "bakery"), "description": w(
        "alice", "a bakery that opens at five every morning")}).json()["id"]
    did = ask("deliverable-new", "alice", "POST", "/api/v1/deliverables/produce", {
        "type": "report", "title": w("alice", "flour"), "brief": w("alice", "what flour the bakery buys each month")}).json()
    did = (did.get("deliverable") or did)["id"]
    twin = ask("twin-new", "alice", "POST", "/api/v1/twin/model", {
        "system_name": w("alice", "oven"), "system_description": w("alice", "an oven that is lit at four"), "domain": "enterprise"}).json()
    ask("forge-new", "alice", "POST", "/api/v1/forge/run", {"objective": w("alice", "a better oven"), "name": w("alice", "oven")})
    rid = json.loads((data / "forge_runs.json").read_text(encoding="utf-8"))[-1]["run_id"]
    ask("plan-new", "alice", "POST", "/api/v1/business-plan/set", {"scope": ea, "mission": w("alice", "bread before six")})
    from agentic_core.api import capital_fund as CF
    fund = CF._load_fund()
    fund["allocations"].append({"allocation_id": "al-1", "project_id": pid, "project_name": w("alice", "bakery"), "amount": 5.0,
                                "purpose": w("alice", "a second oven"), "domain": "enterprise", "realm": "enterprise",
                                "status": "active", "allocated_at": "2026-12-02T00:00:00Z"})
    fund.update(allocated=fund["allocated"] + 5.0, available=fund["available"] - 5.0)
    CF._save_fund(fund)
    for who in ("alice", "adama", "paren"):
        ask("project", who, "POST", f"/api/v1/projects/{pid}/run")
        ask("deliverable", who, "POST", f"/api/v1/deliverables/{did}/regenerate", {})
        ask("twin", who, "POST", "/api/v1/twin/simulate", {
            "model_id": twin.get("model_id"), "scenario_name": "a cold morning", "scenario_description": "the oven is lit late"})
        ask("forge", who, "POST", f"/api/v1/forge/runs/{rid}/rerun")
        ask("plan", who, "POST", "/api/v1/business-plan/generate", {"scope": ea})
        ask("fund", who, "POST", "/api/v1/fund/report", {})
        ask("forecast", who, "POST", "/api/v1/intelligence/forecasts")
    #  4. a member, then a former member
    kn = f"/api/v1/org/{ea}/knowledge"
    ask("record", "alice", "POST", kn, {"kind": "sop", "title": w("alice", "till"), "body": f"{M.MARK['alice']} The till is counted at nine.",
                                        "review_by": "2030-01-01"})

    def member(step):
        ask(f"{step}-answer", "carol", "POST", f"{kn}-answers", {"question": "when is the till counted"})
        ask(f"{step}-avatar", "carol", "POST", "/api/v1/avatar/chat", {"message": w("carol", "question"), "vsb_id": ea})
        ask(f"{step}-ceo", "carol", "POST", "/api/v138/ceo/chat", {"message": w("carol", "and theirs?"), "scope": ea})
        ask(f"{step}-cascade", "carol", "POST", "/api/v1/swarm/cascade", {"mission": w("carol", "mission"), "scope": ea})
    member("member")
    ask("leaves", "alice", "PUT", f"/api/v1/people/{ea}/seats/{d.seat['carol']}/fill/state", {"to": "ended", "reason_kind": "by the owner"})
    member("former")
    out["former file"] = marks(file_of("carol"))
    #  5. a machine's account
    LP.make()
    m = core._load_users()["loop-builder"]
    d.H["machine"] = {"Authorization": "Bearer " + core._make_token(core._claims(m, "access"), 60)}
    for url, body in (("/api/v1/avatar/chat", {"message": "zqmachinezq asks the avatar"}),
                      ("/api/v138/ceo/chat", {"message": "zqmachinezq asks the officer"})):
        r = ask("machine", "machine", "POST", url, body)
        out["same"]["machine " + url] = [r.status_code]
    at["step"] = "a machine's job"
    import asyncio
    for owner in ("loop-builder", None):                       # as a job calls it, in process: no request, no person
        asyncio.run(gateway.query_meta("zqmachinezq works a job", agent="machine_job", owner_id=owner, augment=False,
                                       user_text="zqmachinezq works a job"))
    #  6. a renamed account (as an Owner's edit of the store would), and a name used again by a new account
    users = core._load_users()
    users["nmrenamed"] = {**users.pop(d.names["paren"]), "username": "nmrenamed"}
    users[d.names["alice"]] = {**users[d.names["alice"]], "user_id": str(__import__("uuid").uuid4()), "created_at": "2030-01-01T00:00:00Z"}
    from agentic_core.auth import account_origin
    account_origin.stamp(users[d.names["alice"]], "register", gate_asked=True)
    core._save_users(users)
    old = d.H["alice"]
    out["old sign-in"] = [d.c.get("/api/v1/swarm/cascade/runs", headers=h).status_code for h in (old, d.H["paren"])]
    d.H["alice"] = {}
    d.sign_in("alice")
    r = ask("again", "alice", "GET", "/api/v1/swarm/cascade/runs?limit=50")
    ask("again-adapted", "alice", "GET", "/api/v1/qep/adaptation/registry")
    ask("again-avatar", "alice", "POST", "/api/v1/avatar/chat", {"message": "what did I ask about the bakery and its oven?", "vsb_id": ea})
    ask("again-career", "alice", "POST", "/api/v1/career/generate", {"file_ids": [fid], "output_types": ["cv"]})
    out["again file"] = marks(file_of("alice"))
    d.names["paren"] = "nmrenamed"
    d.sign_in("paren")
    ask("renamed-avatar", "paren", "POST", "/api/v1/avatar/chat", {"message": w("paren", "question after the new name")})
    out["renamed file"] = [marks(file_of("paren")), "question after the new name" in file_of("paren")]
    con = sqlite3.connect(str(data / "interactions.db"))
    names = {v: k for k, v in d.names.items()}
    out["log"] = [[a, names.get(o, o), marks(f"{q} {r}"), marks(s), str(q)[:15], "zqmachinezq" in f"{q}{s}"] for a, q, r, o, s in
                  con.execute("SELECT agent, user_query, ai_response, owner_id, said FROM logs")]
    con.close()
    #  7. the erasure takes the person's runs, patterns and delegations, and nobody else's
    from agentic_core import retention as RT
    acct = {"user_id": d.uid["alice"], "username": d.names["alice"]}
    out["erased"] = {k: RT.ERASERS[k][2](d.names["alice"], acct) for k in ("org_cascade_runs.json", "proposed_catalogue.json", "qep_intel") if k in RT.ERASERS}
    out["left"] = [r["run_id"] for r in json.loads((data / "org_cascade_runs.json").read_text(encoding="utf-8")) if r["run_id"] in ("run-old", new)]
    pathlib.Path(to).write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
    os._exit(0)


@pytest.fixture(scope="module")
def drove(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("g186r1b")
    data = tmp / "data"
    data.mkdir()
    env = {**os.environ, "DATA_DIR": str(data), "WORKSTATION_DATA_DIR": str(data), "WORKSTATION_UEG_PATH": str(data / "ueg.json"),
           "LISTINGS_DIR": str(data / "marketplace"), "PROJECTS_DIR": str(data / "projects"), "AI_DISABLE_LOCAL": "1",
           "AUTH_ENABLED": "true", "GATEWAY_RPM": "6000", "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, str(pathlib.Path(__file__).resolve()), str(tmp / "out.json")], cwd=str(ROOT), env=env,
                       capture_output=True, text=True, encoding="utf-8", timeout=900)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads((tmp / "out.json").read_text(encoding="utf-8"))


def test_g186_review1b_a_run_or_a_pattern_with_nobodys_name_is_an_administrators_and_says_nothing_by_its_id(drove):
    assert drove["runs"] == {"alice": ["new"], "paren": [], "adama": ["new", "old"]}
    assert [len(drove["proposed"][k]) for k in ("alice", "paren", "adama")] == [1, 0, 2]
    for act, (code, answers) in ((k, v) for k, v in drove["same"].items() if not k.startswith("machine")):
        assert (code, answers) == (404, 1), (act, "another's run and one with no name answer as one that is not there")
    A = drove["answers"]
    assert (A["adapted alice"], A["adapted paren"], A["adapted adama"]) == (["alice"], [], ["alice"])
    assert drove["seeded"] == 2 and drove["bound"] is False
    assert A["ranks paren"] == [] == A["outcomes paren"], "a resource's name held words another person typed"


def test_g186_review1b_an_upload_is_composed_for_its_owner_alone_whoever_names_its_id(drove):
    P, A = drove["prompts"], drove["answers"]
    for step in ("career", "jobs"):
        assert drove["codes"][f"{step} alice"] == 200
        assert "paren" not in P.get(f"{step} paren", []) and "alice" not in P.get(f"{step} paren", []) + A[f"{step} paren"], step
        assert "alice" in P[f"{step} alice"], (step, "her own upload is composed for her")


STEPS = ("project", "deliverable", "twin", "forge", "plan", "fund", "forecast")


def test_g186_review1b_what_an_administrator_composes_over_a_persons_records_is_kept_in_no_log_of_theirs(drove):
    P, C = drove["prompts"], drove["codes"]
    for step in STEPS:
        assert (C[f"{step} alice"], C[f"{step} adama"]) == (200, 200), step
        assert "alice" in P[f"{step} alice"] and "alice" in P[f"{step} adama"], (step, "the call holds alice's words, as it may")
        assert "alice" not in P.get(f"{step} paren", []) + drove["answers"][f"{step} paren"], (step, "a stranger's holds none")
    assert [r for r in drove["log"] if r[1] == "adama" and set(r[2] + r[3]) - {"adama"}] == []
    assert sum(r[1] == "adama" and r[4] == "[NOT KEPT HERE:" for r in drove["log"]) >= len(STEPS)
    assert [r for r in drove["log"] if r[1] == "paren" and set(r[2] + r[3]) - {"paren"}] == []


def test_g186_review1b_a_former_member_is_handed_nothing_more_and_their_file_holds_none_of_the_business(drove):
    P, C = drove["prompts"], drove["codes"]
    assert C["member-answer carol"] == 200 and C["leaves alice"] == 200
    for step in ("former-answer", "former-ceo", "former-cascade"):
        assert C[f"{step} carol"] in (403, 404), (step, C[f"{step} carol"])
    for step in ("former-answer", "former-avatar", "former-ceo", "former-cascade"):
        assert "alice" not in P.get(f"{step} carol", []) + drove["answers"][f"{step} carol"], step
    assert drove["former file"] == ["carol"]
    assert [r for r in drove["log"] if r[1] == "carol" and set(r[2] + r[3]) - {"carol"}] == []


def test_g186_review1b_a_machines_words_are_kept_under_no_person(drove):
    assert {v[0] for k, v in drove["same"].items() if k.startswith("machine")} == {401}, "no token admits a machine's account"
    rows = [r for r in drove["log"] if r[5]]
    assert [r[1] for r in rows] == ["loop-builder"], ("its own name; and a job with no name keeps none of its text", rows)


def test_g186_review1b_a_name_used_again_gets_nothing_of_the_earlier_person_and_a_renamed_one_keeps_what_they_ask(drove):
    A, P = drove["answers"], drove["prompts"]
    assert drove["old sign-in"] == [401, 401], "the earlier account's sign-in opens the name no more"
    for step in ("again", "again-adapted", "again-avatar", "again-career"):
        assert "alice" not in A[f"{step} alice"] + P.get(f"{step} alice", []), step
    assert drove["again file"] == []
    assert drove["renamed file"][1] is True and set(drove["renamed file"][0]) == {"paren"}
    assert drove["erased"] == {"org_cascade_runs.json": 1, "proposed_catalogue.json": 1, "qep_intel": 1}
    assert drove["left"] == ["run-old"]


if __name__ == "__main__":
    main(sys.argv[1])
