"""G188 review 2 (FU-3551) - A CHILD AND AN OLDER COPY. Made-up families driven through the real routes and commands: consent
given, withdrawn, a guardian's access ended, a child erased, a teacher's link ended, a recording kept and a code issued; a backup
taken at each moment and restored with the live folder there, gone, partly there, damaged, or older than the backup. After each:
nobody who may not signs in as a child, records one or reads about one; what was deleted stays deleted; and where it cannot be
known child mode is closed, says so, and is opened again one guardian at a time. All of it is made up."""
import json
import pathlib
import shutil
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / "integration_tests", ROOT / "scripts"):
    sys.path.insert(0, str(_p))

import backup_stores as BS  # noqa: E402
from agentic_core.auth import child_accounts as CA  # noqa: E402
from agentic_core.auth import core, erase_person as EP, review_accounts as RA, teacher_vetting as TV  # noqa: E402
from test_g188_owner_withdrawals import _use  # noqa: E402
from test_mvp_spine import _w1950_stores, client  # noqa: E402,F401

H, CODE = "/api/v1/child-mode", "/api/v1/auth/child-code"
KIDS = ("stays", "withdrawn", "orphan", "erased")


class World:
    """Four made-up children, a guardian each, and a teacher linked to two of them, in one folder at a time."""

    def __init__(self, client, mp, tmp):
        if not core._AUTH_DEPS_OK:
            pytest.skip("auth crypto deps not installed")
        self.c, self.mp, self.tmp, self.log = client, mp, tmp, ""
        for k in ("WORKSTATION_UEG_PATH", "PROJECTS_DIR", "LISTINGS_DIR", "ERASURE_JOURNAL_MIRROR"):
            mp.delenv(k, raising=False)                     # one data root
        self.live = tmp / "data"
        self.live.mkdir()
        log, uses = RA.log_path, RA.uses_path
        self.pw, self.N = _w1950_stores(client, mp, self.live, uuid.uuid4().hex[:6])
        mp.setattr(RA, "log_path", log)
        mp.setattr(RA, "uses_path", uses)
        mp.setattr(CA, "CODES_PER_HOUR", 10 ** 6)        # a count of codes or of failures would hide a way in
        mp.setattr(BS, "_say", lambda t: setattr(self, "log", self.log + t + "\n"))
        self.serve(self.live)
        self.G, self.K = {}, {}
        for k in KIDS:
            self.G[k] = self.made(f"g188-g-{k}", mode=RA.ADULT)
            self.K[k] = self.made(f"g188-k-{k}", mode=RA.CHILD, guardian=f"g188-g-{k}")
        assert TV.record(self.N["user"], "a made-up check", "2026-12-01", "made up")[1] is None
        for k in ("stays", "withdrawn"):
            TV.link(self.K[k]["username"], self.N["user"])

    def made(self, name, **kw):
        acct, why = RA.make(name, hashed=core._pwd_ctx.hash(self.pw), **kw)
        assert why is None, why
        return acct

    def serve(self, d, start=False):
        """This process keeps its records in d from here on, as a start with DATA_DIR at d does."""
        _use(self.mp, d)
        self.d = d
        for k in ("DATA_DIR", "WORKSTATION_DATA_DIR"):
            self.mp.setenv(k, str(d))
        self.mp.setattr(core, "_USER_STORE", d / "users.json")
        self.mp.setattr(core, "_ATTEMPTS", {})
        self.mp.setattr(RA, "_store", lambda: d / "users.json")
        self.mp.setattr(BS, "_roots", lambda: (self.root.resolve(), self.root.resolve()))
        if start:
            assert not EP.replay(via="the server's start").get("held")
        else:
            self.root = d

    def head(self, name):
        core._ATTEMPTS.clear()
        r = self.c.post("/api/v1/auth/token", data={"username": name, "password": self.pw})
        return {"Authorization": f"Bearer {r.json()['access_token']}"} if r.status_code == 200 else None

    def post(self, k, path, body=None):
        return self.c.post(f"{H}/guardian/{self.K[k]['username']}/{path}", headers=self.head(self.G[k]["username"]) or {},
                           **({"json": body} if body is not None else {}))

    def sign_in(self, k):
        """The child's own sign-in through its guardian, or None."""
        r = self.post(k, "code")
        if r.status_code != 200:
            return None
        t = self.c.post(CODE, json={"code": r.json()["code"]})
        return {"Authorization": f"Bearer {t.json()['access_token']}"} if t.status_code == 200 else None

    def keep(self, k):
        """The guardian switches keeping on and a recording is kept, as _then_keep keeps one."""
        import asyncio
        assert self.post(k, "keep-recordings", {"on": True}).status_code == 200

        async def scored():
            return {"scored": True, "kept": False, "verse": "2:7", "said": ""}
        out = asyncio.run(CA._then_keep(core._get_user(self.K[k]["username"]), b"RIFF made up", scored()))
        assert out["kept"] is True, out

    def reached(self, k):
        """Every way this child is signed in, heard or read about that answers now."""
        out, name = set(), self.K[k]["username"]
        for via, h in (("signs in", self.sign_in(k)), ("an old sign-in", self.old.get(k) if hasattr(self, "old") else None)):
            if h and self.c.get(f"{H}/home", headers=h).status_code == 200:
                out.add(via)
        if self.post(k, "hand-over").status_code == 200:
            out.add("handed over")
        r = self.c.get(f"{H}/guardian/{name}/view", headers=self.head(self.G[k]["username"]) or {})
        if r.status_code == 200:
            out.add("read about")
        t = core._get_user(self.N["user"])
        if core._get_user(name) and TV.reach_problem(t, name) is None:
            out.add("a teacher")
        return out

    def end(self):
        """What people do after the first backup."""
        k = "withdrawn"
        r = self.post(k, "withdraw", {"display_name": self.K[k]["child"]["display_name"]})
        assert r.status_code == 200, r.text
        r = self.c.post(f"/api/v1/auth/users/{self.G['orphan']['username']}/revoke", headers=self.head("admin"),
                        json={"confirm": self.G["orphan"]["username"]})
        assert r.status_code == 200, r.text
        from agentic_core import retention
        assert not retention.erase(self.K["erased"]["username"]).get("stopped")
        TV.unlink(self.K["stays"]["username"], self.N["user"])

    def backup(self, name):
        assert BS.backup(self.tmp / name) == 0, self.log
        return next((self.tmp / name).iterdir())

    def restore(self, archive, name="back"):
        self.log = ""
        assert BS.restore(archive, self.tmp / name) == 0, self.log
        self.serve(self.tmp / name, start=True)
        return self.tmp / name


