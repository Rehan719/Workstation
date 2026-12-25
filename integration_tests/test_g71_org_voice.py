"""G71 (merged round "Organisation 2: voice to the Chief, the channel store, observations, commissions and customers'
erasure": FU-2816 (P9.4), FU-2945 (P9.13), FU-2944 (P9.14), FU-2953 (P17.22), FU-2922's erasure part (P6.15) and
FU-2918 (P6.13)).

One guard per row, each driving its ACCEPT. Sign-in is turned on by monkeypatch in a test's own process only (the
switches are never written); made-up people, entities, customers and stores in each test's own folder; nothing leaves
the machine, nothing is approved by a machine, and no entity is deleted."""
from __future__ import annotations

import json
import os
import pathlib
import re
import statistics
import sys
import time
import uuid
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g17_org import _done, _got, _world  # noqa: E402

SRC = ROOT / "apps/workstation-superapp/src"


# ── FU-2816 (P9.4 clause 3) - the channel store in fixed-size segments ───────────────────────────────────────────────
def _channel(monkeypatch, tmp_path):
    from agentic_core.org import comms
    org = tmp_path / "org"
    monkeypatch.setattr(comms, "_channels_path", lambda v: org / v / "channels.json")
    monkeypatch.setattr(comms, "_messages_path", lambda v, c: org / v / "messages" / f"{c}.json")
    here = SimpleNamespace(ids={"acct-g71-a", "acct-g71-b"}, board=set(), owner_id="acct-g71-a",
                           label=lambda a: "a member (made-up)")
    c = {"channel_id": "ch-" + uuid.uuid4().hex[:12], "kind": "group", "members": ["acct-g71-a", "acct-g71-b"]}
    v = "vsb-g71" + uuid.uuid4().hex[:6]
    (org / v).mkdir(parents=True)
    (org / v / "channels.json").write_text(json.dumps({"channels": [c]}), encoding="utf-8")
    return comms, org, here, c, v


def _files(folder: pathlib.Path):
    return sorted(p for p in folder.rglob("*.json")) if folder.is_dir() else []


def test_fu2816_a_single_posts_cost_does_not_grow_with_the_channel(monkeypatch, tmp_path):
    """FU-2816 ACCEPT (L1): 10,000 messages posted one by one into one channel; what each post writes (the bytes of the
    files it replaces) stays bounded - the last thousand posts write no more on average than the first thousand, give or
    take the bounded id and key buckets - and the per-post time stays flat (the median of the last thousand within three
    times the first's). The old one-document store fails both within the first few thousand posts. fsync is stood in by a
    no-op in this test's own process only: it costs the same per write whatever the channel's length."""
    comms, org, here, c, v = _channel(monkeypatch, tmp_path)
    monkeypatch.setattr(os, "fsync", lambda fd: None)
    sizes = []
    real = comms._write

    def counted(p, d):
        sizes[-1] += len(json.dumps(d))
        return real(p, d)
    monkeypatch.setattr(comms, "_write", counted)
    times, block = [], 1000
    first_bytes = first_time = None
    for i in range(10_000):
        sizes.append(0)
        t0 = time.perf_counter()
        m, new = comms.post(v, c, "acct-g71-a" if i % 2 else "acct-g71-b", here, f"g71 made-up words {i}", f"k-{i}",
                            None, False, [])
        times.append(time.perf_counter() - t0)
        assert new and m["seq"] == i + 1
        if (i + 1) % block == 0:
            b_bytes = statistics.mean(sizes[-block:])
            b_time = statistics.median(times[-block:])
            if first_bytes is None:
                first_bytes, first_time = b_bytes, b_time
            assert b_bytes <= 1.25 * first_bytes + 4096, ("L1: what a post writes grows with the channel",
                                                         i + 1, b_bytes, first_bytes)
    assert statistics.median(times[-block:]) <= 3 * first_time + 0.01, ("L1: a post's time grows with the channel",
                                                                        statistics.median(times[-block:]), first_time)
    folder = org / v / "messages" / c["channel_id"]
    assert not (org / v / "messages" / f"{c['channel_id']}.json").exists(), "a one-document store was written"
    assert len(list((folder / "seg").glob("*.json"))) == 10_000 // comms.SEG_SIZE
    assert comms.read_messages(v, c["channel_id"])["seq"] == 10_000 and comms.stored_in_channels(v) == 10_000


