"""W2011 (P7.11; merged round G07, absorbing N06) - run the loop's replay on docs/REPLAY_SET.json, on a development
worker (WS_LOOP_WORKER=on; never the release machine).

    python scripts/replay_run.py --role "native floor" --hypothesis H --baseline B --control C [--case ID ...]
    python scripts/replay_run.py --role "recorded transcript" --transcript PATH --hypothesis H --baseline B --control C
                                 [--case ID ...] [--changes-loop]

A run states its hypothesis, baseline and control before it runs (refused otherwise); --changes-loop marks a run
whose result is used to tune the loop, and is refused with a held-out case in it; live is refused (P7.15's, after
N08's pre-flight). Review 2 (G07; FU-2625): no held-out case is run here - none is readable here; the set holds
none in plain text, and a sealed one is run only by the Owner's `python -m agentic_core.owner_records holdout replay`
at their own terminal (agentic_core/sandbox/replay.py run_held_out refuses any other process). The record is kept
at data/jobs/loop_replays/<run id>.json and its measures printed, each with its denominator. Exit 0 when it ran, 2 when it was refused."""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="the loop's replay (W2011)")
    ap.add_argument("--role", required=True, choices=["native floor", "recorded transcript", "live"])
    ap.add_argument("--transcript")
    ap.add_argument("--hypothesis", required=True)
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--control", required=True)
    ap.add_argument("--case", action="append")
    ap.add_argument("--changes-loop", action="store_true")
    a = ap.parse_args(argv)
    from agentic_core.ai import transcript_client
    from agentic_core.sandbox import replay, runner
    try:
        rec = replay.run(role=a.role, transcript=a.transcript, hypothesis=a.hypothesis, baseline=a.baseline,
                         control=a.control, cases=a.case, changes_loop=a.changes_loop)
    except (replay.Refused, runner.Refused, transcript_client.Refused) as e:
        print(f"REFUSED - {e}")
        return 2
    print(json.dumps({"run_id": rec["run_id"], "result_digest": rec["result_digest"],
                      "measures": {k: v["said"] for k, v in rec["measures"].items()}}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
