"""FU-3821 - WHAT IS WRITTEN, AND WHAT A SNAPSHOT AND A BACKUP DO WITH IT. Not a test module: run by test_g188_stores_copied.py
in a process of its own on a fresh data folder. The made-up people of bundle_marks_drive.py use the platform; then a seat is
filled, a pay run kept, a realm made, and the platform's own writers write the files no register row matched before. Then: which
file is neither copied nor left out with a reason; the three stores lost and restored; and each no said since, held against the
copy. The answer is one JSON file."""
import json
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

SEATS, RUNS = "people/seats.json", "people/pay_runs.json"


#  what tests themselves put in a data folder: a root moved by a variable of the test's own, or a store they planted
TESTS_OWN = ("xdist_probe_gw*.txt", "l/*", "l__gw*/*", "listings/*", "pj/*", "pj__gw*/*", "ueg.json*", "ueg__gw*", "ueg/*", "bt/*", "w[0-9]*_planted*",
             "w[0-9]*_stand_in/*", "t/*", "*made_up*", "w539/*.xml", "w537_verdicts/*.json", "w889_*/test_w889_child.py",
             #  the lab's own programs write these into an arm's data root, a folder made for one experiment (lab/drives.py reads
             #  them back from there and nowhere else): the platform's own data folder never holds one
             "lab_protocol_result.json", "lab_e3_result.json")


def look(tops):
    """{a file's path with its ids blanked: each such file} over every data folder under TOPS that a run of the platform
    left (one with accounts and calls in it): each file that no register row names and no rule of the snapshot leaves out. And
    how many folders were looked in. This is how FU-3821's other three were found: a real folder shows what no list foresaw."""
    import fnmatch
    import re
    from agentic_core import owner_stores, retention
    from agentic_core.ops import snapshots as SN
    reg, owners, found, folders = retention.load_register(), owner_stores.names(), {}, set()
    for top in tops:
        for at, dirs, files in os.walk(top):
            if "users.json" in files and "interactions.db" in files and "ops_snapshots" not in pathlib.Path(at).parts:
                folders.add(os.path.realpath(at))
    for root in sorted(folders):
        for at, dirs, files in os.walk(root):
            here = pathlib.Path(at).relative_to(root)
            dirs[:] = [x for x in dirs if not SN.not_entered((here / x).as_posix()) and os.path.realpath(os.path.join(at, x)) not in folders]
            for f in files:
                rel = pathlib.Path(at, f).relative_to(root).as_posix()
                base = rel[:-7] if rel.endswith(".anchor") else rel           # a chain's anchor goes with its chain
                #  one worker's name of a store is judged by the store's own name: marketplace__gw3/x.json as marketplace/x.json
                base = re.sub(r"__gw\d+(?=[./]|$)", "", base)
                if SN.passing(f) or f in SN.NEVER_COPIED \
                        or owner_stores.is_one(f, owners) or SN._customer_upload(rel) or SN.CREDENTIAL.search(f) \
                        or any(fnmatch.fnmatchcase(rel, p) for p in TESTS_OWN) or retention.entry_for(base, reg):
                    continue
                k = re.sub(r"[0-9a-f]{6,}|\d+", "#", rel)
                found.setdefault(k, []).append(os.path.join(at, f))
    return dict(sorted(found.items())), len(folders)


