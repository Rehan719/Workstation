"""Vitest blinds for round SC01 (W2300, L7 and the page halves of L6): each reverts one fix in a page or the registry,
runs the rendered test that holds it, expects it RED, and puts the file's bytes back (SHA-256 checked).

    python .lane/blinds_w2300_vitest.py            # from the repository root; needs the app's node_modules (npm ci)

Each anchor is matched on the file AS STORED (ScienceHub.tsx is CRLF: its anchors carry "\\r\\n"). The file is put
back in a finally, and on SIGTERM / SIGINT, before the process ends. Exit code: the count of VACUOUS + BAD blinds.
"""
import hashlib
import pathlib
import signal
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "apps/workstation-superapp"
SRC = "apps/workstation-superapp/src/"
SCIENCE_TEST = "src/pages/domains/ScienceHub.test.tsx"
GENESIS_TEST = "src/pages/synthesis/GenesisJourney.test.tsx"

BLINDS = [
    #  L7 - the registry calls the literature output a map of key works again
    ("w2300 L7 restore 'key works' in toolRegistry.ts", SRC + "lib/toolRegistry.ts",
     "'A themed outline and search strategy for a review you would run (themes, search terms, gaps); no search is run "
     "here.'",
     "'Map the literature into a themed review outline (themes, key works, gaps).'", SCIENCE_TEST),
    #  L7 - the research synthesis's answer no longer draws what it is beneath its text
    ("w2300 L7 drop the line under the research answer", SRC + "pages/domains/ScienceHub.tsx",
     '                resultKey="report"\r\n                renderAfter={whatThisIs}\r\n',
     '                resultKey="report"\r\n', SCIENCE_TEST),
    #  L7 - DomainTool no longer draws what a form passes beneath the text (renderAfter)
    ("w2300 L7 drop DomainTool's line beneath the text", SRC + "components/DomainTool.tsx",
     "          {renderAfter && renderAfter(result)}\n",
     "", SCIENCE_TEST),
    #  L6 (page) - the journey page no longer shows research_basis beside stage 3
    ("w2300 L6 drop the research_basis line from the journey page", SRC + "pages/synthesis/GenesisJourney.tsx",
     "              {result.research_basis && <p data-testid=\"genesis-research-basis\"",
     "              {false && result.research_basis && <p data-testid=\"genesis-research-basis\"", GENESIS_TEST),
]

_EDITED = {}


def _restore():
    for p, raw in list(_EDITED.items()):
        if p.read_bytes() != raw:
            p.write_bytes(raw)
        _EDITED.pop(p, None)


def _on_signal(signum, _frame):
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, signal.SIG_IGN)
    _restore()
    sys.exit(128 + signum)


def main():
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, _on_signal)
    bad = 0
    try:
        for name, rel, old, new, test in BLINDS:
            p = ROOT / rel
            raw = p.read_bytes()
            sha = hashlib.sha256(raw).hexdigest()
            text = raw.decode("utf-8")
            if text.count(old) != 1:
                print(f"BAD BLIND  {name}: anchor matched {text.count(old)} times")
                bad += 1
                continue
            try:
                _EDITED[p] = raw
                p.write_bytes(text.replace(old, new).encode("utf-8"))
                r = subprocess.run(["npx", "vitest", "run", test, "--no-cache", "--no-file-parallelism"], cwd=APP,
                                   capture_output=True, text=True)
            finally:
                p.write_bytes(raw)
                _EDITED.pop(p, None)
                assert hashlib.sha256(p.read_bytes()).hexdigest() == sha, f"RESTORE FAILED for {rel}"
            tail = [ln.strip() for ln in r.stdout.splitlines() if "Tests " in ln][-1:] or [r.stderr[-200:]]
            print(("BLIND(red)" if r.returncode != 0 else "VACUOUS   ") + f"  {name}  ->  {tail[0]}")
            bad += r.returncode == 0
    finally:
        _restore()
    print("bad:", bad, "of", len(BLINDS), "blind(s) driven")
    return bad


if __name__ == "__main__":
    sys.exit(main())
