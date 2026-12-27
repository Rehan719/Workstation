"""G58 (merged round "The Owner's records and people's accounts"). Rows FU-2710, FU-2605, FU-2474, FU-2452 (the Owner's
records), FU-2666, FU-2862, FU-2711 (accounts), FU-2315, FU-2424, FU-2425, FU-2190, FU-2582 (isolation and erasure),
FU-2703, FU-2859 (deletes), FU-2871 (the MCP call record) and FU-2879 (the offline queue of a learner's own progress).

Sign-in on in this process only (monkeypatch), made-up accounts (W1905's world from the spine) and every store in the
test's own data root. The signing key of every leg is a throwaway Ed25519 key made in the test and never written; the
tree's pin is the Owner's public key (G67), never changed by a test. Nothing connects outward, flips a switch, releases or approves anything, or deletes an
entity. The AI-session refusal is driven by setting a marker for the call only (the suite's conftest takes the markers
out for each test, as CI has none)."""
from __future__ import annotations

import asyncio
import json
import os
import pathlib
import re
import subprocess
import sys
import time
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import (_w1729_sign_in, _w1905_setup, _w2808_doc, _w2808_key, _w2808_manifest,  # noqa: E402
                            _w2808_rec, _w2808_setup, client)  # noqa: F401

APP = ROOT / "apps" / "workstation-superapp" / "src"
#  G67: the public half the Owner's own `python -m agentic_core.owner_signing new-key` printed on 2026-12-20
OWNER_PUBLIC_KEY = "024e4cdeb2d6ffd6aaa90b187b633e7dce58f2ece7ef546e703a1601dce2c4df"
Q = "/api/v1/qep"


def _key():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    return Ed25519PrivateKey.generate()


def _pub(k) -> bytes:
    from cryptography.hazmat.primitives import serialization as s
    return k.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)


def _code(rel: str) -> str:
    return (APP / rel).read_text(encoding="utf-8")


# ── FU-2710: the Owner's one signing key ───────────────────────────────────────────────────────────────────────────
def test_g58_fu2710_the_reader_names_nothing_whose_signature_the_pinned_key_does_not_verify(monkeypatch, tmp_path):
    """FU-2710 (the Owner's ruling of 2026-12-12 on FU-2453):
    L1 THE PIN: docs/OWNER_SIGNING_KEY.json holds the Owner's public key in the tree (G67, pinned from what the Owner's
       own new-key printed on 2026-12-20), it is a protected path (a change to it is CRITICAL); while a pin is pending
       no record verifies, so every release-manifest and external-document names nothing (fail closed), and the
       Owner's pinned key verifies no record a test's key signed;
    L2 THE READER, with a throwaway key pinned for the test: a release signed by it names its hold; the same release
       UNSIGNED, WRONGLY SIGNED (another record's signature), and RE-SIGNED BY ANOTHER KEY name nothing; a withdrawal
       signed by another key makes the store name nothing; an unsigned withdrawal (it only holds back) is read;
    L3 THE WRITER (owner_records.record) refuses a release of either kind without a signature the pinned key verifies,
       writing nothing, and writes one that does; no other kind takes a signature;
    L4 THE KEY NEVER IN THE TREE: no tracked file holds a private key; the key-making and signing commands refuse an AI
       session and a stdin that is not a terminal before anything is made, and a folder inside the repository."""
    from agentic_core import owner_records as O
    from agentic_core import owner_signing as S
    #  L1
    pin = S.read_pin()
    #  G67: the tree's pin is the Owner's key, printed by their own new-key on their laptop on 2026-12-20 (sitting C);
    #  a pending pin is still shown below (monkeypatched) to name nothing, and the Owner's pinned key verifies no record
    #  signed by any other key (the test's own keys among them)
    assert pin["state"] == S.PINNED and pin["public_key"] == OWNER_PUBLIC_KEY
    assert S.pinned_key() == bytes.fromhex(OWNER_PUBLIC_KEY)
    assert set(pin) == {"about", "state", "algorithm", "public_key"} and "Sitting 1" not in pin["about"]
    prot = json.loads((ROOT / "docs/PROTECTED_PATHS.json").read_text(encoding="utf-8"))
    assert any(p["glob"] in ("docs/OWNER_SIGNING_KEY.json", "agentic_core/owner_signing.py") for p in prot["paths"])
    assert {"docs/OWNER_SIGNING_KEY.json", "agentic_core/owner_signing.py"} <= {p["glob"] for p in prot["paths"]}
    H, root, t = _w2808_setup(monkeypatch, tmp_path)
    target = [r["id"] for r in t["reg"]["holds"] if r["what"] == "the search of the sourced text"][0]
    D = "d" * 64
    doc, man = _w2808_doc(H, D, "2026-01-01", "2099-12-31"), _w2808_manifest(H, [target], [(D, [target])])
    t["write"]("doc", [doc])
    t["write"]("man", [man])
    assert H.manifest_allows(target) is True, H.manifest_state()
    monkeypatch.setattr(S, "pinned_key", lambda: None)                 # a pending pin (the tree's until G67)
    assert H.manifest_allows(target) is False and H.manifest_state()["readable"] is False
    monkeypatch.setattr(S, "pinned_key", lambda: bytes.fromhex(S.read_pin()["public_key"]))    # the tree's own pin
    assert H.manifest_allows(target) is False, "a record signed by a test's key verified by the Owner's pinned key"
    #  L2
    mine = _w2808_key()
    monkeypatch.setattr(S, "pinned_key", lambda: _pub(mine))
    other = _key()
    unsigned = {k: v for k, v in man.items() if k != "signature"}
    wrong = dict(man, signature=doc["signature"])
    resigned = dict(man, signature=S.sign_digest(other, S.signing_digest(man)))
    for bad in (unsigned, wrong, resigned):
        t["write"]("man", [bad])
        assert H.manifest_allows(target) is False, bad.get("signature")
        assert H.manifest_state()["readable"] is False
    t["write"]("man", [man])
    t["write"]("doc", [dict(doc, signature=S.sign_digest(other, S.signing_digest(doc)))])
    assert H.manifest_allows(target) is False, "a document re-signed by another key was read"
    t["write"]("doc", [doc])
    w = _w2808_rec(H, H.MANIFEST_KIND, "withdraw", at="2026-12-02T10:00:00Z", manifest_hash=man["manifest_hash"])
    t["write"]("man", [man, dict(w, signature=S.sign_digest(other, S.signing_digest(w)))])
    assert H.manifest_state()["readable"] is False, "a withdrawal signed by another key was read"
    t["write"]("man", [man, w])
    st = H.manifest_state()
    assert st["readable"] is True and st["current"] is None, "an unsigned withdrawal (it only holds back) is read"
    assert S.verify_record(man, _pub(mine)) and not S.verify_record(man, _pub(other))
    assert not S.verify_digest("0" * 64, "zz", _pub(mine)) and not S.verify_record({"no": "signature"}, _pub(mine))
    #  L3 - the writer, as the Owner's command calls it
    files = t["files"]
    files["man"].unlink()
    files["doc"].unlink()
    yes = {"document_read_whole": {"answer": "yes", "on": "2026-12-01"}}
    fields = {k: doc[k] for k in ("doc_kind", "issuer", "digest", "issued", "expiry")}
    for sig in (None, "0" * 128, S.sign_digest(other, S.signing_digest(O.prepared("external-document", "release", yes,
                                                                                       fields=fields)))):
        with pytest.raises(O.Refused, match="signature"):
            O.record("external-document", "release", yes, fields=fields, signature=sig)
        assert not files["doc"].exists(), "a refused record was written"
    good = S.sign_digest(mine, S.signing_digest(O.prepared("external-document", "release", yes, fields=fields)))
    rec = O.record("external-document", "release", yes, fields=fields, signature=good)
    assert rec["signature"] == good and S.verify_record(rec) and H.document_records()[0]["signature"] == good
    monkeypatch.setattr(O, "_kept_by_this_user", lambda p: None)
    with pytest.raises(O.Refused, match="carries no signature"):
        O.record("customer-import-release", "withdraw", signature=good)
    #  L4
    tracked = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True).stdout.split("\0")
    leaked = []
    for rel in tracked:
        p = ROOT / rel
        if rel and p.is_file() and p.stat().st_size < 2_000_000 and p.suffix not in (".png", ".jpg", ".woff2", ".ico"):
            try:
                if re.search(r"-----BEGIN (?:ENCRYPTED |OPENSSH |EC |RSA )?PRIVATE KEY-----\r?\n[A-Za-z0-9+/=]{40,}",
                             p.read_text(encoding="utf-8", errors="ignore")):
                    leaked.append(rel)
            except OSError:
                pass
    assert [x for x in leaked if not x.startswith(("integration_tests/fixtures/", "fixtures/"))] == [], leaked
    from agentic_core import owners_terminal as OT
    monkeypatch.setattr(OT, "typed_at_a_terminal", lambda: True)
    with pytest.raises(S.Refused, match="outside the repository"):
        S.new_key(ROOT / "docs")                                   # asked first, before anything is read or made
    monkeypatch.setenv("CLAUDECODE", "1")                         # an AI agent's session (a marker set, never taken out)
    for go in (lambda: S.new_key(tmp_path / "k"), lambda: S.sign(tmp_path / "k" / S.KEY_FILE_NAME, "a" * 64)):
        with pytest.raises(S.Refused, match="AI agent"):
            go()
    assert not (tmp_path / "k").exists()
    assert S.main(["new-key", "--into", str(tmp_path / "k")]) == 2 and not (tmp_path / "k").exists()
    #  the terminal check stands behind the markers (owners_terminal, as holdout asks it)
    src = (ROOT / "agentic_core/owner_signing.py").read_text(encoding="utf-8")
    act = src.split("def _owners_act_only()", 1)[1].split("\ndef ", 1)[0]
    assert act.index("in_an_ai_session()") < act.index("typed_at_a_terminal()")