@pytest.fixture()
def world(client, monkeypatch, tmp_path):  # noqa: F811
    return World(client, monkeypatch, tmp_path)


def _practice(w, k):
    from agentic_core.api import qep_children as qc
    p = pathlib.Path(qc._record_path(w.K[k]["username"]))
    return p


def _early_and_late(w):
    for k in KIDS:
        assert "signs in" in w.reached(k) and "read about" in w.reached(k), k
        w.keep(k)
        p = _practice(w, k)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"children": {"1": [{"surah": 1, "from_ayah": 1, "to_ayah": 2}]}}), encoding="utf-8")
    assert "a teacher" in w.reached("stays")
    w.old = {k: w.sign_in(k) for k in KIDS}
    early = w.backup("early")
    shutil.copytree(w.live, w.tmp / "early-folder")
    w.end()
    late = w.backup("late")
    assert w.reached("stays") >= {"signs in", "read about"} and "a teacher" not in w.reached("stays")
    assert not any(w.reached(k) for k in KIDS[1:])
    return early, late


def _shut(w, *kids):
    got = {k: w.reached(k) for k in kids}
    return {k: v for k, v in got.items() if v}


def _at_root(w, frm, archive, name, **edit):
    """The live folder (the one the archive was made from) replaced by FRM, or gone, and changed by EDIT; then the restore."""
    shutil.rmtree(w.live, ignore_errors=True)
    if frm:
        shutil.copytree(frm, w.live)
        for rel, raw in edit.items():
            p = w.live / rel.replace("__", ".")
            p.unlink() if raw is None else p.write_text(raw, encoding="utf-8")
    w.root = w.live
    return w.restore(archive, name)


def _holds(d, uid):
    return sorted(p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file() and uid.encode() in p.read_bytes())