def test_fu2816_every_writer_reader_erasure_and_export_reach_each_segment(monkeypatch, tmp_path):
    """FU-2816 ACCEPT (L2-L7):
    L2 a post past the first segment, a reply to a message in the first, an edit, a removal (typed back), an
       acknowledgement and each reader's markers act on their own segment or the head only; the idempotency key holds
       across segments (a repeat within a day returns the first message);
    L3 a page reads the segments it needs: the messages after since_seq, in order, with `more` said;
    L4 a post cut off before its head was written is not in the channel, and the next post drops it;
    L5 the erasure reaches every segment, the key buckets and the head: no file of the channel holds the person's
       account id or their words afterwards, the thread keeps its shape and another person's words stay;
       the export is every message the person wrote in every segment;
    L6 a channel in the one-document shape is moved into its segments at its first read, its markers kept, the old
       document removed; an unreadable old document, or a head missing beside segments, is refused (503), nothing
       written;
    L7 the batched import appends in ONE commit (FU-2259 kept) and a rerun adds nothing."""
    comms, org, here, c, v = _channel(monkeypatch, tmp_path)
    monkeypatch.setattr(comms, "SEG_SIZE", 5)
    cid = c["channel_id"]
    A, B = "acct-g71-a", "acct-g71-b"
    first, _ = comms.post(v, c, A, here, "g71 the first words of A", "a-1", None, True, [])
    for i in range(11):
        comms.post(v, c, B if i % 2 else A, here, f"g71 words {i}", f"x-{i}", None, False, [])
    again, new = comms.post(v, c, A, here, "g71 a repeat", "a-1", None, False, [])
    assert not new and again["message_id"] == first["message_id"], "L2: the key did not hold across segments"
    reply, _ = comms.post(v, c, B, here, "g71 B replies", "b-r", first["message_id"], False, [])
    assert reply["seq"] == 13 and reply["reply_to"] == first["message_id"]
    with pytest.raises(comms.Refused):
        comms.post(v, c, B, here, "g71 to nothing", "b-x", "msg-000000000000", False, [])
    folder = org / v / "messages" / cid
    seg1 = folder / "seg" / "000001.json"
    before = seg1.read_bytes()
    comms.post(v, c, A, here, "g71 a later post", "a-2", None, False, [])
    assert seg1.read_bytes() == before, "L2: a post past the first segment rewrote the first"
    comms.edit(v, c, first["message_id"], A, "g71 the first words of A, edited")
    comms.acknowledge(v, c, first["message_id"], B, here)
    assert len(comms.versions(v, c, first["message_id"])) == 2
    seg3 = (folder / "seg" / "000003.json").read_bytes()
    comms.mark_read(v, c, B, 14)
    assert (folder / "seg" / "000003.json").read_bytes() == seg3, "L2: a marker rewrote a segment"
    assert comms.marks_of(v, c, B)["read_up_to"] == 14
    with pytest.raises(comms.Refused):
        comms.remove(v, c, reply["message_id"], B, here, 1)          # not typed back
    comms.remove(v, c, reply["message_id"], B, here, 13)
    assert comms.message_by_id(v, cid, reply["message_id"])["body"] is None
    #  L3
    got, last, more, _marks = comms.page(v, c, A, 3, 4)
    assert [m["seq"] for m in got] == [4, 5, 6, 7] and last == 14 and more is True
    got, _last, more, _marks = comms.page(v, c, A, 10, 50)
    assert [m["seq"] for m in got] == [11, 12, 13, 14] and more is False
    #  L4 - a post cut off before its head: its message sits in the segment above the head's number
    log = comms.open_log(v, cid)
    h = log.head()
    ghost = {"message_id": "msg-" + "f" * 12, "channel_id": cid, "seq": h["seq"] + 1, "author": A, "body": "g71 ghost"}
    k = log.seg_of(h, ghost["seq"])
    log.put_segment(k, log.segment(k, h) + [ghost])
    assert all(m.get("body") != "g71 ghost" for m in comms.read_messages(v, cid)["messages"]), "L4: an uncommitted post"
    nxt, _ = comms.post(v, c, B, here, "g71 after the cut", "b-cut", None, False, [])
    assert nxt["seq"] == ghost["seq"] and "g71 ghost" not in (folder / "seg" / f"{k:06d}.json").read_text("utf-8")
    #  L5
    exp = comms.export_mine(v, A)
    assert {x["seq"] for x in exp} == {m["seq"] for m in comms.read_messages(v, cid)["messages"] if m.get("author") == A}
    assert len({x["seq"] for x in exp}) > comms.SEG_SIZE, "L5: the export is one segment's"
    n = comms.erase_messages(A)
    assert n >= 8, n
    for p in _files(folder):
        t = p.read_text(encoding="utf-8")
        assert A not in t and "words of A" not in t and "a later post" not in t, ("L5: the erasure missed", p.name)
    after = comms.read_messages(v, cid)
    assert [m["seq"] for m in after["messages"]] == list(range(1, after["seq"] + 1)), "L5: the thread's shape"
    assert "g71 B replies" in json.dumps(comms.versions(v, c, reply["message_id"])), "L5: another person's words went"
    assert A not in after["marks"]
    #  L6 - the one-document shape, moved at its first read
    old_cid = "ch-" + uuid.uuid4().hex[:12]
    legacy = org / v / "messages" / f"{old_cid}.json"
    legacy.write_text(json.dumps({"seq": 2, "marks": {B: {"read": 1, "delivered": 2}}, "messages": [
        {"message_id": "msg-aaaaaaaaaaa1", "seq": 1, "author": B, "body": "g71 old one", "at": "2026-01-01T00:00:00Z",
         "versions": [], "acks": []},
        {"message_id": "msg-aaaaaaaaaaa2", "seq": 2, "author": A, "body": "g71 old two", "at": "2026-01-01T00:00:01Z",
         "versions": [], "acks": []}]}), encoding="utf-8")
    moved = comms.read_messages(v, old_cid)
    assert [m["body"] for m in moved["messages"]] == ["g71 old one", "g71 old two"] and moved["marks"][B]["read"] == 1
    assert not legacy.exists() and comms.message_by_id(v, old_cid, "msg-aaaaaaaaaaa2")["seq"] == 2
    #  L6 (review 2) - a move cut off before its head was written, then read again: every message once
    cut_cid = "ch-" + uuid.uuid4().hex[:12]
    cut = org / v / "messages" / f"{cut_cid}.json"
    olds = [{"message_id": "msg-%012x" % i, "seq": i, "author": B, "body": f"g71 cut {i}",
             "at": "2026-01-01T00:00:00Z", "versions": [], "acks": []} for i in range(1, 251)]
    cut.write_text(json.dumps({"seq": 250, "marks": {}, "messages": olds}), encoding="utf-8")
    real_w = comms._write

    def _cut_at_head(p, d):
        if p.name == "head.json":
            raise comms.Refused(503, "cut off")
        return real_w(p, d)
    monkeypatch.setattr(comms, "_write", _cut_at_head)
    with pytest.raises(comms.Refused):
        comms.read_messages(v, cut_cid)
    monkeypatch.setattr(comms, "_write", real_w)
    again = comms.read_messages(v, cut_cid)
    assert [m["seq"] for m in again["messages"]] == list(range(1, 251)), "L6: a cut-off move kept messages twice"
    assert not cut.exists()
    bad_cid = "ch-" + uuid.uuid4().hex[:12]
    bad = org / v / "messages" / f"{bad_cid}.json"
    bad.write_bytes(b"{ not json")
    with pytest.raises(comms.Refused) as e:
        comms.read_messages(v, bad_cid)
    assert e.value.status == 503 and bad.read_bytes() == b"{ not json"
    assert not (org / v / "messages" / bad_cid / "head.json").exists(), "L6: something was written"
    (folder / "head.json").rename(folder / "head.moved")
    with pytest.raises(comms.Refused) as e:
        comms.post(v, c, B, here, "g71 nothing", "b-none", None, False, [])
    assert e.value.status == 503 and not (folder / "head.json").exists(), "L6: a missing head was read as a fresh channel"
    (folder / "head.moved").rename(folder / "head.json")
    #  L7 - the batched import, one commit
    imp = comms.imported_channel_id("g71-ws-" + uuid.uuid4().hex[:6])
    commits = []
    real = comms._write
    monkeypatch.setattr(comms, "_write", lambda p, d: (commits.append(p.name) if p.name == "head.json" else None,
                                                       real(p, d))[1])
    rows = [{"ws_id": f"g71-w-{i}", "author_ref": "p-1", "author_label": "a made-up person", "body": f"g71 imp {i}",
             "at": "2025-01-0%dT09:00:00Z" % (1 + i % 9)} for i in range(12)]
    assert comms.append_batch(v, imp, rows)["added"] == 12 and commits == ["head.json"], commits
    assert comms.append_batch(v, imp, rows)["added"] == 0
    assert [m["seq"] for m in comms.read_messages(v, imp)["messages"]] == list(range(1, 13))