# ── FU-2605: every kind refuses an AI session ─────────────────────────────────────────────────────────────────────
def test_g58_fu2605_every_kind_refuses_an_ai_session_before_anything_is_read(monkeypatch, tmp_path):
    """FU-2605: each kind's release and withdraw, through the Owner's command (main), refuses a process carrying an AI
    session's marker before anything is read (the kind's store and subject are never asked: a probe raises if they
    are); each marker alone is one; `show` only reads; and the module's words on the terminal check name every kind."""
    from agentic_core import owner_records as O
    from agentic_core import owners_terminal as OT
    for marker in O.AI_SESSION_MARKERS:
        assert OT.in_an_ai_session({marker: "1"}) is True and OT.in_an_ai_session({marker: " "}) is False, marker
    assert OT.in_an_ai_session({}) is False
    asked = []
    for kind in O.KINDS:
        monkeypatch.setitem(O.KINDS, kind, lambda kind=kind: asked.append(kind) or (_ for _ in ()).throw(
            AssertionError(f"{kind} was read in an AI session")))
    monkeypatch.setenv("AI_AGENT", "1")                            # a marker set for this test (never one taken out)
    for kind in list(O.KINDS):
        for action in O.ACTIONS:
            with pytest.raises(O.Refused, match="AI agent"):
                O.refuse_an_ai_session()
            assert O.main([kind, action]) == 2
    assert asked == []
    src = (ROOT / "agentic_core/owner_records.py").read_text(encoding="utf-8")
    m = src.split("def main(argv", 1)[1]
    assert m.index("refuse_an_ai_session()") < m.index("k = KINDS[args.kind]()")
    doc = O.__doc__
    tail = doc.split("G58 (FU-2605)", 1)[1]
    for kind in O.KINDS:
        assert kind in tail, kind


# ── FU-2474: the Windows owner and access-list check ──────────────────────────────────────────────────────────────
def test_g58_fu2474_on_windows_a_store_another_sid_owns_or_may_write_is_refused(monkeypatch, tmp_path):
    """FU-2474: on Windows the reader and the writer ask the store's and its folder's owner SID and DACL: one owned by
    another SID, one granting write to Everyone (or any SID but the owner's, SYSTEM's and the Administrators'), and one
    whose security cannot be read are refused; the owner's own, with SYSTEM and the Administrators, is read. The
    stand-in reader takes the place of GetNamedSecurityInfoW on this machine; the POSIX checks are unchanged."""
    from agentic_core import holds as H
    from agentic_core import owner_records as O
    me, other = "S-1-5-21-1-2-3-1001", "S-1-5-21-1-2-3-1002"
    good = (me, me, [(0, 0x1F01FF, me), (0, 0x1F01FF, "S-1-5-18"), (0, 0x1F01FF, "S-1-5-32-544"),
                     (0, 0x120089, "S-1-1-0")])                     # Everyone may READ only
    #  owned by another SID, whose access list grants this process nothing but read: refused for the owner alone
    cases = {"owned by another": (other, me, [(0, 0x1F01FF, other), (0, 0x1F01FF, "S-1-5-18"), (0, 0x120089, me)]),
             "Everyone may write": (me, me, good[2] + [(0, 0x2, "S-1-1-0")]),
             "Users may append": (me, me, good[2] + [(0, 0x4, "S-1-5-32-545")])}
    assert H.windows_store_refusal("x", read=lambda p: good) is None
    for what, sec in cases.items():
        assert H.windows_store_refusal("x", read=lambda p, sec=sec: sec), what
    assert H.windows_store_refusal("x", read=lambda p: (_ for _ in ()).throw(OSError("no"))), "unreadable read"
    #  the reader and the writer reach it on Windows (os.name), and not on POSIX
    store = tmp_path / "w2474_store.json"
    store.write_text("[]", encoding="utf-8")
    seen = []
    monkeypatch.setattr(H, "windows_security", lambda p: seen.append(os.path.basename(str(p))) or (
        cases["Everyone may write"] if str(p).endswith(".json") else good))    # the folder its owner's, the store not
    monkeypatch.setattr(H.os, "name", "nt")
    try:
        with pytest.raises(ValueError, match="Windows account may write"):
            H.store_kept_by_the_owners_user(store)
        with pytest.raises(O.Refused, match="Windows account may write"):
            O._kept_by_this_user(store)
    finally:
        monkeypatch.setattr(H.os, "name", "posix")
    assert {tmp_path.name, store.name} <= set(seen), seen
    seen.clear()
    if sys.platform == "win32":                                        # PR 488: the POSIX leg asks os.geteuid, which
        return                                                         # Windows lacks; its own leg is the next test
    H.store_kept_by_the_owners_user(store)                             # POSIX: the uid and mode checks, as before
    assert seen == []


def test_pr488_an_owner_store_owned_by_the_administrators_is_read_and_another_owner_is_still_refused():
    """PR 488 (Windows leg): a file an elevated administrator's process creates is owned by the Administrators group,
    not by the user; such a store is read (those SIDs may write it already), with the user's own write entry; a store
    owned by any other SID, or writable by one, is still refused; a failed read names why."""
    from agentic_core import holds as H
    me, admins, other = "S-1-5-21-1-2-3-1001", "S-1-5-32-544", "S-1-5-21-1-2-3-1002"
    acl = [(0, 0x1F01FF, me), (0, 0x1F01FF, "S-1-5-18"), (0, 0x1F01FF, admins), (0, 0x120089, "S-1-5-32-545")]
    assert H.windows_store_refusal("x", read=lambda p: (admins, me, acl)) is None
    assert H.windows_store_refusal("x", read=lambda p: ("S-1-5-18", me, acl)) is None
    assert "owned by another" in H.windows_store_refusal("x", read=lambda p: (other, me, acl))
    assert "may write" in H.windows_store_refusal("x", read=lambda p: (admins, me, acl + [(0, 0x2, other)]))
    assert H.windows_store_refusal("x", read=lambda p: (me, me, acl + [(0, 0x1F01FF, "S-1-3-4")])) is None
    assert "may write" in H.windows_store_refusal("x", read=lambda p: (me, me, acl + [(9, 0x2, "S-1-1-0")]))
    assert "may write" in H.windows_store_refusal("x", read=lambda p: (me, me, acl + [(5, 0x1, "")]))
    assert "may write" in H.windows_store_refusal("x", read=lambda p: (me, me, acl + [(0, 0x40, other)]))
    assert H.windows_store_refusal("x", read=lambda p: (me, me, acl + [(1, 0x1F01FF, "S-1-1-0")])) is None
    assert "(no)" in H.windows_store_refusal("x", read=lambda p: (_ for _ in ()).throw(OSError("no")))


