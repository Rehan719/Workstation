"""W1824 + W1825 (merged round M45) - the page blinds: each reverts one fix in a page or component and its rendered
test goes red.

    python .lane/blinds_w1824_vitest.py

For each blind the file is changed (its `old` must occur exactly once, as stored), the rendered test is run alone
(npx vitest run --no-cache --no-file-parallelism <test>, in apps/workstation-superapp), and the file is put back from
the bytes read before the change and its SHA-256 checked; a SIGTERM, a SIGINT or any exit puts it back first.
Verdicts as scripts/round_tools/blinds.py says them: BLIND(red), VACUOUS, BAD BLIND; the exit code is the count of
VACUOUS + BAD.
"""
import atexit
import hashlib
import pathlib
import signal
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "apps/workstation-superapp"

BLINDS = [
    # W1825 Genesis: an empty stage drawn without the server's sentence (only the produced stages say what they made)
    ("w1825 Genesis: an empty stage's sentence is not drawn",
     "src/components/JourneySummary.tsx",
     "<span className={s.produced ? 'text-slate-300' : 'text-amber-400/90'}>{s.what}</span>",
     "{s.produced && <span className=\"text-slate-300\">{s.what}</span>}",
     "src/pages/synthesis/GenesisJourney.summary.test.tsx"),
    # W1825 Deliverables: a price the server did not give is drawn with no reason
    ("w1825 Deliverables: the price's missing reason is not said",
     "src/pages/Deliverables.tsx",
     "setPriceSaid(`Not priced: ${why || 'the server named no reason'}.`);",
     "setPriceSaid('Not priced.');",
     "src/pages/Deliverables.journey.test.tsx"),
    # W1825 Cockpit: the deliverable's row loses its provenance badge (the floor's label)
    ("w1825 Cockpit: the deliverable's row draws no provenance",
     "src/pages/enterprise/VSBCockpit.tsx",
     "                            return <span className={`px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}\n",
     "                            return b ? null : null; })()}\n",
     "src/pages/enterprise/VSBCockpit.journey.test.tsx"),
    # W1825 Economy: the cycle's intake (the sale's receipt) is not said
    ("w1825 Economy: the cycle's intake sentence is not drawn",
     "src/pages/enterprise/VSBEconomy.tsx",
     '{intakeSaid && <p className="text-[9px] text-slate-400 mt-2" data-testid="cycle-intake-said">{intakeSaid}</p>}',
     "{null}",
     "src/pages/enterprise/VSBEconomy.journey.test.tsx"),
]

_EDITED = {}


def restore():
    n = 0
    for p, raw in list(_EDITED.items()):
        if p.read_bytes() != raw:
            p.write_bytes(raw)
            n += 1
        _EDITED.pop(p, None)
    return n


def _on_signal(signum, _frame):
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, signal.SIG_IGN)
    restore()
    sys.exit(128 + signum)


def main():
    atexit.register(restore)
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, _on_signal)
    bad = 0
    for name, rel, old, new, test in BLINDS:
        p = APP / rel
        raw = p.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        text = raw.decode("utf-8")
        if text.count(old) != 1:
            print(f"BAD BLIND   {name}  ->  the anchor occurs {text.count(old)} times in {rel}")
            bad += 1
            continue
        _EDITED[p] = raw
        try:
            p.write_bytes(text.replace(old, new).encode("utf-8"))
            r = subprocess.run(["npx", "vitest", "run", "--no-cache", "--no-file-parallelism", test], cwd=APP,
                               capture_output=True, text=True, timeout=600)
        finally:
            restore()
        assert hashlib.sha256(p.read_bytes()).hexdigest() == sha, (rel, "was not restored")
        tail = [ln.strip() for ln in (r.stdout + r.stderr).splitlines() if ln.strip().startswith("Tests ")]
        if r.returncode != 0:
            print(f"BLIND(red)  {name}  ->  {tail[-1] if tail else 'exit ' + str(r.returncode)}")
        else:
            print(f"VACUOUS     {name}  ->  {tail[-1] if tail else 'passed'}")
            bad += 1
    return bad


if __name__ == "__main__":
    sys.exit(main())