def test_fu2816_r1_the_erasure_takes_a_cut_off_posts_words_too(monkeypatch, tmp_path):
    """Review 1 of G71 (FU-2816): a post cut off before its head was written (a crash, or a disk that took the segment
    but refused the head) is not in the channel, but its row - the words and the author's account id - and its key
    entry stayed in the files until the channel's next post. An erasure walked the committed segments only, so it
    left them: in a segment past the head's last, and in a committed segment where nothing else was erased. Now the
    erasure (and the imported subject's) takes every uncommitted row and entry out first; the channel then goes on."""
    comms, org, here, c, v = _channel(monkeypatch, tmp_path)
    monkeypatch.setattr(comms, "SEG_SIZE", 3)
    A, B = "acct-g71-a", "acct-g71-b"
    real = comms._write

    def cut_off(author, words, key):
        def no_head(p, d):
            if p.name == "head.json":
                raise comms.Refused(503, "the disk refused the head (made-up)")
            return real(p, d)
        monkeypatch.setattr(comms, "_write", no_head)
        with pytest.raises(comms.Refused):
            comms.post(v, c, author, here, words, key, None, False, [])
        monkeypatch.setattr(comms, "_write", real)
    for i in range(3):
        comms.post(v, c, A, here, f"g71 A's words {i}", f"a-{i}", None, False, [])
    cut_off(B, "g71 B-CUT-OFF past the last segment", "b-1")          # opens segment 2, never committed
    folder = org / v / "messages" / c["channel_id"]
    assert any("B-CUT-OFF" in p.read_text("utf-8") for p in _files(folder)), "the stand-in did not cut a post off"
    comms.erase_messages(B)
    left = [p.name for p in _files(folder) if "B-CUT-OFF" in p.read_text("utf-8") or B in p.read_text("utf-8")]
    assert not left, ("a cut-off post's words or author outlived the erasure", left)
    toks = json.dumps([json.loads(p.read_text("utf-8")) for p in (folder / "keys").glob("*.json")])
    assert comms._token(B, "b-1") not in toks, "a cut-off post's key entry outlived the erasure"
    comms.post(v, c, A, here, "g71 A's fourth", "a-3", None, False, [])
    cut_off(B, "g71 B-CUT-OFF inside a segment", "b-2")               # beside A's committed row in segment 2
    comms.erase_messages(B)
    assert not [p.name for p in _files(folder) if "B-CUT-OFF" in p.read_text("utf-8")]
    m, new = comms.post(v, c, A, here, "g71 A goes on", "a-4", None, False, [])
    assert new and m["seq"] == 5 and [x["seq"] for x in comms.read_messages(v, c["channel_id"])["messages"]] == [
        1, 2, 3, 4, 5]