@pytest.mark.skipif(sys.platform != "win32", reason="reads a real file's owner SID and DACL through ctypes")
def test_pr488_on_windows_the_real_reader_reads_a_store_this_process_made(tmp_path):
    """PR 488 (Windows leg): the real GetNamedSecurityInfoW reader reads the owner and access list of a store and its
    folder that this process made, and neither is refused."""
    from agentic_core import holds as H
    store = tmp_path / "pr488_store.json"
    store.write_text("[]", encoding="utf-8")
    for q in (tmp_path, store):
        owner, me, aces = H.windows_security(q)
        assert owner.startswith("S-1-") and me.startswith("S-1-") and aces, (owner, me, aces)
        assert H.windows_store_refusal(q) is None, (H.windows_store_refusal(q), owner, me, aces)
    H.store_kept_by_the_owners_user(store)


# ── FU-2452: a manifest for another build names nothing ───────────────────────────────────────────────────────────
def test_g58_fu2452_a_manifest_whose_commit_or_configuration_is_not_the_running_builds_names_nothing(
        monkeypatch, tmp_path):
    """FU-2452 (P13.14, change-triggered requalification): with every other condition met, a manifest names its hold
    only while its commit is the running commit AND its configurations include the running configuration's
    fingerprint; another commit, another configuration, or a running commit not known names nothing; the running
    build is read from the image's WORKSTATION_BUILD_COMMIT and the protected switches."""
    H, root, t = _w2808_setup(monkeypatch, tmp_path)
    target = [r["id"] for r in t["reg"]["holds"] if r["what"] == "the search of the sourced text"][0]
    D = "e" * 64
    t["write"]("doc", [_w2808_doc(H, D, "2026-01-01", "2099-12-31")])
    t["write"]("man", [_w2808_manifest(H, [target], [(D, [target])])])
    assert H.manifest_allows(target) is True
    for run in ({"commit": "a" * 40, "configuration": "w2808-config"},
                {"commit": "c0ffee" + "0" * 34, "configuration": "cfg-another"},
                {"commit": None, "configuration": "w2808-config"}):
        monkeypatch.setattr(H, "running_build", lambda run=run: run)
        st = H.manifest_state()
        assert H.manifest_allows(target) is False and st["this_build"] is False and st["allows"] == [], run
        assert st["said"] == H.MANIFEST_OTHER_BUILD
    monkeypatch.undo()
    monkeypatch.setenv(H.BUILD_COMMIT_SETTING, "B" * 40)
    assert H.running_commit() == "b" * 40
    monkeypatch.setenv(H.BUILD_COMMIT_SETTING, "not-a-commit")
    assert H.running_commit() is None
    f1 = H.configuration_fingerprint()
    monkeypatch.setenv("A2A_LISTEN", "true")
    assert H.configuration_fingerprint() != f1 and f1.startswith("cfg-")
    assert "ARG WORKSTATION_BUILD_COMMIT" in (ROOT / "Dockerfile").read_text(encoding="utf-8")


# ── FU-2666: an outside reviewer's access expires and is scoped ────────────────────────────────────────────────────
def test_g58_fu2666_a_reviewers_access_expires_and_is_scoped_and_answers_as_no_account_outside_it(
        client, monkeypatch, tmp_path):
    """FU-2666 (decision C18):
    L1 a reviewer registered by the administrator carries an expiry (30 days by default, at most 90) and a scope;
       an expiry or scope that is not one is refused (422) and nothing is made; another role takes neither;
    L2 within its scope a route answers it; outside its scope every route answers as for no account (401); its own
       details and sign-out are always in scope;
    L3 past its expiry: every route 401, and sign-in is refused; an account made before the record existed is given
       the default record (30 days, every area) at its first use, never none; the Owner's revoke still ends it at once;
    L4 the invitation and the Owner's review_accounts command stamp it too (a made-up child under a reviewer carries
       its guardian's); a made-up AI tester is not asked."""
    from agentic_core.auth import core, review_accounts as ra
    mods, N, H, pw = _w1905_setup(client, monkeypatch, tmp_path)
    adm = H["adm"]
    run = uuid.uuid4().hex[:6]
    name = f"g58-rev-{run}"
    for bad in ({"reviewer_days": 0}, {"reviewer_days": 91}, {"reviewer_scope": []}, {"reviewer_scope": ["../x"]}):
        r = client.post("/api/v1/auth/register", headers=adm, json={"username": name, "password": pw,
                                                                     "role": "reviewer", **bad})
        assert r.status_code == 422, (bad, r.text[:200])
    r = client.post("/api/v1/auth/register", headers=adm, json={"username": name, "password": pw, "role": "user",
                                                                 "reviewer_days": 5})
    assert r.status_code == 422
    assert name not in core._load_users()
    r = client.post("/api/v1/auth/register", headers=adm, json={"username": name, "password": pw, "role": "reviewer",
                                                                 "reviewer_days": 7, "reviewer_scope": ["qep"]})
    assert r.status_code == 200, r.text[:300]
    acc = core._load_users()[name][core.REVIEWER_ACCESS]
    assert acc["scope"] == ["qep"] and acc["expires_at"] > time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    dflt = core.reviewer_access_record()
    assert dflt["scope"] == ["*"]
    h = _w1729_sign_in(client, name, pw)
    #  L2
    assert client.get("/api/v1/auth/me", headers=h).status_code == 200
    assert client.get(f"{Q}/consent", headers=h).status_code != 401
    for out in ("/api/v1/kept/care", "/api/v1/notifications/preferences", "/api/v1/wellbeing/entries"):
        r = client.get(out, headers=h)
        assert (r.status_code, r.json()) == (401, {"detail": "Not authenticated"}), (out, r.text[:200])
    #  L3
    users = core._load_users()
    users[name][core.REVIEWER_ACCESS]["expires_at"] = "2026-01-01T00:00:00Z"
    core._save_users(users)
    for url in ("/api/v1/auth/me", f"{Q}/consent"):
        assert client.get(url, headers=h).status_code == 401, url
    r = client.post("/api/v1/auth/token", data={"username": name, "password": pw})
    assert r.status_code in (401, 403) and "access_token" not in r.text, r.text[:200]
    assert core.reviewer_access_refusal({"role": "reviewer", "username": "x"}) is not None      # no record: closed
    users = core._load_users()
    users[name].pop(core.REVIEWER_ACCESS)                      # an account made before the record existed
    core._save_users(users)
    h = _w1729_sign_in(client, name, pw)                       # its first use gives it the default record
    got = core._load_users()[name][core.REVIEWER_ACCESS]
    assert got["scope"] == ["*"] and got["granted_by"] == core.LEGACY_REVIEWER_GRANT[:80], got
    assert got["expires_at"] <= time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 31 * 86400))
    users = core._load_users()
    users[name][core.REVIEWER_ACCESS] = core.reviewer_access_record(3, ["qep"])
    core._save_users(users)
    h = _w1729_sign_in(client, name, pw)
    assert client.get("/api/v1/auth/me", headers=h).status_code == 200
    users = core._load_users()
    core.revoke_access(users[name], "g58")
    core._save_users(users)
    assert client.get("/api/v1/auth/me", headers=h).status_code == 401
    #  L4
    acct, why = ra.make(f"g58-rr-{run}", mode=ra.ADULT, kind=ra.REVIEWER_KIND, hashed=core._pwd_ctx.hash(pw), days=2,
                        scope=["qep"])
    assert why is None and acct[core.REVIEWER_ACCESS]["scope"] == ["qep"]
    acct2, why = ra.make(f"g58-rr2-{run}", mode=ra.ADULT, kind=ra.REVIEWER_KIND, hashed=core._pwd_ctx.hash(pw), days=99)
    assert acct2 is None and "90" in why
    kid, why = ra.make(f"g58-rk-{run}", mode=ra.CHILD, guardian=f"g58-rr-{run}", hashed=None)
    assert why is None and kid[core.REVIEWER_ACCESS] == acct[core.REVIEWER_ACCESS]
    inv = client.post("/api/v1/auth/invite", headers=adm, json={"name": "A Made-up Reviewer", "role": "reviewer",
                                                                 "email": f"g58-{run}@example.com", "reviewer_days": 4})
    assert inv.status_code == 200, inv.text[:300]
    assert core._load_users()[f"g58-{run}@example.com"][core.REVIEWER_ACCESS]["scope"] == ["*"]
    assert core.reviewer_access_refusal({"role": "reviewer", "synthetic": True}, "/api/v1/x/y") is None


