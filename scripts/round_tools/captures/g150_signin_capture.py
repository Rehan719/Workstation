"""G150 (FU-2097) - capture again seven fixtures whose first capture scripts gave a sign-in or sign-up switch a value in
their own process, or named a machine's folder, and so are not kept: Sidebar, WorkspaceSync, StaleTab,
useAvatarSession, RatifiedPlanEntry, KeptQuestions and MyWeek (.fixture.json each). A TEST, not a script: copied into a
copy's integration_tests/ (or its functions appended to that copy's test_mvp_spine.py) and run there by
-k test_g150_capture with CAPTURE_OUT naming a folder; with it unset each is skipped and writes nothing. Every switch is
set through monkeypatch, in the test's own process only; every account, question, week and project is made up, on a users
store in the test's own folder; no model is installed and no outside host is reached. Each answer is kept as {status,
body}, a token's value never; ids and instants are the run's own, so what a rerun is compared by is each answer's status
and the names of its fields (same_shape), and a name the route gave up or gained since is printed, never written over. On
the tree of G150 every status and every field the seven fixtures hold comes back, but three of the edited plan's
(action_plan, provenance, refreshes: that store had composed a plan before it was edited); the routes have gained fields
since (an account's tester role and second factor, an avatar reply's provenance)."""
import json
import os
import pathlib
import uuid

import pytest

try:
    from test_mvp_spine import client, _m18_people  # noqa: F401
except ImportError:                                 # appended to the spine itself: both are already here
    pass

SRC = "apps/workstation-superapp/src"
PW = "g150 a made-up password"


def _g150_out(rel, obj):
    p = pathlib.Path(os.environ["CAPTURE_OUT"]) / SRC / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    kept = pathlib.Path(__file__).resolve().parents[1] / SRC / rel
    if kept.is_file():
        for line in same_shape(json.loads(kept.read_text(encoding="utf-8")), obj):
            print("differs from the kept fixture:", rel, line)


def same_shape(old, new, at=""):
    """What a new capture's answers have that the kept ones do not, and the reverse: statuses and field names only."""
    if isinstance(old, dict) and isinstance(new, dict):
        out = [f"{at}/{k} {'gone' if k in old else 'new'}" for k in sorted(set(old) ^ set(new))]
        for k in sorted(set(old) & set(new)):
            if k == "status" and old[k] != new[k] and isinstance(old[k], int):
                out.append(f"{at}/status {old[k]} is now {new[k]}")
            out += same_shape(old[k], new[k], f"{at}/{k}")
        return out
    if isinstance(old, list) and isinstance(new, list) and old and new:
        return same_shape(old[0], new[0], at + "[0]")
    return []


def _kept(r):
    body = r.json()
    if isinstance(body, dict):
        body = {k: v for k, v in body.items() if k not in ("access_token", "refresh_token", "expires_in")}
    return {"status": r.status_code, "body": body}


def _asked_for():
    if not os.environ.get("CAPTURE_OUT"):
        pytest.skip("a capture: run only with CAPTURE_OUT naming a folder")


def _signup_world(monkeypatch, tmp_path):
    from agentic_core.auth import core
    monkeypatch.setattr(core, "_USER_STORE", tmp_path / f"users_{uuid.uuid4().hex[:6]}.json")
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    for s in ("AUTH_ENABLED", "SELF_SERVE_SIGNUP_ENABLED"):
        monkeypatch.setenv(s, "true")


def _joins(client, name):
    """A made-up person signs up, signs in, and is asked who they are: the three answers, and their headers."""
    up = client.post("/api/v1/auth/signup", json={"username": name, "password": PW})
    tok = client.post("/api/v1/auth/token", data={"username": name, "password": PW})
    assert (up.status_code, tok.status_code) == (200, 200), (up.text[:200], tok.text[:200])
    h = {"Authorization": f"Bearer {tok.json()['access_token']}"}
    return _kept(up), _kept(tok), _kept(client.get("/api/v1/auth/me", headers=h)), h


