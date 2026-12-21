"""The Owner's made-up-record loader for the separate services (merged round G68; FU-2845; docs/OWNER_SITTINGS.md act 8).

    python scripts/service_load.py ports FILE            # FILE: the output of `docker compose config --format json`;
                                                         # exit 0 when every published port is bound to 127.0.0.1
    python scripts/service_load.py check twenty|erpnext [--host 127.0.0.1] [--port N]   # reads only: empty, or
                                                         # already loaded, or refused (exit 2)
    python scripts/service_load.py load twenty|erpnext [--host 127.0.0.1] [--port N]    # checks, then writes the
                                                         # fixture maker's made-up records into an empty service

Run by the Owner only, in the one terminal where the service's switch (SERVICE_TWENTY or SERVICE_ERPNEXT) and its
credential (SERVICE_TWENTY_KEY or SERVICE_ERPNEXT_TOKEN) are set for that terminal alone. It takes no credential as an
argument and reads none from a file: agentic_core/adapters/service_load.py reads it from this process's environment
for each request, sends it only to the loopback literal, and never prints it. The output is counts, kinds and status
codes only. Exit 0 done, 1 the ports check found a port off the loopback address, 2 refused."""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main(argv=None) -> int:
    from agentic_core.adapters import service as S, service_load as L
    ap = argparse.ArgumentParser(prog="service_load.py", description="the made-up-record loader (act 8)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("ports")
    p.add_argument("file")
    for name in ("check", "load"):
        q = sub.add_parser(name)
        q.add_argument("service", choices=sorted(L.WRITES))
        q.add_argument("--host", default="127.0.0.1")
        q.add_argument("--port", type=int, default=None)
    a = ap.parse_args(argv)
    if a.cmd == "ports":
        try:
            raw = pathlib.Path(a.file).read_bytes()
            #  review 2 of G68: Windows PowerShell 5.1's `>` writes UTF-16 with a byte-order mark (PowerShell 7 and
            #  cmd write UTF-8), so act 8 step 4's file is read by its mark
            enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
            resolved = json.loads(raw.decode(enc))
        except (OSError, ValueError):
            print("ports: REFUSED - the file is not readable JSON (docker compose config --format json > FILE)")
            return 2
        bad = L.ports_refusal(resolved)
        if bad:
            print("ports: NOT LOOPBACK - " + "; ".join(bad[:20]))
            return 1
        n = sum(len(v.get("ports") or []) for v in resolved["services"].values() if isinstance(v, dict))
        print(f"ports: ok, every published port ({n}) is bound to the loopback address")
        return 0
    try:
        if a.cmd == "check":
            print(f"{a.service}: {L.state(a.service, a.host, a.port)}")
            return 0
        out = L.load(a.service, a.host, a.port)
    except S.Refused as e:
        print(f"{a.service}: REFUSED - {e}")
        return 2
    by = ", ".join(f"{k} {v}" for k, v in (out.get("by_path") or {}).items())
    print(f"{a.service}: {out['state']}; {out['written']} record(s) written" + (f" ({by})" if by else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