def test_g58_review1_fu2666_a_held_connection_ends_at_the_reviewers_expiry_and_the_socket_asks_the_scope(
        client, monkeypatch, tmp_path):
    """G58 review 1 (FU-2666):
    L1 a long-lived connection a reviewer opened with an API key (the comms stream, held_sign_in) ended at a revoke or a
       suspension but was fed past the reviewer's expiry: held_sign_in.ended now ends it, in core's words;
    L2 the stream socket asks get_current_user with no request, so no path, and a reviewer scoped to other areas
       opened it: the socket's own path is now asked of the reviewer's scope;
    L3 an unversioned API path (/api/tools/discover) answered no area, so a reviewer scoped to qep reached it: its
       first segment is its area now, and a path in no area is outside a scoped reviewer's scope."""
    from agentic_core import app_mvp
    from agentic_core.auth import core, held_sign_in as hs
    #  L1
    def acct(rec):
        return {"username": "g58-held-rev", "user_id": "u-g58-held", "role": "reviewer", "api_keys": [
            {"key_id": "k1", "key_prefix": "x", "hashed_key": "h"}], core.REVIEWER_ACCESS: rec}
    held = {"kind": hs.API_KEY, "sub": "g58-held-rev", "uid": "u-g58-held", "key_id": "k1"}
    live = acct(core.reviewer_access_record(30))
    assert hs.ended(held, {"g58-held-rev": live}) is None
    gone = acct(core.reviewer_access_record(30, now=time.time() - 40 * 86400))
    assert hs.ended(held, {"g58-held-rev": gone}) == core.REVIEWER_EXPIRED
    assert hs.ended(held, {"g58-held-rev": acct(None)}) == core.REVIEWER_EXPIRED       # none recorded: closed
    #  L2
    mods, N, H, pw = _w1905_setup(client, monkeypatch, tmp_path)
    name = f"g58-rws-{uuid.uuid4().hex[:6]}"
    r = client.post("/api/v1/auth/register", headers=H["adm"], json={"username": name, "password": pw,
                                                                      "role": "reviewer", "reviewer_scope": ["qep"]})
    assert r.status_code == 200, r.text[:300]
    token = _w1729_sign_in(client, name, pw)["Authorization"].split(" ", 1)[1]
    assert asyncio.run(app_mvp._stream_listener(token)) is None, "a reviewer scoped to qep opened the stream socket"
    users = core._load_users()
    users[name][core.REVIEWER_ACCESS] = core.reviewer_access_record(30, ["qep", "ws"])
    core._save_users(users)
    got = asyncio.run(app_mvp._stream_listener(token))
    assert isinstance(got, dict) and got.get("username") == name
    #  L3 an unversioned API path (/api/tools/..., /api/qep/analytics/...) answered no area, so it was in every scope
    users = core._load_users()
    users[name][core.REVIEWER_ACCESS] = core.reviewer_access_record(30, ["qep"])
    core._save_users(users)
    h = {"Authorization": f"Bearer {token}"}
    r = client.get("/api/tools/discover", headers=h)
    assert (r.status_code, r.json()) == (401, {"detail": "Not authenticated"}), r.text[:200]
    scoped = core._load_users()[name]
    assert core.reviewer_access_refusal(scoped, "/api/qep/analytics/overview") is None
    assert core.reviewer_access_refusal(scoped, "/api/ai/query") is not None
    assert core.reviewer_access_refusal(scoped, "/health/beat") is not None          # a path in no area
    assert core.reviewer_access_refusal(scoped, "/api/v1/auth/me") is None           # always in scope
    assert client.get("/api/v1/auth/me", headers=h).status_code == 200


def test_g58_review1_fu2424_the_erasure_keeps_no_word_of_the_reason_for_an_offer_to_the_person(monkeypatch, tmp_path):
    """G58 review 1 (FU-2424): the administrator's typed reason says why a record is the person's, so it is about them.
    The erasure took their account id out of the offers but kept the reason, in the offers and in the admin actions
    history's line of the offer. Now an offer to the erased account keeps none of it in either; an offer to another
    person, and every other line, are untouched."""
    from agentic_core.api import qep_admin
    from agentic_core.auth import record_returns as RR
    offers, hist = tmp_path / "g58r1_offers.json", tmp_path / "g58r1_actions.jsonl"
    monkeypatch.setattr(RR, "_offers_path", lambda: offers)
    monkeypatch.setattr(qep_admin, "actions_path", lambda: hist)
    said = "made-up: the person told us in March this entry is theirs"
    other = "made-up: another person's own reason, kept"
    offers.write_text(json.dumps([
        {"id": "rr-gone", "store": "wellbeing_entries", "record_id": "we-1", "account_id": "u-gone", "reason": said,
         "offered_by": "u-adm", "offered_at": "2026-12-01T00:00:00Z", "state": "offered", "answered_at": None},
        {"id": "rr-kept", "store": "wellbeing_entries", "record_id": "we-2", "account_id": "u-kept", "reason": other,
         "offered_by": "u-adm", "offered_at": "2026-12-01T00:00:00Z", "state": "offered", "answered_at": None}]))
    qep_admin.record("adm", "gone-person", "record_return_offered", None,
                     {"offer": "rr-gone", "store": "wellbeing_entries", "record_id": "we-1", "reason": said})
    qep_admin.record("adm", "kept-person", "record_return_offered", None,
                     {"offer": "rr-kept", "store": "wellbeing_entries", "record_id": "we-2", "reason": other})
    assert RR.erase_hook("gone-person", {"user_id": "u-gone"}) == 1
    for p in (offers, hist):
        text = p.read_text(encoding="utf-8")
        assert said not in text and RR.ERASED_REASON in text and other in text, p.name
    rows = {r["id"]: r for r in json.loads(offers.read_text())}
    assert rows["rr-gone"]["account_id"] == "an erased account" and rows["rr-kept"]["account_id"] == "u-kept"


# ── FU-2711: a customer's emergency-access notice is always on ────────────────────────────────────────────────────
def test_g58_fu2711_the_emergency_access_notice_is_always_on_and_cannot_be_turned_off(client, monkeypatch, tmp_path):
    """FU-2711 (the Owner's ruling of 2026-12-12): the kind customer_access_alert is registered always on; emit stores
    it whatever the person's switch; a request to switch it off is refused (422, nothing written); the preferences show
    it on and fixed and the page draws it disabled; every other kind stays off until switched on."""
    from agentic_core import notifications as nt
    mods, N, H, pw = _w1905_setup(client, monkeypatch, tmp_path)
    monkeypatch.setattr(nt, "_path", lambda a: tmp_path / f"nt-{a}.json")
    monkeypatch.setattr(nt, "_recipient", lambda a, aud: {"user_id": a})
    row = nt.KINDS["customer_access_alert"]
    assert row["always_on"] is True and row["default"] == nt.ALWAYS_ON_DEFAULT and nt.ALWAYS_ON == ("customer_access_alert",)
    assert [k for k, r in nt.KINDS.items() if r.get("always_on")] == ["customer_access_alert"]
    import agentic_core.auth.access_grants as AG

    def emit_as(module, kind, facts):
        g = {"__name__": module, "nt": nt}
        return eval("nt.emit('acct-g58', kind, facts)", g, {"kind": kind, "facts": facts})
    got = emit_as(AG.__name__, "customer_access_alert", {"entity": "vsb-0123456789", "until": "2026-12-20",
                                                         "grant": "g-1"})
    assert got is not None and got["kind"] == "customer_access_alert", "the always-on notice was not stored"
    assert emit_as("agentic_core.api.people", "seat_state_changed", {"entity": "e", "state": "s"}) is None
    before = (tmp_path / "nt-acct-g58.json").read_bytes()
    with pytest.raises(nt.Refused) as e:
        nt.set_preferences("acct-g58", {"kinds": {"customer_access_alert": False}})
    assert e.value.status == 422 and (tmp_path / "nt-acct-g58.json").read_bytes() == before
    prefs = nt.get_preferences("acct-g58")["kinds"]
    assert prefs["customer_access_alert"]["on"] is True and prefs["customer_access_alert"]["fixed"] is True
    assert all(not v["on"] and not v["fixed"] for k, v in prefs.items() if k != "customer_access_alert")
    page = _code("components/NotificationPreferences.tsx")
    assert "disabled={!!k.fixed}" in page and "checked={k.on || !!k.fixed}" in page


