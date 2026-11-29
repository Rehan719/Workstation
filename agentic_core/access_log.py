"""THE REQUEST LOG KEEPS NO DEVICE'S FULL ADDRESS AND NO QUERY STRING (W1746, merged round M14; P4.2).

The image runs uvicorn with its access log on, and behind the release machine's front the log line names the
person's own address (FORWARDED_ALLOW_IPS is the front's) and the whole path with its query string. The Owner's
question 1 of W1746, its recommendation: cut the address short rather than turn the log off, so the log stays useful
for finding faults and no longer names a device. What the log keeps, where and for how long is measured from the tree
into docs/PRIVACY_FACTS.json (agentic_core/privacy_facts.py).

install() adds one logging.Filter to the "uvicorn.access" logger. It rewrites each record's client address to its
network - an IPv4 address to its first three parts (the last one zeroed, /24), an IPv6 address to its first 48 bits
(/48; one that carries an IPv4 address in those bits, 6to4 or IPv4-mapped, as that IPv4 address) - drops the port, and logs the path without its query string. A record it cannot read is logged with the address
replaced by "address withheld": never dropped silently, never with the full address. Nothing else about logging
changes. Not a route module.
"""
from __future__ import annotations

import ipaddress
import logging

LOGGER = "uvicorn.access"
WITHHELD = "address withheld"


def network_of(client) -> str:
    """The network a client address belongs to, port dropped: a.b.c.0/24 or x:y:z::/48; WITHHELD if not an address."""
    text = str(client if client is not None else "").strip()
    candidates = [text]
    if text.startswith("[") and "]" in text:                   # [v6]:port
        candidates.insert(0, text[1:text.index("]")])
    if text.count(":") == 1 or (":" in text and "." in text.rsplit(":", 1)[0]):   # v4:port
        candidates.insert(0, text.rsplit(":", 1)[0])
    elif text.count(":") >= 2:                                 # v6:port, as uvicorn writes it ("%s:%d")
        #  review 1 (2026-11-29): tried before the whole text, which can also read as an address ("a::c:d:e:f:g:443"
        #  as a:0:c:...), and cut the wrong /48; dropping a group only moves groups away from the first 48 bits
        candidates.insert(0, text.rsplit(":", 1)[0])
    for c in candidates:
        try:
            ip = ipaddress.ip_address(c)
        except ValueError:
            continue
        if ip.version == 4:
            return str(ipaddress.ip_network(f"{ip}/24", strict=False))
        if ip.ipv4_mapped:
            return str(ipaddress.ip_network(f"{ip.ipv4_mapped}/24", strict=False))
        #  review 2 (2026-11-29): a 6to4 address (2002::/16) carries the device's whole IPv4 address in bits 16-48, so
        #  its /48 named the device (driven: 2002:cb00:714d::1 kept 203.0.113.77 whole); it is cut as that IPv4 is
        if ip.sixtofour:
            return str(ipaddress.ip_network(f"{ip.sixtofour}/24", strict=False))
        return str(ipaddress.ip_network(f"{ip}/48", strict=False))
    return WITHHELD


def path_of(full_path) -> str:
    """The path without its query string (or fragment)."""
    return str(full_path if full_path is not None else "").split("?", 1)[0].split("#", 1)[0]


class AddressCutShort(logging.Filter):
    """uvicorn's access record carries (client, method, path with query, http version, status) as its args."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            args = record.args
            if isinstance(args, tuple) and len(args) == 5:
                client, method, full_path, version, status = args
                record.args = (network_of(client), method, path_of(full_path), version, status)
                return True
        except Exception:                                      # noqa: BLE001 - said below, never dropped
            pass
        record.msg = WITHHELD + ": a request log line this filter could not read"
        record.args = ()
        return True


def install() -> None:
    """Add the filter once to the request logger (a second call adds nothing)."""
    lg = logging.getLogger(LOGGER)
    if not any(isinstance(f, AddressCutShort) for f in lg.filters):
        lg.addFilter(AddressCutShort())
