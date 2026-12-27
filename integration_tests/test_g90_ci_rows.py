"""G90 (rows that close on a CI run). Rows FU-2929 (the Owner's record stores checked on Windows itself), FU-2131 (the
release image job's limit from its own runs; held in test_w1678, test_mvp_spine.py) and the reads of FU-2130, FU-1924,
FU-1071, FU-1072, FU-1085 and FU-417 (their notes in docs/FOLLOWUPS.json name the runs read).

FU-2929: the W2808 review 2 reader legs on a real Windows store. G58 (FU-2474) built holds.windows_store_refusal (the
owner SID and the access list through ctypes, GetNamedSecurityInfoW) and drove it with a stand-in reader on Linux; PR 488
drove the real reader once on a store this process made. Here, on the Windows CI job (Backend on Windows runs the whole
integration_tests folder), a real store is given an allow entry for Everyone (S-1-1-0) with write, and another real store
is given to another SID (LOCAL SERVICE, S-1-5-19) as its owner, each through icacls; each is refused by the reader the
Owner's record stores go through (holds._owner_records -> store_kept_by_the_owners_user), and the Owner's own store is
read. Off Windows the leg is skipped; on the GitHub runner a step that cannot be taken fails the test, never skips it.

Nothing connects outward, flips a switch, releases or approves anything, or deletes an entity."""
from __future__ import annotations

import ast
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
EVERYONE, LOCAL_SERVICE = "S-1-1-0", "S-1-5-19"


def _icacls(*args) -> subprocess.CompletedProcess:
    return subprocess.run(["icacls", *map(str, args)], capture_output=True, text=True, timeout=60)


def _read(H, store):
    """The Owner's record store read as the W2808 reader reads it: the store's keeper checked first, then the rows."""
    return H._owner_records(store, "g90-probe", "digest", lambda body: body, {})


@pytest.mark.skipif(sys.platform != "win32", reason="sets and reads a real file's owner SID and access list on Windows")
def test_g90_fu2929_on_windows_a_store_everyone_may_write_and_one_another_sid_owns_are_refused_and_the_owners_is_read(
        tmp_path):
    """FU-2929 ACCEPT, the three legs on Windows itself, each on a real store in a folder this process made:
    1. the Owner's own store (made by this process, its access list inherited) is read: no refusal, its rows returned;
    2. the same store with an allow entry granting Everyone write is refused, as one another account may write;
    3. a store whose owner is set to LOCAL SERVICE is refused, as one owned by another Windows account.
    The default owner: an elevated process's files are owned by the Administrators group (its token's default owner),
    which windows_store_refusal trusts with SYSTEM (PR 488); the owner is compared with the token's user and those two
    SIDs, and that choice is recorded in FU-2929's close note."""
    from agentic_core import holds as H
    on_runner = os.environ.get("GITHUB_ACTIONS") == "true"

    own = tmp_path / "g90_own.json"
    own.write_text("[]", encoding="utf-8")
    assert H.windows_store_refusal(tmp_path) is None, ("the test's own folder is refused", H.windows_security(tmp_path))
    assert H.windows_store_refusal(own) is None, ("the Owner's own store is refused", H.windows_security(own))
    assert _read(H, own) == [], "the Owner's own store was not read"

    #  2. Everyone may write it
    wide = tmp_path / "g90_everyone.json"
    wide.write_text("[]", encoding="utf-8")
    got = _icacls(wide, "/grant", f"*{EVERYONE}:(W)")
    assert got.returncode == 0, ("icacls could not grant Everyone write", got.stdout, got.stderr)
    owner, me, aces = H.windows_security(wide)
    assert any(sid == EVERYONE and mask & 0x2 for kind, mask, sid in aces if kind == 0), (
        "the store's access list holds no write entry for Everyone", aces)
    with pytest.raises(ValueError, match="another Windows account may write"):
        H.store_kept_by_the_owners_user(wide)
    with pytest.raises(ValueError, match="another Windows account may write"):
        _read(H, wide)

    #  3. another SID owns it (taking the restore privilege an elevated runner holds; icacls enables it)
    other = tmp_path / "g90_other_owner.json"
    other.write_text("[]", encoding="utf-8")
    got = _icacls(other, "/setowner", f"*{LOCAL_SERVICE}")
    if got.returncode != 0:
        msg = ("icacls could not give the store to another SID (an unelevated process lacks the privilege)",
               got.stdout, got.stderr)
        if on_runner:
            pytest.fail(repr(msg))
        pytest.skip(repr(msg))
    owner, me, aces = H.windows_security(other)
    assert owner == LOCAL_SERVICE, ("the store's owner was not set", owner)
    with pytest.raises(ValueError, match="owned by another Windows account"):
        H.store_kept_by_the_owners_user(other)
    with pytest.raises(ValueError, match="owned by another Windows account"):
        _read(H, other)
    #  the Owner's own store beside them is still read
    assert _read(H, own) == []


def test_g90_fu2929_the_windows_legs_run_in_the_windows_job_and_are_skipped_only_off_windows():
    """FU-2929, held where Windows is not: the Windows leg above is skipped only when the platform is not Windows (one
    skipif, on sys.platform), fails rather than skips on the GitHub runner, and Backend on Windows runs the whole
    integration_tests folder with nothing that would leave this file out (-k, --deselect, --ignore, -m)."""
    import yaml
    tree = ast.parse(pathlib.Path(__file__).read_text(encoding="utf-8"))
    leg = next(f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name.startswith("test_g90_fu2929_on_windows"))
    marks = [ast.unparse(d) for d in leg.decorator_list]
    assert len(marks) == 1 and marks[0].startswith("pytest.mark.skipif(sys.platform != 'win32'"), marks
    src = ast.unparse(leg)
    assert "pytest.fail(" in src and "on_runner" in src, "a step the runner cannot take would skip, not fail"
    for want in ("store_kept_by_the_owners_user(wide)", "store_kept_by_the_owners_user(other)", "_read(H, own) == []",
                 "/grant", "/setowner", "EVERYONE", "LOCAL_SERVICE"):
        assert want in src, ("a leg is missing", want)
    spine = yaml.safe_load((ROOT / ".github" / "workflows" / "spine.yml").read_text(encoding="utf-8"))
    win = spine["jobs"]["backend-windows"]
    assert win["runs-on"] == "windows-latest", win["runs-on"]
    suite = [s for s in win["steps"] if s.get("name") == "Integration suite"]
    assert len(suite) == 1, [s.get("name") for s in win["steps"]]
    run = " ".join(str(suite[0]["run"]).split())
    assert run.startswith("python -m pytest integration_tests ") or run == "python -m pytest integration_tests", run
    args = run.split("integration_tests", 1)[1].split()
    for leave_out in ("-k", "--deselect", "--ignore", "--ignore-glob", "-m", "--lf", "--sw"):
        assert not any(a == leave_out or a.startswith(leave_out + "=") for a in args), (
            "the Windows suite could leave this file out", run)
    assert "test_g90" not in run, run
    #  G192 (W3537): the run is one part of the suite, and the parts together leave no test out (test_g192_ci_parts.py)
    assert args == ["-q", "-n", "4", "--suite-part", "${{", "matrix.part", "}}/${{", "strategy.job-total", "}}"], run