# ── FU-2315: the erasure reaches the agent registry ───────────────────────────────────────────────────────────────
def test_g58_fu2315_the_erasure_denames_every_registration_of_the_person_live_or_retired(
        client, monkeypatch, tmp_path):
    """FU-2315: a made-up person's registrations - one live, one they retired - and another person's registration they
    retired are, after the person's erasure through the hook row "agent_registry": de-named (registered_by "an erased
    account", no account binding), the live one retired, and the other person's kept with its retirer de-named; nothing
    is deleted; the hook is a row of the one table, and the register names the method."""
    from agentic_core import retention
    from agentic_core.api import agent_hub as AH
    from agentic_core.auth import erase_person as EP
    mods, N, H, pw = _w1905_setup(client, monkeypatch, tmp_path)
    reg = tmp_path / "g58_agent_registry"
    reg.mkdir()
    monkeypatch.setattr(AH, "_REG_DIR", reg)
    me, them = H["pub"], H["au"]
    for h, aid in ((me, "g58-live"), (me, "g58-gone"), (them, "g58-theirs")):
        r = client.post("/api/v1/hub/agents/register", headers=h, json={"agent_id": aid, "role": "USER"})
        assert r.status_code == 201, r.text[:300]
    assert client.delete("/api/v1/hub/agents/g58-gone", headers=me).status_code == 200
    f_theirs = next(reg.glob("g58-theirs*.json"))
    rec = json.loads(f_theirs.read_text(encoding="utf-8"))
    rec.update(retired_at=AH._iso_now(), retired_by=N["pub"])
    f_theirs.write_text(json.dumps(rec), encoding="utf-8")
    files = sorted(p.name for p in reg.glob("*.json"))
    assert "agent_registry" in EP.HOOKS and EP.HOOKS["agent_registry"][2] == "agentic_core.api.agent_hub:erase_hook"
    n = EP.run_hook(EP.HOOKS["agent_registry"][2], N["pub"], mods[-1]._load_users()[N["pub"]])
    assert n == 3, n
    assert sorted(p.name for p in reg.glob("*.json")) == files, "a registration file was deleted"
    for p in reg.glob("*.json"):
        r = json.loads(p.read_text(encoding="utf-8"))
        if r["agent_id"] in ("g58-live", "g58-gone"):
            assert r["registered_by"] == AH.ERASED and "owner_account_id" not in r and r["retired_by"] in (AH.ERASED,), r
        else:
            assert r["registered_by"] == N["au"] and r["retired_by"] == AH.ERASED, r
        assert N["pub"] not in json.dumps(r)
    entry = next(e for e in retention.load_register()["stores"] if e.get("store") == "agent_registry")
    assert "agent_hub" in entry["erasure"]["method"], entry


# ── FU-2424: a record that is no one's, returned with a reason and the person's own confirmation ─────────────────
def test_g58_fu2424_an_administrator_offers_a_no_ones_record_and_only_the_persons_confirmation_binds_it(
        client, monkeypatch, tmp_path):
    """FU-2424 (decision C2): a week entry that states no time is no one's; the administrator offers it to one account
    with a typed reason (recorded in the admin actions history); a short reason, a record that is someone's, an account
    that is not a person's, and anyone but an administrator are refused and nothing is written; nothing is bound until
    that person confirms with the fixed words from their own account (another person cannot; wrong words 409); then
    the entry is theirs by the account id; a decline binds nothing; the erasure takes the person's id out of the offers."""
    from agentic_core.api import qep_admin, wellbeing
    from agentic_core.auth import owner_ids as oi, record_returns as RR
    mods, N, H, pw = _w1905_setup(client, monkeypatch, tmp_path)
    core = mods[-1]
    store = tmp_path / "g58_week.json"
    monkeypatch.setattr(wellbeing, "_store_path", lambda: store)
    monkeypatch.setattr(RR, "_offers_path", lambda: tmp_path / "g58_offers.json")
    monkeypatch.setattr(qep_admin, "actions_path", lambda: tmp_path / "g58_admin_actions.jsonl")
    store.write_text(json.dumps({"entries": [
        {"id": "we-nobody", "week": "2026-W40", "text": "made-up words", "owner": N["pub"]},
        {"id": "we-someone", "week": "2026-W41", "text": "made-up", "owner": N["pub"],
         "written_at": "2026-12-01T00:00:00Z", **oi.binding(N["pub"])}]}), encoding="utf-8")
    st = RR.RETURNABLE["wellbeing_entries"]()
    assert RR.no_ones(json.loads(store.read_text())["entries"][0], st)
    adm, me, other = H["adm"], H["pub"], H["au"]
    url = "/api/v1/admin/record-returns"
    body = {"store": "wellbeing_entries", "record_id": "we-nobody", "account": N["pub"],
            "reason": "made-up: the person wrote it before times were stamped"}
    before = store.read_bytes()
    for bad, code in (({**body, "reason": "short"}, 422), ({**body, "record_id": "we-someone"}, 409),
                      ({**body, "account": N["adm"]}, 422), ({**body, "store": "nowhere"}, 422),
                      ({**body, "record_id": "we-none"}, 404)):
        r = client.post(url, headers=adm, json=bad)
        assert r.status_code == code, (bad, r.status_code, r.text[:200])
    assert client.post(url, headers=me, json=body).status_code == 403
    assert not (tmp_path / "g58_offers.json").exists() and store.read_bytes() == before
    o = client.post(url, headers=adm, json=body)
    assert o.status_code == 200, o.text[:300]
    oid = o.json()["id"]
    lines = [json.loads(x) for x in (tmp_path / "g58_admin_actions.jsonl").read_text().splitlines()]
    assert lines[-1]["act"] == "record_return_offered" and lines[-1]["after"]["reason"] == body["reason"]
    assert store.read_bytes() == before, "an offer bound the record"
    assert client.get("/api/v1/auth/record-returns", headers=other).json()["offers"] == []
    mine = client.get("/api/v1/auth/record-returns", headers=me).json()
    assert [x["id"] for x in mine["offers"]] == [oid] and "text" not in json.dumps(mine["offers"][0]["record"])
    c = f"/api/v1/auth/record-returns/{oid}/confirm"
    assert client.post(c, headers=other, json={"confirm": RR.CONFIRM_WORDS}).status_code == 404
    assert client.post(c, headers=me, json={"confirm": "yes"}).status_code == 409
    assert store.read_bytes() == before
    r = client.post(c, headers=me, json={"confirm": RR.CONFIRM_WORDS})
    assert r.status_code == 200 and r.json()["state"] == RR.CONFIRMED, r.text[:300]
    e = json.loads(store.read_text())["entries"][0]
    assert e[oi.ENTITY_ACCOUNT] == core._load_users()[N["pub"]]["user_id"] and e[oi.ENTITY_BASIS] == RR.RETURNED
    assert e["text"] == "made-up words", "the record's words changed"
    assert client.post(c, headers=me, json={"confirm": RR.CONFIRM_WORDS}).status_code == 404     # answered once
    #  a decline binds nothing
    store.write_text(json.dumps({"entries": [{"id": "we-two", "week": "2026-W42", "text": "x", "owner": N["au"]}]}))
    o2 = client.post(url, headers=adm, json={**body, "record_id": "we-two", "account": N["au"]}).json()["id"]
    before2 = store.read_bytes()
    assert client.post(f"/api/v1/auth/record-returns/{o2}/decline", headers=other).json()["state"] == RR.DECLINED
    assert store.read_bytes() == before2
    n = RR.erase_hook(N["pub"], core._load_users()[N["pub"]])
    assert n >= 1 and core._load_users()[N["pub"]]["user_id"] not in (tmp_path / "g58_offers.json").read_text()


