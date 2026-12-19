"""G52 (merged round "Live teaching on the shared live core, held": W1916 (P6.8 clauses 1 and 3), W1917 (P6.8 clause 2)
and FU-2718; row FU-2828). One guard per absorbed brief (test_w1916_, test_w1917_, test_fu2718_) and the round's own
(test_g52_). Sign-in on in this process only (monkeypatch), made-up accounts and stores in each test's own folder, the
live rooms in this process; media is never carried (signals only, host candidates only); nothing touches the network,
flips a switch, records, transcribes, calls a model, approves, releases or deletes anything."""
from __future__ import annotations

import ast
import json
import pathlib
import re
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g46_identity import _opt_in, _world  # noqa: E402
from test_mvp_spine import _w1729_owner_record  # noqa: E402

EXTERNAL = "AI_ALLOW_" + "EXTERNAL"
FIVE = ("AUTH_ENABLED", "SELF_SERVE_SIGNUP", EXTERNAL, "REAL_MONEY_ENABLED", "SOLE_TRADER_PACK_ENABLED")
NONE_ID = "ts-000000000000"
HOST = "candidate:1 1 udp 2122260223 a-made-up-host.local 50000 typ host generation 0"
SRFLX = "candidate:2 1 udp 1686052607 made-up-srflx.invalid 50001 typ srflx raddr made-up-base.invalid rport 50000"
LIVE_FILES = ("agentic_core/live/__init__.py", "agentic_core/live/rooms.py", "agentic_core/live/screen.py",
              "agentic_core/live/whiteboard.py", "agentic_core/live/captions.py", "agentic_core/live/breakout.py",
              "agentic_core/live/share_routes.py", "agentic_core/religious_domain/teaching_sessions.py",
              "agentic_core/api/qep_teaching.py", "agentic_core/org/live_meetings.py")
PAGES = ("apps/workstation-superapp/src/components/live/Whiteboard.tsx",
         "apps/workstation-superapp/src/components/live/ScreenShare.tsx",
         "apps/workstation-superapp/src/components/qep/TeachingSession.tsx",
         "apps/workstation-superapp/src/components/org/LiveMeeting.tsx",
         "apps/workstation-superapp/src/components/live/useLiveRoom.ts")


def _got(r, code=200):
    assert r.status_code == code, (code, r.status_code, r.text[:400])
    return r.json()


def _same(a, b, real, fake):
    skip = {"date", "content-length", "x-request-id", "x-response-time", "server-timing"}
    hs = (lambda r: {k.lower(): v for k, v in r.headers.items() if k.lower() not in skip})
    return (a.status_code, a.text.replace(real, "X"), hs(a)) == (b.status_code, b.text.replace(fake, "X"), hs(b))


def _teaching_world(client, monkeypatch, tmp_path):
    """E the circle's educator, onboarded as its teacher; A, B learners of the circle (opted in); X a review account in
    no circle; P an ordinary adult (H28 and H15 closed). Every store of the round in this test's own folder."""
    from agentic_core.live import rooms
    from agentic_core.religious_domain import circle as ci
    from agentic_core.religious_domain import teachers as te
    from agentic_core.religious_domain import teaching_sessions as ts
    tag = uuid.uuid4().hex[:6]
    E, A, B, X, P = (f"g52{x}{tag}" for x in ("e", "a", "b", "x", "p"))
    H = _world(client, monkeypatch, tmp_path, tag, review=(E, A, B, X), plain=(P,))
    monkeypatch.setattr(ts, "_path", lambda: tmp_path / "qep_teaching_sessions.json")
    monkeypatch.setattr(ts, "_records_path", lambda: tmp_path / "qep_teaching_records.json")
    _w1729_owner_record("qep-optin-wording")
    for x in (A, B, X):
        _opt_in(client, H[x])
    assert ci.main(["name-educator", E, "--confirm", E]) == 0
    assert client.post("/api/v1/qep/circle", headers=H[E]).status_code == 200
    for x in (A, B):
        assert client.post("/api/v1/qep/circle/learners", json={"account": x}, headers=H[E]).status_code == 200
    assert te.main(["onboard", E, "--named-by", "the Owner", "--basis", "made up", "--confirm", E]) == 0
    for k in [k for k in rooms._ROOMS if k[0] == ts.DOMAIN]:
        rooms._ROOMS.pop(k, None)
    return (E, A, B, X, P), H, {n: f"id-{n}" for n in (E, A, B, X, P)}


def _session(client, H, E, kind, learners, title="Made-up session"):
    return _got(client.post("/api/v1/qep/teaching", headers=H[E], json={
        "kind": kind, "learners": list(learners), "starts_at": "2026-12-21T10:00Z", "minutes": 45, "title": title}))


def _leave_all(client, H, base, names):
    for n in names:
        client.post(f"{base}/live/leave", headers=H[n])


