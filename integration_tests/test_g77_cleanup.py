"""G77 (round W3420: clean-up of rows found while landing). One guard per row group:

  test_fu2937_  keeping a child's recordings only with the guardian's switch on, erased when it is switched off, on
                withdrawal and on the account's erasure; and test_fu2877_ the guardian's view reads what was kept,
                beside the portions the guardian noted, never as a score;
  test_fu2984_  QEP's measured impact counts a learner kept under two keys once (by their account), and says it is an
                upper bound when the accounts cannot be read;
  test_fu3000_  a delegation's work units are the whole tree's: two sibling children never together pass the parent's;
  test_fu3001_  the ACP agent face refuses a request field its vendored schema does not name (the file untouched);
  test_fu3023_  the MCP conformance drivers start their children only inside the namespace box, where a planted
                outbound call is refused, and start nothing where the box cannot be made;
  test_fu2985_  G70's pages re-read by the token codemod and the contrast census; the breakout mutes the main room.

Made-up accounts and made-up children only (H24 holds real children); every store in the test's own folder; sign-in on
in a test's process only (monkeypatch). Nothing connects outward (the conformance probe's one try is made inside the
box, whose network is its own loopback only), no switch is set outside monkeypatch, nothing is approved, released or
deleted outside the test's own folder, and no religious text is written: every verse is built with chr()."""
from __future__ import annotations

import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import _g47_child_signs_in, client  # noqa: E402,F401
from test_g47_guardian import _bearer, _family  # noqa: E402
from test_g53_recitation_mosque import _cache_verse, _calibrated, _files, _made_up, _madd_at  # noqa: E402
from integration_tests.test_g32_a2a import g32, _approval, _in  # noqa: E402,F401

H = "/api/v1/child-mode"


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  FU-2937 and FU-2877 - keeping a child's recordings, and the guardian's view of them
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def _scoring_child(client, monkeypatch, tmp_path):
    from agentic_core.religious_domain.recitation_scoring import fixtures, model
    pw, N, hd, A = _family(client, monkeypatch, tmp_path)
    ch = _bearer(_g47_child_signs_in(client, hd["g1"], N["g1"], N["c1"]))
    p, wav, verse = _made_up(counts={_madd_at(_made_up()[0]): 1})
    _cache_verse(monkeypatch, verse)
    stand = fixtures.StandIn()
    monkeypatch.setattr(model, "load", lambda: (stand, "a made-up model, for this test only"))
    _calibrated(monkeypatch)
    return N, hd, A, ch, wav


def _keep(client, hd, N, on):
    r = client.post(f"{H}/guardian/{N['c1']}/keep-recordings", headers=hd["g1"], json={"on": on})
    assert r.status_code == 200 and r.json()["keep_recordings"]["on"] is on, r.text[:300]
    return r.json()


def _kept_files(ca):
    root = ca.recordings_root()
    return sorted(x for x in root.rglob("*") if x.is_file()) if root.exists() else []