# ── FU-2425: recall entries by account id ─────────────────────────────────────────────────────────────────────────
def test_g58_fu2425_a_recall_entry_carries_its_writers_account_id_and_the_pages_take_only_the_callers(
        client, monkeypatch, tmp_path):
    """FU-2425: add_memory stamps the writer's account id and the time; an earlier holder's entry under the same name,
    made from the same question (bound to another account), is neither counted on the later holder's page nor forgotten
    by their delete; the caller's own is; the erasure's by-name sweep is unchanged."""
    from agentic_core.ai.memory import VectorMemory
    from agentic_core.api import kept
    from agentic_core.auth import owner_ids as oi
    mods, N, H, pw = _w1905_setup(client, monkeypatch, tmp_path)
    core = mods[-1]
    mem = VectorMemory()
    mem.storage_path = str(tmp_path / "g58_memory.json")
    mem._write([])
    name, q = N["pub"], "a made-up care question"
    mem.add_memory(f"User: {q}", {"agent": "care_planner"}, owner_id=name)
    got = mem._load_strict()[0]["metadata"]
    uid = core._load_users()[name]["user_id"]
    assert got[oi.ENTITY_ACCOUNT] == uid and re.match(r"^\d{4}-\d\d-\d\dT", got["made_at"]), got
    earlier = {"text": f"User: {q}", "metadata": {"owner_id": name, "agent": "care_planner",
                                                  oi.ENTITY_ACCOUNT: "an-earlier-account", "made_at": "2026-01-01T00:00:00Z"}}
    mem._write(mem._load_strict() + [earlier])
    user = core._load_users()[name]
    assert [kept._entry_mine(e, user) for e in mem._load_strict()] == [True, False]
    n = mem.forget(name, ("care_planner",), keep_if=lambda e: not kept._entry_mine(e, user))
    assert n == 1 and mem._load_strict() == [earlier], "the earlier holder's entry was forgotten"
    src = (ROOT / "agentic_core/api/kept.py").read_text(encoding="utf-8")
    assert src.count("keep_if=lambda e: not _entry_mine(e, user)") >= 3


# ── FU-2582: an entity's read-modify-write under its lock ─────────────────────────────────────────────────────────
def test_g58_fu2582_two_interleaved_writers_of_one_entity_both_keep_their_change(monkeypatch, tmp_path):
    """FU-2582: two writers that each read one entity record, then write in turn a change to a different field, both
    find their change on disk; the write holds the entity file's store_lock across its read and write."""
    from agentic_core.api import vsb as V
    monkeypatch.setattr(V, "_VSB_STORE", tmp_path)
    vid = "vsb-" + uuid.uuid4().hex[:10]
    (tmp_path / f"{vid}.json").write_text(json.dumps({"vsb_id": vid, "name": "made-up", "owner_id": "default"}))
    a, b = V._load_vsb(vid), V._load_vsb(vid)
    b["stage"] = "b's change"
    V._save_vsb(b)
    a["mission"] = "a's change"
    V._save_vsb(a)
    disk = json.loads((tmp_path / f"{vid}.json").read_text())
    assert disk["stage"] == "b's change" and disk["mission"] == "a's change", disk
    assert a["stage"] == "b's change", "the writer's record was not brought up to what was written"
    src = (ROOT / "agentic_core/api/vsb.py").read_text(encoding="utf-8")
    body = src.split("def _save_vsb(", 1)[1].split("\ndef ", 1)[0]
    assert "with _lock2582(path):" in body and "_merged(base, vsb, disk)" in body


# ── FU-2703: the deletes asked by name ────────────────────────────────────────────────────────────────────────────
FU2703 = ("DELETE /api/v1/avatar/session/{session_id}", "DELETE /api/v1/ingest/{file_id}", "DELETE /api/v1/kept/{page}",
          "DELETE /api/v1/kept/{page}/{rowid}", "DELETE /api/v1/law/kept", "DELETE /api/v1/law/kept/{rowid}",
          "DELETE /api/v1/qep/children/companion/{child}/feedback", "DELETE /api/v1/qep/circle/word-notes/{word_note_id}",
          "DELETE /api/v1/qep/notes/{note_id}", "DELETE /api/v1/qep/reflection/fitrah/{entry_id}",
          "DELETE /api/v1/qep/reflection/writing/{entry_id}", "DELETE /api/v1/qep/worship/deeds/{entry_id}",
          "DELETE /api/v1/wellbeing/entries/{entry_id}")


def test_g58_fu2703_each_irreversible_delete_is_asked_by_its_words_and_its_page_asks(client, monkeypatch, tmp_path):
    """FU-2703 (P5.14 clause 6): every row FU-2703 named, and the three G50 added, is in IRREVERSIBLE_ACTS (none is left
    in NOT_YET_ASKED naming the row); driven: the kept questions (one and all) and the Law page's, a week entry, a
    private writing entry and an avatar conversation are refused (409, nothing changed) with no words or the wrong
    ones and done with the right ones; another person's is not found (404) before anything is asked; each page asks
    through AskPerson and sends what was typed."""
    from agentic_core.api import _irreversible as I
    for k in FU2703:
        assert k in I.IRREVERSIBLE_ACTS and k not in I.NOT_YET_ASKED, k
        assert I.IRREVERSIBLE_ACTS[k]["by"] == "G58 (FU-2703)"
    assert not [k for k, v in I.NOT_YET_ASKED.items() if I._ROW in v], "a row still waits"
    for k in FU2703:
        page = " ".join(_code(I.IRREVERSIBLE_ACTS[k]["page"]).split())
        assert "<AskPerson " in page and "typeBack={{" in page, k
        assert "?confirm=" in page or "confirm: " in page, k
    #  driven, sign-in off: the avatar's conversation (the single person's own)
    s = client.post("/api/v1/avatar/session").json()["session_id"]
    for bad in (None, {"confirm": ""}, {"confirm": I.CONVERSATION_WORDS.upper()}):
        assert client.delete(f"/api/v1/avatar/session/{s}", params=bad).status_code == 409
    assert client.delete(f"/api/v1/avatar/session/{s}", params={"confirm": I.CONVERSATION_WORDS}).status_code == 200
    assert client.delete(f"/api/v1/avatar/session/{s}", params={"confirm": I.CONVERSATION_WORDS}).status_code == 404
    #  sign-in on: the week entries, another's 404 first
    from agentic_core.api import wellbeing
    mods, N, H, pw = _w1905_setup(client, monkeypatch, tmp_path)
    monkeypatch.setattr(wellbeing, "_store_path", lambda: tmp_path / "g58_week2.json")
    monkeypatch.setattr(wellbeing, "wellbeing_open", lambda u: True)
    e = client.post("/api/v1/wellbeing/entries", headers=H["la"], json={"week": "2026-W50", "text": "made-up"})
    assert e.status_code == 200, e.text[:300]
    eid = e.json()["entry"]["id"] if "entry" in e.json() else e.json()["id"]
    for params in (None, {"confirm": I.ENTRY_WORDS}):
        assert client.delete(f"/api/v1/wellbeing/entries/{eid}", headers=H["lb"], params=params).status_code == 404
    assert client.delete(f"/api/v1/wellbeing/entries/{eid}", headers=H["la"]).status_code == 409
    assert client.delete(f"/api/v1/wellbeing/entries/{eid}", headers=H["la"], params={"confirm": "yes"}).status_code == 409
    r = client.delete(f"/api/v1/wellbeing/entries/{eid}", headers=H["la"], params={"confirm": I.ENTRY_WORDS})
    assert r.status_code == 200, r.text[:200]
    #  the kept questions: nothing kept is still asked for the words of all, and an unknown row is 404 first
    for page_url in ("/api/v1/kept/care", "/api/v1/law/kept"):
        assert client.delete(page_url, headers=H["la"]).status_code == 409
        assert client.delete(page_url, headers=H["la"], params={"confirm": I.QUESTIONS_WORDS}).status_code == 200
        assert client.delete(f"{page_url}/nope", headers=H["la"], params={"confirm": I.QUESTION_WORDS}).status_code == 404


