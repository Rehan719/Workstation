"""The Owner's commands on the machine (W2101, P8.2; G06's W2114, P8.13):

  python -m agentic_core.ops stop [--reason TEXT]   ATS to OFF now: no approval, no Change Control, no network
  python -m agentic_core.ops status                 the ATS mode the record gives, and its sentence
  python -m agentic_core.ops snapshot               take a local snapshot of the register's stores and the two chains,
                                                    then verify it by a restore into an isolated copy (not a backup)
  python -m agentic_core.ops snapshots              the local snapshots: ids, times, counts, verification
  python -m agentic_core.ops verify SNAPSHOT_ID     verify one snapshot again
  python -m agentic_core.ops restore-request SNAPSHOT_ID PATH --as ACCOUNT
                                                    file the Change Control request a restore of one store needs (a
                                                    MEDIUM action: a person approves it there; nothing is restored)
  python -m agentic_core.ops restore SNAPSHOT_ID PATH --approval CCA_ID --as ACCOUNT
                                                    restore one store under its approved record (the executor is never
                                                    the approver); the live file is kept beside it; then the erasure
                                                    journal is replayed before anything is served
  python -m agentic_core.ops replay-journal         replay the erasure journal now, in full (the server's start does it
                                                    too); a replay that finishes whole lifts the erasure hold

Each prints the record it read or wrote as an absolute path where there is one, so a DATA_DIR that points somewhere
unexpected (a relative one, read from another folder) is seen at once. There is no command that raises the mode.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys


def main(argv=None) -> int:
    from agentic_core.ops import mode
    ap = argparse.ArgumentParser(prog="python -m agentic_core.ops", description="ATS's stop, status and snapshots")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("stop", help="set ATS to OFF now (no approval needed)")
    s.add_argument("--reason", default="", help="why, kept on the record")
    sub.add_parser("status", help="the ATS mode and its sentence")
    sub.add_parser("snapshot", help="take a local snapshot and verify it (W2114)")
    sub.add_parser("snapshots", help="the local snapshots (W2114)")
    v = sub.add_parser("verify", help="verify one snapshot again (W2114)")
    v.add_argument("snapshot_id")
    rq = sub.add_parser("restore-request", help="file the Change Control request a restore of one store needs")
    rq.add_argument("snapshot_id")
    rq.add_argument("path")
    rq.add_argument("--as", dest="who", required=True, help="the administrator's account filing it")
    rs = sub.add_parser("restore", help="restore one store under its approved Change Control record (W2114)")
    rs.add_argument("snapshot_id")
    rs.add_argument("path")
    rs.add_argument("--approval", required=True, help="the approved Change Control record's id")
    rs.add_argument("--as", dest="who", required=True, help="the administrator executing it (never the approver)")
    sub.add_parser("replay-journal", help="replay the erasure journal now (W2114)")
    a = ap.parse_args(argv)
    if a.cmd in ("stop", "status"):
        where = mode.record_path().resolve().as_posix()
        if a.cmd == "stop":
            out = mode.stop(mode.MACHINE, a.reason, via="command")
            if out["stopped"]:          # review 1 of A01 - a stop that did not land is not logged as one, and exits 1
                out["ledger"] = asyncio.run(mode.log_stop(out, "ops.command"))
        else:
            out = {**mode.read_mode(), "actions_basis": mode.ACTIONS_BASIS}
        out["record"] = where
        print(json.dumps(out, indent=1, ensure_ascii=False, default=str))
        return 0 if out.get("stopped", True) else 1
    from agentic_core.ops import snapshots
    try:
        if a.cmd == "snapshot":
            got = snapshots.take(by="the machine's command (python -m agentic_core.ops snapshot)")
            got["verification"] = snapshots.verify(got["snapshot"], by="the machine's command")
            got["folder"] = snapshots.folder().resolve().as_posix()
            out = got
        elif a.cmd == "snapshots":
            out = snapshots.listing()
        elif a.cmd == "verify":
            out = snapshots.verify(a.snapshot_id, by="the machine's command")
        elif a.cmd == "restore-request":
            out = asyncio.run(snapshots.file_restore(a.snapshot_id, a.path, a.who))
        elif a.cmd == "restore":
            out = asyncio.run(snapshots.restore_store(a.snapshot_id, a.path, a.approval, {"username": a.who}))
        else:
            from agentic_core.auth import erase_person
            out = erase_person.replay(via="the machine's command", full=True)   # review 2 of G06: in full
    except snapshots.Refused as r:
        print(json.dumps({"refused": r.detail, "status": r.status}, indent=1, ensure_ascii=False))
        return 1
    print(json.dumps(out, indent=1, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
