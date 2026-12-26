"""W1674 - capture the rendered tests' fixtures from the routes' own answers, on a fresh store, in this process only.

    env DATA_DIR=<fresh> WORKSTATION_DATA_DIR=<fresh> AUTH_ENABLED=true python w1674_capture.py TREE OUT_DIR

Sign-in is on in THIS process's environment, set on the command line, never in a file. A made-up administrator
(w1674-owner), a synthetic AI tester in the teacher role and a made-up person in the law-reviewer role are made in a
fresh users store; the tester and the person are invited through the invite route and set their passwords through
its link (held in memory only). Each files feedback through the form; the administrator reads the inbox, triages the
person's item as a row drafted and the tester's as for the Owner, and reads the export. Written to OUT_DIR:
FeedbackInbox.fixture.json (form_tester, form_person, kept_tester, kept_person, mine_person, inbox, triage_refused_ai,
triage, inbox_after, row_drafts) and feedback_kept.json (the person's POST answer, for W1672's Sidebar fixture). No
token, link or password is written: each body is checked for them before it is written."""
import json
import os
import pathlib
import sys

TREE, OUT = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
data = os.environ.get("DATA_DIR", "")
assert data and not pathlib.Path(data).resolve().is_relative_to(TREE.resolve()), "a fresh data root outside the tree"
assert os.environ.get("AUTH_ENABLED") == "true", "sign-in on, set by the caller on the command line"
sys.path.insert(0, str(TREE))
os.chdir(TREE)

from fastapi.testclient import TestClient  # noqa: E402

from agentic_core.app_mvp import app  # noqa: E402
from agentic_core.auth import core  # noqa: E402
from agentic_core.auth import testers  # noqa: E402

c = TestClient(app)
PW = "w1674 a made-up password"
seen = [PW]


def got(r):
    return {"status": r.status_code, "body": r.json()}


def sign_in(name, pw=PW):
    r = c.post("/api/v1/auth/token", data={"username": name, "password": pw})
    assert r.status_code == 200, r.text
    seen.extend(str(v) for v in r.json().values())
    return {"Authorization": "Bearer " + r.json()["access_token"]}


users = core._load_users()
users["w1674-owner"] = {"user_id": "w1674-owner-id", "username": "w1674-owner", "role": "admin",
                        "hashed_password": core._pwd_ctx.hash(PW), "created_at": "2026-11-28T16:00:00Z",
                        "api_keys": []}
users.pop("admin", None)
core._save_users(users)
#  G146 (FU-3134) - in this capture's own process its made-up accounts stand for ones a gated route made
core.core_gate_refusal = lambda **_k: ""
owner = sign_in("w1674-owner")


def invited(email, name, role, synthetic):
    r = c.post("/api/v1/auth/invite", headers=owner, json={"name": name, "email": email, "role": "reviewer",
                                                           "tester_role": role, "synthetic": synthetic})
    assert r.status_code == 200, r.text
    tok = r.json()["link"].split("#token=", 1)[1]
    seen.append(tok)
    s = c.post("/api/v1/auth/set-password", json={"token": tok, "password": PW, "password_again": PW})
    assert s.status_code == 200, s.text
    return sign_in(email)


teacher = testers.role("teacher")["persona"]
ai = invited(teacher["email"], teacher["display_name"], "teacher", True)
person = invited("w1674-person-law@example.com", "A Made-up Law Reviewer", "law-reviewer", False)
cap = {"form_tester": got(c.get("/api/v200/contribute/feedback/form", headers=ai)),
       "form_person": got(c.get("/api/v200/contribute/feedback/form", headers=person))}
cap["kept_tester"] = got(c.post("/api/v200/contribute/feedback", headers=ai, json={
    "text": "W1674 made-up: the lesson plan gave no timings.", "page": "/education",
    "answers": {"usable": "Not as it is: no timings."}, "how_much": "it slowed me", "run": "run-0123456789abcdef",
    "steps": [2, 3]}))
cap["kept_person"] = got(c.post("/api/v200/contribute/feedback", headers=person, json={
    "text": "W1674 made-up: the time limit said no source.", "page": "/law", "how_much": "a small thing"}))
cap["mine_person"] = got(c.get("/api/v200/contribute/feedback", headers=person))
cap["inbox"] = got(c.get("/api/v200/contribute/feedback/inbox", headers=owner))
aid, pid = cap["kept_tester"]["body"]["feedback_id"], cap["kept_person"]["body"]["feedback_id"]
cap["triage_refused_ai"] = got(c.post(f"/api/v200/contribute/feedback/{aid}/triage", headers=owner, json={
    "state": "row drafted", "draft": {"title": "W1674 made-up", "why": "made up", "severity": "low"}}))
cap["triage"] = got(c.post(f"/api/v200/contribute/feedback/{pid}/triage", headers=owner, json={
    "state": "row drafted", "note": "W1674 made-up note",
    "draft": {"title": "A time limit's answer names no source for its rule", "severity": "low",
              "why": "The answer gave the limit with no source for the rule it applied."}}))
c.post(f"/api/v200/contribute/feedback/{aid}/triage", headers=owner, json={"state": "for the Owner"})
cap["inbox_after"] = got(c.get("/api/v200/contribute/feedback/inbox", headers=owner))
cap["row_drafts"] = got(c.get("/api/v200/contribute/feedback/row-drafts", headers=owner))
said = json.dumps(cap)
assert not any(s and s in said for s in seen), "a token, link or password is in a captured answer"
assert cap["triage_refused_ai"]["status"] == 422 and cap["triage"]["status"] == 200, cap["triage_refused_ai"]
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "FeedbackInbox.fixture.json").write_text(json.dumps(cap, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
(OUT / "feedback_kept.json").write_text(json.dumps(cap["kept_person"], indent=1) + "\n", encoding="utf-8")
print("captured:", ", ".join(cap))