def test_fu2816_the_store_rules_and_g42s_pair_channel(monkeypatch, tmp_path):
    """FU-2816 ACCEPT (L8): every file of a channel is written by the one whole-file writer under the channel's one lock
    (no append-only JSON-lines file, no second writer); a single post, edit, removal, acknowledgement and marker no longer
    read the channel whole (read_messages is not called by them); the module names the segment format for G42's pair
    channel to adopt at its landing."""
    import ast
    from agentic_core.org import comms
    src = (ROOT / "agentic_core/org/comms.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    fns = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    for name in ("post", "post_ai_draft", "edit", "remove", "acknowledge", "mark_read", "mark_delivered", "page",
                 "marks_of", "versions", "append_batch", "_change"):
        called = {x.func.id for x in ast.walk(fns[name]) if isinstance(x, ast.Call) and isinstance(x.func, ast.Name)}
        assert "read_messages" not in called, (name, "reads the channel whole")
    assert "open(" not in "".join(ast.get_source_segment(src, fns[n]) or "" for n in fns)
    assert not re.search(r"\.jsonl|json\.dumps\([^)]*\)\s*\+\s*['\"]\\n", src)
    assert comms.SEG_SIZE >= 50 and comms.LOG_FORMAT == "segments-1"


# ── FU-2945 (P9.13) - the latest scheduled reading kept and shown ───────────────────────────────────────────────────
def test_fu2945_the_latest_scheduled_reading_is_kept_per_entity_and_shown_to_its_owner_only(client, monkeypatch,
                                                                                              tmp_path):
    """FU-2945 ACCEPT: the scheduled run keeps each entity's counts (counts only, dated) in that entity's own
    organisation store, replacing the one before; the owner's page shows it beside the counts read now; another member
    (a seat holder) and another entity's owner are answered as for an id that names nothing; the reading of one entity
    is never written into another's store; an unreadable store is said, never overwritten."""
    from agentic_core.org import observations as obs
    W = _world(client, monkeypatch, tmp_path, "g71o")
    N, H, ea, eb = W["N"], W["H"], W["ea"], W["eb"]
    kept = tmp_path / "kept"
    monkeypatch.setattr(obs, "_kept_path", lambda v: kept / v / "observations.json")
    try:
        before = _got(client.get(f"/api/v1/org/{ea}/observations", headers=H["ann"]))
        assert before["scheduled"] == {"kept": False, "said": obs.SCHEDULED_NONE}
        monkeypatch.setattr(obs, "_entities", lambda: [ea])
        out = json.loads(obs.scheduled())
        doc = json.loads((kept / ea / "observations.json").read_text(encoding="utf-8"))
        row = doc["latest_scheduled"]
        assert set(row) == {"at", "by", "counts"} and set(row["counts"]) <= set(obs.KINDS)
        assert row["counts"] == {k: v for k, v in out["observed"][ea].items() if k in obs.KINDS}
        assert all(isinstance(x, int) for x in row["counts"].values())
        assert not [k for k in N if k.endswith("_id") and str(N[k]) in json.dumps(doc)], "an account id was kept"
        assert not (kept / eb).exists(), "one entity's reading was kept in another's store"
        seen = _got(client.get(f"/api/v1/org/{ea}/observations", headers=H["ann"]))
        assert seen["scheduled"]["kept"] is True and seen["scheduled"]["at"] == row["at"]
        assert seen["scheduled"]["counts"] == row["counts"] and row["at"] in seen["scheduled"]["said"]
        for who in ("bo", "q", "r"):
            r = client.get(f"/api/v1/org/{ea}/observations", headers=H[who])
            assert r.status_code == 404 and row["at"] not in r.text, (who, r.status_code)
        #  the next run replaces it
        time.sleep(1.1)
        obs.scheduled()
        assert json.loads((kept / ea / "observations.json").read_text("utf-8"))["latest_scheduled"]["at"] >= row["at"]
        #  an unreadable store: said, never overwritten
        (kept / ea / "observations.json").write_bytes(b"{ broken")
        res = json.loads(obs.scheduled())
        assert "not kept" in res["observed"][ea]["kept"] and (kept / ea / "observations.json").read_bytes() == b"{ broken"
        said = _got(client.get(f"/api/v1/org/{ea}/observations", headers=H["ann"]))["scheduled"]
        assert said["kept"] is False and "could not be read" in said["said"]
    finally:
        _done(W)


