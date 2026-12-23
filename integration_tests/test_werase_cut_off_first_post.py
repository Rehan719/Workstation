"""W-ERASE (FU-3002 on the landing tree; found by G42c's review 1): a gap in G71's channel store (FU-2816,
agentic_core/org/comms.py). When a channel's FIRST post is cut off after its segment was written but before its head,
the channel has no head; erase_messages refused for every person (StoreUnavailable: the head is missing beside its
messages), so an erased person's words in that post were kept. Now the erasures walk such a channel by a head rebuilt in
memory from the segments present (never written), and take the person's words, account id and idempotency entries out
of every segment and bucket, "removed: erased" left where each message stood, as G71 does.

Made-up people and channels in each test's own folder; sign-in and every switch untouched; nothing leaves the machine."""
from __future__ import annotations

import json
import pathlib
import sys
import uuid
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

A, B = "acct-werase-a", "acct-werase-b"


def _channel(monkeypatch, tmp_path):
    from agentic_core.org import comms
    org = tmp_path / "org"
    monkeypatch.setattr(comms, "_channels_path", lambda v: org / v / "channels.json")
    monkeypatch.setattr(comms, "_messages_path", lambda v, c: org / v / "messages" / f"{c}.json")
    here = SimpleNamespace(ids={A, B}, board=set(), owner_id=A, label=lambda a: "a member (made-up werase)")
    c = {"channel_id": "ch-" + uuid.uuid4().hex[:12], "kind": "group", "members": [A, B]}
    v = "vsb-werase" + uuid.uuid4().hex[:6]
    (org / v).mkdir(parents=True)
    (org / v / "channels.json").write_text(json.dumps({"channels": [c]}), encoding="utf-8")
    return comms, here, c, v, org / v / "messages" / c["channel_id"]


def _cut_off(comms, monkeypatch, fn):
    """Run fn with the disk taking every file but the head (a crash between the segment and the commit)."""
    real = comms._write

    def no_head(p, d):
        if p.name == "head.json":
            raise comms.Refused(503, "the disk refused the head (made-up)")
        return real(p, d)
    monkeypatch.setattr(comms, "_write", no_head)
    with pytest.raises(comms.Refused):
        fn()
    monkeypatch.setattr(comms, "_write", real)


def _left(folder: pathlib.Path, *needles: str):
    """Every file under the channel's folder (any name), with the needles it still holds."""
    out = []
    for p in sorted(folder.rglob("*")):
        if p.is_file():
            t = p.read_text(encoding="utf-8", errors="replace")
            hit = [n for n in needles if n in t]
            if hit:
                out.append((str(p.relative_to(folder)), hit))
    return out


def _rows(folder: pathlib.Path):
    return [m for p in sorted((folder / "seg").glob("*.json"))
            for m in json.loads(p.read_text("utf-8"))["messages"]]


def test_werase_a_cut_off_first_post_is_erased_and_the_erasure_refuses_nobody(monkeypatch, tmp_path):
    """E1: B's first post into a fresh channel is cut off before its head: the channel has segments and buckets but no
    head. An erasure of anyone (A, named nowhere here) no longer refuses, and keeps B's row (what was committed cannot be
    told, so another person's words are never dropped). B's erasure then leaves nothing of B in any file under the
    channel's folder (account id, words, key token), "removed: erased" where the message stood. No head is written:
    every ordinary read and post of the channel is still refused (G71's L6), never read as a fresh channel."""
    comms, here, c, v, folder = _channel(monkeypatch, tmp_path)
    _cut_off(comms, monkeypatch, lambda: comms.post(v, c, B, here, "WERASE-B-FIRST words", "b-first", None, False, []))
    assert not (folder / "head.json").exists() and _left(folder, B, "WERASE-B-FIRST"), "no cut-off first post planted"
    comms.erase_messages(A)                             # was StoreUnavailable for every person
    assert _left(folder, "WERASE-B-FIRST"), "another person's words were dropped"
    comms.erase_messages(B)
    tok = comms._token(B, "b-first")
    assert not _left(folder, B, "WERASE-B-FIRST", tok, "b-first"), "the erased person outlived the erasure"
    rows = _rows(folder)
    assert len(rows) == 1 and rows[0]["seq"] == 1 and rows[0]["author"] is None and rows[0]["body"] is None
    assert comms.REMOVED[rows[0]["tombstone"]["by_role"]] == "removed: erased"
    assert rows[0]["author_label"] == comms.ERASED_LABEL and rows[0]["versions"] == []
    assert not (folder / "head.json").exists(), "a head was invented"
    with pytest.raises(comms.Refused) as e:
        comms.read_messages(v, c["channel_id"])
    assert e.value.status == 503
    with pytest.raises(comms.Refused) as e:
        comms.post(v, c, A, here, "WERASE A after", "a-after", None, False, [])
    assert e.value.status == 503 and not (folder / "head.json").exists()