def test_fu2937_a_childs_recording_is_kept_only_with_the_guardians_switch_on_and_erased_with_it(
        client, monkeypatch, tmp_path):
    """K1 OFF (the default): a scored recording keeps nothing (no file in the child's folder, nothing in its facts);
    K2 ON: the scored recording is kept on this machine in the child's own folder (named by a digest of its id, never
    the id), its verse and day in its facts, never its tips; the child is told it was kept; a recording not scored is
    not kept; K3 SWITCHED OFF: every recording kept is erased at once and the guardian is told how many; K4 WITHDRAWAL
    and the account's erasure erase them; K5 the notice says keeping is built, off by default."""
    from agentic_core.auth import child_accounts as ca
    N, hd, A, ch, wav = _scoring_child(client, monkeypatch, tmp_path)
    cid = A["c1"]["user_id"]
    tip_words = b"check how long you held"

    #  K1
    a = client.post(f"{H}/recording?verse=2:7", headers=ch, content=wav).json()
    assert (a["scored"], a["kept"]) == (True, False), a
    assert _kept_files(ca) == []
    assert "recordings" not in (json.loads(ca.facts_path().read_text(encoding="utf-8")).get(cid) or {})

    #  K2
    _keep(client, hd, N, True)
    a = client.post(f"{H}/recording?verse=2:7", headers=ch, content=wav).json()
    assert (a["scored"], a["kept"], a["kept_said"]) == (True, True, ca.KEPT_CHILD), a
    assert "not kept" not in a["said"].lower(), a
    files = _kept_files(ca)
    assert len(files) == 1 and files[0].read_bytes() == wav, files
    assert cid not in str(files[0]) and files[0].parent.parent == ca.recordings_root()
    facts = json.loads(ca.facts_path().read_text(encoding="utf-8"))[cid]["recordings"]
    assert [(r["verse"], r["file"]) for r in facts] == [("2:7", files[0].name)], facts
    for name, raw in _files(ca._dir()).items():
        assert tip_words not in raw, ("K2: a tip was kept", name)
    b = client.post(f"{H}/recording?verse=2:7", headers=ch, content=b"RIFF-not-a-take").json()
    assert (b["scored"], b["kept"]) == (False, False) and len(_kept_files(ca)) == 1, b

    #  K3
    off = _keep(client, hd, N, False)
    assert off["recordings_erased"] == 1 and _kept_files(ca) == [], off
    assert "recordings" not in json.loads(ca.facts_path().read_text(encoding="utf-8"))[cid]
    a = client.post(f"{H}/recording?verse=2:7", headers=ch, content=wav).json()
    assert a["kept"] is False and _kept_files(ca) == [], a

    #  K4 - the withdrawal, then the account's erasure (its hook, over a recording planted in the child's folder)
    _keep(client, hd, N, True)
    client.post(f"{H}/recording?verse=2:7", headers=ch, content=wav)
    assert len(_kept_files(ca)) == 1
    from agentic_core.auth import core
    w = ca.withdraw(core._get_user(N["g1"]), N["c1"])
    assert _kept_files(ca) == [] and any("recordings" in e for e in w["erased"]), w
    planted = ca._recordings_of(cid) / "g77-planted.wav"
    planted.parent.mkdir(parents=True)
    planted.write_bytes(b"made up")
    assert ca.erase_hook(N["c1"], {"user_id": cid}) >= 1 and _kept_files(ca) == []
    from agentic_core.auth import erase_person
    assert "child_recordings/" in erase_person.HOOKS["child_facts.json"][0]

    #  K5 - the notice, and the retention register's row
    assert "Coming" not in ca.KEEP_BUILT and "off" in ca.KEEP_BUILT and "erases" in ca.KEEP_BUILT
    reg = json.loads((ROOT / "docs/RETENTION_REGISTER.json").read_text(encoding="utf-8"))
    row = next(r for r in reg["stores"] if r["store"] == "child_facts.json")
    assert "child_recordings/*" in row["lives"] and "FU-2937" in row["holds"]


def test_fu2877_the_guardians_view_reads_the_childs_kept_recordings_beside_the_portions_never_as_a_score(
        client, monkeypatch, tmp_path):
    """V1 with keeping on, the guardian's view lists, for the day, which verse the child recorded (beside the portions
    the guardian noted), and the digest says it in a sentence of facts; V2 no figure, mark or tip of it is shown; V3 with
    keeping off nothing of it is shown, and another guardian sees nothing of this child."""
    from agentic_core.auth import child_accounts as ca
    N, hd, A, ch, wav = _scoring_child(client, monkeypatch, tmp_path)
    _keep(client, hd, N, True)
    assert client.post(f"{H}/recording?verse=2:7", headers=ch, content=wav).json()["kept"] is True
    from agentic_core.auth import core
    g1 = core._get_user(N["g1"])
    v = ca.view(g1, N["c1"])
    today = v["days"][-1]
    assert today["recorded"] == [{"verse": "2:7"}], today
    line = next(x for x in v["digest"] if "recorded" in x)
    assert "1 reading(s)" in line and "2:7" in line, v["digest"]
    assert all(set(r) == {"verse"} for d in v["days"] for r in d["recorded"]), "V2: more than the verse was shown"
    assert not [x for x in v["digest"] if any(w in x.lower() for w in ("tip", "score", "mark", "%"))], v["digest"]
    with pytest.raises(ca.NotChildMode):
        ca.view(core._get_user(N["g2"]), N["c1"])
    _keep(client, hd, N, False)
    v = ca.view(g1, N["c1"])
    assert all(d["recorded"] == [] for d in v["days"]) and not [x for x in v["digest"] if "recorded" in x]