def main(to):
    import bundle_marks_drive as MD
    data = pathlib.Path(os.environ["DATA_DIR"])
    d = MD.start(data)
    MD.world(d, data)
    from agentic_core import retention
    from agentic_core.api import capital_fund as CF, people as P, sole_trader as ST
    from agentic_core.api.v290 import realms as RL
    from agentic_core.config import atomic_write_json
    from agentic_core.interop import peer_auth as PA
    from agentic_core.interop.ap2 import trust as T
    from agentic_core.ops import snapshots as SN
    ea = d.biz["alice"]
    for who in ("alice", "bobby"):
        d.got(who, "POST", "/api/realms/v2/create", {"id": "made-up", "name": f"a made-up realm of {who}"})
    #  a pay run, by its store's own path and shape (composing one asks for a reserve and a hold at Change Control)
    atomic_write_json(P._runs_path(), {ea: {"run-000000000001": {"run_id": "run-000000000001", "status": "held", "lines": [],
                                                                 "total_wst": 1.0}}})
    CF._record_created(None)
    for p in (ST.store_path(), PA.nonce_path("peer-" + "0" * 32), T._dir(T.KEYS_DIR) / ("person-" + "0" * 32 + ".pem")):
        p = pathlib.Path(p)
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists():
            p.write_text("{}", encoding="utf-8")
    realms = sorted(p.relative_to(data).as_posix() for p in pathlib.Path(RL._REALMS_DIR).glob("*.json"))
    three = [SEATS, RUNS, *realms]
    out = {"realms": len(realms)}

    def bare():
        return sorted(o["path"] for o in SN._candidates()[1] if o["why"] == SN.NOT_NAMED)
    out["neither copied nor said why"] = bare()
    (data / "made_up_store.json").write_text("[]", encoding="utf-8")
    out["planted"] = bare()
    (data / "made_up_store.json").unlink()
    reg = retention.load_register()
    cut = {**reg, "stores": [e for e in reg["stores"] if e["store"] not in (SEATS, RUNS, "realms")]}
    real = retention.load_register
    retention.load_register = lambda *a: cut
    out["as it was"] = bare()
    retention.load_register = real
    #  copied, lost, restored
    sid = SN.take(by="g188")["snapshot"]
    assert SN.verify(sid)["state"] == "verified"
    copies = {r["path"]: r["sha256"] for r in SN.manifest(sid)["files"]}
    out["not copied"] = [r for r in three if r not in copies]
    was = {r: (data / r).read_bytes() for r in three}

    def back(rel):
        try:
            SN._do_restore(sid, rel, copies[rel], "made-up")
            return "restored"
        except SN.Refused as e:
            return str(e)
    for r in three:
        (data / r).unlink()
    out["after a loss"] = {r: back(r) for r in three}
    out["the same bytes"] = [r for r in three if (data / r).read_bytes() != was[r]] == []
    (data / "lab" / "runs").mkdir(parents=True, exist_ok=True)
    (data / "lab" / "runs" / "lab-E1-0123456789.json").write_text("{}", encoding="utf-8")
    #  a backup of the whole folder, restored after the folder was lost
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    aside = data.parent / "out"
    cli = str(ROOT / "scripts" / "backup_stores.py")

    def run(*a, **k):
        r = subprocess.run([sys.executable, cli, *map(str, a)], cwd=str(ROOT), env={**env, **k}, capture_output=True, text=True,
                           encoding="utf-8")
        assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-1500:]
        return r.stdout
    run("backup", "--to", aside)
    archive = next(aside.iterdir())
    other = data.parent / "another"
    other.mkdir()

    def alone(what, into):
        """Restored where the live folder is gone: a restore also looks where the archive names it."""
        gone = data.rename(data.parent / "gone")
        try:
            return run("restore", what, "--into", into, DATA_DIR=str(other), WORKSTATION_DATA_DIR=str(other))
        finally:
            gone.rename(data)
    alone(archive, data.parent / "alone")
    #  every file the look found, not the three alone
    CF._record_created(None)
    more = [pathlib.Path(p).relative_to(data).as_posix() for p in (ST.store_path(), CF._created_record_path(),
                                                                   PA.nonce_path("peer-" + "0" * 32))]
    lab = data / "lab" / "runs" / "lab-E1-0123456789.json"
    out["in the backup"] = len(more) + 1 + len(three)
    out["a backup alone"] = [r for r in [*three, *more, lab.relative_to(data).as_posix()]
                             if (data.parent / "alone" / r).read_bytes() != was.get(r, (data / r).read_bytes())]
    #  each no said since: a seat ended, a seat given to another person, a pay run released
    seat = d.seat["bobby"]
    out["since"] = {}
    P._move(ea, seat, P.ENDED, "owner", P.REASON_KINDS[0])
    out["since"]["a seat ended"] = back(SEATS)
    run("restore", archive, "--into", data.parent / "beside")
    out["a backup beside"] = json.loads((data.parent / "beside" / SEATS).read_text(encoding="utf-8"))[ea][seat]["state"]
    (data / SEATS).write_bytes(was[SEATS])
    d.got("alice", "PUT", f"/api/v1/people/{ea}/seats/{seat}/fill", {"kind": "person", "label": "Made up", "account_id": d.uid["carol"]})
    out["since"]["a seat given to another"] = back(SEATS)
    P._set_run(ea, "run-000000000001", lambda r: r.update(status="released"))
    out["since"]["a pay run released"] = back(RUNS)
    #  money: a restore says how many later entries it loses, and is refused when one more came after it was approved
    import asyncio
    st = pathlib.Path(ST.store_path())
    rel = st.relative_to(data).as_posix()
    st.write_text(json.dumps({"schema": 1, "lines": [], "entries": [{"entry_id": "e-1"}]}), encoding="utf-8")
    sid2 = SN.take(by="g188 money")["snapshot"]
    SN.verify(sid2)
    st.write_text(json.dumps({"schema": 1, "lines": [], "entries": [{"entry_id": f"e-{n}"} for n in range(1, 4)]}), encoding="utf-8")
    from agentic_core.ops import approvals
    asked = {}

    async def filed(payload, principal, rationale):
        asked.update(rationale=rationale, args=json.dumps(payload, default=str))
        return {}
    file_approval, approvals.file_approval = approvals.file_approval, filed
    asyncio.run(SN.file_restore(sid2, rel, "made-up"))
    approvals.file_approval = file_approval
    sha = next(r["sha256"] for r in SN.manifest(sid2)["files"] if r["path"] == rel)
    held = st.read_bytes()
    out["money"] = {"asked": asked["rationale"], "bound": SN._restore_args(SN.manifest(sid2), rel).get("entries_lost")}
    try:
        SN._do_restore(sid2, rel, sha, "made-up", 1)
    except SN.Refused as e:
        out["money"]["one more since"] = str(e)
    out["money"]["unchanged"] = st.read_bytes() == held
    run("backup", "--to", data.parent / "out2")
    st.write_text(json.dumps({"schema": 1, "lines": [], "entries": [{"entry_id": f"e-{n}"} for n in range(1, 6)]}), encoding="utf-8")
    money = next((data.parent / "out2").iterdir())
    out["money"]["a backup"] = run("restore", money, "--into", data.parent / "money")
    out["money"]["a backup alone"] = alone(money, data.parent / "money2")
    #  the live book emptied, and one of another installation at the same place: neither says that nothing is lost
    said = st.read_bytes()
    st.unlink()
    out["money"]["the live book gone"] = run("restore", money, "--into", data.parent / "money3")
    st.write_text("{}", encoding="utf-8")
    out["money"]["the live book emptied"] = run("restore", money, "--into", data.parent / "money5")
    st.write_bytes(said)
    users = (data / "users.json").read_bytes()
    (data / "users.json").write_text(json.dumps({"made-up": {"username": "made-up", "user_id": "made-up"}}), encoding="utf-8")
    out["money"]["another installation"] = run("restore", money, "--into", data.parent / "money4")
    (data / "users.json").write_bytes(users)
    out["money"]["disguised"] = [SN._restore_args({**SN.manifest(sid2), "files": [{"path": n, "sha256": sha}]}, n).get("entries_lost", "not a book")
                                 for n in (rel + "/.", rel.upper())]
    out["money"]["restored"] = SN._do_restore(sid2, rel, sha, "made-up", 4)["said"]
    #  an erased person's realms go, and another's stay
    from agentic_core import retention as R
    d.got("bobby", "POST", "/api/realms/v2/create", {"id": "shared", "name": "a realm of several", "member_count": 3})
    acct = {"user_id": d.uid["bobby"], "username": d.names["bobby"]}
    out["realms erased"] = R._erase_realms(d.names["bobby"], acct)
    left = [json.loads(p.read_text(encoding="utf-8")) for p in pathlib.Path(RL._REALMS_DIR).glob("*.json")]
    out["realms left"] = sorted([r["name"], r[RL.MAKER] == d.uid["alice"], r["creator_id"]] for r in left)
    pathlib.Path(to).write_text(json.dumps(out), encoding="utf-8")
    os._exit(0)


if __name__ == "__main__":
    main(sys.argv[1])
