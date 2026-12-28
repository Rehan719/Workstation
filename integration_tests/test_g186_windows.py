"""G186 on Windows (the red runs of 27 December 2026): a file that is open cannot be removed there, and two names that differ only
in capitals are one file. Where the test runs elsewhere, `windows` stands in for the first: it refuses to remove a file this
process has open, as Windows does."""
from __future__ import annotations

import dataclasses
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from integration_tests.test_g47_guardian import client  # noqa: E402,F401
from integration_tests import test_g186_bundle_erasure as BE  # noqa: E402


@pytest.fixture
def windows(monkeypatch):
    if os.name == "nt":
        return
    if not pathlib.Path("/proc/self/fd").is_dir():
        pytest.skip("this system does not say which files a process has open")
    from agentic_core import config
    real = os.unlink

    def unlink(path, *, dir_fd=None):
        at = os.stat(path, dir_fd=dir_fd, follow_symlinks=False)
        for fd in os.listdir("/proc/self/fd"):
            try:
                st = os.fstat(int(fd))
            except OSError:
                continue
            if (st.st_dev, st.st_ino) == (at.st_dev, at.st_ino):
                raise PermissionError(13, "the file is open in another program", str(path))
        return real(path, dir_fd=dir_fd)
    for name in ("unlink", "remove"):
        monkeypatch.setattr(os, name, unlink)
    monkeypatch.setattr(config, "_OPEN_STAYS", True)


def test_g186_windows_no_lock_is_left_named_for_the_person_and_one_held_open_is_said(windows, tmp_path, monkeypatch):
    from agentic_core import config, person_rows, retention
    monkeypatch.setattr(config, "settings", dataclasses.replace(config.settings, data_dir=str(tmp_path)))
    monkeypatch.setattr(config, "LOCK_REMOVE_WAIT", 0.3)
    acct = {"username": "made-up-ann", "user_id": "11111111-aaaa-4aaa-8aaa-111111111111"}
    names = ("hifz_progress/made-up-ann", f"integration/activity_{acct['user_id']}", "hifz_progress/made-up-anna", "hifz_progress/kept")
    for n in names:
        with config.store_lock(tmp_path / f"{n}.json"):
            pass

    def there():
        return sorted(p.relative_to(tmp_path).as_posix()[:-len(".json.lock")] for p in tmp_path.rglob("*.lock"))
    assert there() == sorted(names)
    report = {}
    with open(tmp_path / f"{names[0]}.json.lock", "rb"):
        retention._sweep(report, acct["username"], acct)
        assert there() == sorted((names[0], *names[2:])) and report["locks"] == 1
        assert report["locks_left"].startswith("1 empty lock file")
    report = {}
    retention._sweep(report, acct["username"], acct)                    # as a replay, or the erasure run again, does
    assert there() == sorted(names[2:]) and report == {"locks": 1}, report
    #  a store that stands keeps its lock
    (tmp_path / "hifz_progress" / "made-up-ann.json").write_text("{}", encoding="utf-8")
    with config.store_lock(tmp_path / "hifz_progress" / "made-up-ann.json"):
        pass
    assert person_rows.sweep_locks(acct["username"], acct) == 0


def test_g186_windows_an_ended_link_leaves_no_part_of_the_file_being_made(windows, client, monkeypatch, tmp_path):  # noqa: F811
    BE.test_g186_a_guardians_ended_link_ends_what_their_file_holds_of_the_child(client, monkeypatch, tmp_path, "withdrawn")


def test_g186_windows_a_bundle_being_fetched_stops_the_erasure_and_is_never_passed_over(windows, tmp_path, monkeypatch):
    from agentic_core import config
    from agentic_core.migration import bundle as B
    monkeypatch.setattr(config, "settings", dataclasses.replace(config.settings, data_dir=str(tmp_path)))
    monkeypatch.setattr(B, "HELD_WAIT", 0.3)
    B.folder().mkdir()
    for n in ("bnd-1.zip", "bnd-2.zip"):
        (B.folder() / n).write_bytes(b"x")
    with open(B.folder() / "bnd-1.zip", "rb"):
        with pytest.raises(OSError, match="1 bundle"):
            B.erase_account_hook("x", None)
        assert [p.name for p in B.folder().iterdir()] == ["bnd-1.zip"]
    assert B.erase_account_hook("x", None) == 1 and not any(B.folder().iterdir())


TWINS = [("Made-Up-Ann", "made-up-ann"), ("made-up-ann", "MADE-UP-ANN"), ("jos\u00e9-made-up", "JOSE\u0301-made-up")]