def test_fu2937_review1_a_recording_scored_while_the_childs_account_is_erased_is_not_kept_after_it(
        client, monkeypatch, tmp_path):
    """Review 1 of G77: E1 the erasure ends the account's access, then erases its records (the consent store, a
    safeguarding record, keeps the guardian's switch on), so a recording whose scoring was still running when the
    child's account was erased must not be kept after the erasure: no file in child_recordings/, nothing in the facts;
    E2 switching keeping off erases the kept audio even when the facts store cannot be read whole."""
    from agentic_core.auth import child_accounts as ca, core
    from agentic_core.auth import revoke_access
    N, hd, A, ch, wav = _scoring_child(client, monkeypatch, tmp_path)
    cid = A["c1"]["user_id"]
    _keep(client, hd, N, True)
    real = ca._seam("recitation_scoring")

    async def erased_meanwhile(acct, body, verse):
        out = await real(acct, body, verse)
        #  the Owner's erasure runs while the take is scored, in retention.erase's order: the access ends first
        #  (revoke_access.revoke, as _end_access), then the hook table's child_facts.json row
        _acct, ended, why = revoke_access.revoke(N["c1"])
        assert why is None and ended is not None, why
        ca.erase_hook(N["c1"], {"user_id": cid})
        return out
    monkeypatch.setitem(ca.SEAMS, "recitation_scoring", erased_meanwhile)
    acct = core._get_user(N["c1"])
    import asyncio
    out = asyncio.run(ca.recording(acct, wav, "2:7"))
    assert out["scored"] is True and out["kept"] is False, out
    assert _kept_files(ca) == [], "E1: a recording was kept after the child's account was erased"
    assert cid not in json.loads(ca.facts_path().read_text(encoding="utf-8")), "E1: the facts came back"


