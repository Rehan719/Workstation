"""Drive BLINDS against a guard: mutate the source, expect the guard to go RED, restore the bytes exactly.

    python scripts/round_tools/blinds.py <blinds_file.py> -k <pytest -k expression>

<blinds_file.py> defines BLINDS = [(name, relative_path, old, new), ...]. Each `old` must occur exactly once in
the file AS STORED — in a CRLF file write the anchor with "\\r\\n" (unlike patch.py, this matches raw text,
because a blind must reproduce the exact bytes it restores). For each blind: the file is mutated, the -k
selection runs on an isolated data root, and the file is restored and its SHA-256 asserted.

Verdicts: BLIND(red) — the guard caught the mutation (good); VACUOUS — the guard passed with the fix
broken, so it does not test the fix (strengthen the guard); BAD BLIND — the anchor did not match once.
Exit code is the count of VACUOUS + BAD. Read the exit code from this script, never through a pipe.

RESTORED ON A SIGNAL OR AN EXIT (W1769, FU-1966): while a blind's edit is in place, a SIGTERM, a SIGINT (Ctrl-C) or
any exit of this process (an exception, sys.exit, the end of the interpreter) puts the file back from the bytes read
before the edit, and stops the guard's run, before the process ends; a second restore finds nothing left to put back
and does nothing. A SIGTERM ends the run with exit code 143 and a SIGINT with 130, each after the restore. A SIGKILL
cannot be caught by any process: after one, restore the file from git. On Windows a Ctrl-C arrives as SIGINT and a
Ctrl-Break (or a CTRL_BREAK_EVENT sent to the run's process group) as SIGBREAK, which restores the same way and ends
with 149; Windows has no catchable SIGTERM (it stops a process as a SIGKILL does), so there too restore from git.
"""
import atexit
import hashlib
import os
import pathlib
import runpy
import signal
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
#  W1769 (FU-1966) - the file a blind has edited and the bytes it held before, while the edit is in place
_EDITED = {}
_HOOKED = {"atexit": False}
#  the signals that restore: SIGBREAK is Windows' own (Ctrl-Break), where it is the one a process group can be sent
SIGNALS = (signal.SIGTERM, signal.SIGINT) + ((signal.SIGBREAK,) if hasattr(signal, "SIGBREAK") else ())


def restore():
    """Put every edited file back from the bytes read before its edit; answer how many were put back. A second call
    finds nothing left and does nothing (0)."""
    n = 0
    for p, raw in list(_EDITED.items()):
        if p.read_bytes() != raw:
            p.write_bytes(raw)
            n += 1
        _EDITED.pop(p, None)
    return n


def _on_signal(signum, _frame):
    """A SIGTERM or SIGINT mid-blind: the file is restored first; then SystemExit ends the run, and the guard's
    process is stopped by subprocess.run on its way out. Review 1 of M15: a second signal (a second Ctrl-C) is
    ignored from here on, since this restore has already taken the file off the record and a second handler would
    stop the finally that rewrites it part-way (an empty file); main puts the previous handlers back."""
    for s in SIGNALS:
        signal.signal(s, signal.SIG_IGN)
    restore()
    sys.exit(128 + signum)


def _hook():
    """Install the handlers for this run (main only: importing the module changes no handler)."""
    previous = {s: signal.signal(s, _on_signal) for s in SIGNALS}
    if not _HOOKED["atexit"]:
        atexit.register(restore)
        _HOOKED["atexit"] = True
    return previous


def main(argv):
    if len(argv) < 4 or argv[2] != "-k":
        sys.exit(__doc__)
    blinds = runpy.run_path(argv[1])["BLINDS"]
    if not blinds:
        #  FU-671 - an empty BLINDS drove nothing and ended "bad: 0", which reads as every guard having seen its blind
        sys.exit(f"REFUSING: examined nothing - {argv[1]} defines no blind, so no guard was driven. "
                 f"That is not a pass.")
    sel = argv[3]
    previous = _hook()
    try:
        return _drive(blinds, sel)
    finally:
        restore()
        for s, h in previous.items():
            signal.signal(s, h)


def _drive(blinds, sel):
    bad = 0
    for name, rel, old, new in blinds:
        p = ROOT / rel
        raw = p.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        text = raw.decode("utf-8")
        n = text.count(old)
        if n != 1:
            print(f"BAD BLIND  {name}: anchor matched {n} times")
            bad += 1
            continue
        data = tempfile.mkdtemp(prefix="blind_")
        env = dict(os.environ, DATA_DIR=data, WORKSTATION_DATA_DIR=data, WORKSTATION_UEG_PATH=os.path.join(data, "ueg.json"),
                   PROJECTS_DIR=os.path.join(data, "projects"), AI_DISABLE_LOCAL="1")
        try:
            _EDITED[p] = raw
            p.write_bytes(text.replace(old, new).encode("utf-8"))
            r = subprocess.run([sys.executable, "-m", "pytest", "integration_tests/test_mvp_spine.py", "-q", "--no-header",
                                "-p", "no:warnings", "-k", sel], cwd=ROOT, env=env, capture_output=True, text=True)
        finally:
            p.write_bytes(raw)
            _EDITED.pop(p, None)
            assert hashlib.sha256(p.read_bytes()).hexdigest() == sha, f"RESTORE FAILED for {rel}"
        if r.returncode == 5:
            sys.exit(f"ABORT: no tests collected for -k {sel!r} (blind {name})")
        tail = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-200:]
        print(("BLIND(red)" if r.returncode != 0 else "VACUOUS   ") + f"  {name}  ->  {tail}")
        bad += r.returncode == 0
    print("bad:", bad, "of", len(blinds), "blind(s) driven")
    return bad


if __name__ == "__main__":
    sys.exit(main(sys.argv))
