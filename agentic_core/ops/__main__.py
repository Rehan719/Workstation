"""The Owner's commands on the machine (W2101, P8.2):

  python -m agentic_core.ops stop [--reason TEXT]   ATS to OFF now: no approval, no Change Control, no network
  python -m agentic_core.ops status                 the ATS mode the record gives, and its sentence

Each prints the record it read or wrote as an absolute path, so a DATA_DIR that points somewhere unexpected (a relative
one, read from another folder) is seen at once. There is no command that raises the mode.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys


def main(argv=None) -> int:
    from agentic_core.ops import mode
    ap = argparse.ArgumentParser(prog="python -m agentic_core.ops", description="ATS's stop and status")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("stop", help="set ATS to OFF now (no approval needed)")
    s.add_argument("--reason", default="", help="why, kept on the record")
    sub.add_parser("status", help="the ATS mode and its sentence")
    a = ap.parse_args(argv)
    where = mode.record_path().resolve().as_posix()
    if a.cmd == "stop":
        out = mode.stop(mode.MACHINE, a.reason, via="command")
        if out["stopped"]:              # review 1 of A01 - a stop that did not land is not logged as one, and exits 1
            out["ledger"] = asyncio.run(mode.log_stop(out, "ops.command"))
    else:
        out = {**mode.read_mode(), "actions_basis": mode.ACTIONS_BASIS}
    out["record"] = where
    print(json.dumps(out, indent=1, ensure_ascii=False, default=str))
    return 0 if out.get("stopped", True) else 1


if __name__ == "__main__":
    sys.exit(main())