def test_g188r2_no_restore_of_a_backup_opens_a_child_that_was_shut(world):
    """Twelve states of the live folder, each driven through the real routes after the restore and the first start."""
    w = world
    early, late = _early_and_late(w)
    L, E = w.tmp / "late-folder", w.tmp / "early-folder"
    shutil.copytree(w.live, L)
    ended, found = KIDS[1:], {}

    def look(name, d, closed):
        left = _shut(w, *(KIDS if closed else ended))
        said = "CHILD MODE IS CLOSED" in w.log
        me = w.c.get("/api/v1/auth/me", headers=w.head("admin") or {}).json().get("safeguarding", {}).get("said", "")
        found[name] = {"open": left, "said by the restore": said is closed, "told to the Owner": ("Child mode is closed" in me) is closed,
                       "a deleted practice record": _practice(w, "withdrawn").exists(),
                       "recordings": (d / "child_recordings").exists() and any((d / "child_recordings").rglob("*.wav"))}
        ok = {"open": {}, "said by the restore": True, "told to the Owner": True, "a deleted practice record": False, "recordings": False}
        if name in ("gone", "consent gone", "consent damaged", "consent emptied", "closed before"):
            #  nothing left says that child was withdrawn
            ok["a deleted practice record"] = found[name]["a deleted practice record"]
        found[name]["ok"] = found[name] == ok
    d = w.restore(early, "there")
    look("there", d, False)
    assert w.reached("stays") == {"signs in", "handed over", "read about", "an old sign-in"}, w.reached("stays")
    assert "CHILDREN'S RECORDINGS LEFT BEHIND: 2 file(s)" in w.log, w.log      # the child who stays, and the one whose guardian's access ended
    #  nothing of what was erased of a child is kept beside: the facts' older copy is not left under another name
    assert not list(d.glob("child_facts.json.from-backup-*"))
    for name, frm, archive, edit in (
            ("gone", None, early, {}), ("consent gone", L, early, {"child_consent__json": None}),
            ("consent damaged", L, early, {"child_consent__json": "{"}), ("consent emptied", L, early, {"child_consent__json": "{}"}),
            ("users damaged", L, early, {"users__json": "{"}),
            ("facts gone", L, early, {"child_facts__json": None}), ("facts damaged", L, early, {"child_facts__json": "["}),
            ("older than the backup", E, late, {}), ("older, and the consent the same", E, late, {"child_consent__json": None})):
        if name.endswith("the same"):
            edit = {"child_consent__json": (L / "child_consent.json").read_text(encoding="utf-8")}
        look(name, _at_root(w, frm, archive, name.replace(" ", "-").replace(",", ""), **edit), True)
    #  a folder closed by a restore, restored beside itself from the same early backup: still closed
    _at_root(w, None, early, "closed-once")
    shutil.copytree(w.tmp / "closed-once", w.live)
    w.root = w.live
    look("closed before", w.restore(early, "closed-twice"), True)
    #  the live accounts gone: the archive's are put aside, so nothing at all is served until the Owner repairs it
    shutil.rmtree(w.live, ignore_errors=True)
    shutil.copytree(L, w.live)
    (w.live / "users.json").unlink()
    w.serve(w.live)
    assert BS.restore(early, w.tmp / "users-gone") == 0 and "CHILD MODE IS CLOSED" in w.log
    w.serve(w.tmp / "users-gone")
    assert EP.replay(via="the server's start").get("held") and CA.consent_may_be_older(w.K["stays"]["user_id"])
    bad = {k: v for k, v in found.items() if not v["ok"]}
    assert not bad, json.dumps(bad, indent=1, default=sorted)
    #  what only the archive knew is not lost: the later withdrawal, the erasure and the concerns sent
    w.serve(w.tmp / "older-than-the-backup")
    assert CA.consent_refusal(w.K["withdrawn"]["user_id"]) == core.CHILD_CONSENT_WITHDRAWN
    assert core._get_user(w.K["erased"]["username"]) is None


