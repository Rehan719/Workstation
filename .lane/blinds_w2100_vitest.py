"""Round W2100 (merged round A01) - the vitest blinds: each reverts one piece of the Support page; Support.test.tsx must
go red. Run from the tree's root:  python .lane/blinds_w2100_vitest.py
Each blind edits apps/workstation-superapp/src/pages/support/Support.tsx, runs
`npx vitest run src/pages/support/Support.test.tsx --no-cache --no-file-parallelism`, and puts the file's bytes back
(checked by SHA-256), on a signal or an exit too. Exit code: the count of VACUOUS + BAD blinds.
"""
import atexit
import hashlib
import pathlib
import signal
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "apps" / "workstation-superapp"
PAGE = APP / "src" / "pages" / "support" / "Support.tsx"
SPEC = "src/pages/support/Support.test.tsx"

BLINDS = [
    ("the sentence under the ask box dropped",
     '        <p data-testid="support-staffing" className="text-amber-400 text-sm font-bold">{staffing}</p>\n', ""),
    ("the sentence beside an escalated ticket dropped",
     '                  <p data-testid="support-ticket-staffing" className="text-amber-400 text-sm font-bold">{staffing}</p>',
     "                  <span />"),
    ("the server's sentence replaced by a typed promise",
     "  const staffing = tk?.staffing_sentence ?? ans?.staffing_sentence ?? NO_SUPPORT_TEAM;",
     "  const staffing = 'Our support team will reply soon.';"),
    ("a refused read of the tickets left silent",
     "        else { setTk(null); setTkErr(`Your tickets could not be read (${said(r)}).`); }",
     "        else { setTk(null); }"),
    ("the reopen's result not said",
     "          setReopenMsg(m => ({ ...m, [t.ticket_id]: 'Reopened with your words. Nobody is notified: it is recorded "
     "for the platform\\'s operator to read.' }));",
     "          setReopenMsg(m => ({ ...m }));"),
]

RAW = PAGE.read_bytes()
SHA = hashlib.sha256(RAW).hexdigest()


def restore():
    if PAGE.read_bytes() != RAW:
        PAGE.write_bytes(RAW)


def _sig(signum, _f):
    restore()
    sys.exit(128 + signum)


atexit.register(restore)
for s in (signal.SIGTERM, signal.SIGINT):
    signal.signal(s, _sig)

bad = 0
text = RAW.decode("utf-8")
for name, old, new in BLINDS:
    if text.count(old) != 1:
        print(f"BAD BLIND  {name}: the anchor occurs {text.count(old)} times")
        bad += 1
        continue
    try:
        PAGE.write_bytes(text.replace(old, new).encode("utf-8"))
        r = subprocess.run(["npx", "vitest", "run", SPEC, "--no-cache", "--no-file-parallelism"], cwd=str(APP),
                           capture_output=True, text=True, timeout=600)
    finally:
        restore()
    assert hashlib.sha256(PAGE.read_bytes()).hexdigest() == SHA, "the page was not restored"
    tail = [ln.strip() for ln in (r.stdout + r.stderr).splitlines() if "Tests" in ln and ("failed" in ln or "passed" in ln)]
    if r.returncode != 0:
        print(f"BLIND(red)  {name}  ->  {tail[-1] if tail else 'exit ' + str(r.returncode)}")
    else:
        print(f"VACUOUS     {name}  ->  {tail[-1] if tail else 'passed'}")
        bad += 1
print(f"bad: {bad} of {len(BLINDS)} blind(s) driven")
sys.exit(bad)