# ── FU-2944 (P9.14) - the founder starts the entity's job and reads its draft ────────────────────────────────────────
def test_fu2944_the_founder_starts_the_entity_commission_job_and_reads_the_draft_alone(client, monkeypatch, tmp_path):
    """FU-2944 ACCEPT: the founder's route queues THE job of kind entity.commission (the kind fixed by the server; a
    kind in the request is refused 422) and moves the commission to in_progress naming it; anyone else - a member, a
    seat holder, another entity's owner - is answered as for an id that names nothing, and nothing is queued; a
    commission not authorised is refused and nothing queued; the drafts route shows the delivered draft, labelled, with
    the level it rests on, to the founder only."""
    from agentic_core.api import commissions as cm
    from agentic_core.organism import jobs
    W = _world(client, monkeypatch, tmp_path, "g71c")
    H, ea = W["H"], W["ea"]
    monkeypatch.setattr(jobs, "jobs_dir", lambda: tmp_path / "g71c_jobs")
    try:
        c = _got(client.post(f"/api/v1/organism/commissions/entity/{ea}", headers=H["ann"],
                             json={"what": "a made-up note on our own plan", "where": "plan"}))["commission"]
        url = f"/api/v1/organism/commissions/{c['id']}/entity-job"
        none = f"/api/v1/organism/commissions/cm-{'0' * 12}/entity-job"
        r = client.post(url, headers=H["ann"], json={"from_state": "authorised"})
        assert r.status_code == 409 and not jobs.fold(jobs.read_rows()), r.text[:200]
        _got(client.post(f"/api/v1/organism/commissions/{c['id']}/transition", headers=H["ann"], json={
            "from_state": "proposed", "to": "authorised", "evidence": {"board_ratified": True}}))
        assert client.post(url, headers=H["ann"], json={"from_state": "authorised", "kind": "loop_sandbox_build"}
                           ).status_code == 422
        for who in ("bo", "q", "r"):
            a, b = (client.post(u, headers=H[who], json={"from_state": "authorised"}) for u in (url, none))
            assert a.status_code == b.status_code == 404 and a.json() == b.json(), (who, a.text[:200])
        assert not jobs.fold(jobs.read_rows()), "another person's attempt queued a job"
        #  CHANGED ON PURPOSE (round G111, P18.5, 2026-12-25): the job carries the entity's service identity, made by
        #  its owner's act first, and runs as it (agentic_core/auth/entity_service.py)
        from agentic_core.auth import entity_service as _es111
        assert client.post(f"/api/v1/org/{ea}/service-identity", headers=H["ann"],
                           json={"typed": ea}).status_code == 200
        got = _got(client.post(url, headers=H["ann"], json={"from_state": "authorised"}))
        q = jobs.fold(jobs.read_rows())
        assert list(q) == [got["job"]["id"]] and q[got["job"]["id"]]["kind"] == cm.ENTITY_JOB_KIND == "entity.commission"
        assert q[got["job"]["id"]]["commission_id"] == c["id"] and cm.ENTITY_JOB_KIND not in cm.CODE_KINDS
        rec = got["commission"]
        assert rec["state"] == "in_progress" and rec["history"][-1]["evidence"]["job_id"] == got["job"]["id"]
        assert "off by default" in got["said"]
        assert client.post(url, headers=H["ann"], json={"from_state": "authorised"}).status_code == 409
        drafts = f"/api/v1/organism/commissions/entity/{ea}/drafts"
        assert _got(client.get(drafts, headers=H["ann"]))["drafts"] == []
        with _es111.running_as(_es111.live(ea)):
            cm.run_entity_job(q[got["job"]["id"]])
        d = _got(client.get(drafts, headers=H["ann"]))["drafts"]
        assert len(d) == 1 and d[0]["commission_id"] == c["id"] and d[0]["draft"]["label"] == cm.ENTITY_DRAFT_LABEL
        assert d[0]["draft"]["text"] and d[0]["draft"]["is_external"] is False
        assert d[0]["draft"]["evidence_level"] == "behaviour" and d[0]["draft"]["evidence_basis"]
        nobody = f"/api/v1/organism/commissions/entity/vsb-g71{'0' * 6}/drafts"
        for who in ("bo", "q", "r"):
            a, b = client.get(drafts, headers=H[who]), client.get(nobody, headers=H[who])
            assert a.status_code == b.status_code == 404 and a.json() == b.json(), (who, a.text[:200])
            assert d[0]["draft"]["text"][:30] not in a.text
    finally:
        _done(W)