def test_g188r2_the_owner_opens_one_child_at_a_time_and_only_with_its_guardian(world, monkeypatch, capsys):
    w = world
    early, _late = _early_and_late(w)
    d = _at_root(w, None, early, "alone")
    name = {k: w.K[k]["username"] for k in KIDS}
    typed = []
    monkeypatch.setattr("builtins.input", lambda prompt="": typed.pop(0) if typed else (_ for _ in ()).throw(EOFError()))

    def run(*args, answers=()):
        typed[:] = answers
        capsys.readouterr()
        code = RA.main(list(args))
        o = capsys.readouterr()
        return code, o.out + o.err
    code, out = run("ask-guardians")
    assert code == 0 and out.startswith("4 guardian(s) to ask") and all(f"guardian-said {n} yes" in out for n in name.values()), out
    assert "CLOSED UNTIL ITS GUARDIAN IS ASKED" in run("list")[1]
    #  the guardian is told why, may withdraw, and may do nothing else for the child
    g = w.head(w.G["stays"]["username"])
    assert CA.OLDER_COPY_SAID in w.c.get("/api/v1/auth/me", headers=g).json()["review_account"]["guardian_notices"][0]["said"]
    assert w.post("stays", "keep-recordings", {"on": True}).status_code == 403 and not _shut(w, *KIDS)
    r = w.post("erased", "withdraw", {"display_name": w.K["erased"]["child"]["display_name"]})
    assert r.status_code == 200, r.text
    #  no answer, a wrong name, a child that is not there: nothing opens
    for args, answers in ((("guardian-said", name["stays"], "yes"), ()), (("guardian-said", name["stays"], "yes"), (name["stays"], "x")),
                          (("guardian-said", "nobody", "yes"), ("nobody", "x")), (("guardian-said", name["stays"]), ()),
                          (("guardian-said", name["stays"], "maybe"), ())):
        assert run(*args, answers=answers)[0] != 0 and not _shut(w, *KIDS), args
    #  a guardian whose account ended cannot open; asking says so
    assert w.c.post(f"/api/v1/auth/users/{w.G['orphan']['username']}/revoke", headers=w.head("admin"),
                    json={"confirm": w.G["orphan"]["username"]}).status_code == 200
    assert run("guardian-said", name["orphan"], "yes", answers=(name["orphan"], w.G["orphan"]["username"]))[0] != 0
    assert "guardian's own account has ended" in run("ask-guardians")[1] and not _shut(w, *KIDS)
    #  yes, for one: that one alone; every switch off; no teacher's link the backup brought back
    assert TV._read()["links"]
    code, out = run("guardian-said", name["stays"], "yes", answers=(name["stays"], w.G["stays"]["username"]))
    assert code == 0 and "to no other child" in out, out
    assert w.reached("stays") >= {"signs in", "read about"} and "a teacher" not in w.reached("stays")
    assert not _shut(w, *KIDS[1:])
    rec = CA.record_of(core._get_user(name["stays"]))
    assert not any(f["on"] for f in rec["features"].values()) and rec["keep_recordings"]["on"] is False
    #  no, for another: the withdrawal, its records erased
    code, out = run("guardian-said", name["withdrawn"], "no", answers=(name["withdrawn"], w.G["withdrawn"]["username"]))
    assert code == 0 and CA.consent_refusal(w.K["withdrawn"]["user_id"]) == core.CHILD_CONSENT_WITHDRAWN and not _practice(w, "withdrawn").exists()
    #  a child made since, whose guardian has just been asked, is open; a file beside the store closes every one again
    w.G["new"] = w.made("g188-g-new", mode=RA.ADULT)
    w.K["new"] = w.made("g188-k-new", mode=RA.CHILD, guardian="g188-g-new")
    assert "signs in" in w.reached("new") and "signs in" in w.reached("stays")
    (d / (CA.OLDER_COPY + ".txt")).write_text("", encoding="utf-8")     # as Windows names a file made by hand
    assert not _shut(w, *KIDS, "new")
    assert run("guardian-said", name["stays"], "yes", answers=(name["stays"], w.G["stays"]["username"]))[0] == 0
    assert "signs in" in w.reached("stays") and not _shut(w, *KIDS[1:]) and not CA._closing_files()
    assert run("close-child-mode")[0] == 0 and not _shut(w, *KIDS, "new")
    #  a backup of the closed folder, restored elsewhere: still closed, whoever was asked before it
    assert run("guardian-said", name["stays"], "yes", answers=(name["stays"], w.G["stays"]["username"]))[0] == 0
    again = w.backup("closed-and-one-asked")
    shutil.rmtree(d)
    w.root = d
    w.restore(again, "elsewhere")
    assert not _shut(w, *KIDS, "new") and "CHILD MODE IS CLOSED" in w.log


def test_g188r2_a_lost_or_damaged_record_is_never_a_yes_about_a_child(world):
    """The consent store gone, emptied, cut short or holding something else, with no restore at all."""
    w = world
    p = w.live / CA.CONSENT_NAME
    whole = p.read_bytes()
    uid = w.K["stays"]["user_id"]
    assert json.loads(whole)[uid]["guardian_id"] == w.G["stays"]["user_id"] and "signs in" in w.reached("stays")
    for raw in (None, "{}", "", "{", "[]", json.dumps({uid: None}), json.dumps({uid: "yes"}), json.dumps({**json.loads(whole), CA.CLOSED_KEY: None})):
        p.unlink(missing_ok=True) if raw is None else p.write_text(raw, encoding="utf-8")
        assert not w.reached("stays"), raw
        assert "Child mode is closed" in CA.closed_said(), raw
    p.write_bytes(whole)
    assert "signs in" in w.reached("stays") and CA.closed_said() == ""


