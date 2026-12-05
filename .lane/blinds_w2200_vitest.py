"""W2200 (merged round R01) - the vitest blinds for L4: each reverts one part of the bell's fix in Header.tsx, runs the
rendered test alone (components/layout/Header.test.tsx), expects it RED, and restores the file byte for byte.

    python .lane/blinds_w2200_vitest.py            # every blind (needs apps/workstation-superapp's node modules)

The coordinator strips .lane/ at integration.
"""
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "apps" / "workstation-superapp"
HEADER = APP / "src" / "components" / "layout" / "Header.tsx"
TEST = "src/components/layout/Header.test.tsx"

BLINDS = {
    #  the always-on dot restored
    "dot": ("{typeof unread === 'number' && unread > 0 && (", "{(true) && ("),
    #  the label says Notifications again
    "label": ('title="Transparency"\n          aria-label="Transparency"',
              'title="View Notifications / Transparency"\n          aria-label="View Notifications"'),
    #  the seam ignored: a count never draws the dot
    "seam": ("{typeof unread === 'number' && unread > 0 && (", "{false && ("),
}


def main(names):
    ok = True
    for name in names or list(BLINDS):
        old, new = BLINDS[name]
        saved = HEADER.read_bytes()
        s = saved.decode("utf-8")
        assert s.count(old) == 1, (name, "the anchor is not there once")
        try:
            HEADER.write_text(s.replace(old, new), encoding="utf-8")
            r = subprocess.run(["npx", "vitest", "run", TEST, "--no-cache", "--no-file-parallelism"], cwd=APP,
                               capture_output=True, text=True, timeout=600)
        finally:
            HEADER.write_bytes(saved)
        red = r.returncode != 0 and "failed" in (r.stdout + r.stderr)
        ok = ok and red
        print(f"{name:6} {'RED (as it should be)' if red else 'NOT RED rc=%d' % r.returncode}", flush=True)
        if not red:
            print((r.stdout + r.stderr)[-2000:])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
