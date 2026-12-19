"""W1923 (merged round G55; P6.13 clause 1) - A WEB PAGE, BY ITS ADDRESS. OFF UNLESS THE OWNER TURNS IT ON.

fetch(address) is the only function here that sends, and it sends one GET. In this order, the first that fails
answering (Refused, naming the step; nothing is sent):

  1. the perimeter's HEAD (agentic_core/mcp/perimeter.py head_refusal: the Owner's scoped stop, the run's stage and
     depth ceilings, the policy pre-gate): the ONE admission order every outbound crossing passes first (I5; G10);
  2. the switch: the machine's DESCRIBE_WEB_FETCH is exactly "true" (no tracked file sets it; off by default);
  3. the address: http or https, no user or password, no fragment sent, at most MAX_ADDRESS characters; its host a DNS
     name (never an address literal, never a single label), resolved ONCE, every address it resolves to a public
     internet address, and the connection made to the first of them (pinned: a second lookup cannot rebind it; the name
     kept for TLS and Host); the default port of its scheme only;
  4. the send: httpx with trust_env False (no proxy, netrc or certificate path from the environment), connect, read and
     total time limits, the body streamed and cut past MAX_BYTES, no content encoding but identity, and a page whose
     type is not HTML or plain text not read;
  5. A REDIRECT IS REFUSED, never followed: the record says where it pointed only as "a redirect" (its target is not
     fetched, and not kept).
The page is UNTRUSTED: its bytes are read for their visible text by the platform's own reader in its contained process
(media.py, the network none); a script on it never runs and a link on it is never followed. Nothing is kept but the
person's own record of what was read (the address's host, the text, the sha256 of the bytes).

TESTS ONLY: a loopback literal (127.0.0.1 or ::1) is a host only while _LOOPBACK_FOR_TESTS is True, which a guard sets
with monkeypatch; no setting or file sets it."""
from __future__ import annotations

import hashlib
import ipaddress
import os
import socket
import time
import urllib.parse
from contextlib import closing as _closing
from typing import Any, Dict

SETTING = "DESCRIBE_WEB_FETCH"
AGENT = "describe_web"
MAX_ADDRESS = 2000
MAX_BYTES = 2 * 1024 * 1024
CONNECT_S, READ_S, TOTAL_S = 5.0, 10.0, 20.0
TYPES = ("text/html", "text/plain", "application/xhtml+xml")
OFF = (f"fetching a web page by its address is off on this machine ({SETTING} is not \"true\"): nothing was sent. "
       "Save the page and attach the file instead")
REDIRECT = "the address answered with a redirect, and a redirect is never followed: nothing more was fetched"
NOT_PUBLIC = "the address's host does not resolve to public internet addresses only, so nothing was sent to it"
_LOOPBACK_FOR_TESTS = False
_getaddrinfo = socket.getaddrinfo


class Refused(ValueError):
    def __init__(self, step: str, why: str, status: int = 403):
        super().__init__(why)
        self.step, self.why, self.status = step, why, status


def on() -> bool:
    return (os.environ.get(SETTING) or "").strip() == "true"


def state() -> Dict[str, Any]:
    return ({"state": "installed", "switch": "on", "said": f"{SETTING} is on: a page is fetched through the one "
                                                           "perimeter, public addresses only, no redirect followed"}
            if on() else {"state": "off", "switch": "off", "said": OFF})


def _loopback(host: str) -> bool:
    return _LOOPBACK_FOR_TESTS is True and host in ("127.0.0.1", "::1")


def check_address(address: Any) -> Dict[str, Any]:
    """{url, host, port, scheme} for an address this module may send to, or Refused("address")."""
    raw = str(address or "").strip()
    if not raw or len(raw) > MAX_ADDRESS or not raw.isascii() or any(c.isspace() or ord(c) < 33 for c in raw) \
            or "\\" in raw:
        raise Refused("address", "the address is not a plain web address", 422)
    u = urllib.parse.urlsplit(raw)
    if u.scheme not in ("http", "https"):
        raise Refused("address", "only an http or https address is fetched", 422)
    if u.username is not None or u.password is not None or "@" in u.netloc:
        raise Refused("address", "an address carrying a user or password is never fetched", 422)
    host = (u.hostname or "").lower()
    try:
        port = u.port
    except ValueError:
        raise Refused("address", "the address's port is not a port", 422) from None
    if _loopback(host):
        return {"url": urllib.parse.urlunsplit((u.scheme, u.netloc, u.path or "/", u.query, "")), "host": host,
                "port": port, "scheme": u.scheme, "pinned": host}
    from agentic_core.science.egress import dns_name
    if not dns_name(host):
        raise Refused("address", "the address's host is not a DNS name (an address literal or a single label is "
                                 "never fetched)", 422)
    if port is not None:
        raise Refused("address", "only the default port of the address's scheme is fetched", 422)
    return {"url": urllib.parse.urlunsplit((u.scheme, host, u.path or "/", u.query, "")), "host": host, "port": None,
            "scheme": u.scheme, "pinned": None}