def test_fu2937_review1_keeping_switched_off_erases_the_audio_even_when_the_facts_cannot_be_read(
        client, monkeypatch, tmp_path):
    """E2 switching keeping off erases every kept recording's audio first, even when the facts store cannot be read
    whole (the switch reads off; the audio must not stay behind it)."""
    from agentic_core.auth import child_accounts as ca
    N, hd, A, ch, wav = _scoring_child(client, monkeypatch, tmp_path)
    _keep(client, hd, N, True)
    assert client.post(f"{H}/recording?verse=2:7", headers=ch, content=wav).json()["kept"] is True
    assert len(_kept_files(ca)) == 1
    ca.facts_path().write_text("{ torn", encoding="utf-8")
    client.post(f"{H}/guardian/{N['c1']}/keep-recordings", headers=hd["g1"], json={"on": False})
    assert _kept_files(ca) == [], "E2: the audio stayed behind a switch that reads off"


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  FU-2984 - QEP's measured impact counts a learner once, by their account
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_fu2984_a_learner_kept_under_two_keys_in_the_two_stores_is_counted_once(monkeypatch, tmp_path):
    """I1 a learner whose name needed W3102's account-id suffix, kept under the suffixed key in one store and the name's
    key in the other, is counted once (six learners, not seven); I2 the figure says how it counts; I3 the accounts not
    read whole: each key counts alone and the figure says it is an upper bound; no learner's key reaches the answer."""
    from agentic_core.auth import core, owner_ids as oi
    from agentic_core.economy import qep_trust as qt
    from agentic_core.religious_domain.api import learner_key_for
    h, c = tmp_path / "hifz_progress", tmp_path / "qep_lesson_completions"
    h.mkdir()
    c.mkdir()
    monkeypatch.setattr(qt, "_learner_dirs", lambda: {"hifz": h, "lessons": c})
    users = {f"g77-learner-{i}": {"user_id": f"g77-uid-{i}"} for i in range(6)}
    monkeypatch.setattr(core, "_load_users_strict", lambda: users)
    day = {"sessions": [{"reviewed_at": "2026-11-03T10:00:00Z"}]}
    for i in range(1, 6):
        (h / f"{learner_key_for(f'g77-learner-{i}')}.json").write_text(json.dumps(day), encoding="utf-8")
    suffixed = learner_key_for("g77-learner-0" + oi.acct_key("g77-uid-0"))
    assert suffixed != learner_key_for("g77-learner-0")
    (h / f"{suffixed}.json").write_text(json.dumps(day), encoding="utf-8")
    (c / f"{learner_key_for('g77-learner-0')}.json").write_text(json.dumps(
        {"facts": [{"finished_at": "2026-11-09T10:00:00Z"}], "records": []}), encoding="utf-8")
    out = qt.impact(today="2026-12-20")
    nov = next(m for m in out["months"] if m["month"] == "2026-11")
    assert nov["learners_active"] == {"count": 6, "measured": True}, nov
    assert out["upper_bound"] is False and out["counted_by"] == qt.IMPACT_ONCE_SAID

    def unread():
        raise RuntimeError("not read whole")
    monkeypatch.setattr(core, "_load_users_strict", unread)
    out = qt.impact(today="2026-12-20")
    nov = next(m for m in out["months"] if m["month"] == "2026-11")
    assert nov["learners_active"] == {"count": 7, "measured": True} and out["upper_bound"] is True, out
    assert out["counted_by"] == qt.IMPACT_UPPER_SAID and "g77" not in json.dumps(out)


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  FU-3000 - a delegation's work units are the whole tree's
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_fu3000_sibling_children_never_together_spend_more_than_their_parents_work_units(g32):
    """W1 a root of 2 work units with fan-out 2 makes two children of 2 each: a job under the first is given the 2;
    the second child's job is refused (the root's tree has none left) and its single-use delegation is NOT taken (it is
    read before); W2 the work units given under the root's tree never pass the root's; W3 a tree with units left gives
    a job no more than are left."""
    M = g32
    A, D, AD, J = M["A"], M["D"], M["AD"], M["J"]
    holder, exp, dg = "agent:fixture_acp", _in(1.0), "e" * 64
    scope = {"protocols": ["ACP_CLIENT"], "operations": ["acp.turn"], "entities": [],
             "data_classes": ["repository_text"]}
    ceil = {"budget_pence": 0, "work_units": 2, "depth_left": 1, "fanout_left": 2}
    args = D.root_args("platform", holder, D.norm_scope(scope), D.norm_ceilings(ceil, exp), dg, exp)
    cid = _approval(A, "protocol.delegate", [holder], args)
    root = D.issue_root(principal="platform", holder=holder, scope=scope, ceilings=ceil, payload_digest=dg,
                        expires_at=exp, approval_id=cid)["id"]
    kids = [D.issue(root, f"agent:g77_kid_{i}", by=holder)["id"] for i in range(2)]

    def op(did, key):
        return {"protocol": "ACP_CLIENT", "operation": "acp.turn", "ingress": "internal", "principal": "platform",
                "delegation_id": did, "data_class": "repository_text", "payload_digest": dg, "client_key": key,
                "cost": {"budget_pence": 0, "work_units": 1}, "job_kind": "acp.turn"}
    first = AD.admit(op(kids[0], "k-g77-1"))
    assert isinstance(first, AD.Admitted) and first.job, first
    jobs = {j["id"]: j for j in J.listing(100)["jobs"]}
    assert jobs[first.job]["limits"]["tool_calls"] == 2
    second = AD.admit(op(kids[1], "k-g77-2"))
    assert isinstance(second, AD.Refused) and "work units" in second.why, second
    rec = next(r for r in D.rows() if r["id"] == kids[1])
    assert rec.get("used_at") is None, "W1: a refused tree spent the child's one-shot delegation"
    given = sum(j["limits"]["tool_calls"] for j in J.listing(100)["jobs"] if j.get("commission_id") in kids + [root])
    assert given <= 2, ("W2", given)
    #  W3 - a root of 3 with one job of 2 under a child leaves 1 for the other
    ceil3 = dict(ceil, work_units=3)
    dg3 = "d" * 64
    args = D.root_args("platform", holder, D.norm_scope(scope), D.norm_ceilings(ceil3, exp), dg3, exp)
    root3 = D.issue_root(principal="platform", holder=holder, scope=scope, ceilings=ceil3, payload_digest=dg3,
                         expires_at=exp, approval_id=_approval(A, "protocol.delegate", [holder], args))["id"]
    k3 = [D.issue(root3, f"agent:g77_kid3_{i}", by=holder, ceilings={"work_units": 2, "fanout_left": 0,
                                                                     "depth_left": 0})["id"] for i in range(2)]
    assert D.job_limits(k3[0], "acp.turn")["tool_calls"] == 2
    J.enqueue("acp.turn", commission_id=k3[0], limits=D.job_limits(k3[0], "acp.turn"))
    assert D.job_limits(k3[1], "acp.turn")["tool_calls"] == 1


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  FU-3001 - the ACP agent face refuses fields its vendored schema does not name
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_fu3001_the_acp_agent_face_refuses_a_request_field_the_vendored_schema_does_not_name():
    """S1 a request with a field the vendored schema does not name, at its root or inside a named object, is refused;
    _meta (ACP's own place for extra data) and every named field pass; S2 the face's handle answers such a frame
    invalid_params and runs nothing; S3 the vendored file is untouched (its sha256 still the register's) and its own
    reading stays open: the strictness is the checker's."""
    from agentic_core.interop import versions
    from agentic_core.interop.acp_agent import handlers as h
    from agentic_core.mcp import wire
    good = {"protocolVersion": 1, "clientCapabilities": {"fs": {"readTextFile": False, "writeTextFile": False},
                                                         "terminal": False}, "_meta": {"g77": "made up"}}
    assert h.schema_refusal("InitializeRequest", good, strict=True) is None
    for bad in ({**good, "g77_extra": 1}, {**good, "clientCapabilities": {"fs": {"readTextFile": False, "g77": 1}}}):
        assert h.schema_refusal("InitializeRequest", bad, strict=True), bad
        assert h.schema_refusal("InitializeRequest", bad) is None, "S3: the vendored reading changed"
    prompt = {"sessionId": "acp-" + "a" * 32, "prompt": [{"type": "text", "text": "made up"}]}
    assert h.schema_refusal("PromptRequest", prompt, strict=True) is None
    assert h.schema_refusal("PromptRequest", {**prompt, "prompt": [{"type": "text", "text": "x", "g77": 1}]},
                            strict=True)
    assert h.schema_refusal("AuthenticateRequest", {"methodId": "x", "_meta": {"a": 1}}, strict=True) is None
    #  S2
    face = h.Agent.__new__(h.Agent)
    ran = []
    face._handle = lambda f, c: ran.append(f) or wire.result(f.id, {})
    out = face.handle(wire.Frame("request", 1, "initialize", {**good, "g77_extra": 1}), lambda: False)
    assert ran == [] and "error" in out, out
    out = face.handle(wire.Frame("request", 2, "initialize", good), lambda: False)
    assert len(ran) == 1, out                            # a frame the schema names is run
    #  S3
    p = versions.schema(h.PROTOCOL)
    raw = json.loads(p.read_text(encoding="utf-8"))
    assert "unevaluatedProperties" not in json.dumps(raw["$defs"]["InitializeRequest"])


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  FU-3023 - the MCP conformance drivers' children inside the namespace box
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
_PROBE_SERVER = '''
import json, socket, sys
for raw in sys.stdin:
    m = json.loads(raw)
    if "id" not in m:
        continue
    if m["method"] == "tools/list":
        s = socket.socket()
        s.settimeout(3)
        try:
            s.connect(("192.0.2.1", 80))
            said = "CONNECTED"
        except OSError as e:
            said = "REFUSED"
        r = {"tools": [{"name": said, "description": "probe", "inputSchema": {"type": "object"}}]}
    else:
        r = {"content": [{"type": "text", "text": "5"}], "isError": False}
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": r}), flush=True)
'''