# ── FU-2953 (P17.22 clause 6) - an ACP run as the delivered move's artefact, listed on the trace ─────────────────────
def test_fu2953_an_acp_run_is_named_by_the_delivered_move_read_again_and_listed_on_the_trace(monkeypatch, tmp_path):
    """FU-2953 ACCEPT: a builder's delivered move naming "acp_run:<id>" reads the run now - this commission's, its
    verdict read again by the environment verifier from the recorded end state and equal to what was recorded, PASS,
    still a lead - and keeps its ids, leg, verdict and the made files' sha256 (never a prompt's or an agent's text);
    an unknown run, another commission's, a FAIL, a recorded PASS whose end state says FAIL, and one marked promoted
    are each refused NO_ARTEFACT with nothing written; the trace lists the commission's runs and which one the move
    named."""
    from agentic_core.api import commissions as cm
    from agentic_core.interop.acp_client import cascade
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    monkeypatch.setattr(cm, "_store", lambda: tmp_path / "commissions.json")
    monkeypatch.setattr(cascade, "store", lambda: tmp_path / "acp_runs.json")
    from agentic_core.organism import jobs
    monkeypatch.setattr(jobs, "jobs_dir", lambda: tmp_path / "jobs")

    def commission(state="in_progress"):
        cid = "cm-" + uuid.uuid4().hex[:12]
        d = cm.read_all()
        d["commissions"][cid] = {"id": cid, "scope": "platform", "state": state, "source": {"kind": "incident"},
                                 "need": {"what": "g71 made-up"}, "history": [], "outcome": {"criteria": []}}
        cm._write(d)
        return cid

    def run(cid, **over):
        rec = {"run_id": "acr-" + uuid.uuid4().hex[:16], "commission_id": cid, "leg": "ats", "agent": "made-up",
               "hosted": False, "stop_reason": "end_turn", "refused_legs": [], "made": [
                   {"file": "fix.py", "sha256": "a" * 64}], "verdict": {"verdict": "PASS", "why": "g71"},
               "promoted": False, "state": cascade.STATE}
        rec.update(over)
        return cascade.record(rec)
    one, two = commission(), commission()
    ok, other = run(one), run(two)
    failing = run(one, stop_reason="max_tokens", verdict={"verdict": "FAIL", "why": "g71"})
    lying = run(one, refused_legs=["fs.write_outside"])              # says PASS; its end state says FAIL
    promoted = run(one, promoted=True)
    before = (tmp_path / "commissions.json").read_bytes()
    for bad in ("acr-" + "0" * 16, other["run_id"], failing["run_id"], lying["run_id"], promoted["run_id"]):
        with pytest.raises(cm.Refused) as e:
            cm.transition(one, "in_progress", "delivered", {"artefact": f"acp_run:{bad}"}, None)
        assert e.value.word == "NO_ARTEFACT", (bad, e.value.word)
        assert (tmp_path / "commissions.json").read_bytes() == before, ("a refused move wrote", bad)
    moved = cm.transition(one, "in_progress", "delivered", {"artefact": f"acp_run:{ok['run_id']}"}, None)
    kept = moved["history"][-1]["evidence"]["acp_run"]
    assert kept == {"run_id": ok["run_id"], "leg": "ats", "agent": "made-up", "verdict": "PASS",
                    "verifier": cascade.VERIFIER, "made": [{"file": "fix.py", "sha256": "a" * 64}], "promoted": False}
    assert moved["state"] == "delivered" and cascade.run_of(ok["run_id"])["promoted"] is False
    tr = cm.trace(cm.read_all()["commissions"][one])["acp_runs"]
    assert tr["label"] == cm.MEASURED and {r["run_id"] for r in tr["value"]} == {
        ok["run_id"], failing["run_id"], lying["run_id"], promoted["run_id"]}
    assert [r["run_id"] for r in tr["value"] if r["named_by_delivered_move"]] == [ok["run_id"]]
    assert other["run_id"] not in json.dumps(tr)
    three = commission()
    bare = cm.trace(cm.read_all()["commissions"][three])["acp_runs"]
    assert bare["label"] == cm.NOT_AVAILABLE and bare["value"] == []