def public_address(host: str) -> str:
    """The first address `host` resolves to now, every one of them public, or Refused("address")."""
    try:
        infos = _getaddrinfo(host, 443, 0, socket.SOCK_STREAM)
    except (OSError, UnicodeError):
        raise Refused("address", NOT_PUBLIC, 422) from None
    out = []
    for info in infos:
        try:
            a = ipaddress.ip_address(str(info[4][0]).split("%", 1)[0])
        except (ValueError, IndexError, TypeError):
            raise Refused("address", NOT_PUBLIC, 422) from None
        a = getattr(a, "ipv4_mapped", None) or a
        #  review 1 (G55): fec0::/10 (site-local, deprecated but still routed inside some networks) reads as global
        if not a.is_global or a.is_multicast or a.is_private or a.is_loopback or a.is_link_local or a.is_reserved \
                or getattr(a, "is_site_local", False):
            raise Refused("address", NOT_PUBLIC, 422)
        out.append(str(a))
    if not out:
        raise Refused("address", NOT_PUBLIC, 422)
    return out[0]


def admit() -> None:
    """Steps 1 and 2: the perimeter's HEAD first (the one order), then the switch."""
    from agentic_core.mcp import perimeter
    head = perimeter.head_refusal(agent=AGENT)
    if head is not None:
        raise Refused(f"perimeter:{head.step}", head.why, 403)
    if not on():
        raise Refused("switch", OFF, 403)


def fetch(address: Any) -> Dict[str, Any]:
    """The page's bytes and what was sent, or Refused (module docstring). One GET; nothing is followed."""
    admit()
    a = check_address(address)
    import httpx
    target = httpx.URL(a["url"])
    send_to, ext, headers = target, {}, {"Accept": ", ".join(TYPES), "Accept-Encoding": "identity",
                                         "User-Agent": "workstation-describe"}
    if a["pinned"] is None:
        ip = public_address(a["host"])
        send_to = target.copy_with(host=ip)
        headers["Host"] = a["host"]
        if a["scheme"] == "https":
            ext = {"sni_hostname": a["host"]}
    started = time.monotonic()
    try:
        with httpx.Client(follow_redirects=False, trust_env=False,
                          timeout=httpx.Timeout(connect=CONNECT_S, read=READ_S, write=READ_S, pool=CONNECT_S)) as c:
            with _closing(c.send(c.build_request("GET", send_to, headers=headers, extensions=ext),
                                 stream=True)) as resp:
                if 300 <= resp.status_code < 400:
                    raise Refused("redirect", REDIRECT, 422)
                if resp.status_code != 200:
                    raise Refused("answer", f"the address answered HTTP {resp.status_code}, so nothing was read", 422)
                enc = str(resp.headers.get("content-encoding") or "identity").strip().lower()
                if enc != "identity":
                    raise Refused("answer", "the page came in an encoding this reader does not take", 422)
                ctype = str(resp.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
                if ctype not in TYPES:
                    raise Refused("answer", "the address's answer is not a web page (HTML or plain text), so it "
                                            "was not read", 422)
                body = bytearray()
                for chunk in resp.stream:
                    body += chunk
                    if len(body) > MAX_BYTES:
                        raise Refused("answer", f"the page is longer than {MAX_BYTES:,} bytes, so it was not read",
                                      422)
                    if time.monotonic() - started > TOTAL_S:
                        raise Refused("answer", f"the page took longer than {TOTAL_S:g} s, so it was not read", 422)
    except httpx.TimeoutException:
        raise Refused("answer", "the address did not answer in time, so nothing was read", 422) from None
    except httpx.HTTPError as e:
        raise Refused("answer", f"the address could not be reached ({e.__class__.__name__})", 422) from None
    return {"bytes": bytes(body), "host": a["host"], "content_type": ctype,
            "sha256": hashlib.sha256(bytes(body)).hexdigest()}


def describe(address: Any) -> Dict[str, Any]:
    """Fetch (above), then the page's visible text by the platform's contained reader; one record like media's."""
    got = fetch(address)
    from agentic_core.describe import media
    t0 = time.monotonic()
    kind = "html" if got["content_type"] != "text/plain" else None
    if kind is None:
        text = got["bytes"].decode("utf-8", errors="replace")[:media.READ_LIMITS["chars"]]
        facts = {"format": "plain text", "chars": len(text)}
    else:
        try:
            r = media._contained(got["bytes"], "html")
        except media.Refused as e:
            return {"medium": "web", "kind": "html", "state": media.NOT_READ, "host": got["host"], "text": None,
                    "facts": {}, "said": f"fetched, but its reader refused it: {e.reason}", "sha256": got["sha256"],
                    "bytes": len(got["bytes"]), "never_executed": True, "redirects_followed": 0}
        text, facts = r.get("text"), r["facts"]
    return {"medium": "web", "kind": kind or "text", "state": media.READ, "host": got["host"], "text": text,
            "facts": facts, "read_by": media.PLATFORM_READER, "not_read": ["scripts (never run)",
                                                                           "links (never followed)"],
            "said": f"fetched once from {got['host']} and read by {media.PLATFORM_READER}",
            "sha256": got["sha256"], "bytes": len(got["bytes"]), "never_executed": True, "redirects_followed": 0,
            "seconds": round(time.monotonic() - t0, 3)}
