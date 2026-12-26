"""G37 (merged round: BM-17 W3118, BM-18 W3119, BM-19 W3120; P16.32 (the design's P16.11a), P16.21, P16.22). Migration
4: one data subject's erasure in imported records, the bundle (A08's snapshot format: the ONE bundle format), restore
and exit.

One guard per absorbed brief (test_w3118_ for P16.32, test_w3119_ for P16.21, test_w3120_ for P16.22), each driving
its ACCEPT clauses, the erase -> bundle -> restore -> replay leg, the untrusted archive's limits, a route guard and a
static guard over every module the round wrote. Every record is made up here (made-up names and example.com
addresses); sign-in is turned on by monkeypatch in each test's own process; nothing leaves the machine."""
from __future__ import annotations

import ast
import asyncio
import datetime
import hashlib
import io
import json
import pathlib
import shutil
import sys
import uuid
import zipfile

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
G37_MODULES = ("migration/bundle.py", "migration/restore.py")


@pytest.fixture(autouse=True)
def _own_customer_list(monkeypatch, tmp_path):
    from agentic_core.migration import mandate as _m
    monkeypatch.setattr(_m, "customer_entities_path", lambda: tmp_path / "g37_customer_entities.json")


@pytest.fixture(autouse=True)
def _own_snapshots_and_logs(monkeypatch, tmp_path):
    """A bundle reads from A08's snapshot: each test keeps its snapshots, its grant ledger and its access log in its
    own folder; the bundles held on the server are taken out when it ends."""
    from agentic_core.auth import access_grants as AG
    from agentic_core.mcp import grants as G
    from agentic_core.ops import snapshots as SN
    monkeypatch.setattr(SN, "folder", lambda: tmp_path / "g37_snapshots")
    monkeypatch.setattr(G, "ledger_path", lambda: tmp_path / "g37_grants.json")
    monkeypatch.setattr(AG, "log_path", lambda: tmp_path / "g37_access_log.jsonl")
    yield
    from agentic_core.migration import bundle as B
    shutil.rmtree(B.folder(), ignore_errors=True)


@pytest.fixture(autouse=True)
def _leave_no_migration_records():
    """What a test here made under data/migrations/ is taken out when it ends."""
    from agentic_core.migration import mandate as _m
    root = pathlib.Path(_m.root())
    before = {p for p in root.rglob("*")} if root.exists() else set()
    existed = root.exists()
    yield
    if not root.exists():
        return
    if not existed:
        shutil.rmtree(root, ignore_errors=True)
        return
    made = sorted((p for p in root.rglob("*") if p not in before), key=lambda p: len(p.parts), reverse=True)
    for p in made:
        if p.is_dir() and not p.is_symlink():
            shutil.rmtree(p, ignore_errors=True)
        elif p.exists() or p.is_symlink():
            p.unlink(missing_ok=True)


@pytest.fixture(scope="module")
def g37_client():
    from fastapi.testclient import TestClient as _TC
    from agentic_core.app_mvp import app
    from agentic_core.organism import heartbeat as _hb
    with _TC(app, raise_server_exceptions=True) as c:
        async def _stop():
            _hb.heartbeat.stop()
            t = _hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
            w = [x for x in list(getattr(_hb.heartbeat, "_job_workers", {}).values()) if not x.done()]
            if w:
                await asyncio.wait(w, timeout=120)
        c.portal.call(_stop)
        yield c


def _people(monkeypatch, tmp_path, tag, users=("a", "b"), admins=("rep", "adm")):
    from agentic_core.auth import core
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    store = tmp_path / f"{tag}_users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    run = uuid.uuid4().hex[:6]
    pw = f"{tag} a made-up password {run}"
    full = {k: f"{tag}-{k}-{run}" for k in tuple(users) + tuple(admins)}
    store.write_text(json.dumps({
        n: {"user_id": f"{n}-id", "username": n, "role": "admin" if k in admins else "user",
            "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-11-29T00:00:00Z", "api_keys": []}
        for k, n in full.items()}), encoding="utf-8")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    who = {k: {"username": n, "user_id": f"{n}-id", "role": "admin" if k in admins else "user"}
           for k, n in full.items()}
    return full, who, pw


def _entity(owner_name, owner_id, tag="G37"):
    from agentic_core.api import vsb as V
    vid = f"vsb-{uuid.uuid4().hex[:10]}"
    V._save_vsb({"vsb_id": vid, "name": f"{tag} made-up business {vid[-4:]}", "owner_id": owner_name,
                 "owner_account_id": owner_id, "stage": "launch", "status": "operating",
                 "created_at": "2026-12-01T00:00:00Z"})
    return vid


def _in(days=0.0, hours=0.0):
    t = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=days, hours=hours)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _doc(vid):
    from agentic_core.migration import synthetic
    return {"entity_target": {"kind": "existing", "vsb_id": vid},
            "sources": [{"source_id": synthetic.make_source()["source_id"]}],
            "datasets": ["customers", "invoices"], "operations": ["read", "stage", "import", "export"],
            "purposes": ["move the business's own records onto the platform"], "expires_at": _in(days=30),
            "basis_of_authority": "the business's sole director (as stated)"}


def _land(mid, by, name, data):
    from agentic_core.migration import staging as ST
    item, p = ST.new_upload(mid)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return ST.land(mid, item, name, by=by)


def _sme(rep, vid, n=6, tag="g37"):
    """The reference SME: a made-up business, its mandate, n made-up customers imported through every zone, a
    crosswalk entry whose source id is a customer's own address, and a fidelity ledger over them."""
    from agentic_core.migration import crosswalk as XW, execute as X, fidelity as FD, mandate as M, spec as S
    from agentic_core.migration import staging as ST
    run = uuid.uuid4().hex[:8]
    mid = M.make(_doc(vid), by=rep)["mandate_id"]
    people = [(f"Madeup{chr(65 + i)} Person{run}", f"madeup{i}.{run}@example.com", f"{10 + i}.50") for i in range(n)]
    csv = "name,email,amount\n" + "".join(f"{a},{b},{c}\n" for a, b, c in people)
    _land(mid, rep, "customers.csv", csv.encode("utf-8"))
    ST.normalise(mid, S.identity())
    ST.validate(mid, S.identity())
    refs, wids = {}, {}
    for r in ST.zone_records(mid, "validated"):
        wids[r["values"]["name"]] = X.upsert(mid, r["source_ref"], r["values"])
        refs[r["values"]["name"]] = r["source_ref"]
    first = people[0]
    got = XW.resolve(mid, "directory", "record", first[1], {"exact_external_id": f"EXT-{run}"},
                     [{"ws_id": wids[first[0]], "keys": {"exact_external_id": f"EXT-{run}"}}], by=rep)
    assert "entry" in got and got["entry"]["ws_id"] == wids[first[0]], got
    led = FD.account(mid, "customers.csv", f"snap-{run}", sorted(refs.values()),
                     {"operational": sorted(refs.values())}, by=rep)
    return {"mid": mid, "people": people, "refs": refs, "wids": wids, "ledger": led["ledger_id"], "run": run}