def test_g150_capture_the_sign_in_and_each_persons_workspace(client, monkeypatch, tmp_path):
    _asked_for()
    _signup_world(monkeypatch, tmp_path)
    out_me = _kept(client.get("/api/v1/auth/me"))
    up, tok, me, _h = _joins(client, f"w1237-made-up-{uuid.uuid4().hex[:6]}")
    _g150_out("components/layout/Sidebar.fixture.json",
              {"me_signed_out": out_me, "signup": up, "token": tok, "me_signed_in": me})
    W, P = "/api/v1/user/workspace", "/api/v1/user/profile"

    def record(who, n):
        return {"history": [{"id": f"out-g150-made-up-{who}", "kind": "domain-tool", "title": f"G150 made-up record of {who}",
                             "domain": "law", "input": f"G150 made up by {who}", "output": f"G150 made-up output of {who}",
                             "ts": n}]}

    def profile(who):
        return {"about_you": f"g150 made-up account {who}, for the capture", "context": f"a made-up setting of {who}",
                "goals": f"a made-up goal of {who}", "constraints": "one made-up hour a week",
                "success_criteria": f"a made-up outcome of {who}"}
    ws = {"me_signed_out": out_me}
    heads = {}
    for x in "ab":
        ws[f"signup_{x}"], ws[f"token_{x}"], ws[f"me_{x}"], heads[x] = _joins(client, f"w1687-made-up-{x}-{uuid.uuid4().hex[:6]}")
    ws["put_a"] = _kept(client.put(W, json={**record("a", 1), "prefs": {"pinned": ["law"]}}, headers=heads["a"]))
    for x in "ab":
        ws[f"workspace_{x}"] = _kept(client.get(W, headers=heads[x]))
    ws["workspace_signed_out"] = _kept(client.get(W))
    _g150_out("components/layout/WorkspaceSync.fixture.json", ws)
    st = {}
    for n, x in enumerate("ab", 1):
        st[f"signup_{x}"], st[f"token_{x}"], st[f"me_{x}"], h = _joins(client, f"w1700-made-up-{x}-{uuid.uuid4().hex[:6]}")
        heads[x] = h
    for n, x in enumerate("ab", 1):
        h = heads[x]
        st[f"put_{x}"] = _kept(client.put(W, json={**record(x, n), "prefs": {"displayName": f"G150 made-up {x}"}}, headers=h))
        st[f"workspace_{x}"] = _kept(client.get(W, headers=h))
        st[f"profile_put_{x}"] = _kept(client.put(P, json=profile(x), headers=h))
        st[f"profile_{x}"] = _kept(client.get(P, headers=h))
    from agentic_core.api import _irreversible as ir
    st["workspace_cleared"] = _kept(client.delete(W, params={"confirm": ir.HISTORY_WORDS}, headers=heads["a"]))
    st["profile_deleted"] = _kept(client.delete(P, params={"confirm": ir.PROFILE_WORDS}, headers=heads["a"]))
    _g150_out("pages/StaleTab.fixture.json", st)


def test_g150_capture_the_avatars_conversation(client, monkeypatch, tmp_path):
    _asked_for()
    _signup_world(monkeypatch, tmp_path)
    _u, _t, _m, a = _joins(client, f"w1076-made-up-a-{uuid.uuid4().hex[:6]}")
    _u, _t, _m, b = _joins(client, f"w1076-made-up-b-{uuid.uuid4().hex[:6]}")

    def born(name):
        r = client.post("/api/v1/genesis/establish", json={"problem": f"G150 made up: {name}", "name": name,
                                                           "ship_output": False}, headers=a)
        assert r.status_code == 200, r.text[:300]
        return r.json()["vsb_id"]

    def entities():                                    # each entity's id and name alone, which is what the hook reads
        k = _kept(client.get("/api/v1/vsb", headers=a))
        return {**k, "body": {"entities": [{"vsb_id": e["vsb_id"], "name": e["name"]} for e in k["body"]["entities"]]}}
    out = {"vsb_none": entities()}
    one = born("W1076 Made-up Bakery")
    out["vsb_one"] = entities()
    out["status"] = _kept(client.get("/api/v1/avatar/status", headers=a))
    out["ask_1"] = {"session_id": None, "message": "W1076 made up: what should my bakery do first?", "context": "general",
                    "vsb_id": one}
    out["reply_1"] = _kept(client.post("/api/v1/avatar/chat", json=out["ask_1"], headers=a))
    sid = out["reply_1"]["body"]["session_id"]
    two = born("W1076 Made-up Bike Shop")
    out["vsb_two"] = entities()
    out["ask_2"] = {"session_id": sid, "message": "W1076 made up: and after that?", "context": "general", "vsb_id": two}
    out["reply_2"] = _kept(client.post("/api/v1/avatar/chat", json=out["ask_2"], headers=a))
    gone = f"/api/v1/avatar/session/{sid}"
    from agentic_core.api._irreversible import CONVERSATION_WORDS
    out["not_theirs"] = _kept(client.delete(gone, params={"confirm": CONVERSATION_WORDS}, headers=b))
    out["deleted"] = _kept(client.delete(gone, params={"confirm": CONVERSATION_WORDS}, headers=a))
    _g150_out("hooks/useAvatarSession.fixture.json", out)