def test_werase_a_cut_off_after_later_posts_is_erased_and_the_channel_goes_on(monkeypatch, tmp_path):
    """E2: A and B post (committed), then B's later post is cut off before its head; B's erasure leaves nothing of B in
    any file, A's words stay, B's committed message reads "removed: erased", and the channel goes on."""
    comms, here, c, v, folder = _channel(monkeypatch, tmp_path)
    comms.post(v, c, A, here, "WERASE A's words", "a-1", None, False, [])
    comms.post(v, c, B, here, "WERASE-B committed", "b-1", None, False, [])
    _cut_off(comms, monkeypatch, lambda: comms.post(v, c, B, here, "WERASE-B-LATER cut", "b-2", None, False, []))
    assert _left(folder, "WERASE-B-LATER"), "no cut-off later post planted"
    comms.erase_messages(B)
    assert not _left(folder, B, "WERASE-B", comms._token(B, "b-1"), comms._token(B, "b-2"))
    got = comms.read_messages(v, c["channel_id"])
    assert [m["seq"] for m in got["messages"]] == [1, 2] and got["messages"][0]["body"] == "WERASE A's words"
    assert got["messages"][1]["tombstone"]["by_role"] == "erased"
    m, new = comms.post(v, c, A, here, "WERASE A goes on", "a-2", None, False, [])
    assert new and m["seq"] == 3


def test_werase_the_pair_channel_shares_the_store_and_the_head_is_never_invented(monkeypatch, tmp_path):
    """E3: G42's two-entity pair channel keeps its messages in this same _Log (its own folder, no one-document file): a
    first post cut off there is walked by the erasure too. A pair's walker shaped as G42's erase_between (head,
    drop_uncommitted, segments, forget_keys) reaches it inside _erasure_walk and refuses outside it; a head rebuilt for
    the erasure is never written (put_head and append refuse it)."""
    from agentic_core.org import comms
    log = comms._Log(tmp_path / "between" / "vsb-a__vsb-b", None, "the pair's channel")
    m = {"message_id": "msg-" + "e" * 12, "seq": 1, "author": B, "author_label": "a made-up person",
         "parts": [{"kind": "text", "text": "WERASE-PAIR words"}], "idempotency_key": "p-1", "at": comms._now()}
    _cut_off(comms, monkeypatch, lambda: log.append([m], comms._new_head()))
    with pytest.raises(comms.Refused):
        log.head()

    @comms._erasure_walk
    def erase_pair(account_id):
        with log.lock():
            h = log.head()
            log.drop_uncommitted(h)
            erased, toks = set(), set()
            for k in range(1, log.seg_of(h, h["seq"]) + 1 if h["seq"] else 1):
                rows = log.segment(k, h)
                for r in rows:
                    if r.get("author") == account_id:
                        toks.add(comms._token(account_id, r["idempotency_key"]))
                        r.update({"author": None, "author_label": comms.ERASED_LABEL, "parts": [],
                                  "idempotency_key": None, "tombstone": {"by_role": "erased", "at": comms._now()}})
                        erased.add(r["seq"])
                log.put_segment(k, rows)
            log.forget_keys(erased, toks)
            with pytest.raises(comms.Refused):
                log.put_head(h)
            with pytest.raises(comms.Refused):
                log.append([dict(m, seq=h["seq"] + 1)], h)
    erase_pair(B)
    assert not _left(log.dir, B, "WERASE-PAIR", comms._token(B, "p-1")), "the pair channel kept the erased person"
    assert not log.head_path.exists()
    with pytest.raises(comms.Refused):
        log.head()