def _bytes_under(folder, word):
    folder = pathlib.Path(folder)
    if not folder.exists():
        return []
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*")
                  if p.is_file() and word.encode("utf-8") in p.read_bytes())


def _zip_bytes(path):
    out = b""
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            out += z.read(n)
    return out


def _rezip(src, dst, change):
    """A copy of a bundle with its members changed by change(name, bytes) -> bytes or None (dropped)."""
    with zipfile.ZipFile(src) as zi, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zo:
        for n in zi.namelist():
            b = change(n, zi.read(n))
            if b is not None:
                zo.writestr(n, b)
    return dst


# ── W3118 (BM-17, P16.32): one data subject's erasure in imported records ─────────────────────────────────────────

def test_w3118_one_subjects_erasure_tombstones_every_row_keeps_the_key_and_the_ledger_and_replays_after_a_restore(
        monkeypatch, tmp_path):
    """W3118 (BM-17, P16.32). ACCEPT:
    L1 retention.erase_subject finds the subject through the crosswalk (every source reference joined to their
       Workstation id) and erases them through the ONE journal: a model, a loop principal, the biobus, another person
       and a free-text reason are refused;
    L2 no personal value of the subject remains in any zone, crosswalk or log row (a scan of the mandate's folder,
       the access grant log and the journal); every row is kept, its personal fields a tombstone {erased_at,
       journal_id, reason} naming the journal's line; the crosswalk's chain still reads whole, and a personal field
       changed in a live entry is refused (the seal);
    L3 every other subject's digests are recomputable (the key kept); the subject's digests joined the erased set,
       and the ledger still balances with its counts unchanged;
    L4 the journal replays after an A08 restore: the subject's rows, brought back, are tombstoned again and the
       erased set made again."""
    from agentic_core import retention as R
    from agentic_core.auth import access_grants as AG, erase_person as EP
    from agentic_core.config import data_path
    from agentic_core.migration import crosswalk as XW, fidelity as FD, mandate as M, staging as ST
    from agentic_core.ops import snapshots as SN
    assert EP.held() is None, "a hold was left by an earlier test"
    full, who, _ = _people(monkeypatch, tmp_path, "w3118")
    rep = who["rep"]
    vid = _entity(full["rep"], rep["user_id"])
    sme = _sme(rep, vid)
    mid = sme["mid"]
    (name, email, _), (other, other_email, _) = sme["people"][0], sme["people"][1]
    wid = sme["wids"][name]
    folder = M.zone_path(mid)
    assert _bytes_under(folder, name) and _bytes_under(folder, email), "the fixture must hold the subject first"
    AG.log_path().write_text("", encoding="utf-8")
    #  L1
    for bad in ({"username": "biobus", "user_id": "biobus", "role": "service"},
                {**rep, "role": "loop_principal"}, who["a"]):
        with pytest.raises(R.Refused):
            R.erase_subject(mid, wid, by=bad)
    with pytest.raises(R.Refused):
        R.erase_subject(mid, wid, by=rep, reason=f"{name} asked by {email}")
    with pytest.raises(R.Refused):
        R.erase_subject(mid, "ws-" + "0" * 20, by=rep)
    snap = SN.take(by="w3118")["snapshot"]
    out = R.erase_subject(mid, wid, by=rep)
    assert out["source_refs"] == 2 and out["journal"].startswith("journalled"), out
    #  L2
    for word in (name, email):
        assert _bytes_under(folder, word) == [], (word, _bytes_under(folder, word))
        assert word not in AG.log_path().read_text(encoding="utf-8")
        assert word not in EP.journal_paths()[0].read_text(encoding="utf-8")
    assert _bytes_under(folder, other) and _bytes_under(folder, other_email), "another subject stays"
    line = [e for e in EP.read_journal(strict=True) if e.get("event") == "subject_erased"
            and e.get("mandate_id") == mid][-1]
    #  minimised evidence: a reference the platform made as it is, the customer's own id only as a keyed digest
    assert line["by"] == rep["user_id"] and line["source_refs"] == [sme["refs"][name]]
    assert line["source_digests"] == [FD.keyed(mid, "subject|" + email)]
    assert EP.subject_refs(line) == [sme["refs"][name]], "erased: nothing of the address is left to match"
    ref = sme["refs"][name]
    kept = 0
    for z in ST.ZONES + (ST.AFTER_VALIDATED,):
        for k, v in ST._zone_read(mid, z).items():
            if isinstance(v, dict) and v.get("source_ref") == ref:
                assert v["erased"] is True and v["tombstone"]["journal_id"] == line["id"], (z, v)
                assert v["tombstone"]["reason"] == R.SUBJECT_REASONS[0] and v["tombstone"]["erased_at"]
                kept += 1
    assert kept >= 4, "every zone's row is kept as a tombstone (raw, normalised, validated, imported), never deleted"
    assert ST._read(mid)["records"][ref]["tombstone"]["journal_id"] == line["id"]
    es = XW.entries(mid, checked=True)
    tombs = [e for e in es if "tombstone" in e]
    assert len(tombs) == 2 and all(e["source_id"] == XW.ERASED and e["ws_id"] is None for e in tombs), tombs
    assert all(e["tombstone"]["journal_id"] == line["id"] for e in tombs)
    raw = json.loads(XW._path(mid).read_text(encoding="utf-8"))
    live = next(e for e in raw["entries"] if "tombstone" not in e and e["source_id"] == sme["refs"][other])
    live["source_id"] = "a planted rewrite"
    XW._path(mid).write_text(json.dumps(raw), encoding="utf-8", newline="\n")
    with pytest.raises(XW.Rewritten):
        XW.entries(mid, checked=True)
    live["source_id"] = sme["refs"][other]
    XW._path(mid).write_text(json.dumps(raw), encoding="utf-8", newline="\n")
    XW.entries(mid, checked=True)
    #  L3
    assert FD.key_path(mid).is_file(), "one subject's erasure never touches the key"
    lg = FD.ledgers(mid, rep)[0]
    FD.check(lg)
    assert lg["count"] == len(sme["refs"]) and lg["dispositions"]["operational"]["count"] == len(sme["refs"])
    assert FD.member(mid, sme["refs"][other]) in lg["dispositions"]["operational"]["members"]
    assert lg["erased"] == [FD.member(mid, ref)] and FD.erased_members(mid) == sorted(
        [FD.member(mid, ref), FD.member(mid, email)])
    #  L4
    rows = [r["path"] for r in SN.manifest(snap)["files"] if r["path"].startswith(f"migrations/{mid}/")]
    for rel in rows:                                                  # the Owner's disk restore, as a test can
        dst = pathlib.Path(data_path(rel))
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SN.folder() / snap / "files" / rel, dst)
    assert _bytes_under(folder, email), "the restore did not bring the subject back: the leg would prove nothing"
    assert FD.erased_members(mid) == []
    assert EP.subject_refs(line) == sorted([sme["refs"][name], email]), "the digest finds the restored address"
    rep_ = EP.replay(via="w3118 disk restore")
    assert rep_["stopped"] is None and rep_["held"] is None and line["id"] in rep_["erased_again"], rep_
    assert _bytes_under(folder, name) == [] and _bytes_under(folder, email) == []
    assert FD.erased_members(mid) == sorted([FD.member(mid, ref), FD.member(mid, email)])
    FD.check(FD.ledgers(mid, rep)[0])
    XW.entries(mid, checked=True)


