"""Turn on the privacy checks for this clone (W732, W1680). Git then runs the two committed hooks in .githooks/ in
this clone and in every worktree of it: the commit check before every commit, and the push check before every push.
Each refuses when what it would record or send holds a credential or the Owner's private material.

    python scripts/install_privacy_hook.py

It sets `git config core.hooksPath .githooks` (W1680); in PowerShell that one line alone does the same. Check it with
`git config --get core.hooksPath`, which prints .githooks; undo it with `git config --unset core.hooksPath`. The
setting lives in the clone's own settings, so it is made once per clone.

While core.hooksPath is set, git runs no hook in <git common dir>/hooks. The commit check is still written there as
pre-commit (W732), so a clone whose core.hooksPath is unset later still checks every commit; an existing hook there
that is not this one is kept beside it as pre-commit.before-privacy and still runs first, from either place. Any other
hook in that folder stops running, and the install names it. A checkout without .githooks/ (an older branch), or a
clone whose core.hooksPath already names another folder, is refused, and nothing is changed.

Bypassing a hook (`git commit --no-verify`, `git push --no-verify`) is the Owner's call alone and leaves no record;
the suite and CI run the same check over the whole tree regardless.
"""
from __future__ import annotations

import pathlib
import stat
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
MARK = "# workstation privacy check (W732)"
HOOKS_PATH = ".githooks"        # W1680 - the committed hooks: pre-commit (HOOK, byte for byte) and pre-push
HOOK = f"""#!/bin/sh
{MARK}
# W1680 - the commit check. Committed as .githooks/pre-commit, which git runs once core.hooksPath is .githooks
# (python scripts/install_privacy_hook.py sets it), and written to <git common dir>/hooks/pre-commit as well. A hook
# that was there before is kept as pre-commit.before-privacy and runs first.
COMMON="$(git rev-parse --git-common-dir)" || exit 2
if [ -x "$COMMON/hooks/pre-commit.before-privacy" ]; then "$COMMON/hooks/pre-commit.before-privacy" "$@" || exit $?; fi
TOP="$(git rev-parse --show-toplevel)" || exit 2
PY="$TOP/venv/Scripts/python.exe"; [ -x "$PY" ] || PY="$TOP/venv/bin/python"; [ -x "$PY" ] || PY=python
exec "$PY" "$TOP/scripts/privacy_check.py" --staged
"""


def _git(root: pathlib.Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def install(root: pathlib.Path = ROOT) -> int:
    r = _git(root, "rev-parse", "--git-common-dir")
    if r.returncode != 0:
        print("not a git clone - nothing installed")
        return 2
    common = pathlib.Path(r.stdout.strip())
    if not common.is_absolute():
        common = (root / common).resolve()
    #  W1680 - git is pointed at the committed hooks only when this checkout holds both, and only when no other folder
    #  is already named: a core.hooksPath naming a folder without them would leave every commit and push unchecked
    top = _git(root, "rev-parse", "--show-toplevel")
    if top.returncode != 0 or not top.stdout.strip():
        print("this clone has no working tree, so there is no .githooks/ for git to run - nothing installed")
        return 2
    committed = pathlib.Path(top.stdout.strip()) / HOOKS_PATH
    missing = [f"{HOOKS_PATH}/{n}" for n in ("pre-commit", "pre-push") if not (committed / n).is_file()]
    if missing:
        print(f"this checkout has no {' and no '.join(missing)} (pull the branch that adds them, W1680), so "
              "core.hooksPath was not set - nothing installed")
        return 2
    was = _git(root, "config", "--local", "--get", "core.hooksPath").stdout.strip()
    if was and was != HOOKS_PATH:
        print(f"core.hooksPath is already set to {was} in this clone, so git runs the hooks there and not those in "
              f"{HOOKS_PATH}/; nothing changed. Unset it (git config --unset core.hooksPath), or move those hooks, and "
              "run this again.")
        return 2
    hooks = common / "hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    hook = hooks / "pre-commit"
    if hook.exists() and MARK not in hook.read_text(encoding="utf-8", errors="replace"):
        keep = hooks / "pre-commit.before-privacy"
        if keep.exists():
            print(f"an earlier hook is already kept at {keep}; nothing changed")
            return 2
        hook.rename(keep)
    hook.write_bytes(HOOK.encode("utf-8"))
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    #  W1680 - the committed hooks, the commit check and the push check, for this clone and every worktree of it
    if (_git(root, "config", "core.hooksPath", HOOKS_PATH).returncode != 0
            or _git(root, "config", "--get", "core.hooksPath").stdout.strip() != HOOKS_PATH):
        print(f"core.hooksPath could not be set to {HOOKS_PATH}, so no push is checked; the commit check is at {hook}")
        return 2
    others = sorted(p.name for p in hooks.iterdir() if p.is_file() and not p.name.endswith(".sample")
                    and p.name not in ("pre-commit", "pre-commit.before-privacy"))
    if others:
        print(f"NOTE: git no longer runs these hooks in {hooks} while core.hooksPath is set: {', '.join(others)}")
    print(f"installed: core.hooksPath = {HOOKS_PATH} ({committed}: pre-commit, the commit check, and pre-push, the "
          f"push check); the commit check is also at {hook}")
    print(f"check it with: git config --get core.hooksPath   (it prints {HOOKS_PATH})")
    return 0


if __name__ == "__main__":
    sys.exit(install())
