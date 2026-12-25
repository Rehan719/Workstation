"""G102 (FU-2977; the Owner's ruling of 23 Dec 2026, decision sheet A2): "PM4Py behind a small HTTP service"
(agentic_core/adapters/service.py HEAVY_SERVICES["pm4py"]) for .github/workflows/heavy_tools_live.yml ONLY.

PM4Py (AGPL-3.0) serves no HTTP of its own, so the service the kit names is this small one: it is run on the runner
by the pm4py job, with the interpreter of PM4Py's OWN environment (a virtual environment made in the job from
.github/heavy/pm4py.requirements.txt, hash-pinned), as a separate process. It is never imported, linked, copied or
vendored into the product: no module under agentic_core/ imports it or PM4Py, no product build file, lock or image
names either, and test_w3126_'s L1 admits this one file by name (round G102, on the Owner's ruling) and nothing else.

It binds the loopback literal 127.0.0.1 only, on the kit's port, and answers exactly the kit's endpoints:
  GET /health    -> {"ok": true}
  POST /discover -> {"activities": [...], "edges": [[from, to, count], ...]} for one event log of the kit's shape
                    (agentic_core/migration/process_mining.py: {kit, marker, events: [{case, activity, timestamp,
                    resource}]}), the directly-follows graph PM4Py discovers (pm4py.discover_dfg)
Anything else is 404. It keeps nothing (no file is written; the log is read from the request and dropped), logs no
request and no value, and ends when the job ends it."""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "127.0.0.1"
PORT = 8099
BODY_MOST = 8 * 1024 * 1024
KEYS = {"case", "activity", "timestamp", "resource"}


def discover(log):
    import pandas as pd
    import pm4py
    events = log.get("events") if isinstance(log, dict) else None
    if not isinstance(events, list) or not events or not all(isinstance(e, dict) and set(e) == KEYS for e in events):
        raise ValueError("an event log of the kit's shape")
    df = pd.DataFrame(events)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    dfg, _start, _end = pm4py.discover_dfg(df, case_id_key="case", activity_key="activity",
                                           timestamp_key="timestamp")
    return {"activities": sorted(set(df["activity"])),
            "edges": [[a, b, int(n)] for (a, b), n in sorted(dfg.items())]}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):                      # nothing is logged: no request line, no value
        pass

    def _send(self, status, body):
        raw = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/health":
            return self._send(200, {"ok": True})
        return self._send(404, {"error": "not an endpoint of this service"})

    def do_POST(self):
        if self.path != "/discover":
            return self._send(404, {"error": "not an endpoint of this service"})
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > BODY_MOST:
            return self._send(413, {"error": "the body is empty or too large"})
        try:
            return self._send(200, discover(json.loads(self.rfile.read(n).decode("utf-8"))))
        except Exception as e:                      # noqa: BLE001 - the class only, never a value
            return self._send(422, {"error": e.__class__.__name__})


def main(argv):
    port = int(argv[1]) if len(argv) > 1 else PORT
    import pandas  # noqa: F401 - loaded before the first answer, so /health answers only once PM4Py is ready
    import pm4py  # noqa: F401
    ThreadingHTTPServer((HOST, port), Handler).serve_forever()


if __name__ == "__main__":
    main(sys.argv)