# ── FU-2859: a self-service delete of everything survives a restore ───────────────────────────────────────────────
def test_g58_fu2859_a_made_up_adults_delete_everything_stays_deleted_after_a_snapshot_restore(
        client, monkeypatch, tmp_path):
    """FU-2859 (MQ10 widened): a made-up adult writes privately, a snapshot is taken, they delete everything (the
    route's words typed back): the delete appends a "self_deleted" journal line; the snapshot's copy of their file is
    restored through the restore action, whose replay removes it again before anything is served; what they write
    after the delete is kept by a later replay; a line naming no known row stops the replay and holds."""
    from agentic_core.api._irreversible import REFLECTION_WORDS
    from agentic_core.auth import erase_person as EP
    from agentic_core.ops import snapshots as S
    from agentic_core.religious_domain.reflection import writing as w
    mods, N, H, pw = _w1905_setup(client, monkeypatch, tmp_path)
    jr = tmp_path / "g58_journal.jsonl"
    monkeypatch.setattr(EP, "journal_paths", lambda: [jr])
    monkeypatch.setattr("agentic_core.religious_domain.reflection.routes._r.learner", lambda u, hold: u)
    h = H["la"]
    read = client.get(f"{Q}/consent", headers=h).json()
    client.post(f"{Q}/consent/opt-in", json={"wording_hash": read["wording_hash"]}, headers=h)
    r = client.post(f"{Q}/reflection/writing", headers=h, json={"text": "made-up private words"})
    assert r.status_code == 200, r.text[:300]
    uid = mods[-1]._load_users()[N["la"]]["user_id"]
    f = w.path_for(uid)
    assert f.exists()
    t = S.take(by="g58", synthetic=True)
    rel = f.relative_to(S._root()).as_posix()
    row = next(x for x in S.manifest(t["snapshot"])["files"] if x["path"] == rel)
    time.sleep(1.1)
    d = client.delete(f"{Q}/reflection/mine", headers=h, params={"confirm": REFLECTION_WORDS})
    assert d.status_code == 200 and d.json()["journal"].startswith("journalled"), d.text[:300]
    assert not f.exists()
    lines = [json.loads(x) for x in jr.read_text().splitlines()]
    assert [(x["event"], x["store"], x["user_id"]) for x in lines] == [("self_deleted", "reflection_private", uid)]
    out = S._do_restore(t["snapshot"], rel, row["sha256"], "g58-restore")
    assert out["restored"] is True and not f.exists(), out
    assert out["replay"]["self_deletes_replayed"] == 1 and EP.held() is None, out["replay"]
    #  what they write after the delete is theirs to keep: a later replay leaves it
    time.sleep(1.1)
    assert client.post(f"{Q}/reflection/writing", headers=h, json={"text": "later words"}).status_code == 200
    again = EP.replay(via="g58")
    assert again["stopped"] is None and f.exists() and "later words" in f.read_text(), again
    #  a self_deleted line that is not whole stops the replay and holds
    with open(jr, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"id": "erj-0123456789ab", "version": 1, "event": "self_deleted", "at": "2026-12-19T00:00:00Z",
                             "provenance": {"by": "x", "via": "y", "at": "2026-12-19T00:00:00Z"}, "store": "nowhere",
                             "name": "n", "user_id": "u"}) + "\n")
    stopped = EP.replay(via="g58")
    assert stopped["stopped"] and EP.held() is not None
    jr.write_text("\n".join(x for x in jr.read_text().splitlines()[:-1]) + "\n")
    assert EP.replay(via="g58")["stopped"] is None and EP.held() is None
    #  CHANGED ON PURPOSE at G81 (FU-2926): the learner's own Qur'an delete is a row too
    #  CHANGED ON PURPOSE at G176 (FU-3489): what a data complaint said, removed when the person asks
    assert set(EP.SELF_DELETE_HOOKS) == {"reflection_private", "kept", "user_workspace", "qep_learner",
                                         "data_complaints.json",
                                         #  CHANGED ON PURPOSE at G193 (FU-3552): a delete of one thing is a line too
                                         "one_thing"}


# ── FU-2871: the MCP stdio server's record of its calls ───────────────────────────────────────────────────────────
def test_g58_fu2871_each_mcp_call_is_recorded_by_its_outcome_word_and_ids_only(monkeypatch, tmp_path):
    """FU-2871: a read the grant does not reach (unknown) opens no store at its call and is carried by the next entry;
    a read it does (answered) and a bad tool call (bad arguments) each leave one entry: when, the grant's id, read or
    call, the projection's word, the outcome; never the URI as asked or a result's text; the record keeps the last
    CALLS_KEPT; the governance panel shows it; it lives under mcp/."""
    from agentic_core.mcp import calls, dispatch, grants, projections, server
    monkeypatch.setattr(calls, "path", lambda: tmp_path / "mcp" / "calls.json")
    monkeypatch.setattr(grants, "call_allowed", lambda g: True)
    monkeypatch.setattr(projections, "resources_list", lambda: {"resources": ["made-up"]})
    s = server.PlatformSurface({"id": "gr-g58", "scope": "platform", "projections": ["resources.list",
                                                                                   "compositions.propose"]})
    with pytest.raises(dispatch.Unknown):
        s.read("workstation://platform/../secret%2e")
    out = s.read("workstation://platform/resources")
    assert out and out[0]["uri"] == "workstation://platform/resources"
    with pytest.raises(dispatch.BadArguments):
        s.call("compositions_propose", {"other": 1}, lambda: False)
    got = json.loads((tmp_path / "mcp" / "calls.json").read_text())
    assert [(g["grant"], g["op"], g["projection"], g["outcome"], g["unknown_before"]) for g in got] == [
        ("gr-g58", "read", "resources.list", "answered", 1),
        ("gr-g58", "call", "compositions.propose", "bad arguments", 0)], got
    assert set(got[0]) == {"at", "grant", "op", "projection", "outcome", "unknown_before"}
    assert "secret" not in json.dumps(got) and "made-up" not in json.dumps(got)
    for _ in range(calls.CALLS_KEPT + 3):
        calls.record("gr-g58", "read", "plan.status", "answered")
    assert len(json.loads((tmp_path / "mcp" / "calls.json").read_text())) == calls.CALLS_KEPT
    last = calls.last()
    assert last["readable"] and len(last["last"]) == calls.SHOWN and last["counts"]["answered"] >= calls.CALLS_KEPT - 2
    assert calls.record("gr-g58", "read", None, "unknown") is False      # an unknown is never written at its own call
    src = (ROOT / "agentic_core/mcp/projections.py").read_text(encoding="utf-8")
    assert '"calls": _calls_shown()' in src and "not recorded: the stdio server" not in src