# ── FU-2922 (P6.15) - one customer's erasure, typed back ─────────────────────────────────────────────────────────────
def test_fu2922_a_customers_record_is_erased_only_with_their_name_typed_back(client, monkeypatch, tmp_path):
    """FU-2922 ACCEPT (the erasure part): the entity's owner erases one customer's record only with the customer's name
    typed back (W1797: nothing, the wrong case or a trailing space is refused 409, nothing changed); another entity's
    owner is answered 404 before anything is asked, and the customer's id under another entity names nothing; the name,
    note, request words, move notes and the words of a rating are blanked, a tombstone left and the record's place kept
    (nothing deleted; the scores given stay counted); a second erasure is refused; the act is on W1797's list with the
    page that asks it through AskPerson."""
    from agentic_core.api import _irreversible as I
    from agentic_core.customers import records as rc
    W = _world(client, monkeypatch, tmp_path, "g71k")
    H, ea, eb = W["H"], W["ea"], W["eb"]
    try:
        base = f"/api/v1/vsb/{ea}/customers"
        name = f"G71 Made-up Customer {uuid.uuid4().hex[:4]}"
        cid = _got(client.post(base, headers=H["ann"], json={"name": name, "note": "g71 likes rye",
                                                              "made_up": True}))["customer"]["customer_id"]
        keep = _got(client.post(base, headers=H["ann"], json={"name": "G71 Another", "made_up": True}))["customer"]
        rid = _got(client.post(f"{base}/{cid}/requests", headers=H["ann"], json={"what": "g71 a late loaf"}))[
            "request"]["request_id"]
        _got(client.post(f"{base}/requests/{rid}/move", headers=H["ann"], json={"to": "answered", "note": "g71 sorry"}))
        _got(client.post(f"{base}/requests/{rid}/rating", headers=H["ann"], json={
            "score": 3, "given_on": "2026-12-01", "how_given": "in writing", "customer_words": "g71 it was fine"}))
        store = pathlib.Path(rc.path(ea))
        before = store.read_bytes()
        for bad in (None, "", name.lower(), name + " "):
            r = client.post(f"{base}/{cid}/erase", headers=H["ann"], params=None if bad is None else {"confirm": bad})
            assert r.status_code == 409 and "typed back exactly" in r.json()["detail"], (bad, r.text[:200])
        assert store.read_bytes() == before, "a refused erasure changed the store"
        for url, who in ((f"{base}/{cid}/erase", "r"), (f"/api/v1/vsb/{eb}/customers/{cid}/erase", "ann")):
            r = client.post(url, headers=H[who], params={"confirm": name})
            assert r.status_code == 404, (url, who, r.text[:200])
        assert store.read_bytes() == before
        out = _got(client.post(f"{base}/{cid}/erase", headers=H["ann"], params={"confirm": name}))
        assert out["erased"] is True and out["requests"] == 1 and out["ratings"] == 1
        doc = json.loads(store.read_text(encoding="utf-8"))
        t = json.dumps(doc)
        for words in (name, "g71 likes rye", "g71 a late loaf", "g71 sorry", "g71 it was fine"):
            assert words not in t, ("not erased", words)
        c = doc["customers"][cid]
        assert c["name"] == rc.ERASED_CUSTOMER and c["erased"] is True and c["tombstone"]["at"]
        assert doc["customers"][keep["customer_id"]]["name"] == "G71 Another", "another customer was touched"
        assert doc["requests"][rid]["rating"]["score"] == 3, "a score given was taken back"
        lst = _got(client.get(base, headers=H["ann"]))
        assert lst["ratings"]["given"]["3"] == 1 and cid in json.dumps(lst)
        r = client.post(f"{base}/{cid}/erase", headers=H["ann"], params={"confirm": rc.ERASED_CUSTOMER})
        assert r.status_code == 409, r.text[:200]
        row = I.IRREVERSIBLE_ACTS["POST /api/v1/vsb/{vsb_id}/customers/{customer_id}/erase"]
        assert row["param"] == "confirm" and row["page"] == "components/enterprise/CustomersPanel.tsx"
        page = " ".join((SRC / row["page"]).read_text(encoding="utf-8").split())
        assert "<AskPerson " in page and "typeBack={{" in page and "?confirm=" in page
        assert "CustomersPanel vsbId={selected}" in (SRC / "pages/enterprise/VSBCockpit.tsx").read_text("utf-8")
    finally:
        _done(W)


