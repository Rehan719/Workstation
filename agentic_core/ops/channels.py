"""THE SINK FOR TESTS (a synthetic sink): the one channel ATS adds to the notification centre, for tests (W2104, P8.5; merged round A03).

The centre (agentic_core/notifications.py, R04) owns channels; ATS builds none of its own and no interim adapter (the
consolidation of 4 Dec 2026, section h). This module keeps only SyntheticSink, registered in the centre's channel
registry under the name "ops_synthetic_sink". Like every channel beyond in-app it is OFF unless the Owner's setting
WORKSTATION_NOTIFY_CHANNELS names it (no tracked file does): then the centre's send_through refuses it with "this
channel is off (the Owner's setting)" and never calls send().

send() sends NOWHERE: it writes the delivery request as one JSON line to data_path("ops_sandbox", "sink.jsonl"), a
fixed path inside the data root (no part of it comes from a request or a record), retrying twice with a backoff when
the write fails and then putting the request on the dead-letter list (data_path("ops_sandbox",
"dead_letter.jsonl")). It opens no socket, sends no e-mail and calls no webhook: external alert channels stay off
until the product is complete and the Owner says otherwise (ATS question 4); the cloud uptime e-mail is the Owner's
own and is not touched (FU-1095). The request holds an alert's id, rule, severity and title: no person's data.
"""
from __future__ import annotations

import json
import pathlib
import time
from typing import Any, Callable, Dict, List, Optional

NAME = "ops_synthetic_sink"
RETRIES = 2
BACKOFF_SECONDS = (0.05, 0.2)
SANDBOX = "ops_sandbox"


def sink_path() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("ops_sandbox", "sink.jsonl"))


def dead_letter_path() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("ops_sandbox", "dead_letter.jsonl"))


def _append(path: pathlib.Path, row: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, sort_keys=True) + "\n")


def read_lines(path: Optional[pathlib.Path] = None) -> List[Dict[str, Any]]:
    p = path or sink_path()
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


class SyntheticSink:
    """A channel that writes its requests to a file in the data root's sandbox and sends nowhere. `write` is the one
    step that may fail (a test hands one that raises); `sleep` is the backoff's."""

    def __init__(self, name: str = NAME, write: Optional[Callable[[pathlib.Path, Dict[str, Any]], None]] = None,
                 sleep: Callable[[float], None] = time.sleep):
        self.name = name
        self._write = write or _append
        self._sleep = sleep

    def enabled(self, settings: Dict[str, Any]) -> bool:
        return self.name in (settings.get("on") or [])

    def send(self, notice: Dict[str, Any]):
        from agentic_core.notifications import DeliveryRecord
        row = {"channel": self.name, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "request": {k: notice.get(k) for k in ("alert_id", "rule", "severity", "title", "what")}}
        tries, last = 0, ""
        while True:
            tries += 1
            try:
                self._write(sink_path(), row)
                return DeliveryRecord(self.name, "written", f"written to the sandbox sink after {tries} attempt(s)")
            except Exception as e:                      # noqa: BLE001 - retried, then dead-lettered, said
                last = type(e).__name__
            if tries > RETRIES:
                break
            self._sleep(BACKOFF_SECONDS[min(tries - 1, len(BACKOFF_SECONDS) - 1)])
        _append(dead_letter_path(), {**row, "attempts": tries, "failure": last})
        return DeliveryRecord(self.name, "dead_letter",
                              f"not written after {tries} attempts ({last}); put on the dead-letter list")


def register() -> None:
    """The sink in the centre's channel registry, once per process."""
    from agentic_core import notifications as nt
    if NAME not in nt.CHANNELS:
        nt.register_channel(SyntheticSink())


register()
