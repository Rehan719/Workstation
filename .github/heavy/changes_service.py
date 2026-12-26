"""G151 (FU-2977, FU-3072; the Owner's ruling of 23 Dec 2026, decision sheet A2): the change log's reader, for the
change-capture job of .github/workflows/heavy_tools_live.yml ONLY.

Kafka Connect serves its connectors' configuration and status, never the changes: the first live run (26 Dec 2026) was
answered 404 to GET /changes. The changes are in Kafka's topics. This small service is the bundle's reader the change-
capture module (agentic_core/migration/cdc.py) asks: it is run on the runner as a separate process, reads Debezium's own
messages from its standard input (Kafka's console consumer inside the broker's container, print.offset=true, handed over by a
pipe) and answers, on the loopback literal 127.0.0.1 only and on the kit's port:
  GET /changes?table=T&after=N                          -> {"changes": [{offset, table, op, after}, ...]}, the topic's
                                                           own offsets past N, in the order Kafka gave them
  GET /connectors/workstation-reference/config, /status -> passed on, read only, from Kafka Connect at 127.0.0.1:8183
Anything else is 404. It never changes an offset, an operation or a row's value: "after" is the message's own. A
tombstone (a null message) is not a change and is left out; a line that is not a change is counted and said on standard
error, by number only. It keeps the messages in memory only, writes no file, logs no request and no value, and ends when
the job ends it. The standard library only; nothing under agentic_core/ imports it."""
import json
import re
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "127.0.0.1"
PORT = 8083
CONNECT = "http://127.0.0.1:8183"
PASSED = ("/connectors/workstation-reference/config", "/connectors/workstation-reference/status")
LINE = re.compile(r"^(?:Partition:0\t)?Offset:(\d+)\t(.*)$", re.S)
MOST = 5000


class Log:
    def __init__(self):
        self.lock = threading.Lock()
        self.changes, self.left_out = [], 0

    def take(self, line):
        """One line of the console consumer: "Offset:N<tab>value"."""
        m = LINE.match(line.rstrip("\n"))
        if not m or m.group(2) == "null":
            self.left_out += 1
            return
        try:
            doc = json.loads(m.group(2))
            p = doc.get("payload", doc)
            row = {"offset": int(m.group(1)), "table": p["source"]["table"], "op": p["op"], "after": p["after"]}
        except (ValueError, KeyError, TypeError, AttributeError):
            self.left_out += 1
            return
        with self.lock:
            self.changes.append(row)

    def after(self, table, offset):
        with self.lock:
            return [c for c in self.changes if c["table"] == table and c["offset"] > offset][:MOST]


LOG = Log()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):                      # nothing is logged: no request line, no value
        pass

    def _send(self, status, raw):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        if u.path in PASSED and not u.query:
            op = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
            try:
                with op.open(CONNECT + u.path, timeout=10) as r:
                    return self._send(r.status, r.read())
            except urllib.error.HTTPError as e:
                return self._send(e.code, b"{}")
            except OSError:
                return self._send(503, b"{}")
        if u.path == "/changes":
            q = urllib.parse.parse_qs(u.query)
            table, after = (q.get("table") or [""])[0], (q.get("after") or [""])[0]
            if re.fullmatch(r"[a-z][a-z0-9_]{0,62}", table) and re.fullmatch(r"-1|\d{1,18}", after):
                return self._send(200, json.dumps({"changes": LOG.after(table, int(after))}).encode("utf-8"))
            return self._send(422, b"{}")
        return self._send(404, b"{}")


def main():
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    for line in sys.stdin:
        LOG.take(line)
    sys.stderr.write(f"changes: the log's reader ended; {LOG.left_out} line(s) were not changes\n")
    threading.Event().wait()                        # the log ended; what it held is still answered until the job ends


if __name__ == "__main__":
    main()