def _strings(rel):
    tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1916 (P6.8 clauses 1 and 3)
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1916_a_session_is_led_by_the_named_teacher_for_their_own_circle_held_and_never_with_a_child(
        client, monkeypatch, tmp_path):
    """W1916 (P6.8 clause 1).
    S1 only the circle's onboarded teacher schedules; one_to_one has one learner, group 2 to GROUP_CAP, each a learner
       of the teacher's own circle (X, in no circle, refused); a title in Arabic script refused; nothing written then;
    S2 a learner reads only their own sessions; X and an id naming nothing are answered alike (404);
    S3 the public (P) is answered by the circle's hold before anything; with H15 closed the session surfaces answer
       423 HELD, which says what opens them (H15's own row);
    S4 a learner joins only once the teacher is in; the room is browser to browser (no relay, no ICE server, host
       candidates only); a peer is opaque; the room's scope is the circle and its institution;
    S5 A CHILD'S ACCOUNT is refused (403) at the gate and never reaches a room; the core refuses a child in any room
       with one adult or with no recording (none is approved), a one-to-one included;
    S6 a teacher no longer onboarded leads nothing: the session is not joined; a cancelled session is kept and not
       joined; only the teacher cancels;
    S7 chat lines are typed by people in the room only: an AI's seat is refused, a person outside the room reads none;
       (G52 review 2, FU-2897, the Owner's standing ruling) a line in Arabic is the typist's own words: kept as typed,
       labelled with its author's role and "not verified", never presented as Qur'an text (no line says it is a verse
       or names a source); a verse is shown only by its id from the verified source."""
    from agentic_core import holds
    from agentic_core.auth import core as _core
    from agentic_core.live import captions, rooms
    from agentic_core.religious_domain import circle as ci
    from agentic_core.religious_domain import roles
    from agentic_core.religious_domain import teachers as te
    from agentic_core.religious_domain import teaching_sessions as ts
    (E, A, B, X, P), H, ID = _teaching_world(client, monkeypatch, tmp_path)
    store = tmp_path / "qep_teaching_sessions.json"
    #  S1
    assert client.post("/api/v1/qep/teaching", headers=H[A], json={
        "kind": "one_to_one", "learners": [B], "starts_at": "2026-12-21T10:00Z", "minutes": 45,
        "title": "t"}).json()["detail"] == ts.NOT_A_TEACHER
    for body, code in (({"kind": "one_to_one", "learners": [A, B]}, 422), ({"kind": "group", "learners": [A]}, 422),
                       ({"kind": "group", "learners": [A, X]}, 409), ({"kind": "one_to_one", "learners": [X]}, 409),
                       ({"kind": "one_to_one", "learners": [A], "title": "\u0628\u0633\u0645"}, 422),
                       ({"kind": "one_to_one", "learners": [A], "starts_at": "tomorrow"}, 422),
                       ({"kind": "one_to_one", "learners": [A], "minutes": 500}, 422)):
        full = {"starts_at": "2026-12-21T10:00Z", "minutes": 45, "title": "Made-up", **body}
        r = client.post("/api/v1/qep/teaching", headers=H[E], json=full)
        assert r.status_code == code, (body, r.status_code, r.text[:200])
    assert not store.exists()
    one = _session(client, H, E, "one_to_one", [A])
    grp = _session(client, H, E, "group", [A, B])
    assert one["kind"] == "one_to_one" and one["you"] == "teacher" and grp["learners"] == 2
    #  S2
    assert {s["id"] for s in _got(client.get("/api/v1/qep/teaching", headers=H[B]))["sessions"]} == {grp["id"]}
    assert _got(client.get("/api/v1/qep/teaching", headers=H[X]))["sessions"] == []
    for path in ("", "/live", "/live/join", "/records", "/live/board", "/live/screen", "/live/lines"):
        verb = "post" if path.endswith("join") else "get"
        a = getattr(client, verb)(f"/api/v1/qep/teaching/{one['id']}{path}", headers=H[B])
        b = getattr(client, verb)(f"/api/v1/qep/teaching/{NONE_ID}{path}", headers=H[B])
        assert a.status_code == 404 and _same(a, b, one["id"], NONE_ID), (path, a.text[:200], b.text[:200])
    #  S3
    r = client.get("/api/v1/qep/teaching", headers=H[P])
    assert r.status_code == 423 and r.json()["detail"] == ci.HELD
    real = holds.is_open
    monkeypatch.setattr(holds, "is_open", lambda h, u: False if h == "H15" else real(h, u))
    for verb, path in (("get", ""), ("post", "/live/join"), ("get", "/records"), ("get", "/live/board")):
        r = getattr(client, verb)(f"/api/v1/qep/teaching/{one['id']}{path}", headers=H[E])
        assert (r.status_code, r.json()["detail"]) == (423, ts.HELD), (path, r.text[:200])
    monkeypatch.setattr(holds, "is_open", real)
    st = _got(client.get("/api/v1/qep/teaching", headers=H[A]))["held"]
    assert st["held"] is True and st["hold"] == "H15" and st["opens_when"] == holds.row("H15")["opens_to_the_public_when"]
    #  S4
    tb = f"/api/v1/qep/teaching/{one['id']}"
    try:
        r = client.post(f"{tb}/live/join", headers=H[A])
        assert (r.status_code, r.json()["detail"]) == (409, ts.TEACHER_FIRST)
        je = _got(client.post(f"{tb}/live/join", headers=H[E]))
        assert je["relay"] == rooms.RELAY_EMPTY and je["ice_servers"] == [] and je["host_candidates_only"] is True
        assert je["peer_id"].startswith("pe-") and ID[E] not in json.dumps(je) and E not in json.dumps(je)
        ja = _got(client.post(f"{tb}/live/join", headers=H[A]))
        assert ja["peers"] == [je["peer_id"]] and ja["you"] == "learner"
        assert rooms.scope_of(ts.key(one["id"])).startswith(f"circle:{one['circle_id']}|institution:")
        _got(client.post(f"{tb}/live/signal", headers=H[E], json={"to_peer": ja["peer_id"], "kind": "candidate",
                                                                   "payload": HOST}))
        r = client.post(f"{tb}/live/signal", headers=H[E], json={"to_peer": ja["peer_id"], "kind": "candidate",
                                                                  "payload": SRFLX})
        assert r.status_code == 422 and "Only host candidates" in r.json()["detail"]
        assert _got(client.get(f"{tb}/live/signals", headers=H[A]))["signals"] == [
            {"from": je["peer_id"], "kind": "candidate", "payload": HOST}]
        #  S7
        line = _got(client.post(f"{tb}/live/lines", headers=H[A], json={"kind": "caption", "text": "Made-up words"}))
        assert line["label"] == captions.label("a learner") and line["by"] == ja["peer_id"]
        assert line["author_role"] == "a learner" and line["verified"] is False and A not in json.dumps(line)
        #  CHANGED ON PURPOSE (G52 review 2, FU-2897): Arabic that the typist writes as their own words is kept as typed,
        #  labelled by role and "not verified", never as Qur'an text
        ar = "\u0627\u0644\u062d\u0645\u062f"
        la = _got(client.post(f"{tb}/live/lines", headers=H[A], json={"kind": "chat", "text": ar}))
        assert la["text"] == ar and la["verified"] is False and la["author_role"] == "a learner", la
        assert "not verified" in la["label"] and "never Qur'an text" in la["label"], la
        assert set(la) == {"seq", "kind", "text", "by", "author_role", "verified", "label", "content_role"}, la
        assert la["content_role"] == "session_words" and "not scripture" in roles.ROLES["session_words"], la
        le = _got(client.post(f"{tb}/live/lines", headers=H[E], json={"kind": "caption", "text": ar}))
        assert le["label"] == captions.label("the teacher") and le["author_role"] == "the teacher", le
        assert not any(w in json.dumps({k: v for k, v in la.items() if k != "content_role"}).lower()
                       for w in ("verse", "ayah", "surah", "source", "scripture")), la
        rooms.join(ts.key(one["id"]), "made-up-ai-seat", kind="ai", scope=rooms.scope_of(ts.key(one["id"])))
        with pytest.raises(rooms.Refused) as e:
            captions.say(ts.key(one["id"]), "made-up-ai-seat", "caption", "machine words")
        assert (e.value.status, e.value.detail) == (403, captions.BY_PEOPLE)
        rooms.leave(ts.key(one["id"]), "made-up-ai-seat")
        got = _got(client.get(f"{tb}/live/lines", headers=H[E]))["lines"]
        assert [x["text"] for x in got] == ["Made-up words", ar, ar]
        assert all(x["verified"] is False and "not verified" in x["label"] for x in got), got
        #  S5 - the gate first; then the core, whatever reaches it
        real_child = _core.is_child_account
        monkeypatch.setattr(_core, "is_child_account", lambda u: isinstance(u, dict) and u.get("user_id") == ID[A])
        r = client.post(f"{tb}/live/join", headers=H[A])
        #  the child mode floor answers first, or the circle's own gate (CHILD_NEVER): never a room with a child
        assert r.status_code == 403 and "child's account" in r.json()["detail"], r.text[:200]
        assert ci.CHILD_NEVER.startswith("This is a child's account")
        monkeypatch.setattr(_core, "is_child_account", real_child)
    finally:
        _leave_all(client, H, tb, (A, E))
    for setup in ([("teacher", "person")], [("teacher", "person"), ("ai", "ai")],
                  [("teacher", "person"), ("adult-b", "person")]):
        k = ("test-g52-child", uuid.uuid4().hex)
        for acc, kind in setup:
            rooms.join(k, acc, kind=kind, scope="circle:c|institution:none")
        with pytest.raises(rooms.Refused) as e:
            rooms.join(k, "child-a", child=True, scope="circle:c|institution:none")
        assert (e.value.status, e.value.detail) == (403, rooms.SAFEGUARD), setup
        for acc, _ in setup:
            rooms.leave(k, acc)
    #  S6
    real_rec = te.record_of
    monkeypatch.setattr(te, "record_of", lambda u: None if u.get("username") == E else real_rec(u))
    r = client.post(f"/api/v1/qep/teaching/{grp['id']}/live/join", headers=H[A])
    assert (r.status_code, r.json()["detail"]) == (409, ts.NOT_VETTED)
    monkeypatch.setattr(te, "record_of", real_rec)
    assert client.post(f"/api/v1/qep/teaching/{grp['id']}/cancel", headers=H[A]).status_code == 403
    assert _got(client.post(f"/api/v1/qep/teaching/{grp['id']}/cancel", headers=H[E]))["state"] == "cancelled"
    r = client.post(f"/api/v1/qep/teaching/{grp['id']}/live/join", headers=H[E])
    assert (r.status_code, r.json()["detail"]) == (409, ts.CANCELLED)
    assert {s["id"] for s in json.loads(store.read_text(encoding="utf-8"))["sessions"]} == {one["id"], grp["id"]}