# ── W3119 (BM-18, P16.21): the bundle ────────────────────────────────────────────────────────────────────────────

def test_w3119_the_bundle_is_a08s_format_holds_no_secret_names_every_omission_and_resumes_to_the_same_digests(
        monkeypatch, tmp_path):
    """W3119 (BM-18, P16.21). ACCEPT:
    L1 ONE FORMAT: the manifest is A08's snapshot shape and format (contract StoreSnapshot), its files the partitions
       in order with A08's row (path, bytes, sha256, records), the statement said, signed by this installation and
       sealed by the mandate's key; no key of this installation or the mandate is in its bytes;
    L2 a secret-shaped string anywhere refuses the whole bundle and nothing is kept; a field named like a credential
       is left out and listed as an omission with its reason; an omission without a reason is refused;
    L3 a kill mid-export, then a resume, gives the same partition digests as a run never killed; a resume after an
       erasure journalled since its snapshot is refused;
    L4 an erased subject is never in a bundle: listed as "erased on <date>", their name and address nowhere;
    L5 an administrator's export of a customer business needs a current grant (logged to the customer); another
       person meets 404; a model is refused."""
    from agentic_core import retention as R
    from agentic_core.auth import access_grants as AG
    from agentic_core.migration import bundle as B, execute as X, fidelity as FD, staging as ST
    from agentic_core.ops import contracts as C, snapshots as SN
    full, who, _ = _people(monkeypatch, tmp_path, "w3119")
    rep = who["rep"]
    vid = _entity(full["rep"], rep["user_id"])
    sme = _sme(rep, vid, n=7)
    mid = sme["mid"]
    #  L1
    made = B.export({"entity": vid}, by=rep)
    man = made["manifest"]
    assert C.check("StoreSnapshot", man) == [] and man["format"] == SN.FORMAT
    assert [r["path"] for r in man["files"]] == [f"bundle/{p}.jsonl" for p in B.PARTITIONS]
    assert set(man["files"][0]) == {"path", "stores", "bytes", "sha256", "records"}
    assert man["bundle"]["statement"] == B.STATEMENT and B.STATEMENT in man["said"]
    assert man["bundle"]["snapshot"] in man["said"] and man["bundle"]["mandates"] == [mid]
    import hmac as _hmac
    assert man["bundle"]["signature"] == _hmac.new(B.install_key(), ("bundle|" + B.manifest_digest(man)).encode(),
                                                   hashlib.sha256).hexdigest(), "signed by this installation's key"
    assert man["bundle"]["mandate_seals"][mid] == FD.keyed(mid, "bundle|" + man["bundle"]["manifest_digest"])
    data = _zip_bytes(made["path"])
    for k in (B.install_key(), FD.key(mid)):
        assert k.hex().encode() not in data and k not in data
    rows = {}
    with zipfile.ZipFile(made["path"]) as z:
        assert sorted(z.namelist()) == sorted(["MANIFEST.json"] + [f"files/bundle/{p}.jsonl" for p in B.PARTITIONS])
        for p in B.PARTITIONS:
            rows[p] = [json.loads(x) for x in z.read(f"files/bundle/{p}.jsonl").decode().splitlines() if x]
    assert len(rows["data"]) == 7 and rows["organisation"][0]["store"] == f"vsb_entities/{vid}.json"
    assert all(o["why"] for o in man["omitted"])
    #  L2
    with pytest.raises(B.Refused):
        B.omit({}, "something", "")
    bad = json.loads(json.dumps(man))
    bad["omitted"].append({"path": "a thing", "why": ""})
    with pytest.raises(B.Refused):
        B.check_manifest(bad)
    p = ST._zone_store(mid, ST.AFTER_VALIDATED)
    d = json.loads(p.read_text(encoding="utf-8"))
    k0 = sorted(d)[0]
    d[k0]["values"]["api_token"] = "a made-up value"
    p.write_text(json.dumps(d), encoding="utf-8", newline="\n")
    made2 = B.export({"entity": vid}, by=rep)
    assert any("api_token" in o["path"] and o["why"] == B.CREDENTIAL_FIELD_SAID for o in made2["manifest"]["omitted"])
    assert b"a made-up value" not in _zip_bytes(made2["path"])
    planted = "ghp_" + hashlib.sha256(sme["run"].encode()).hexdigest()[:36]
    d[k0]["values"]["note"] = f"made up {planted}"
    p.write_text(json.dumps(d), encoding="utf-8", newline="\n")
    before = sorted(x.name for x in B.folder().iterdir())
    with pytest.raises(B.Refused) as e:
        B.export({"entity": vid}, by=rep)
    assert "secret" in str(e.value)
    assert sorted(x.name for x in B.folder().iterdir()) == before, "a refused bundle keeps nothing"
    del d[k0]["values"]["note"], d[k0]["values"]["api_token"]
    p.write_text(json.dumps(d), encoding="utf-8", newline="\n")
    #  L3
    monkeypatch.setattr(B, "CHECKPOINT_EVERY", 2)

    class Killed(Exception):
        pass

    def kill(name, n):
        if name == "data" and n == 5:
            raise Killed()
    with pytest.raises(Killed):
        B.export({"entity": vid}, by=rep, _rows_hook=kill)
    work = [x for x in B.folder().iterdir() if x.name.endswith(".partial")]
    assert len(work) == 1
    prog = json.loads((work[0] / "progress.json").read_text(encoding="utf-8"))
    assert prog["parts"]["data"] == {"done": False, "count": 4, "bytes": prog["parts"]["data"]["bytes"]}
    bid = prog["bundle_id"]
    with open(work[0] / "files" / "bundle" / "data.jsonl", "ab") as f:
        f.write(b'{"half a line written when the kill came')
    resumed = B.export({"entity": vid}, by=rep, resume=bid)
    whole = B.export({"entity": vid}, by=rep)
    a = {r["path"]: r["sha256"] for r in resumed["manifest"]["files"]}
    b = {r["path"]: r["sha256"] for r in whole["manifest"]["files"]}
    assert {k: v for k, v in a.items() if k != "bundle/recovery.jsonl"} == \
        {k: v for k, v in b.items() if k != "bundle/recovery.jsonl"}, "a resume makes the same digests"
    assert resumed["manifest"]["bundle"]["snapshot"] == prog["snapshot"]
    with pytest.raises(Killed):
        B.export({"entity": vid}, by=rep, _rows_hook=kill)
    bid2 = json.loads(next(x for x in B.folder().iterdir() if x.name.endswith(".partial"))
                      .joinpath("progress.json").read_text(encoding="utf-8"))["bundle_id"]
    from agentic_core.auth import erase_person as EP
    real = EP.read_journal
    fake = {"id": "erj-0000000w3119", "version": 1, "at": "2999-01-01T00:00:00Z", "event": "subject_erased",
            "mandate_id": mid, "extent": "subject", "source_refs": ["up-0000000000000000:0:1"], "provenance": {}}
    with monkeypatch.context() as mp:
        mp.setattr(EP, "read_journal", lambda strict=False: real(strict) + [fake])
        with pytest.raises(B.Refused) as e:
            B.export({"entity": vid}, by=rep, resume=bid2)
    assert "erasure" in str(e.value)
    #  second review of G37: an erasure journalled WHILE a bundle is made (no kill, no resume) refuses it too
    with monkeypatch.context() as mp:
        def journalled_meanwhile(name, n):
            if name == "data" and n == 1:
                mp.setattr(EP, "read_journal", lambda strict=False: real(strict) + [fake])
        with pytest.raises(B.Refused) as e:
            B.export({"entity": vid}, by=rep, _rows_hook=journalled_meanwhile)
    assert "erasure" in str(e.value)
    assert not [x for x in B.folder().iterdir() if x.name.endswith(".partial")], "a refused bundle keeps nothing"
    with pytest.raises(Killed):
        B.export({"entity": vid}, by=rep, _rows_hook=kill)
    bid3 = json.loads(next(x for x in B.folder().iterdir() if x.name.endswith(".partial"))
                      .joinpath("progress.json").read_text(encoding="utf-8"))["bundle_id"]
    (name, email, _) = sme["people"][0]
    R.erase_subject(mid, sme["wids"][name], by=rep)
    assert not [x for x in B.folder().iterdir()], "an erasure removes every bundle held, made or part made"
    with pytest.raises(B.Refused):
        B.export({"entity": vid}, by=rep, resume=bid3)
    #  L4
    after = B.export({"entity": vid}, by=rep)
    zb = _zip_bytes(after["path"])
    assert name.encode() not in zb and email.encode() not in zb
    assert any(o["why"].startswith("erased on ") for o in after["manifest"]["omitted"])
    with zipfile.ZipFile(after["path"]) as z:
        assert len(z.read("files/bundle/data.jsonl").decode().splitlines()) == 6
    #  L5
    adm, other = who["adm"], who["a"]
    from agentic_core.migration import mandate as M
    assert M.customer_entities_path().exists()
    with pytest.raises(B.Refused) as e:
        B.export({"entity": vid}, by=adm)
    assert e.value.status == 404
    with pytest.raises(B.Refused) as e:
        B.export({"entity": vid}, by=other)
    assert e.value.status == 404
    with pytest.raises(B.Refused) as e:
        B.export({"entity": vid}, by={"username": "biobus", "user_id": "biobus", "role": "service"})
    assert e.value.status == 403
    g = AG.request(adm, vid, ["entity"], "read", AG.PURPOSES[2], "the customer asked for their records", 2)
    AG.consent(rep, g["id"], True)
    from agentic_core.auth import owner_ids as OI
    OI.note_request("POST", False)
    n0 = len(AG.log_lines(vid))
    viaadm = B.export({"entity": vid}, by=adm)
    assert viaadm["manifest"]["bundle"]["made_as"] == "administrator under a current grant"
    #  CHANGED ON PURPOSE (G159): the grant names the entity alone, so the mandate's older partitions are asked for
    #  as their own pages ask, and each kind refused is a line the customer sees; the entity's own records are carried
    asked = AG.log_lines(vid)[n0:]
    assert asked[0]["outcome"] == "allowed" and [x["outcome"] for x in asked[1:]] == ["denied"] * len(set(B.OLDER.values()))
    assert X  # the executor module stays imported for the SME