# ── FU-2879: the offline queue of the learner's own progress facts ───────────────────────────────────────────────
def test_g58_fu2879_a_queued_review_is_applied_only_after_the_server_checks_sign_in_consent_and_whose_it_is(
        client, monkeypatch, tmp_path):
    """FU-2879 (the Owner's ruling recorded by G47 review 2):
    L1 THE REPLAY ROUTE: another kind (422), a time in the future (422), no sign-in (401), another learner's record
       (404), a learner whose opt-in does not stand (409) are each refused with nothing written; the learner's own,
       opted in, is applied through the review's own route;
    L2 THE DEVICE (lib/offlinePack.ts): only QUEUED_KINDS ('hifz_review', and since G81 'trouble_spot') is queued, only for the uid it is given and
       the account signed in, only with the offline copy kept, encrypted; on reconnect a queue kept for another
       account is dropped, never sent; each change leaves the queue whatever the answer and the learner is told;
       W1776's rule is changed on purpose (the module's words say so)."""
    mods, N, H, pw = _w1905_setup(client, monkeypatch, tmp_path)
    from agentic_core.religious_domain import api as qa
    monkeypatch.setattr(qa, "_hifz_path", lambda key: tmp_path / f"g58_hifz_{key}.json")
    monkeypatch.setattr(qa, "_gami_path", lambda key: tmp_path / f"g58_gami_{key}.json")
    h, name = H["la"], N["la"]
    ok = {"kind": "hifz_review", "uid": name, "ayah_ref": "1:2", "quality": 4, "made_at": "2026-12-18T10:00:00Z"}
    url = f"{Q}/offline/replay"
    for bad, code in (({**ok, "kind": "hifz_schedule"}, 422), ({**ok, "made_at": "2099-01-01T00:00:00Z"}, 422),
                      ({**ok, "extra": 1}, 422)):
        assert client.post(url, headers=h, json=bad).status_code == code, bad
    assert client.post(url, json=ok).status_code == 401
    assert client.post(url, headers=H["lb"], json=ok).status_code == 404       # another learner's record
    r = client.post(url, headers=h, json=ok)
    assert r.status_code == 409, r.text[:200]                                  # no opt-in yet
    assert not list(tmp_path.glob("g58_hifz_*.json"))
    read = client.get(f"{Q}/consent", headers=h).json()
    client.post(f"{Q}/consent/opt-in", json={"wording_hash": read["wording_hash"]}, headers=h)
    r = client.post(url, headers=h, json=ok)
    assert r.status_code == 200 and r.json()["applied"] is True, r.text[:300]
    #  L2 - the device's half, read from the module the studio uses
    pack = " ".join(_code("lib/offlinePack.ts").split())
    #  CHANGED ON PURPOSE at G81 (FU-2126): a trouble spot is the learner's own fact too; another account's queue is told
    #  as well as dropped; a sign-in that cannot be read leaves the queue waiting; each answer is kept to show
    assert "export const QUEUED_KINDS = ['hifz_review', 'trouble_spot'] as const;" in pack
    q = pack.split("export async function queueOwnProgress(", 1)[1].split("export function replayOwnProgress(", 1)[0]
    assert "if (!(QUEUED_KINDS as readonly string[]).includes(change.kind)) throw" in q
    assert "if (change.uid !== uid) throw" in q and "if (!(await offlineKept())) throw" in q
    assert "had && had.account === account" in q and "crypto.subtle.encrypt" in pack.split("async function writeQueue(", 1)[1]
    rp = pack.split("export function replayOwnProgress(", 1)[1].split("export function replayOwnProgressWhenOnline(", 1)[0]
    assert "await idb('readwrite', s => s.delete('queue'));" in rp
    assert "if (had.account !== account) { refuse('another sign-in', otherSignInSaid(had.changes.length)); return out; }" in rp
    assert "if (account === null || (account === 'local' && had.account !== 'local')" in rp
    assert rp.index("if (had.account !== account)") < rp.index("await send(c)")
    assert rp.index("s.delete('queue')") < rp.index("await send(c)")
    assert "CHANGED ON PURPOSE (merged round G58, FU-2879" in pack and "No change is queued offline" not in pack
    studio = " ".join(_code("components/QEPStudio.tsx").split())
    assert "apiJson<{ said?: string }>('/api/v1/qep/offline/replay', { method: 'POST', body: c })" in studio
    assert "queueOwnProgress(own, { kind: 'trouble_spot', uid: own" in studio
    assert "navigator.onLine === false" in studio and "queueOwnProgress(own, { kind: 'hifz_review', uid: own" in studio


# ── FU-2862 and FU-2190: the pages ────────────────────────────────────────────────────────────────────────────────
def test_g58_fu2862_fu2190_the_callback_page_and_the_newcomers_preferences(client):
    """FU-2862: the callback page is routed, keeps the sign-in's pair as the password sign-in does and goes back only
    to a path on this site; the sign-in page and Settings start the flow only when the server says outside sign-in is
    open (it is held: the switch stays off and the status says held). FU-2190: the newcomer's stored preferences win
    over what the browser held for someone else (lib/outputHistory.ts). The rendered legs are the vitest files."""
    st = client.get("/api/v1/auth/outside/status").json()
    assert st["held"] is True and st["switch_on"] is False
    app = _code("App.tsx")
    assert '<Route path="/signin/outside/callback" element={<OutsideSignInCallback />} />' in app
    cb = " ".join(_code("pages/OutsideSignInCallback.tsx").split())
    #  G70 (FU-2928; CHANGED ON PURPOSE) - the pair is kept by one helper, from the callback's answer or, for an account
    #  with a second factor, from the verify route's; the path back is only ever on this site (returnPath)
    assert "setToken(d.access_token as string); setRefreshToken(d.refresh_token as string); nav(returnPath(to));" in cb
    assert "signedIn(d, d.return_to ?? '/')" in cb and "signedIn(d, back.current)" in cb
    comp = _code("components/OutsideSignIn.tsx")
    assert comp.count("if (!st || st.held) return null;") == 2
    assert "<OutsideSignInStart back={back} />" in _code("pages/Login.tsx")
    assert "<OutsideSignInLink />" in _code("pages/Settings.tsx")
    for rel in ("pages/OutsideSignInCallback.test.tsx", "lib/outputHistory.prefs.test.ts",
                "components/NotificationPreferences.test.tsx"):
        assert (APP / rel).exists(), rel
    oh = " ".join(_code("lib/outputHistory.ts").split())
    assert "const someoneElses = heldFor !== null && heldFor !== now && heldFor !== PREFS_FOR_NOBODY;" in oh
    assert "setPrefs(someoneElses ? { ...getPrefs(), ...doc.prefs } : { ...doc.prefs, ...getPrefs() }, now);" in oh


# ── review 2: what the closures say is what was built, and the two clauses left are owned ─────────────────────────────
def test_g58_review2_the_closures_say_what_was_built_and_the_clauses_left_are_owned(monkeypatch):
    """G58 review 2. FU-2452's close note named a fallback to the checkout's HEAD that the round dropped: with
    WORKSTATION_BUILD_COMMIT unset the running commit is not known (no manifest names anything), even in a checkout.
    FU-2666's close note said a reviewer with no record is no account; the round gives such an account the default
    record at its first use. Each note now says what is built. Two clauses the round left are rows of their own: the
    Windows check run on Windows (FU-2474's last clause) and a same-field change by two entity writers (FU-2582's
    merge reaches top-level fields only)."""
    from agentic_core import holds as H
    monkeypatch.delenv(H.BUILD_COMMIT_SETTING, raising=False)
    assert H.running_commit() is None and H.running_build()["commit"] is None
    rows = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    assert "HEAD" not in rows["FU-2452"]["close_note"] and "not known" in rows["FU-2452"]["close_note"]
    assert "no record is no account" not in rows["FU-2666"]["close_note"]
    assert "default record" in rows["FU-2666"]["close_note"]
    #  CHANGED ON PURPOSE (review of batch 3's landing, 2026-12-24): the same-field row (FU-2930) was built by merged
    #  round G82 and closed at its landing, W3443; the two rows are still each held, open or closed by that round alone
    left = {k: r for k, r in rows.items() if r.get("source", "").startswith("G58 review 2")
            and (r.get("status") == "open" or (k == "FU-2930" and (r["status"], r["closed_by"]) == ("done", "W3443")))}
    said = {(r["slot"], r["files"][0]) for r in left.values()}
    assert ("P2.40", "agentic_core/holds.py") in said and ("P5.10", "agentic_core/api/vsb.py") in said, said
    assert any("Everyone:W" in r["why"] for r in left.values())
    assert any("same top-level field" in r["title"] for r in left.values())