def test_w1916_recordings_and_transcription_are_held_for_everyone_made_up_never_fed_to_a_model_and_erased(
        client, monkeypatch, tmp_path):
    """W1916 (P6.8 clause 3; X16).
    R1 capture and transcription (X16's live transcription) answer 423 CAPTURE_SAID to every account, the teacher's and
       a learner's review accounts included; nothing is written;
    R2 the store is filled only by the Owner's command with made-up items, each synthetic, its expiry the register's;
       an import of a real recording is refused and nothing written; another session's people read none;
    R3 nothing of the round imports or calls a model, a transcription engine or a speech recogniser;
    R4 the erasure goes through the one journal's hook rows: a learner's items and seat out, a teacher's session kept,
       cancelled, shown with "an erased account"; the retention register's rows exist."""
    from agentic_core.auth import erase_person
    from agentic_core.religious_domain import teaching_sessions as ts
    (E, A, B, X, P), H, ID = _teaching_world(client, monkeypatch, tmp_path)
    one = _session(client, H, E, "one_to_one", [A])
    tb = f"/api/v1/qep/teaching/{one['id']}"
    recs = tmp_path / "qep_teaching_records.json"
    #  R1
    for who in (E, A):
        for path in ("capture", "transcribe"):
            r = client.post(f"{tb}/records/{path}", headers=H[who])
            assert (r.status_code, r.json()["detail"]) == (423, ts.CAPTURE_SAID), (who, path, r.text[:200])
    assert not recs.exists()
    #  R2
    assert ts.main(["seed", one["id"]]) == 0
    items = _got(client.get(f"{tb}/records", headers=H[A]))["items"]
    assert {i["kind"] for i in items} == {"recording", "transcript"} and all(i["synthetic"] for i in items)
    assert all("not decided: the Owner's" in i["expiry"]["policy"] for i in items)
    assert {i["participant_label"] for i in items} == {"the teacher", "learner 1"}
    before = recs.read_bytes()
    fake = tmp_path / "made_up.wav"
    fake.write_bytes(b"RIFF\x00\x00\x00\x00WAVEfmt ")
    assert ts.main(["import", str(fake)]) == 1 and recs.read_bytes() == before
    assert client.get(f"{tb}/records", headers=H[B]).status_code == 404
    #  R3
    banned = re.compile(r"agentic_core\.ai|gateway|whisper|speech_recognition|vosk|transcri(be|ption)_engine|openai|"
                        r"anthropic")
    for rel in LIVE_FILES:
        tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
        mods = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        mods += [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
        assert not [m for m in mods if banned.search(m)], (rel, mods)
    #  R4
    rows = {k: v for k, v in erase_person.HOOKS.items() if "teaching_sessions" in v[2]}
    assert set(rows) == {"qep_teaching_sessions.json", "qep_teaching_records.json"}, rows
    assert ts.erase_records_hook(A, {"user_id": ID[A]}) == 2
    assert ts.erase_hook(A, {"user_id": ID[A]}) == 1
    doc = json.loads((tmp_path / "qep_teaching_sessions.json").read_text(encoding="utf-8"))
    assert ID[A] not in json.dumps(doc) and ID[A] not in recs.read_text(encoding="utf-8")
    ts.erase_hook(E, {"user_id": ID[E]})
    s = json.loads((tmp_path / "qep_teaching_sessions.json").read_text(encoding="utf-8"))["sessions"][0]
    assert s["id"] == one["id"] and s["state"] == "cancelled" and s["teacher"] is None
    assert ts.shown(s, {"username": "x", "user_id": "y"})["teacher"] == "an erased account"
    reg = json.loads((ROOT / "docs/RETENTION_REGISTER.json").read_text(encoding="utf-8"))
    names = {r["store"] for r in reg["stores"]}
    assert {"qep_teaching_sessions.json", "qep_teaching_records.json"} <= names


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1917 (P6.8 clause 2)
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1917_screen_share_whiteboard_materials_and_breakouts_stay_inside_the_sessions_scope(
        client, monkeypatch, tmp_path):
    """W1917 (P6.8 clause 2).
    W1 screen share: one at a time, only by someone in the room, stopped by its sharer or when they leave;
    W2 the whiteboard: strokes and text checked field by field, a text (Arabic too: FU-2897) labelled with its
       writer's role and "not verified", read by the room's people only (X
       answered as for no session), a new page by the teacher only;
    W3 shared materials: a passage id or an assignment of the session's own circle; another circle's assignment and
       anything else answered as none;
    W4 breakouts: the teacher's, in a group session only; a person joins only their own; a room never mixes scopes
       (circles or institutions), its breakouts neither; the children's safeguard holds in every group;
    W5 the census of hosts: no outside address in the live core, the teaching module, its routes or the pages; the
       pages make every peer connection with no ICE servers and pass host candidates only."""
    from agentic_core.live import breakout, rooms, screen, whiteboard
    from agentic_core.religious_domain import circle as ci
    from agentic_core.religious_domain import teaching_sessions as ts
    (E, A, B, X, P), H, ID = _teaching_world(client, monkeypatch, tmp_path)
    grp = _session(client, H, E, "group", [A, B])
    one = _session(client, H, E, "one_to_one", [A])
    tb = f"/api/v1/qep/teaching/{grp['id']}"
    try:
        _got(client.post(f"{tb}/live/join", headers=H[E]))
        ja = _got(client.post(f"{tb}/live/join", headers=H[A]))
        jb = _got(client.post(f"{tb}/live/join", headers=H[B]))
        #  W1
        s = _got(client.post(f"{tb}/live/screen/start", headers=H[A]))
        assert s["sharing"] == ja["peer_id"] and s["yours"] and s["ice_servers"] == [] and s["said"] == screen.SAID
        r = client.post(f"{tb}/live/screen/start", headers=H[B])
        assert (r.status_code, r.json()["detail"]) == (409, screen.ONE_AT_A_TIME)
        assert client.post(f"{tb}/live/screen/stop", headers=H[B]).status_code == 409
        assert _got(client.get(f"{tb}/live/screen", headers=H[B]))["sharing"] == ja["peer_id"]
        _got(client.post(f"{tb}/live/leave", headers=H[A]))
        assert _got(client.get(f"{tb}/live/screen", headers=H[B]))["sharing"] is None
        ja = _got(client.post(f"{tb}/live/join", headers=H[A]))
        #  W2
        d = _got(client.post(f"{tb}/live/board", headers=H[A], json={"item": {
            "kind": "stroke", "points": [[0.1, 0.1], [0.5, 0.5]], "colour": "accent", "width": 3}}))
        assert d["drawn"] and d["page"] == 1
        for bad in ({"kind": "stroke", "points": [[0.1, 2.0], [0.5, 0.5]]}, {"kind": "stroke", "points": [[0.1, 0.1]]},
                    {"kind": "text", "text": "x", "at": [0.1, 0.1], "url": "made-up"}, {"kind": "image"},
                    {"kind": "text", "text": "line\nbreak", "at": [0.2, 0.2]}):
            r = client.post(f"{tb}/live/board", headers=H[A], json={"item": bad})
            assert (r.status_code, r.json()["detail"]) == (422, whiteboard.BAD_ITEM), bad
        #  CHANGED ON PURPOSE (G52 review 2, FU-2897): a whiteboard text in Arabic is kept, labelled, not verified
        _got(client.post(f"{tb}/live/board", headers=H[A], json={"item": {"kind": "text", "text": "\u0642\u0644",
                                                                           "at": [0.2, 0.2]}}))
        _got(client.post(f"{tb}/live/board", headers=H[B], json={"item": {"kind": "text", "text": "Made-up note",
                                                                           "at": [0.2, 0.2]}}))
        page = _got(client.get(f"{tb}/live/board", headers=H[E]))
        assert [i["kind"] for i in page["items"]] == ["stroke", "text", "text"] and ID[B] not in json.dumps(page)
        notes = [i for i in page["items"] if i["kind"] == "text"]
        assert [(i["text"], i["author_role"], i["verified"]) for i in notes] == [
            ("\u0642\u0644", "a learner", False), ("Made-up note", "a learner", False)], notes
        assert all(i["label"] == whiteboard.captions.label("a learner") for i in notes), notes
        a = client.get(f"{tb}/live/board", headers=H[X])
        b = client.get(f"/api/v1/qep/teaching/{NONE_ID}/live/board", headers=H[X])
        assert a.status_code == 404 and _same(a, b, grp["id"], NONE_ID)
        assert client.post(f"{tb}/live/board/page", headers=H[A]).status_code == 403
        assert _got(client.post(f"{tb}/live/board/page", headers=H[E]))["page"] == 2
        assert _got(client.get(f"{tb}/live/board", headers=H[A]))["items"] == []
        #  W3
        m = _got(client.post(f"{tb}/live/materials", headers=H[E], json={"kind": "passage", "ref": "2:255"}))
        assert m["shown_from"] == "/api/v1/qep/ayah/2/255" and "text" not in m
        for bad in ({"kind": "passage", "ref": "115:1"}, {"kind": "assignment", "ref": "a-made-up"},
                    {"kind": "link", "ref": "made-up"}):
            r = client.post(f"{tb}/live/materials", headers=H[E], json=bad)
            assert (r.status_code, r.json()["detail"]) == (404, ts.NOT_MATERIAL), bad
        assert client.post(f"{tb}/live/materials", headers=H[A], json={"kind": "passage", "ref": "1:1"}).status_code == 403
        assert [x["ref"] for x in _got(client.get(f"{tb}/live/materials", headers=H[B]))["materials"]] == ["2:255"]
        #  W4
        assert client.post(f"{tb}/live/breakouts", headers=H[A], json={"groups": [[ja["peer_id"]]]}).status_code == 403
        r = client.post(f"{tb}/live/breakouts", headers=H[E], json={"groups": [[ja["peer_id"]], [ja["peer_id"]]]})
        assert (r.status_code, r.json()["detail"]) == (422, breakout.BAD_SPLIT)
        sp = _got(client.post(f"{tb}/live/breakouts", headers=H[E], json={"groups": [[ja["peer_id"]], [jb["peer_id"]]]}))
        assert len(sp["breakouts"]) == 2
        mine = _got(client.get(f"{tb}/live/breakouts", headers=H[A]))
        assert mine["breakout_id"] in {x["breakout_id"] for x in sp["breakouts"]}
        r = client.post(f"{tb}/live/join?room=breakout", headers=H[E])
        assert (r.status_code, r.json()["detail"]) == (404, breakout.NOT_PUT)
        jab = _got(client.post(f"{tb}/live/join?room=breakout", headers=H[A]))
        assert jab["peers"] == [] and jab["ice_servers"] == []
        bk = breakout.assigned(ts.key(grp["id"]), ID[A])
        assert rooms.scope_of(bk) == rooms.scope_of(ts.key(grp["id"]))
        with pytest.raises(rooms.Refused) as e:
            rooms.join(ts.key(grp["id"]), "made-up-other-circle", scope="circle:c-other|institution:none")
        assert (e.value.status, e.value.detail) == (403, rooms.MIXED)
        with pytest.raises(rooms.Refused) as e:
            rooms.join(bk, "made-up-other-institution", scope=f"circle:{grp['circle_id']}|institution:in-other")
        assert (e.value.status, e.value.detail) == (403, rooms.MIXED)
        _got(client.post(f"{tb}/live/board?room=breakout", headers=H[A], json={"item": {
            "kind": "text", "text": "In the breakout", "at": [0.3, 0.3]}}))
        assert [i.get("text") for i in _got(client.get(f"{tb}/live/board", headers=H[E]))["items"]] == []
        _got(client.post(f"{tb}/live/leave?room=breakout", headers=H[A]))
        _got(client.post(f"{tb}/live/breakouts/end", headers=H[E]))
        r = client.post(f"/api/v1/qep/teaching/{one['id']}/live/breakouts", headers=H[E], json={"groups": [[]]})
        assert r.status_code in (403, 404, 422)
        #  the core's split refuses a group mixing scopes and a group leaving a child with one adult
        k = ("test-g52-split", uuid.uuid4().hex)
        rooms.join(k, "lead", scope="circle:c1|institution:none")
        p2 = rooms.join(k, "adult-2", scope="circle:c1|institution:none")["peer_id"]
        rooms._ROOMS[k]["peers"]["pe-planted"] = {"account": "planted", "kind": "person", "child": False,
                                                  "scope": "circle:c2|institution:none"}
        with pytest.raises(rooms.Refused) as e:
            breakout.split(k, "lead", [[p2, "pe-planted"]])
        assert (e.value.status, e.value.detail) == (403, breakout.MIXED)
        rooms._ROOMS[k]["peers"]["pe-planted"].update({"child": True, "scope": "circle:c1|institution:none"})
        with pytest.raises(rooms.Refused) as e:
            breakout.split(k, "lead", [[p2, "pe-planted"]])
        assert (e.value.status, e.value.detail) == (403, rooms.SAFEGUARD)
        rooms._ROOMS.pop(k, None)
    finally:
        _leave_all(client, H, tb, (A, B, E))
    #  W5 - the census of hosts
    outside = re.compile(r"https?://|wss?://|\bstuns?:[^\s(]|\bturns?:[^\s(]")
    for rel in LIVE_FILES:
        for s in _strings(rel):
            assert not outside.search(s), (rel, s[:120])
    for rel in PAGES:
        src = (ROOT / rel).read_text(encoding="utf-8")
        assert not re.search(r"https?://|wss?://|stun\.|turn\.", src), rel
    ss = (ROOT / PAGES[1]).read_text(encoding="utf-8")
    assert "getDisplayMedia" in ss and "new RTCPeerConnection" not in ss
    hook = (ROOT / PAGES[4]).read_text(encoding="utf-8")
    assert "new RTCPeerConnection({ iceServers: [] })" in hook and "hostOnly(ev.candidate.candidate)" in hook
    ts_page = (ROOT / PAGES[2]).read_text(encoding="utf-8")
    assert "useLiveRoom" in ts_page and not re.search(r"getUserMedia|RTCPeerConnection|MediaRecorder", ts_page)
    for rel in (PAGES[3], PAGES[4]):
        src = (ROOT / rel).read_text(encoding="utf-8")
        if "RTCPeerConnection(" in src:
            assert src.count("new RTCPeerConnection(") == src.count("new RTCPeerConnection({ iceServers: [] })"), rel
            assert "hostOnly(ev.candidate.candidate)" in src, rel
    assert rooms.ICE_SERVERS == []


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  FU-2718 - the organisation's meeting reuses the screen share and whiteboard
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_fu2718_an_organisation_meeting_reuses_the_one_screen_share_and_whiteboard_behind_its_own_gate(
        client, monkeypatch, tmp_path):
    """FU-2718. M1 one implementation: share_routes.mount is called once by api/org.py and once by api/qep_teaching.py,
    no other module defines screen or board routes, and the meeting page renders W1917's own components; M2 an invitee
    draws and reads the meeting's board and shares a screen; a member not invited and another entity's owner are
    answered as for no meeting; M3 with H15 closed the routes answer the meeting's 423; M4 the meeting's room carries
    its entity's scope: a join from another entity is refused (rooms.MIXED)."""
    from fastapi.routing import APIRoute
    from agentic_core import holds
    from agentic_core.api import org as org_api
    from agentic_core.app_mvp import app as _app
    from agentic_core.live import rooms
    from agentic_core.org import live_meetings
    from test_g17_org import NONE_MEETING, _done
    from test_g17_org import _world as _org_world
    #  M1
    mounts = []
    for p in (ROOT / "agentic_core").rglob("*.py"):
        t = p.read_text(encoding="utf-8", errors="replace")
        if re.search(r"\b(share_routes|_share|_share_routes)\.mount\(", t):
            mounts.append(p.relative_to(ROOT).as_posix())
    assert sorted(mounts) == ["agentic_core/api/org.py", "agentic_core/api/qep_teaching.py"], mounts
    shared = [r for r in _app.routes if isinstance(r, APIRoute) and re.search(r"/live/(board|screen)", r.path)]
    assert {r.endpoint.__module__ for r in shared} == {"agentic_core.live.share_routes"}, shared
    assert len(shared) == 12
    page = (ROOT / "apps/workstation-superapp/src/components/org/LiveMeeting.tsx").read_text(encoding="utf-8")
    assert "from '../live/Whiteboard'" in page and "from '../live/ScreenShare'" in page
    assert "<Whiteboard" in page and "<ScreenShare" in page and "not built yet" not in page
    W = _org_world(client, monkeypatch, tmp_path, "g52m")
    H, ea = W["H"], W["ea"]
    mb = f"/api/v1/org/{ea}/meetings"
    try:
        mt = _got(client.post(mb, headers=H["ann"], json={"title": "Made-up call", "starts_at": "2026-12-20T10:00Z",
                                                          "invitees": ["dir_finance"]}))["meeting_id"]
        lb = f"{mb}/{mt}/live"
        _got(client.post(f"{lb}/join", headers=H["ann"]))
        jb = _got(client.post(f"{lb}/join", headers=H["bo"]))
        #  M2
        _got(client.post(f"{lb}/board", headers=H["bo"], json={"item": {"kind": "text", "text": "Made-up point",
                                                                         "at": [0.5, 0.5]}}))
        assert [i["text"] for i in _got(client.get(f"{lb}/board", headers=H["ann"]))["items"]] == ["Made-up point"]
        assert _got(client.post(f"{lb}/screen/start", headers=H["bo"]))["sharing"] == jb["peer_id"]
        assert client.post(f"{lb}/board/page", headers=H["bo"]).status_code == 403
        assert _got(client.post(f"{lb}/board/page", headers=H["ann"]))["page"] == 2
        none = f"vsb-g52-none-{uuid.uuid4().hex[:8]}"
        for who in ("q", "r"):
            for verb, path in (("get", "board"), ("get", "screen"), ("post", "screen/start")):
                a = getattr(client, verb)(f"{lb}/{path}", headers=H[who])
                fake = f"{mb}/{NONE_MEETING}/live" if who == "q" else f"/api/v1/org/{none}/meetings/{NONE_MEETING}/live"
                b = getattr(client, verb)(f"{fake}/{path}", headers=H[who])
                real, made = (mt, NONE_MEETING) if who == "q" else (ea, none)
                assert a.status_code == 404 and _same(a, b, real, made), (who, path, a.text[:200], b.text[:200])
        #  M3
        real_open = holds.is_open
        monkeypatch.setattr(holds, "is_open", lambda h, u: False if h == "H15" else real_open(h, u))
        r = client.get(f"{lb}/board", headers=H["ann"])
        assert (r.status_code, r.json()["detail"]) == (423, org_api.HELD_LIVE)
        monkeypatch.setattr(holds, "is_open", real_open)
        #  M4
        assert rooms.scope_of(live_meetings.key(ea, mt)) == live_meetings.scope(ea)
        with pytest.raises(rooms.Refused) as e:
            rooms.join(live_meetings.key(ea, mt), "made-up-other", scope=live_meetings.scope("vsb-other"))
        assert e.value.detail == rooms.MIXED
        assert "not built yet" not in live_meetings.SCREEN_SHARE
    finally:
        for who in ("ann", "bo"):
            client.post(f"{mb}/{mt}/live/leave", headers=H[who])
        _done(W)


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  the round's registers
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g52_registers_say_what_was_built_and_what_stays_held():
    """H15's row names its second site (the teaching routes) and stays held; the process memory names every live part;
    the retention register lists both stores; an erased person leaves every part of a room; the five switches are
    untouched in the round's files; its new files are LF and UTF-8; FU-2828 and FU-2718 are closed."""
    from agentic_core import holds, retention
    from agentic_core.live import captions, rooms, whiteboard
    h15 = holds.row("H15")
    assert h15["built"] is True and h15["released_on"] is None and holds.stays_held(h15)
    assert "agentic_core/api/qep_teaching.py" in h15["site"]["asked_by"] and "P6.8" in h15["built_by"]
    src = (ROOT / "agentic_core/religious_domain/teaching_sessions.py").read_text(encoding="utf-8")
    assert 'holds.is_open("H15", u)' in src
    for name in ("rooms.py:_ROOMS", "screen.py:_SHARING", "whiteboard.py:_BOARDS", "captions.py:_LINES",
                 "breakout.py:_SPLITS"):
        assert f"agentic_core/live/{name}" in retention.PROCESS_MEMORY, name
    #  an erased person's own lines and drawings leave with them; the room's others keep theirs
    k = ("test-g52-forget", uuid.uuid4().hex)
    rooms.join(k, "made-up-a", scope="s")
    rooms.join(k, "made-up-b", scope="s")
    captions.say(k, "made-up-a", "chat", "a's line")
    captions.say(k, "made-up-b", "chat", "b's line")
    whiteboard.draw(k, "made-up-a", {"kind": "text", "text": "a's note", "at": [0.1, 0.1]})
    assert rooms.forget("made-up-a") == 1
    assert [x["text"] for x in captions.read(k, "made-up-b")["lines"]] == ["b's line"]
    assert whiteboard.read(k, "made-up-b")["items"] == []
    rooms.leave(k, "made-up-b")
    assert k not in captions._LINES and k not in whiteboard._BOARDS
    fu = json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))
    rows = {r["id"]: r for r in fu["items"]}
    for rid in ("FU-2828", "FU-2718"):
        assert rows[rid]["status"] == "done", rid
    files = list(LIVE_FILES[1:]) + ["integration_tests/test_g52_live_teaching.py"] + list(PAGES[:3]) + [PAGES[4]]
    for rel in files:
        raw = (ROOT / rel).read_bytes()
        raw.decode("utf-8")
        assert b"\r\n" not in raw, rel
        for sw in FIVE:
            assert not re.search(sw.encode() + rb"\s*=\s*['\"]?(1|true|on|yes)", raw, re.I), (rel, sw)