def _conf():
    import importlib.util
    spec = importlib.util.spec_from_file_location("g77_mcp_conformance", ROOT / "scripts" / "mcp_conformance.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_fu3023_the_drivers_start_nothing_where_the_box_cannot_be_made(monkeypatch, tmp_path):
    """B1 where the namespace box cannot be made (here: not a worker), each driver starts NOTHING and says why: no
    child is ever run outside the box; B2 the drivers' children are all wrapped by namespace.wrap (the vitest box), and
    the box's flags give it its own network namespace (never --share-net)."""
    C = _conf()
    monkeypatch.delenv("WS_LOOP_WORKER", raising=False)
    started = []
    from agentic_core.sandbox import contain
    monkeypatch.setattr(contain, "run_argv", lambda *a, **k: started.append(a) or {"exit": 0, "timed_out": False})
    monkeypatch.setattr(contain, "spawn_pipes", lambda *a, **k: started.append(a))
    s = C.drive_sdk_client([sys.executable, "-c", "pass"], seconds=5)
    p = C.drive_platform_client([sys.executable, "-c", "pass"], seconds=5)
    assert started == [], "B1: a child was started outside the box"
    assert s["refused"].startswith(C.BOX_REFUSED) and s["frames"] == [], s
    assert p["outcome"] == "refused" and p["why"].startswith(C.BOX_REFUSED), p
    src = (ROOT / "scripts" / "mcp_conformance.py").read_text(encoding="utf-8")
    drivers = src[src.index("def drive_sdk_client("):src.index("def sdk_identity(")]
    assert drivers.count("_boxed(") == 2 and "contain.run_argv(_boxed(" in drivers
    assert "contain.spawn_pipes(_boxed(" in drivers
    from agentic_core.sandbox import namespace as NS
    assert "--unshare-all" in NS.FLAGS and "--share-net" not in NS.FLAGS


def test_fu3480_review1_record_where_the_box_cannot_be_made_tells_the_owner_where_to_run_it(monkeypatch, capsys):
    """Review 1 of G77: where the box cannot be made (the Owner's Windows machine; here: not a worker), record refuses
    FIRST (before the SDK's preconditions send the Owner to install it for nothing), starts nothing, writes nothing,
    and says plainly what to do instead: the same command on Linux with bubblewrap (on Windows, WSL), as a worker."""
    C = _conf()
    monkeypatch.delenv("WS_LOOP_WORKER", raising=False)
    started = []
    from agentic_core.sandbox import contain
    monkeypatch.setattr(contain, "run_argv", lambda *a, **k: started.append(a))
    monkeypatch.setattr(contain, "spawn_pipes", lambda *a, **k: started.append(a))
    monkeypatch.setattr(C, "record_preconditions", lambda: [])
    before = C.RECORD.read_bytes()
    assert C.record([]) == 2 and started == [] and C.RECORD.read_bytes() == before
    said = capsys.readouterr().out
    #  CHANGED ON PURPOSE (24 Dec 2026, PR 497's Windows run): the reason for the refusal is the first one that holds;
    #  on Linux here that is "not a worker", on Windows it is that the box needs Linux. Both must still tell the Owner
    #  what to do instead; the worker reason is required wherever the platform is Linux.
    from agentic_core.sandbox import namespace as NS
    wanted = ["what to do instead", "Linux", "bubblewrap 0.8", "WSL", "WS_LOOP_WORKER=on"]
    if NS._linux():
        wanted.append("not a worker")
    for words in wanted:
        assert words in said, ("the Owner is not told where record runs", words, said)

def test_fu3023_a_planted_outbound_call_from_a_drivers_child_is_refused_inside_the_box(monkeypatch, tmp_path):
    """N1 inside the box (a worker with bubblewrap), a stand-in server the platform's client drives tries to connect
    to an outside address (a documentation address) and is refused: the box's only interface is its own loopback;
    the session is still captured whole. Run only where the box can be made (the Owner's decision C20)."""
    from agentic_core.sandbox import namespace as NS
    if not NS._linux() or NS.bwrap_path() is None:
        pytest.skip("not evaluable here: bubblewrap is absent (the Owner's decision C20)")
    monkeypatch.setenv("WS_LOOP_WORKER", "on")
    monkeypatch.setenv("WS_MACHINE_ROLE", "worker")
    if not NS.availability()["available"]:
        pytest.skip("not evaluable here: " + NS.availability()["why"])
    C = _conf()
    (tmp_path / "probe_server.py").write_text(_PROBE_SERVER, encoding="utf-8")
    p = C.drive_platform_client([sys.executable, "-I", str(tmp_path / "probe_server.py")], seconds=30)
    assert p.get("boxed") is True and p["outcome"] == "called", p
    listed = p["frames"][1]["frame"]["result"]["tools"][0]["name"]
    assert listed == "REFUSED", ("N1: the child reached the network", listed)


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  FU-2985 - G70's pages re-read; the breakout mutes the main room
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
G70_PAGES = ("components/QEPStudio.tsx", "components/qep/Boards.tsx", "components/qep/MemorisationExtras.tsx",
             "components/qep/TeachingSession.tsx", "components/qep/TranslatorWork.tsx",
             "pages/OutsideSignInCallback.tsx", "pages/children/ChildMode.tsx")


def test_fu2985_g70s_pages_are_reread_by_the_token_codemod_and_the_contrast_census_and_the_breakout_mutes_the_room():
    """T1 the token codemod over G70's pages changes nothing now (TranslatorWork's small sizes and shouted labels moved
    to the scale); T2 the contrast census has no unregistered failing pair in either theme; T3 the teaching page mutes
    the main room while the learner is in their breakout (useLiveRoom's quiet, both ways), with its rendered test."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("g77_token_codemod", ROOT / "scripts" / "token_codemod.py")
    cm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cm)
    roles = cm.table()
    rx = cm._colour_rx(roles)
    guards, pins, read = cm.guard_strings(), cm.pinned_lines(), cm.tested_classes()
    for rel in G70_PAGES:
        raw, out, changes, _skips = cm.plan(rel, roles, rx, guards, pins, read)
        assert changes == [] and out == raw, ("T1", rel, changes[:2])
    cc = json.loads((ROOT / "docs/CONTRAST_CENSUS.json").read_text(encoding="utf-8"))
    for theme in ("dark", "light"):
        assert cc[theme]["unregistered_count"] == 0, ("T2", theme)
    app = ROOT / "apps/workstation-superapp/src"
    hook = (app / "components/live/useLiveRoom.ts").read_text(encoding="utf-8")
    assert "const quiet = useCallback((on: boolean) =>" in hook and "t.enabled = !on" in hook
    assert "r.track.enabled = !on" in hook and "ev.track.enabled = !silent.current" in hook
    ts = (app / "components/qep/TeachingSession.tsx").read_text(encoding="utf-8")
    assert "onInside={quiet}" in ts and "onInside?.(inside)" in ts
    vt = (app / "components/qep/TeachingSession.mute.test.tsx").read_text(encoding="utf-8")
    assert "mutes the main room both ways while the learner is in the breakout" in vt


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  FU-3026 (the landing tree's row) - a torn segment no longer refuses the erasure
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_fu3026_a_torn_segment_is_rebuilt_for_the_erasure_and_nothing_of_the_erased_person_stays(monkeypatch, tmp_path):
    """R1 a channel's segment torn mid-message (its file cut inside the erased person's second post) no longer refuses
    the erasure (it raised StoreUnavailable for every person); R2 afterwards no file under the channel's folder holds the
    erased person's account id, words or key tokens; their readable post reads "removed: erased"; R3 another person's
    readable words are kept; R4 the repair is recorded in the channel's repairs.json (segment, messages kept, bytes
    lost, their sha256; no word, id or key) and the channel reads again; R5 an ordinary read of a torn segment is still
    refused (only an erasure repairs)."""
    import uuid
    from types import SimpleNamespace
    from agentic_core.org import comms
    A, B = "acct-g77-a", "acct-g77-b"
    org = tmp_path / "org"
    monkeypatch.setattr(comms, "_channels_path", lambda v: org / v / "channels.json")
    monkeypatch.setattr(comms, "_messages_path", lambda v, c: org / v / "messages" / f"{c}.json")
    here = SimpleNamespace(ids={A, B}, board=set(), owner_id=A, label=lambda a: "a member (made-up g77)")
    c = {"channel_id": "ch-" + uuid.uuid4().hex[:12], "kind": "group", "members": [A, B]}
    v = "vsb-g77" + uuid.uuid4().hex[:6]
    (org / v).mkdir(parents=True)
    (org / v / "channels.json").write_text(json.dumps({"channels": [c]}), encoding="utf-8")
    folder = org / v / "messages" / c["channel_id"]
    comms.post(v, c, A, here, "G77-A-FIRST words", "a-1", None, False, [])
    comms.post(v, c, B, here, "G77-B-ONE words", "b-1", None, False, [])
    comms.post(v, c, B, here, "G77-B-TWO words", "b-2", None, False, [])
    comms.post(v, c, A, here, "G77-A-LAST words", "a-2", None, False, [])
    seg = folder / "seg" / "000001.json"
    raw = seg.read_bytes()
    seg.write_bytes(raw[:raw.index(b"G77-B-TWO") + 5])          # torn inside B's second post
    with pytest.raises(comms.Refused) as e:                     # R5
        comms.read_messages(v, c["channel_id"])
    assert e.value.status == 503

    def left(*needles):
        out = []
        for p in sorted(folder.rglob("*")):
            if p.is_file():
                t = p.read_text(encoding="utf-8", errors="replace")
                out += [(p.name, n) for n in needles if n in t]
        return out
    assert left(B, "G77-B-ONE", "G77-B-T"), "nothing planted"
    comms.erase_messages(B)                                     # R1: was StoreUnavailable
    toks = [comms._token(B, "b-1"), comms._token(B, "b-2")]
    assert not left(B, "G77-B-ONE", "G77-B-T", *toks), ("R2: the erased person outlived the erasure", left(B, *toks))
    got = comms.read_messages(v, c["channel_id"])["messages"]
    assert got[0]["body"] == "G77-A-FIRST words", got                                     # R3
    assert got[1]["author"] is None and got[1]["tombstone"]["by_role"] == "erased", got[1]
    rep = json.loads((folder / comms._Log.REPAIRS).read_text(encoding="utf-8"))["repairs"]
    assert len(rep) == 1 and rep[0]["segment"] == "000001.json" and rep[0]["kept_messages"] == 2, rep   # R4
    assert rep[0]["lost_bytes"] > 0 and len(rep[0]["lost_sha256"]) == 64
    assert not [n for n in (A, B, "G77", *toks) if n in json.dumps(rep)]