def test_werase_an_imported_subjects_erasure_reaches_a_headless_channel(monkeypatch, tmp_path):
    """E4: an imported batch cut off before its head leaves a headless channel; the imported subject's erasure
    (tombstone_imported) walks it too and blanks their words."""
    comms, here, c, v, folder = _channel(monkeypatch, tmp_path)
    imp = comms.imported_channel_id("werase-ws-" + uuid.uuid4().hex[:6])
    rows = [{"ws_id": "werase-w-1", "author_ref": "p-werase", "author_label": "a made-up imported person",
             "body": "WERASE-IMPORTED words", "at": "2025-01-02T03:04:05Z"}]
    _cut_off(comms, monkeypatch, lambda: comms.append_batch(v, imp, rows))
    ifolder = folder.parent / imp
    assert _left(ifolder, "WERASE-IMPORTED") and not (ifolder / "head.json").exists()
    assert comms.tombstone_imported(v, ["p-werase"], {"at": comms._now()}) == 1
    assert not _left(ifolder, "WERASE-IMPORTED", "p-werase", "a made-up imported person")


def test_werase_r1_a_cut_off_posts_key_outlives_a_later_post_that_took_its_number(monkeypatch, tmp_path):
    """E5 (review 1): B's post is cut off before its head, then A's next post takes its number (append drops B's row);
    B's key entry (a token of B's account id and key) stayed in its bucket, pointing at A's row, and B's erasure did
    not take it out (no row of B's was left to name it). The erasure takes out every key entry no kept row answers to;
    A's own key entries stay (A's post is still found by its key)."""
    comms, here, c, v, folder = _channel(monkeypatch, tmp_path)
    comms.post(v, c, A, here, "WERASE A one", "a-1", None, False, [])
    _cut_off(comms, monkeypatch, lambda: comms.post(v, c, B, here, "WERASE-B-TAKEN words", "b-taken", None, False, []))
    comms.post(v, c, A, here, "WERASE A two", "a-2", None, False, [])
    tok = comms._token(B, "b-taken")
    assert _left(folder, tok) and not _left(folder, "WERASE-B-TAKEN"), "no orphaned key planted"
    comms.erase_messages(B)
    assert not _left(folder, B, "WERASE-B", tok), "the erased person's key token outlived the erasure"
    assert _left(folder, comms._token(A, "a-1")) and _left(folder, comms._token(A, "a-2"))
    m, new = comms.post(v, c, A, here, "WERASE A two", "a-2", None, False, [])
    assert not new and m["seq"] == 2


def test_werase_r1_a_dead_writers_temporary_file_is_taken_out_by_the_erasure(monkeypatch, tmp_path):
    """E6 (review 1): a writer killed inside atomic_write_json before its replace leaves ".<name>.<random>.tmp" beside
    the store holding the whole document (B's words and account id), in the channel's folder or beside its one-document
    file. The erasure (holding the channel's lock, under which every write happens) takes such files out; A's words in
    the live segment stay and no head is written."""
    comms, here, c, v, folder = _channel(monkeypatch, tmp_path)
    _cut_off(comms, monkeypatch, lambda: comms.post(v, c, B, here, "WERASE-B-DEAD words", "b-dead", None, False, []))
    seg = folder / "seg" / "000001.json"
    doc = json.loads(seg.read_text("utf-8"))
    doc["messages"].append({"message_id": "msg-" + "a" * 12, "seq": 2, "author": A, "author_label": "x",
                            "body": "WERASE A beside", "versions": [], "at": doc["messages"][0]["at"]})
    seg.write_text(json.dumps(doc), encoding="utf-8")
    for p in (folder / "seg" / ".000001.json.k1l2m3.tmp", folder / ".head.json.n4o5p6.tmp",
              folder.parent / f".{c['channel_id']}.json.q7r8s9.tmp"):
        p.write_text(json.dumps(doc), encoding="utf-8")
    comms.erase_messages(B)
    assert not _left(folder, B, "WERASE-B-DEAD"), "a dead writer's temporary file kept the erased person"
    assert not _left(folder.parent, B, "WERASE-B-DEAD"), "a temporary file beside the store kept the erased person"
    assert _left(folder, "WERASE A beside") and not (folder / "head.json").exists()