def test_w3119_a_persons_bundle_reaches_what_erasure_reaches_and_never_another_persons_records(monkeypatch, tmp_path):
    """W3119 (BM-18, P16.21) clause 4. Each store the person's bundle takes is named with its rule (FU-3515): a record kept by the
    account's name (support tickets), one kept by the account's id (feedback), the account's own file (the
    workspace) and a SQLite row, each a store the erasure reaches by that same key, are all in it; another person's
    records in the same stores never are. A record of the person's own that names someone else is theirs, and is carried without
    that person (G186, FU-3516, the Owner's word of 2026-12-26); only the person has their own bundle."""
    import sqlite3
    from agentic_core.config import data_path
    from agentic_core.migration import bundle as B
    full, who, _ = _people(monkeypatch, tmp_path, "w3119p")
    a, b = who["a"], who["b"]
    run = uuid.uuid4().hex[:8]
    made_paths = []

    def put(rel, doc):
        p = pathlib.Path(data_path(rel))
        p.parent.mkdir(parents=True, exist_ok=True)
        old = p.read_bytes() if p.exists() else None
        made_paths.append((p, old))
        p.write_text(json.dumps(doc), encoding="utf-8", newline="\n")
    try:
        tickets = json.loads(pathlib.Path(data_path("support_tickets.json")).read_text(encoding="utf-8")) \
            if pathlib.Path(data_path("support_tickets.json")).exists() else []
        put("support_tickets.json", tickets + [
            {"id": f"t-a-{run}", "user_id": full["a"], "query": f"a's made-up ticket {run}"},
            {"id": f"t-b-{run}", "user_id": full["b"], "query": f"b's made-up ticket {run}"},
            {"id": f"t-ab-{run}", "user_id": full["a"], "query": f"shared made-up {run}", "messages": [{"by": b["user_id"]}]}])
        fb = json.loads(pathlib.Path(data_path("feedback.json")).read_text(encoding="utf-8")) \
            if pathlib.Path(data_path("feedback.json")).exists() else []
        put("feedback.json", fb + [{"id": f"f-a-{run}", "owner_id": a["user_id"], "text": f"a's made-up note {run}"},
                                   {"id": f"f-b-{run}", "owner_id": b["user_id"], "text": f"b's made-up note {run}"}])
        put(f"user_workspace/{full['a']}.json", {"owner_id": full["a"], "profile": f"a's made-up profile {run}"})
        put(f"user_workspace/{full['b']}.json", {"owner_id": full["b"], "profile": f"b's made-up profile {run}"})
        dbp = pathlib.Path(data_path("interactions.db"))
        old_db = dbp.read_bytes() if dbp.exists() else None
        made_paths.append((dbp, old_db))
        con = sqlite3.connect(str(dbp))
        con.execute("CREATE TABLE IF NOT EXISTS logs (owner_id TEXT, user_query TEXT)")
        con.execute("INSERT INTO logs (owner_id, user_query) VALUES (?, ?)", (full["a"], f"a's made-up prompt {run}"))
        con.execute("INSERT INTO logs (owner_id, user_query) VALUES (?, ?)", (full["b"], f"b's made-up prompt {run}"))
        con.commit()
        con.close()
        made = B.export({"person": a["user_id"]}, by=a)
        zb = _zip_bytes(made["path"]).decode("utf-8")
        assert b["user_id"] not in zb and full["b"] not in zb
        for t in ("a's made-up ticket", "a's made-up note", "a's made-up profile", "a's made-up prompt", "shared made-up"):
            assert f"{t} {run}" in zb, t
        for t in ("b's made-up ticket", "b's made-up note", "b's made-up profile", "b's made-up prompt"):
            assert f"{t} {run}" not in zb, t
        assert any(o["why"] == B.OTHERS_IN_YOURS_SAID for o in made["manifest"]["omitted"])
        assert made["manifest"]["bundle"]["register_walk"] > 0
        with pytest.raises(B.Refused) as e:
            B.export({"person": a["user_id"]}, by=b)
        assert e.value.status == 404
    finally:
        for p, old in reversed(made_paths):
            if old is None:
                p.unlink(missing_ok=True)
            else:
                p.write_bytes(old)