def test_g150_capture_the_ratified_plans_entry(client, monkeypatch, tmp_path):
    _asked_for()
    from agentic_core.api import business_plan as bp
    monkeypatch.setattr(bp, "_STORE", tmp_path / "plans")
    R = "/api/v1/business-plan/ratified"
    out = {"preview_off": _kept(client.get(f"{R}/preview"))}
    names = {"admin": f"w1105-made-up-admin-{uuid.uuid4().hex[:6]}", "user": f"w1105-made-up-person-{uuid.uuid4().hex[:6]}"}
    sign_in = _m18_people(client, monkeypatch, tmp_path, [names["user"]], admin=names["admin"])
    adm, usr = sign_in(names["admin"]), sign_in(names["user"])
    out["preview_user"] = _kept(client.get(f"{R}/preview", headers=usr))
    out["preview_admin"] = _kept(client.get(f"{R}/preview", headers=adm))
    sha = out["preview_admin"]["body"]["sha256"]
    out["enter_stale"] = _kept(client.post(f"{R}/enter", json={"sha256": "0" * 64}, headers=adm))
    out["entered"] = _kept(client.post(f"{R}/enter", json={"sha256": sha}, headers=adm))
    out["preview_entered"] = _kept(client.get(f"{R}/preview", headers=adm))
    out["entered_again"] = _kept(client.post(f"{R}/enter", json={"sha256": sha}, headers=adm))
    out["edited"] = _kept(client.post("/api/v1/business-plan/set", json={
        "scope": "workstation", "mission": "W1105 made up: a mission edited by hand"}, headers=adm))
    out["preview_edited"] = _kept(client.get(f"{R}/preview", headers=adm))
    out["names"] = names
    _g150_out("components/RatifiedPlanEntry.fixture.json", out)


def test_g150_capture_the_kept_questions_and_the_week(client, monkeypatch, tmp_path):
    _asked_for()
    from agentic_core.api import wellbeing as wb
    monkeypatch.setenv("AI_DISABLE_LOCAL", "1")
    me, friend = f"m18-made-up-reader-{uuid.uuid4().hex[:6]}", f"m18-made-up-friend-{uuid.uuid4().hex[:6]}"
    sign_in = _m18_people(client, monkeypatch, tmp_path, [me, friend])
    h, f = sign_in(me), sign_in(friend)
    for q in ("a made-up rule about a shared wall", "a made-up rule about a notice"):
        r = client.post("/api/v1/law/research", json={"question": f"What does {q} say about a tenancy?"}, headers=h)
        assert r.status_code == 200, r.text[:300]
    K = "/api/v1/law/kept"
    out = {"listed": _kept(client.get(K, headers=h))}
    rid = out["listed"]["body"]["rows"][0]["id"]
    from agentic_core.api._irreversible import QUESTION_WORDS
    ask = {"confirm": QUESTION_WORDS}
    out["refused"] = _kept(client.delete(f"{K}/no-such-row", params=ask, headers=h))
    out["deleted"] = _kept(client.delete(f"{K}/{rid}", params=ask, headers=h))
    out["after"] = _kept(client.get(K, headers=h))
    from agentic_core.ai.memory import memory
    torn = tmp_path / "torn_memory.json"
    torn.write_text("{not json", encoding="utf-8")
    with monkeypatch.context() as mp:
        mp.setattr(memory, "storage_path", torn)
        out["unreadable"] = _kept(client.get(K, headers=h))
    with monkeypatch.context() as mp:
        mp.delenv("AUTH_ENABLED")
        out["signed_out"] = _kept(client.get(K))
    _g150_out("components/KeptQuestions.fixture.json", out)

    E, S = "/api/v1/wellbeing/entries", "/api/v1/wellbeing/shared-with-me"
    wk = {"held": _kept(client.get(E, headers=h))}
    monkeypatch.setattr(wb, "_released", lambda: True)      # opened in this process only, as test_w1802_ opens it
    wk["empty"], wk["shared_none"] = _kept(client.get(E, headers=h)), _kept(client.get(S, headers=h))
    wk["written"] = _kept(client.post(E, json={"week": "2026-W48", "text": "A made-up week: two long days."}, headers=h))
    wk["mine"] = _kept(client.get(E, headers=h))
    wk["shared"] = _kept(client.post(f"{E}/{wk['written']['body']['entry']['id']}/share", json={"account_id": friend}, headers=h))
    wk["mine_shared"], wk["friend_sees"] = _kept(client.get(E, headers=h)), _kept(client.get(S, headers=f))
    _g150_out("pages/MyWeek.fixture.json", wk)