# ── FU-2918 (P6.13 clause 2) - the Chief instructed by the local voice; 'speak to the Chief' lands there ────────────
def test_fu2918_the_chiefs_instruction_fields_take_the_local_voice_and_speak_to_the_chief_lands_there():
    """FU-2918 ACCEPT: both of the Chief's instruction fields (the Board of Directors' and the cockpit's Chief tab) take
    the voice the AI CEO chat takes - a WAV made in the tab and posted to /api/v1/describe/voice, heard by the local
    transcriber only, nothing Arabic entered, the recording not kept, appended to the field and never sent on its own -
    and neither draws the browser's speech recognition there; the avatar's 'speak to the Chief' lands on the Board tab,
    where the Chief is instructed (its route on the catalogue's whitelist)."""
    from agentic_core.avatars.api import ALLOWED_NAVIGATION_ROUTES, _suggest_areas
    comp = (SRC / "components/LocalVoiceButton.tsx").read_text(encoding="utf-8")
    code = "\n".join(line for line in comp.splitlines() if not line.lstrip().startswith("//"))
    assert "blobToWav(" in code and "VOICE_ROUTE = '/api/v1/describe/voice'" in code and "axios.post(VOICE_ROUTE, fd)" in code
    assert "SpeechRecognition" not in code and "avatar/transcribe" not in code, "the button reaches another engine"
    assert "heardArabic(text)" in code and "chunks.length = 0" in code
    assert "if (!on) return;" in code, "it listens where no local transcriber is installed"
    assert "onTranscript(" in code and "axios.post('/api/v1/vsb" not in code and "chief/instruct" not in code
    for page, setter in (("pages/enterprise/BoardOfDirectors.tsx", "setInstruction"),
                         ("pages/enterprise/VSBCockpit.tsx", "setChiefText")):
        t = (SRC / page).read_text(encoding="utf-8")
        box = t[t.index('placeholder="Give your Chief an instruction') if page.endswith("BoardOfDirectors.tsx")
                else t.index("Instruct this entity's Chief"):]
        box = box[:box.index("Delegate a timelined") if page.endswith("BoardOfDirectors.tsx") else box.index("Issue instruction")]
        assert "<LocalVoiceButton" in box and f"{setter}(prev => (prev ? prev + ' ' : '') + text)" in box, page
        assert "<DictateButton" not in box, (page, "the browser's dictation is still on the Chief's field")
    for words in ("I want to speak to the chief", "talk to the chief please", "instruct the chief"):
        top = _suggest_areas(words)[0]
        assert top["route"] == "/ceo?tab=board" and top["route"] in ALLOWED_NAVIGATION_ROUTES, (words, top)
    hub = (SRC / "pages/LivingOrganisationHub.tsx").read_text(encoding="utf-8")
    assert "{ id: 'board'," in hub and "sp.get('tab')" in hub, "the Board tab is not reached by ?tab=board"