# ── W3120 (BM-19, P16.22): restore, round trip and exit ─────────────────────────────────────────────────────────

def test_w3120_restore_only_this_installs_signed_bundle_into_a_fresh_root_round_trip_equal_and_exit_deletes_nothing(
        monkeypatch, tmp_path):
    """W3120 (BM-19, P16.22). ACCEPT:
    L1 a restore into a non-empty root, or into the live data root, is refused;
    L2 a bundle this installation did not sign (no signature, another installation's key) is never restored directly;
       it is accepted only through the screens and quarantine under a mandate; a tampered bundle is refused;
    L3 only into the same business, and only by a person with authority under the mandate;
    L4 the reference SME's round trip is equal on canonical forms, written into the stores' own paths;
    L5 exit leaves every record and appends the exited state; an erasure after exit leaves the entity and its
       ledger's counts."""
    from agentic_core import retention as R
    from agentic_core.config import data_path
    from agentic_core.migration import bundle as B, fidelity as FD, mandate as M, restore as RS
    full, who, _ = _people(monkeypatch, tmp_path, "w3120")
    rep = who["rep"]
    vid = _entity(full["rep"], rep["user_id"])
    sme = _sme(rep, vid)
    mid = sme["mid"]
    made = B.export({"entity": vid}, by=rep)
    path = made["path"]
    #  L1
    full_root = tmp_path / "w3120_full"
    full_root.mkdir()
    (full_root / "something.json").write_text("{}", encoding="utf-8")
    with pytest.raises(RS.Refused) as e:
        RS.restore(path, full_root, by=rep, entity=vid)
    assert "not empty" in str(e.value)
    with pytest.raises(RS.Refused):
        RS.restore(path, data_path(), by=rep, entity=vid)
    with pytest.raises(RS.Refused):
        RS.restore(path, pathlib.Path(data_path("inside")), by=rep, entity=vid)
    #  second review of G37: a fresh-looking folder whose parent is a link into the live root is the live root
    link = tmp_path / "w3120_link_to_live"
    try:
        link.symlink_to(pathlib.Path(data_path()).resolve(), target_is_directory=True)
    except OSError:
        link = None
    if link is not None:
        with pytest.raises(RS.Refused) as e:
            RS.restore(path, link / "w3120_through_a_link", by=rep, entity=vid)
        assert "live" in str(e.value)
        assert not pathlib.Path(data_path("w3120_through_a_link")).exists()
    #  L2
    def unsign(n, raw):
        if n != "MANIFEST.json":
            return raw
        m = json.loads(raw)
        del m["bundle"]["signature"]
        return json.dumps(m).encode()
    with pytest.raises(RS.NotSigned):
        RS.restore(_rezip(path, tmp_path / "unsigned.zip", unsign), tmp_path / "r_unsigned", by=rep, entity=vid)
    other_key = tmp_path / "another_install.key"
    other_key.write_bytes(b"\x01" * 32)
    with monkeypatch.context() as mp:
        mp.setattr(B, "key_path", lambda: other_key)
        foreign = B.export({"entity": vid}, by=rep)["path"]
    shutil.copyfile(foreign, tmp_path / "foreign.zip")
    with pytest.raises(RS.NotSigned):
        RS.restore(tmp_path / "foreign.zip", tmp_path / "r_foreign", by=rep, entity=vid)
    assert not (tmp_path / "r_foreign").exists() or not any((tmp_path / "r_foreign").iterdir())
    item = RS.to_quarantine(mid, tmp_path / "foreign.zip", by=rep)
    from agentic_core.migration import staging as ST
    hist = [r for r in ST._read(mid)["records"].values() if r.get("item") == item["item_id"]]
    assert item["item_id"].startswith(ST.UPLOAD_ID) and ST._read(mid)["items"][item["item_id"]]
    assert all(h["history"][0]["zone"] == "quarantine" for h in hist)
    with pytest.raises(RS.Refused):
        RS.to_quarantine(mid, tmp_path / "foreign.zip", by=who["a"])

    def tamper(n, raw):
        return raw.replace(b"10.50", b"99.50") if n == "files/bundle/data.jsonl" else raw
    with pytest.raises(RS.Refused) as e:
        RS.restore(_rezip(path, tmp_path / "tampered.zip", tamper), tmp_path / "r_tampered", by=rep, entity=vid)
    assert not isinstance(e.value, RS.NotSigned) and "tampered" in str(e.value)
    #  L3
    other_vid = _entity(full["a"], who["a"]["user_id"])
    with pytest.raises(RS.Refused):
        RS.restore(path, tmp_path / "r_other_entity", by=rep, entity=other_vid)
    for bad in (who["a"], who["adm"], {"username": "biobus", "user_id": "biobus", "role": "service"}):
        with pytest.raises(RS.Refused):
            RS.restore(path, tmp_path / f"r_{uuid.uuid4().hex[:6]}", by=bad, entity=vid)
    #  L4
    into = tmp_path / "w3120_fresh"
    out = RS.restore(path, into, by=rep, entity=vid)
    assert out["round_trip"] == "equal on canonical forms", out
    assert (into / "vsb_entities" / f"{vid}.json").is_file()
    assert json.loads((into / "migrations" / mid / "imported" / "records.json").read_text(encoding="utf-8"))
    assert (into / "migrations" / "mandates" / f"{mid}.json").is_file()
    assert (into / "migrations" / mid / "crosswalk.json").is_file()
    #  L5
    before = {p.relative_to(M.zone_path(mid)).as_posix(): p.read_bytes() for p in M.zone_path(mid).rglob("*")
              if p.is_file()}
    ex = B.exit_entity(vid, by=rep)
    ent = json.loads(pathlib.Path(data_path("vsb_entities", f"{vid}.json")).read_text(encoding="utf-8"))
    assert ent["lifecycle_states"][-1]["state"] == "exited"
    assert ent["lifecycle_states"][-1]["bundle_digest"] == ex["manifest"]["bundle"]["manifest_digest"]
    assert ent["status"] == "operating" and ent["name"].startswith("G37 made-up business")
    for rel, raw in before.items():
        assert (M.zone_path(mid) / rel).is_file(), rel
    with pytest.raises(B.Refused):
        B.exit_entity(vid, by=who["adm"])
    counts = FD.ledgers(mid, rep)[0]["dispositions"]
    R.erase_subject(mid, sme["wids"][sme["people"][2][0]], by=rep)
    assert pathlib.Path(data_path("vsb_entities", f"{vid}.json")).is_file()
    assert {k: v["count"] for k, v in FD.ledgers(mid, rep)[0]["dispositions"].items()} == \
        {k: v["count"] for k, v in counts.items()}