def test_g52_review1_standing_is_asked_on_every_call_in_the_room_and_breakouts_end_with_their_split(
        client, monkeypatch, tmp_path):
    """Review 1 (G52, security).
    V1 a teacher no longer onboarded, once in the room, leads nothing more (a new page, a material, a split, a line):
       the standing is asked on every in-room call, not only at the join; leaving is still never refused;
    V2 a cancelled session's room carries nothing more (a learner's line, the board); a learner whose opt-in was
       withdrawn reads and sends nothing more;
    V3 a split's breakout rooms end with it: when the teacher ends it, when the parent room closes and when a new
       split replaces it (their people out, their typed lines and board gone)."""
    from agentic_core.live import breakout, captions, rooms, whiteboard
    from agentic_core.religious_domain import circle as ci
    from agentic_core.religious_domain import teachers as te
    from agentic_core.religious_domain import teaching_sessions as ts
    (E, A, B, X, P), H, ID = _teaching_world(client, monkeypatch, tmp_path)
    grp = _session(client, H, E, "group", [A, B])
    tb = f"/api/v1/qep/teaching/{grp['id']}"
    k = ts.key(grp["id"])
    try:
        #  V3
        _got(client.post(f"{tb}/live/join", headers=H[E]))
        ja = _got(client.post(f"{tb}/live/join", headers=H[A]))
        jb = _got(client.post(f"{tb}/live/join", headers=H[B]))
        for ending in ("end", "resplit", "close"):
            sp = _got(client.post(f"{tb}/live/breakouts", headers=H[E],
                                  json={"groups": [[ja["peer_id"], jb["peer_id"]]]}))
            bk = breakout.room_key(k, sp["breakouts"][0]["breakout_id"])
            _got(client.post(f"{tb}/live/join?room=breakout", headers=H[A]))
            _got(client.post(f"{tb}/live/lines?room=breakout", headers=H[A], json={"kind": "chat", "text": "Made up"}))
            _got(client.post(f"{tb}/live/board?room=breakout", headers=H[A], json={"item": {
                "kind": "text", "text": "Made up", "at": [0.1, 0.1]}}))
            assert bk in rooms._ROOMS and bk in captions._LINES and bk in whiteboard._BOARDS
            if ending == "end":
                _got(client.post(f"{tb}/live/breakouts/end", headers=H[E]))
            elif ending == "resplit":
                _got(client.post(f"{tb}/live/breakouts", headers=H[E], json={"groups": [[ja["peer_id"]]]}))
            else:
                for n in (E, A, B):
                    _got(client.post(f"{tb}/live/leave", headers=H[n]))
            assert bk not in rooms._ROOMS and bk not in captions._LINES and bk not in whiteboard._BOARDS, ending
            if ending == "resplit":
                _got(client.post(f"{tb}/live/breakouts/end", headers=H[E]))
        #  V1
        _got(client.post(f"{tb}/live/join", headers=H[E]))
        ja = _got(client.post(f"{tb}/live/join", headers=H[A]))
        jb = _got(client.post(f"{tb}/live/join", headers=H[B]))
        real = te.record_of
        monkeypatch.setattr(te, "record_of", lambda u: None if u.get("username") == E else real(u))
        for verb, path, body in (("post", "/live/board/page", None),
                                 ("post", "/live/materials", {"kind": "passage", "ref": "1:1"}),
                                 ("post", "/live/breakouts", {"groups": [[ja["peer_id"]], [jb["peer_id"]]]}),
                                 ("post", "/live/lines", {"kind": "chat", "text": "Made up"}),
                                 ("post", "/live/board", {"item": {"kind": "text", "text": "Made up", "at": [0, 0]}}),
                                 ("post", "/live/screen/start", None)):
            for n in (E, A):
                r = getattr(client, verb)(f"{tb}{path}", headers=H[n], **({"json": body} if body else {}))
                assert (r.status_code, r.json()["detail"]) == (409, ts.NOT_VETTED), (n, path, r.text[:200])
        monkeypatch.setattr(te, "record_of", real)
        #  V2
        real_nw = ci._not_withdrawn
        monkeypatch.setattr(ci, "_not_withdrawn", lambda name: name != B and real_nw(name))
        for path in ("/live/lines", "/live/board", "/live/signals"):
            r = client.get(f"{tb}{path}", headers=H[B])
            assert (r.status_code, r.json()["detail"]) == (409, ts.LEFT_CIRCLE), path
        assert _got(client.post(f"{tb}/live/leave", headers=H[B]))["left"] is True
        monkeypatch.setattr(ci, "_not_withdrawn", real_nw)
        _got(client.post(f"{tb}/cancel", headers=H[E]))
        for path in ("/live/lines", "/live/board"):
            r = client.get(f"{tb}{path}", headers=H[A])
            assert (r.status_code, r.json()["detail"]) == (409, ts.CANCELLED), path
        assert _got(client.post(f"{tb}/live/leave", headers=H[A]))["left"] is True
    finally:
        for kk in [kk for kk in rooms._ROOMS if kk[0] == ts.DOMAIN]:
            rooms.close(kk)