def test_g188r2_a_disk_put_back_whole_closes_child_mode_once_when_the_mirror_shows_it(world, monkeypatch):
    w = world
    monkeypatch.setenv("ERASURE_JOURNAL_MIRROR", str(w.tmp / "mirror.jsonl"))
    for k in KIDS:
        w.keep(k)
    shutil.copytree(w.live, w.tmp / "disk-before")
    w.end()
    shutil.rmtree(w.live, ignore_errors=True)
    shutil.copytree(w.tmp / "disk-before", w.live)
    w.serve(w.live, start=True)
    assert not _shut(w, *KIDS) and CA.consent_may_be_older(w.K["stays"]["user_id"])
    CA.guardian_said(w.K["stays"]["username"], "yes", "made up")
    w.serve(w.live, start=True)                         # the next start does not ask again
    assert "signs in" in w.reached("stays") and not _shut(w, *KIDS[1:])


def test_g188r2_no_snapshot_or_bundle_brings_back_a_childs_records(world, monkeypatch):
    """A snapshot from before the withdrawal: what it erased is erased again; and no bundle brings a child's store."""
    from agentic_core.migration import restore as R
    from agentic_core.ops import snapshots as S
    monkeypatch.setattr(S, "_chains", lambda: [])
    w = world
    w.keep("withdrawn")
    p = _practice(w, "withdrawn")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"children": {"1": []}}), encoding="utf-8")
    sid = S.take(by="g188")["snapshot"]
    assert not [r["path"] for r in S.manifest(sid)["files"] if "child_recordings" in r["path"] or r["path"] == "users.json"]
    w.end()
    rel = p.relative_to(w.live).as_posix()
    import hashlib
    S._do_restore(sid, rel, hashlib.sha256((S.folder() / sid / "files" / rel).read_bytes()).hexdigest(), "cca-0123456789")
    assert not p.exists() and not w.reached("withdrawn")
    for name in ("child_consent.json", "child_facts.json", "child_codes.json", "teacher_vetting.json", "users.json",
                 "safeguarding_queue.jsonl"):
        with pytest.raises(S.Refused):
            S._restorable(name)
        with pytest.raises(R.Refused):
            R._safe_rel(name)
    assert not [q for q in (S.folder() / sid).rglob("*") if q.suffix == ".wav"]


def test_g188r2_a_restore_that_did_not_finish_leaves_child_mode_shut(world, monkeypatch):
    """The look at the live folder that stops (exit 1), and a restore killed at each step: served all the same, no child is in."""
    w = world
    early, _late = _early_and_late(w)

    real_older = BS._older
    for name, fn, by in (("cannot look", "_older", RuntimeError("made up")), ("killed as it looks", "_older", KeyboardInterrupt()),
                         ("killed after the files", "_set_times", KeyboardInterrupt()), ("killed after the check", "_sha256", KeyboardInterrupt())):
        w.serve(w.live)
        into, w.log = w.tmp / name.replace(" ", "-"), ""

        def stop(*a, _by=by, **k):
            raise _by
        with monkeypatch.context() as m:
            m.setattr(BS, fn, stop)
            if isinstance(by, KeyboardInterrupt):
                with pytest.raises(KeyboardInterrupt):
                    BS.restore(early, into)
            else:
                assert BS.restore(early, into) == 1 and "DO NOT USE" in w.log and "Child mode is shut" in w.log
        assert not (into / "users.json").exists(), "nobody has an account where a server looks"
        #  and with the files moved up by somebody who does not heed the words
        for p in (into / "unfinished").iterdir():
            os.replace(p, into / p.name)
        assert (into / "users.json").is_file() and (into / CA.CONSENT_NAME).is_file()
        w.serve(into, start=True)
        assert not _shut(w, *KIDS), name
    #  the blind: without the file made first, the same folder lets the withdrawn child in
    w.serve(w.tmp / "cannot-look")
    CA._closing_files()[0].unlink()
    assert _shut(w, "withdrawn")
    #  the real program stopped half way, once it has brought the live consents and not yet the live accounts
    w.serve(w.live)
    into = w.tmp / "half"
    monkeypatch.setattr(BS, "_older", lambda manifest, written, folder: real_older(
        manifest, {**written, "users.json": folder / "not-there" / "users.json"}, folder))
    assert BS.restore(early, into) == 1 and "DO NOT USE" in w.log, w.log
    for p in (into / "unfinished").iterdir():
        os.replace(p, into / p.name)
    w.serve(into, start=True)
    assert not _shut(w, *KIDS)
    CA._closing_files()[0].unlink()                     # the blind: a guardian whose access was ended is back in the accounts
    assert _shut(w, "orphan")