@pytest.mark.parametrize("held, asked", TWINS)
def test_g186_no_account_is_made_whose_name_is_anothers_file_on_windows(client, monkeypatch, held, asked):  # noqa: F811
    """hifz_progress/, qep_gamification/ and qep_consent/ keep a file named after the account. Two accounts that differ only in
    capitals shared one on Windows: each person's Quran practice was the other's, and the erasure of one took both."""
    import asyncio
    from fastapi import HTTPException
    from agentic_core.auth import core, invite, names
    kept = {}
    monkeypatch.setattr(core, "_load_users_strict", lambda *a, **k: {**kept})
    monkeypatch.setattr(core, "_save_users", kept.update)
    monkeypatch.setattr(core, "core_gate_refusal", lambda **k: "")
    monkeypatch.setattr(core, "self_serve_signup_enabled", lambda: True)
    monkeypatch.setattr(core, "auth_enabled", lambda: True)
    kept[held] = {"username": held, "user_id": "u-1", "role": "user"}
    made = [core.register(core.RegisterRequest(username=asked, password="made-up-pass-1"), {"username": "admin", "role": "admin"}),
            core.self_serve_signup(core.SignupRequest(username=asked, password="made-up-pass-1"))]
    for call in made:
        with pytest.raises(HTTPException) as e:
            asyncio.run(call)
        assert e.value.status_code == 409 and e.value.detail == names.TWIN_REFUSED
    assert list(kept) == [held]
    assert names.twin(kept, held) is None and names.twin(kept, "made-up-anna") is None
    #  two made before are kept, and the administrator's list says so on both
    kept[asked] = {"username": asked, "user_id": "u-2", "role": "user"}
    kept["zed"] = {"username": "zed", "user_id": "u-3", "role": "user"}
    rows = {u["username"]: u.get("name_shared") for u in asyncio.run(core.list_users({"role": "admin"}))["users"]}
    assert rows == {held: names.TWIN_HELD, asked: names.TWIN_HELD, "zed": None}
    assert "names.twin(users, email)" in pathlib.Path(invite.__file__).read_text(encoding="utf-8")


def test_g186_no_account_is_made_under_the_key_another_persons_practice_is_kept_by(client, monkeypatch):  # noqa: F811
    """Its review, on any system: the practice of a person whose name is an email address is kept under a key worked out from the
    address, and that key could be typed as a name. The account so named read the person's Quran practice and wrote over it."""
    import asyncio
    from fastapi import HTTPException
    from agentic_core.auth import core, names, owner_ids, review_accounts
    from agentic_core.religious_domain import api as qep
    person = "made.up.person@example.test"
    their_key = qep.learner_key_for(person)
    keys = [their_key, their_key.upper(), "made-up-ann" + owner_ids.acct_key("u-1")]
    assert qep.learner_key_for(their_key) == their_key, "the two would no longer be one record"
    kept = {person: {"username": person, "user_id": "u-1", "role": "user"}}
    monkeypatch.setattr(core, "_load_users_strict", lambda *a, **k: {**kept})
    monkeypatch.setattr(core, "_save_users", kept.update)
    monkeypatch.setattr(core, "core_gate_refusal", lambda **k: "")
    monkeypatch.setattr(core, "self_serve_signup_enabled", lambda: True)
    monkeypatch.setattr(core, "auth_enabled", lambda: True)
    for asked in keys:
        for call in (core.register(core.RegisterRequest(username=asked, password="made-up-pass-1"), {"username": "admin", "role": "admin"}),
                     core.self_serve_signup(core.SignupRequest(username=asked, password="made-up-pass-1"))):
            with pytest.raises(HTTPException) as e:
                asyncio.run(call)
            assert e.value.status_code == 409 and e.value.detail == names.A_KEY_REFUSED, asked
        assert "form of the keys" in str(review_accounts._name_refusal(kept, asked.lower())), asked
    assert list(kept) == [person]
    for free in (person, "u-made-up", "u-" + "a" * 23, "u-" + "g" * 24, "ann.acct-1", "made-up-ann"):
        assert not names.is_a_key(free), free
    asyncio.run(core.register(core.RegisterRequest(username="u-made-up", password="made-up-pass-1"), {"username": "admin", "role": "admin"}))
    assert "u-made-up" in kept


@pytest.mark.parametrize("part", [0, 2])
def test_g186_an_erasure_between_a_parts_write_and_its_saved_progress_leaves_nothing(client, monkeypatch, tmp_path, part):  # noqa: F811
    """Its review: saving the progress made the folder an erasure had just taken away again, the later parts of the person's file
    went into it, and the error at the end kept it for a resume, after the erasure had said that nothing is held."""
    from agentic_core.migration import bundle as B
    _n, _hd, _a, file = BE._family_files(client, monkeypatch, tmp_path)
    real, met = B._save_progress, []

    def save(work, prog):
        if sum(p["done"] for p in prog["parts"].values()) == part + 1 and not met:
            met.append(B._erase_all())
        real(work, prog)
    monkeypatch.setattr(B, "_save_progress", save)
    try:
        assert file("g1") == 409
    finally:
        assert met and met[0] > 0, "the erasure never met the file being made"
        assert not list(B.folder().iterdir()), "a part of the person's file outlived the erasure"
