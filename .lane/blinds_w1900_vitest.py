"""W1900 frontend blinds: each reverts one fix in a page and shows its rendered test goes red. From the repository root:

    python .lane/blinds_w1900_vitest.py          # every blind
    python .lane/blinds_w1900_vitest.py 2 5      # only blinds 2 and 5
    python .lane/blinds_w1900_vitest.py --dry    # only check each blind's text is in the tree once

Each blind replaces one exact text (written with \\n; a CRLF file is matched and written as CRLF), runs the named
vitest file once (--no-cache --no-file-parallelism), and restores the file byte for byte, also on Ctrl-C. A blind
PASSES when the test FAILS with the change in place.
"""
from __future__ import annotations

import pathlib
import signal
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "apps/workstation-superapp"
LOGIN, LOGIN_T = "src/pages/Login.tsx", "src/pages/Login.test.tsx"
PANEL, SETTINGS_T = "src/components/SecurityPanel.tsx", "src/pages/Settings.test.tsx"
CONSOLE, CONSOLE_T = "src/pages/qep/AdminConsole.tsx", "src/pages/qep/AdminConsole.test.tsx"

BLINDS = [
    ("Login: the code step's verify is offered before a code is typed", LOGIN_T, [
        (LOGIN, 'disabled={busy || !code.trim()} data-testid="second-factor-verify"',
         'disabled={busy} data-testid="second-factor-verify"')]),
    ("Login: the step answer is taken for a wrong password", LOGIN_T, [
        (LOGIN, "(d as { second_factor_needed?: boolean }).second_factor_needed)", "false)")]),
    ("Settings: the recovery codes shown without saying they are shown once", SETTINGS_T, [
        (PANEL, '          <p className="text-xs text-amber-300 font-bold">{codes.shown_once}</p>\n', "")]),
    ("Settings: sign out everywhere without asking first", SETTINGS_T, [
        (PANEL, "onClick={() => setAsking(true)}", "onClick={signOutEverywhere}")]),
    ("Admin console: a suspension sent without asking first", CONSOLE_T, [
        (CONSOLE, "onClick={() => setAsking(`suspend:${a.username}`)}",
         "onClick={() => act(acct(a.username, 'suspend'), undefined, 'suspended')}")]),
    ("Admin console: acts offered on the administrator's own row", CONSOLE_T, [
        (CONSOLE, "{may && a.role !== 'admin' && (", "{may && (")]),
    ("Admin console: a refused read without the route's reason", CONSOLE_T, [
        (CONSOLE, "The console could not be read: {readError}</p>", "The console could not be read.</p>")]),
]


def _crlf(text: str, s: str) -> str:
    return s.replace("\n", "\r\n") if "\r\n" in text else s


def dry() -> int:
    bad = 0
    for i, (what, _t, edits) in enumerate(BLINDS, 1):
        for rel, old, _new in edits:
            text = (APP / rel).read_bytes().decode("utf-8")
            n = text.count(_crlf(text, old))
            if n != 1:
                bad += 1
                print(f"{i:2d} {what}: {rel} holds the text {n} times")
    print("every blind's text is in the tree once" if not bad else f"{bad} text(s) not found once")
    return 1 if bad else 0


def run_test(rel: str) -> tuple[int, str]:
    npx = ROOT / "node_modules/.bin/vitest"
    cmd = [str(npx)] if npx.exists() else ["npx", "vitest"]
    p = subprocess.run(cmd + ["run", rel, "--no-cache", "--no-file-parallelism"], cwd=APP, capture_output=True,
                       text=True, timeout=600)
    return p.returncode, p.stdout + p.stderr


def main(argv) -> int:
    if argv == ["--dry"]:
        return dry()
    pick = {int(a) for a in argv} if argv else set(range(1, len(BLINDS) + 1))
    bad = 0
    for i, (what, test, edits) in enumerate(BLINDS, 1):
        if i not in pick:
            continue
        saved = {}
        old_int = signal.getsignal(signal.SIGINT)
        try:
            for rel, old, new in edits:
                p = APP / rel
                saved.setdefault(rel, p.read_bytes())
                text = p.read_bytes().decode("utf-8")
                old, new = _crlf(text, old), _crlf(text, new)
                assert text.count(old) == 1, (what, rel, old[:60], text.count(old))
                p.write_bytes(text.replace(old, new).encode("utf-8"))
            signal.signal(signal.SIGINT, signal.default_int_handler)
            rc, out = run_test(test)
        finally:
            for rel, raw in saved.items():
                (APP / rel).write_bytes(raw)
            signal.signal(signal.SIGINT, old_int)
        red = rc != 0 and ("failed" in out or "FAIL" in out)
        bad += 0 if red else 1
        print(f"{i:2d} {'RED  (blind holds)' if red else 'GREEN (BLIND FAILS)'}  {what}  [{test}]", flush=True)
        why = next((ln.strip() for ln in out.splitlines() if ln.strip().startswith(("×", "FAIL", "AssertionError",
                                                                                      "TestingLibraryElementError"))), "")
        print(f"      {why[:200]}", flush=True)
    print("every blind turned its test red" if not bad else f"{bad} blind(s) left the test green")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