def test_w3120_an_untrusted_bundle_is_read_with_bounds_bombs_steps_up_and_links_refused(monkeypatch, tmp_path):
    """W3120 (BM-19) with BM-04's limits: a bomb inside a signed bundle, a member stepping up (".."), an absolute
    member, a link member, an extra member and a member holding more than it declares are each refused before
    anything is written; backup_stores' restore of an untrusted archive is bounded the same way."""
    from agentic_core.migration import bundle as B, restore as RS
    full, who, _ = _people(monkeypatch, tmp_path, "w3120b")
    rep = who["rep"]
    vid = _entity(full["rep"], rep["user_id"])
    _sme(rep, vid, n=2)
    path = B.export({"entity": vid}, by=rep)["path"]

    def bomb(n, raw):
        return raw + b"\n" * (8 * 1024 * 1024) if n == "files/bundle/sources.jsonl" else raw
    with pytest.raises(RS.Refused) as e:
        RS.open_bundle(_rezip(path, tmp_path / "bomb.zip", bomb))
    assert "bomb" in str(e.value)
    for member in ("../escape.json", "/abs.json", "files/bundle/../../x.jsonl", "C:/drive.json", "extra.json"):
        dst = tmp_path / f"m{uuid.uuid4().hex[:6]}.zip"
        with zipfile.ZipFile(path) as zi, zipfile.ZipFile(dst, "w") as zo:
            for n in zi.namelist():                         # the same member count: refused by its name alone
                zo.writestr(member if n == "files/bundle/processes.jsonl" else n, zi.read(n))
        with pytest.raises(RS.Refused) as e:
            RS.open_bundle(dst)
        assert "member" in str(e.value), (member, str(e.value))
    link = tmp_path / "link.zip"
    with zipfile.ZipFile(path) as zi, zipfile.ZipFile(link, "w") as zo:
        for n in zi.namelist():
            info = zipfile.ZipInfo(n)
            if n == "files/bundle/data.jsonl":
                info.external_attr = (0o120777 << 16)
            zo.writestr(info, zi.read(n))
    with pytest.raises(RS.Refused) as e:
        RS.open_bundle(link)
    assert "link" in str(e.value)
    #  a member that holds more than it declares (its header rewritten smaller)
    lie = tmp_path / "lie.zip"
    with zipfile.ZipFile(path) as zi, zipfile.ZipFile(lie, "w", zipfile.ZIP_STORED) as zo:
        for n in zi.namelist():
            zo.writestr(n, zi.read(n))
    raw = bytearray(lie.read_bytes())
    with zipfile.ZipFile(lie) as z:
        info = z.getinfo("files/bundle/organisation.jsonl")
    import struct
    pos = 0
    while True:
        pos = raw.find(b"PK\x01\x02", pos)
        if pos < 0:
            break
        nlen = struct.unpack("<H", raw[pos + 28:pos + 30])[0]
        if raw[pos + 46:pos + 46 + nlen] == b"files/bundle/organisation.jsonl":
            raw[pos + 24:pos + 28] = struct.pack("<I", max(1, info.file_size - 10))
        pos += 4
    lie.write_bytes(bytes(raw))
    with pytest.raises(RS.Refused):
        RS.open_bundle(lie)
    #  backup_stores: an archive's member stepping up is refused, nothing written
    sys.path.insert(0, str(ROOT / "scripts"))
    import backup_stores as BS
    arch = tmp_path / "untrusted.zip"
    with zipfile.ZipFile(arch, "w") as z:
        z.writestr("data/../../escape.json", b"{}")
        z.writestr(BS.MANIFEST, json.dumps({"files": [{"path": "../../escape.json", "bytes": 2,
                                                         "sha256": hashlib.sha256(b"{}").hexdigest()}],
                                            "file_count": 1, "total_bytes": 2, "made_at": "x", "data_root": "x"}))
    into = tmp_path / "bs_into"
    assert BS.restore(arch, into) != 0
    assert not (tmp_path / "escape.json").exists() and (not into.exists() or not any(into.rglob("*")))
    bombarch = tmp_path / "bomb_backup.zip"
    with zipfile.ZipFile(bombarch, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("data/a.json", b"0" * (4 * 1024 * 1024))
        z.writestr(BS.MANIFEST, json.dumps({"files": [{"path": "a.json", "bytes": 4 * 1024 * 1024,
                                                         "sha256": "0" * 64}],
                                            "file_count": 1, "total_bytes": 1, "made_at": "x", "data_root": "x"}))
    with zipfile.ZipFile(bombarch) as z:
        assert any("bomb" in f for f in BS._check(z)[1])


def test_g37_erase_then_bundle_then_restore_then_replay_the_subject_is_gone(monkeypatch, tmp_path):
    """The erasure leg the round's rules ask for. (1) A subject erased, then a bundle, then a restore into a fresh
    root, then the journal's replay there: the subject is nowhere. (2) A bundle made BEFORE a subject's erasure,
    restored after it: the journal's line is replayed on the rows before a byte is written, carried into the fresh
    root with the hold, and a server's replay there finishes whole and finds nothing of the subject. (3) A bundle made
    before an account's erasure is never restored."""
    from agentic_core import config as CFG
    from agentic_core import retention as R
    from agentic_core.auth import erase_person as EP
    from agentic_core.migration import bundle as B, restore as RS
    full, who, _ = _people(monkeypatch, tmp_path, "g37leg")
    rep = who["rep"]
    vid = _entity(full["rep"], rep["user_id"])
    sme = _sme(rep, vid, n=4)
    mid = sme["mid"]
    (n0, e0, _), (n1, e1, _), (n2, e2, _) = sme["people"][:3]
    early = B.export({"entity": vid}, by=rep)["path"]
    shutil.copyfile(early, tmp_path / "early.zip")
    assert n1.encode() in _zip_bytes(tmp_path / "early.zip"), "the early bundle must hold the subject"
    R.erase_subject(mid, sme["wids"][n0], by=rep)
    later = B.export({"entity": vid}, by=rep)["path"]
    #  (1)
    into = tmp_path / "leg1"
    out = RS.restore(later, into, by=rep, entity=vid)
    assert out["round_trip"] == "equal on canonical forms", out
    for w in (n0, e0):
        assert _bytes_under(into, w) == [], (w, _bytes_under(into, w))
    #  (2)
    R.erase_subject(mid, sme["wids"][n1], by=rep)
    into2 = tmp_path / "leg2"
    out2 = RS.restore(tmp_path / "early.zip", into2, by=rep, entity=vid)
    assert out2["replayed"] >= 1 and out2["journal_lines"] >= 2, out2
    assert out2["round_trip"] == "equal on canonical forms", out2
    for w in (n0, e0, n1, e1):
        assert _bytes_under(into2, w) == [], (w, _bytes_under(into2, w))
    assert _bytes_under(into2, n2), "another subject is restored"
    assert (into2 / EP.JOURNAL_NAME).is_file() and (into2 / EP.HOLD_NAME).is_file()
    with monkeypatch.context() as mp:                         # a server started on the restored root
        mp.delenv(EP.MIRROR_SETTING, raising=False)
        mp.setattr(CFG, "data_path", lambda *parts: pathlib.Path(into2).joinpath(*parts))
        assert EP.held() is not None, "a server started on the restored root serves nothing before the replay"
        rp = EP.replay(via="g37 leg: the restored root's start")
        assert rp["stopped"] is None and rp["held"] is None, rp
        for w in (n0, e0, n1, e1):
            assert _bytes_under(into2, w) == [], (w, _bytes_under(into2, w))
    assert EP.held() is None
    #  (3)
    real = EP.read_journal
    fake = {"id": "erj-000000000g37", "version": 1, "at": "2999-01-01T00:00:00Z", "event": "erased",
            "name": "a made-up erased account", "user_id": "g37-made-up-erased-id", "provenance": {}}
    monkeypatch.setattr(EP, "read_journal", lambda strict=False: real(strict) + [fake])
    with pytest.raises(RS.Refused) as e:
        RS.restore(tmp_path / "early.zip", tmp_path / "leg3", by=rep, entity=vid)
    assert "erasure" in str(e.value)


def test_g37_review1_a_fresh_root_reached_through_a_link_into_the_live_root_is_refused(monkeypatch, tmp_path):
    """Review 1 of G37: the fresh root is compared with the live data root as the disk resolves it. A folder named
    through a link whose target is the live data root (or a folder inside it) is the live root's: refused, and not a
    byte of the bundle is written under the live root."""
    from agentic_core.config import data_path
    from agentic_core.migration import bundle as B, restore as RS
    full, who, _ = _people(monkeypatch, tmp_path, "g37r1")
    rep = who["rep"]
    vid = _entity(full["rep"], rep["user_id"])
    _sme(rep, vid, n=2)
    path = B.export({"entity": vid}, by=rep)["path"]
    live = pathlib.Path(data_path())
    link = tmp_path / "g37r1_link_to_live"
    link.symlink_to(live, target_is_directory=True)
    sub = f"g37r1_restored_{uuid.uuid4().hex[:8]}"
    try:
        with pytest.raises(RS.Refused) as e:
            RS.restore(path, link / sub, by=rep, entity=vid)
        assert "fresh data root" in str(e.value)
        assert not (live / sub).exists(), "a restore wrote under the live data root through a link"
    finally:
        shutil.rmtree(live / sub, ignore_errors=True)
    out = RS.restore(path, tmp_path / "g37r1_fresh", by=rep, entity=vid)
    assert out["round_trip"] == "equal on canonical forms", out


def test_g37_review1_an_exited_business_refuses_new_work_until_reopened_under_its_mandate(monkeypatch, tmp_path):
    """Review 1 of G37: "exited" blocks. Once a business has exited, a second exit, a new entity bundle, a restore into
    it and new migration work (a mandate made for it, a plan, a staging step, any step's check) are each refused with
    409, until a person with authority under its mandate (its current representative) reopens it with a reason; anyone
    else is answered as an unknown id. After the reopening each is allowed again, and nothing was removed."""
    from agentic_core.config import data_path
    from agentic_core.migration import bundle as B, execute as X, mandate as M, restore as RS, staging as ST
    full, who, _ = _people(monkeypatch, tmp_path, "g37x")
    rep = who["rep"]
    vid = _entity(full["rep"], rep["user_id"])
    sme = _sme(rep, vid, n=2)
    mid = sme["mid"]
    before = B.export({"entity": vid}, by=rep)["path"]
    B.exit_entity(vid, by=rep)
    with pytest.raises(B.Refused) as e:
        B.exit_entity(vid, by=rep)
    assert e.value.status == 409 and "exited" in str(e.value)
    with pytest.raises(B.Refused) as e:
        B.export({"entity": vid}, by=rep)
    assert e.value.status == 409
    with pytest.raises(RS.Refused) as e:
        RS.restore(before, tmp_path / "g37x_fresh", by=rep, entity=vid)
    assert e.value.status == 409 and not (tmp_path / "g37x_fresh").exists()
    with pytest.raises(M.Refused) as e:
        M.make(_doc(vid), by=rep)
    assert e.value.status == 409
    chk = M.check(mid, "stage")
    assert not chk["allowed"] and "exited" in chk["why"], chk
    with pytest.raises(ST.Refused) as e:
        _land(mid, rep, "more.csv", b"name,email,amount\nMadeupZ Late,late@example.com,1.00\n")
    assert e.value.status == 409
    with pytest.raises(X.Refused) as e:
        X.plan(mid, [{"step_id": "s1", "autonomy": "A0"}], by=rep)
    assert e.value.status == 409
    #  no one else reopens it; a reason is required; the mandate's representative does
    with pytest.raises(M.Refused) as e:
        M.reopen(vid, by=who["adm"], mandate_id=mid, reason="made-up")
    assert e.value.status == 404
    with pytest.raises(M.Refused) as e:
        M.reopen(vid, by=rep, mandate_id=mid, reason="  ")
    assert e.value.status == 422
    st = M.reopen(vid, by=rep, mandate_id=mid, reason="the made-up business came back")
    assert st["state"] == "reopened" and st["mandate_id"] == mid
    ent = json.loads(pathlib.Path(data_path("vsb_entities", f"{vid}.json")).read_text(encoding="utf-8"))
    assert [x["state"] for x in ent["lifecycle_states"]][-2:] == ["exited", "reopened"]
    with pytest.raises(M.Refused) as e:
        M.reopen(vid, by=rep, mandate_id=mid, reason="again")
    assert e.value.status == 409
    assert M.check(mid, "stage")["allowed"]
    assert B.export({"entity": vid}, by=rep)["path"]
    out = RS.restore(before, tmp_path / "g37x_fresh2", by=rep, entity=vid)
    assert out["round_trip"] == "equal on canonical forms", out
    assert B.exit_entity(vid, by=rep)["state"]["state"] == "exited"


def test_g37_fu2643_an_accounts_erasure_replaces_its_id_as_consenter_reviewer_and_revoker_of_a_grant(monkeypatch,
                                                                                                     tmp_path):
    """FU-2643 (the grant ledger's part, done in G37): an account's erasure replaces its id wherever a grant names it
    - as grantee (revoked), consenter, Board reviewer or revoker - with the erased marker; a grant the person only
    consented to, reviewed or revoked is kept as it was otherwise (not revoked for it); no row is removed."""
    from agentic_core.config import atomic_write_json
    from agentic_core.mcp import grants as G
    gone, other = f"acct-gone-{uuid.uuid4().hex[:6]}", f"acct-other-{uuid.uuid4().hex[:6]}"
    rows = [{"kind": "access_grant", "id": "g1", "account_id": other, "consented_by": gone, "reviewed_by": gone,
             "revoked_by": None, "revoked_at": None},
            {"kind": "access_grant", "id": "g2", "account_id": other, "consented_by": other, "reviewed_by": other,
             "revoked_by": gone, "revoked_at": "2026-12-01T00:00:00Z"},
            {"kind": "access_grant", "id": "g3", "account_id": gone, "consented_by": other, "reviewed_by": None,
             "revoked_by": None, "revoked_at": None},
            {"kind": "access_grant", "id": "g4", "account_id": other, "consented_by": other, "reviewed_by": None,
             "revoked_by": None, "revoked_at": None}]
    p = G.ledger_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    keep = p.read_bytes() if p.exists() else None
    try:
        atomic_write_json(p, rows)
        assert G.erase_person(gone) == 3
        after = {r["id"]: r for r in json.loads(p.read_text(encoding="utf-8"))}
        assert len(after) == 4
        assert after["g1"]["consented_by"] == after["g1"]["reviewed_by"] == G.ERASED
        assert after["g1"]["account_id"] == other and after["g1"]["revoked_at"] is None
        assert after["g2"]["revoked_by"] == G.ERASED and after["g2"]["consented_by"] == other
        assert after["g3"]["account_id"] == G.ERASED and after["g3"]["revoked_at"]
        assert after["g4"] == rows[3]
        assert gone not in p.read_text(encoding="utf-8")
    finally:
        if keep is None:
            p.unlink(missing_ok=True)
        else:
            p.write_bytes(keep)


def test_g37_routes_hand_the_bundle_to_the_person_who_asked_and_keep_no_copy(g37_client, monkeypatch, tmp_path):
    """The export routes: the owner's entity bundle and a person's own bundle come back as one zip in the answer,
    with no copy left on the server; another person meets the unknown id's 404; the exit route appends the exited
    state; no route restores or deletes."""
    from agentic_core.migration import bundle as B
    client = g37_client
    full, who, pw = _people(monkeypatch, tmp_path, "g37r")

    def sign_in(k):
        t = client.post("/api/v1/auth/token", data={"username": full[k], "password": pw})
        assert t.status_code == 200, (k, t.status_code, t.text[:200])
        return {"Authorization": f"Bearer {t.json()['access_token']}"}
    H = {k: sign_in(k) for k in ("rep", "a")}
    vid = _entity(full["rep"], who["rep"]["user_id"])
    r = client.post(f"/api/v1/migrations/bundles/entity/{vid}", headers=H["rep"])
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip", r.text[:300]
    assert zipfile.ZipFile(io.BytesIO(r.content)).read("MANIFEST.json")
    assert not list(B.folder().glob("*.zip")), "the server keeps no copy once it is sent"
    nid = f"vsb-{uuid.uuid4().hex[:10]}"
    ra = client.post(f"/api/v1/migrations/bundles/entity/{vid}", headers=H["a"])
    rn = client.post(f"/api/v1/migrations/bundles/entity/{nid}", headers=H["a"])
    assert ra.status_code == rn.status_code == 404 and ra.json() == rn.json()
    r = client.post("/api/v1/migrations/bundles/me", headers=H["a"])
    assert r.status_code == 200 and r.headers["x-bundle-format"]
    assert client.post(f"/api/v1/migrations/bundles/entity/{vid}/exit", headers=H["a"]).status_code == 404
    r = client.post(f"/api/v1/migrations/bundles/entity/{vid}/exit", headers=H["rep"])
    assert r.status_code == 200 and r.headers["x-entity-state"] == "exited"
    #  review 1 of G37: an exited business takes no second exit and no new bundle (409); only a person with authority
    #  under its mandate reopens it, and anyone else meets the unknown id's 404
    assert client.post(f"/api/v1/migrations/bundles/entity/{vid}/exit", headers=H["rep"]).status_code == 409
    assert client.post(f"/api/v1/migrations/bundles/entity/{vid}", headers=H["rep"]).status_code == 409
    rr = client.post(f"/api/v1/migrations/bundles/entity/{vid}/reopen", headers=H["a"],
                     json={"mandate_id": str(uuid.uuid4()), "reason": "made-up"})
    assert rr.status_code == 404, rr.text[:200]
    from agentic_core.api import migrations as API
    for route in API.router.routes:
        assert "DELETE" not in getattr(route, "methods", set()), route.path
        assert "restore" not in route.path, route.path


def test_g37_no_path_deletes_an_entity_and_no_module_runs_code_or_reaches_out():
    """Clause 4 of P16.22 and the round's static rules, over every module the round wrote and the migration routes:
    no entity store path is unlinked, removed or rewritten away; no eval, exec, compile or __import__; no subprocess,
    socket, urllib, requests, httpx or pickle; no gateway, orchestrator or native AI import; no switch named; every
    text file opened for writing says its encoding and newline="\\n"."""
    base = ROOT / "agentic_core"
    banned_calls = {"eval", "exec", "compile", "__import__"}
    banned_mods = ("subprocess", "socket", "urllib", "requests", "httpx", "pickle", "marshal", "shelve", "ctypes")
    switches = ("AUTH_ENABLED", "SELF_SERVE_SIGNUP", "AI_ALLOW_" + "EXTERNAL", "REAL_MONEY_ENABLED",
                "SOLE_TRADER_PACK_ENABLED", "MIGRATION_PULL_ENABLED")
    for rel in G37_MODULES:
        text = (base / rel).read_text(encoding="utf-8")
        assert "\r\n" not in text, rel
        assert not any(s in text for s in switches), (rel, "names a switch")
        for n in ast.walk(ast.parse(text)):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
                assert n.func.id not in banned_calls, (rel, n.func.id)
            if isinstance(n, ast.Attribute):
                assert n.attr not in ("environ", "putenv", "system", "popen"), (rel, n.attr)
            names = ([a.name for a in n.names] if isinstance(n, ast.Import) else
                     [str(n.module or "")] + [a.name for a in n.names] if isinstance(n, ast.ImportFrom) else [])
            for x in names:
                assert not x.startswith(banned_mods), (rel, x)
                assert not any(k in x for k in ("gateway", "orchestrator", "ai.native")), (rel, x)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open":
                mode = n.args[1].value if len(n.args) > 1 and isinstance(n.args[1], ast.Constant) else "r"
                kw = {k.arg: k.value for k in n.keywords}
                if "b" not in str(mode):
                    assert "encoding" in kw, (rel, n.lineno, "text opened without an encoding")
                    if "w" in str(mode) or "a" in str(mode):
                        assert isinstance(kw.get("newline"), ast.Constant) and kw["newline"].value == "\n", rel
    #  no path deletes an entity: nothing under migration/ or the migration routes removes a file of the entity store
    #  or calls a function named to delete or remove an entity
    for f in sorted((base / "migration").rglob("*.py")) + [base / "api" / "migrations.py"]:
        text = f.read_text(encoding="utf-8")
        tree = ast.parse(text)
        for n in ast.walk(tree):
            if isinstance(n, ast.Call):
                fn = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
                assert not (("delete" in fn.lower() or "remove" in fn.lower()) and
                            any(w in fn.lower() for w in ("entity", "vsb"))), (f.name, n.lineno, fn)
                if fn in ("unlink", "rmtree", "remove", "rmdir"):
                    seg = ast.get_source_segment(text, n) or ""
                    assert "vsb" not in seg and "_store()" not in seg and "entities" not in seg, (f.name, n.lineno)
        assert "@router.delete" not in text, f.name
