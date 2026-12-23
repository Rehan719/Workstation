"""G96 (P16.17's server part, P16.18, P16.27's gate; FU-2372, FU-2373, FU-3033) - THE ONE GATE A MIGRATION PULL
LEAVES THROUGH, AND ITS SWITCH, OFF.

A PULL is the platform reading a customer's own system where it lives: a REST API, an SFTP folder, a PostgreSQL or
MySQL/MariaDB server (agentic_core/migration/sources/remote.py). The modules under agentic_core/migration/ never open a
connection, never read the process environment and never name a switch (the static guards of G08, G24 and G37); every
pull asks this gate, and only this gate opens anything.

THE SWITCH. MIGRATION_PULL_ENABLED is read here and only here (switch_on), at each call, false unless the machine says
exactly "true". It is a protected setting (docs/PROTECTED_PATHS.json) and one of contain.SWITCHES (never handed to a
contained process); no tracked file sets it; switching it on is the Owner's word (P16.27, OD-B3), never a round's or an
AI's. With it off EVERY pull is refused with OFF before anything is opened, the loopback included.

ADMISSION, IN THIS ORDER (admit(mandate_id, host) -> the host as checked, or Refused with a fixed sentence):
  1. the switch is off on this machine (OFF);
  2. no current mandate, or the mandate does not allow reading now (its own check, the expiry and revocation included);
  3. the host is not a plain host (no userinfo, no space, no path, no port, at most 253 characters);
  4. in a test, or in a contained process, a host that is not a loopback literal (127.0.0.1 or ::1, exactly as written)
     is refused (LOOPBACK_ONLY): a test never reaches past the machine;
  5. the host is not on the mandate's own list: the "hosts" each source of the mandate's current version names, made by
     its representative (a person), matched exactly (case aside). A host on no list is never opened.
Each refusal is one of the fixed sentences below and says nothing of what was asked: no address, no path, no value of
a record and no credential.

A REDIRECT IS FOLLOWED BY HAND (http_get): at most REDIRECTS_MOST, each Location read and admitted again from step 3
(the same mandate's list), never to another scheme than http or https and never with userinfo; one off the list is
refused (REDIRECT_OFF_LIST) and nothing is opened toward it. A credential is sent only to the host the pull began at.

CREDENTIALS ONLY BY NAME. A source names its credential by credential_ref, a name of the form
MIGRATION_SECRET_<NAME> (credential_name); the value is read from the machine's environment at the call (the
machine's secret store fills it at boot, never the tree), sent in one header to the first host only, and never kept,
logged, put in a record, an answer, a refusal or a bundle. A missing value refuses the pull (NO_CREDENTIAL) and says
the name only.

THE DRIVERS. HTTP is the standard library's http.client (no added library). SFTP and the PostgreSQL and MySQL/MariaDB
drivers are libraries the product's lock never holds (P16.17 clause 3: the product's lock is byte-identical): each
would run in its own environment behind agentic_core/lab/ext_runner.py, and no such environment is registered in this
tree, so sftp_session() and sql_session() refuse after admission (NO_DRIVER) until one is (FU-3042). A test registers a
stand-in (install_driver) that is reached only after admission, exactly where a driver would be.

Nothing here sets a switch, calls a model, writes a file or keeps what it read."""
from __future__ import annotations

import http.client
import json
import os
import re
import ssl
import urllib.parse
from typing import Any, Callable, Dict, List, Optional, Tuple

SETTING = "MIGRATION_PULL_ENABLED"
LOOPBACK_LITERALS = ("127.0.0.1", "::1")
REDIRECTS_MOST = 3
BODY_MOST = 4 * 1024 * 1024
TIMEOUT_S = 20.0
CREDENTIAL = re.compile(r"^MIGRATION_SECRET_[A-Z0-9_]{1,40}\Z")
_HOST = re.compile(r"^(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}"
                   r"[A-Za-z0-9])?)*|[0-9a-fA-F:.]{2,45})\Z")
DIALECTS = ("postgresql", "mysql")
KINDS = ("sftp",) + DIALECTS

#  the fixed sentences: each refusal says one of these, and nothing of what was asked
OFF = ("a pull from a source's own system is off on this machine (MIGRATION_PULL_ENABLED; switching it on is the "
       "Owner's word, P16.27): nothing was opened")
NO_MANDATE = "no current mandate allows this pull: nothing was opened"
NOT_A_HOST = "the source does not name a plain host: nothing was opened"
LOOPBACK_ONLY = ("a host that is not a loopback literal (127.0.0.1 or ::1) is refused in a test and in a contained "
                 "process: nothing was opened")
OFF_LIST = "the host is not on the mandate's own list of hosts: nothing was opened"
REDIRECT_OFF_LIST = "the source redirected to a host not on the mandate's list, so the redirect was not followed"
REDIRECT_SCHEME = "the source redirected to another kind of address, so the redirect was not followed"
REDIRECTS_TOO_MANY = f"the source redirected more than {REDIRECTS_MOST} times, so the pull stopped"
NOT_HTTP = "a REST source names an http or https address with no user part"
NO_CREDENTIAL = "the credential {name} is not set on this machine, so nothing was sent"
BAD_CREDENTIAL_NAME = "a credential is named only, as MIGRATION_SECRET_<NAME>"
NO_DRIVER = ("the {kind} driver runs only in its own environment behind the worker runner, and none is registered on "
             "this machine (FU-3042): nothing was opened")
TOO_BIG = f"the answer was larger than {BODY_MOST:,} bytes, so it was cut and refused"
UNREACHABLE = "the source could not be reached ({what})"


class Refused(ValueError):
    """Nothing was opened, or what was opened was closed; the message is a fixed sentence."""

    def __init__(self, why: str, status: int = 403):
        super().__init__(why)
        self.status = status


# ── the switch and the host ─────────────────────────────────────────────────────────────────────────────────────

def switch_on() -> bool:
    """MIGRATION_PULL_ENABLED, read at each call: on only when the machine says exactly "true"."""
    return os.environ.get(SETTING) == "true"


def _loopback_only() -> bool:
    """In a test (pytest names the test it runs) or in a contained process, only a loopback literal is opened."""
    return bool(os.environ.get("PYTEST_CURRENT_TEST")) or bool(os.environ.get("WS_CONTAINED"))


def is_loopback(host: Any) -> bool:
    return isinstance(host, str) and host in LOOPBACK_LITERALS


def mandate_hosts(mandate_id: Any) -> List[str]:
    """The hosts the mandate's current version names: each source's "hosts" (a person's own list)."""
    from agentic_core.migration import mandate as M
    try:
        rec = M.current(mandate_id) if M.valid_id(mandate_id) else None
    except Exception:                                   # noqa: BLE001 - a record not read whole admits nothing
        return []
    if not rec or not rec.get("versions"):
        return []
    out: List[str] = []
    for s in (rec["versions"][-1].get("doc") or {}).get("sources") or []:
        hosts = s.get("hosts") if isinstance(s, dict) else None
        for h in hosts if isinstance(hosts, list) else []:
            if isinstance(h, str) and h:
                out.append(h.lower())
    return out


def admit(mandate_id: Any, host: Any) -> str:
    """The host, admitted for this mandate's pull, or Refused (the order of the module's docstring)."""
    if not switch_on():
        raise Refused(OFF)
    from agentic_core.migration import mandate as M
    try:
        ok = M.valid_id(mandate_id) and M.current(mandate_id) is not None and M.check(mandate_id, "read")["allowed"]
    except Exception:                                   # noqa: BLE001
        ok = False
    if not ok:
        raise Refused(NO_MANDATE)
    return _admit_host(mandate_id, host)


def _admit_host(mandate_id: Any, host: Any) -> str:
    if not isinstance(host, str) or not host or len(host) > 253 or not _HOST.match(host):
        raise Refused(NOT_A_HOST)
    if _loopback_only() and not is_loopback(host):
        raise Refused(LOOPBACK_ONLY)
    if host.lower() not in mandate_hosts(mandate_id):
        raise Refused(OFF_LIST)
    return host


# ── credentials, by name only ───────────────────────────────────────────────────────────────────────────────────

def credential_name(ref: Any) -> Optional[str]:
    """A source's credential_ref checked as a name (None: the source takes none)."""
    if ref is None:
        return None
    if not isinstance(ref, str) or not CREDENTIAL.match(ref):
        raise Refused(BAD_CREDENTIAL_NAME, 422)
    return ref


def _credential(ref: Optional[str]) -> Optional[str]:
    """The value of a named credential, read at the call; never kept by the caller."""
    name = credential_name(ref)
    if name is None:
        return None
    v = os.environ.get(name)
    if not v:
        raise Refused(NO_CREDENTIAL.format(name=name))
    return v


# ── HTTP: one GET, redirects by hand ────────────────────────────────────────────────────────────────────────────

def _split(url: Any) -> Tuple[str, str, Optional[int], str]:
    if not isinstance(url, str) or len(url) > 2048 or any(c in url for c in "\r\n\t "):
        raise Refused(NOT_HTTP, 422)
    try:
        u = urllib.parse.urlsplit(url)
        port = u.port
    except ValueError:
        raise Refused(NOT_HTTP, 422) from None
    if u.scheme not in ("http", "https") or u.username is not None or u.password is not None or "@" in u.netloc \
            or not u.hostname:
        raise Refused(NOT_HTTP, 422)
    path = u.path or "/"
    if u.query:
        path += "?" + u.query
    return u.scheme, u.hostname, port, path


def _connection(scheme: str, host: str, port: Optional[int]) -> http.client.HTTPConnection:
    if scheme == "https":
        return http.client.HTTPSConnection(host, port, timeout=TIMEOUT_S, context=ssl.create_default_context())
    return http.client.HTTPConnection(host, port, timeout=TIMEOUT_S)


def http_get(mandate_id: Any, url: Any, *, credential_ref: Optional[str] = None,
             header: str = "Authorization", prefix: str = "Bearer ") -> Dict[str, Any]:
    """One GET of a REST source's page, admitted first, redirects followed by hand (each admitted again). Returns
    {status, body (bytes), url (the address answered)}. A credential goes only to the host the pull began at."""
    scheme, host, port, path = _split(url)
    admit(mandate_id, host)
    first = (scheme, host.lower(), port)
    secret = _credential(credential_ref)
    here = url
    for hop in range(REDIRECTS_MOST + 1):
        headers = {"Accept": "application/json", "User-Agent": "workstation-migration-pull"}
        if secret is not None and (scheme, host.lower(), port) == first:
            headers[header] = prefix + secret
        con = _connection(scheme, host, port)
        try:
            try:
                con.request("GET", path, headers=headers)
                resp = con.getresponse()
            except (OSError, http.client.HTTPException) as e:
                raise Refused(UNREACHABLE.format(what=type(e).__name__), 502) from None
            status = resp.status
            if status in (301, 302, 303, 307, 308):
                loc = resp.getheader("Location") or ""
                resp.read(64 * 1024)
                if hop >= REDIRECTS_MOST:
                    raise Refused(REDIRECTS_TOO_MANY, 502)
                nxt = urllib.parse.urljoin(here, loc)
                try:
                    scheme, nhost, port, path = _split(nxt)
                except Refused:
                    raise Refused(REDIRECT_SCHEME, 502) from None
                try:
                    _admit_host(mandate_id, nhost)
                except Refused:
                    raise Refused(REDIRECT_OFF_LIST, 502) from None
                host, here = nhost, nxt
                continue
            body = resp.read(BODY_MOST + 1)
            if len(body) > BODY_MOST:
                raise Refused(TOO_BIG, 502)
            return {"status": status, "body": body, "url": here}
        finally:
            con.close()
    raise Refused(REDIRECTS_TOO_MANY, 502)


def next_url(here: str, nxt: str) -> str:
    """A next page's address joined to the page that named it (admitted again by http_get: off the list is
    refused)."""
    return urllib.parse.urljoin(here, nxt)


def get_json(mandate_id: Any, url: Any, *, credential_ref: Optional[str] = None) -> Tuple[Any, str]:
    """http_get, the answer read as JSON (an answer that is not 200 or not JSON is refused by its status only)."""
    got = http_get(mandate_id, url, credential_ref=credential_ref)
    if got["status"] != 200:
        raise Refused(f"the source answered HTTP {int(got['status'])}", 502)
    try:
        return json.loads(got["body"].decode("utf-8")), got["url"]
    except (UnicodeDecodeError, ValueError):
        raise Refused("the source's answer could not be read as JSON", 502) from None


# ── SFTP and the SQL servers: drivers in their own environments, none registered ────────────────────────────────

_DRIVERS: Dict[str, Callable[..., Any]] = {}


def install_driver(kind: str, factory: Optional[Callable[..., Any]]) -> None:
    """Register (or with None remove) the driver of one kind. Only the worker runner's adapter (none yet) or a test's
    stand-in is registered; the factory is reached only after admission."""
    if kind not in KINDS:
        raise Refused("not a driver kind", 422)
    if factory is None:
        _DRIVERS.pop(kind, None)
    else:
        _DRIVERS[kind] = factory


def _driver(kind: str, mandate_id: Any, host: Any, port: Any, credential_ref: Any, **extra: Any) -> Any:
    admit(mandate_id, host)
    if not (port is None or (isinstance(port, int) and not isinstance(port, bool) and 0 < port < 65536)):
        raise Refused("a port is a whole number from 1 to 65535", 422)
    secret = _credential(credential_ref)
    factory = _DRIVERS.get(kind)
    if factory is None:
        raise Refused(NO_DRIVER.format(kind=kind), 503)
    try:
        return factory(host=host, port=port, secret=secret, **extra)
    except Refused:
        raise
    except Exception as e:                              # noqa: BLE001 - said by its class only, never its text
        raise Refused(UNREACHABLE.format(what=type(e).__name__), 502) from None


def sftp_session(mandate_id: Any, host: Any, port: Any = 22, credential_ref: Any = None) -> Any:
    """An SFTP session (listdir, stat, read) for the source's host, admitted first."""
    return _driver("sftp", mandate_id, host, port, credential_ref)


def sql_session(mandate_id: Any, dialect: Any, host: Any, port: Any, database: Any, credential_ref: Any = None) -> Any:
    """A SQL server session (execute(sql, params) -> rows; close()), admitted first."""
    if dialect not in DIALECTS:
        raise Refused("a SQL server source is postgresql or mysql", 422)
    if not isinstance(database, str) or not re.match(r"^[A-Za-z0-9_]{1,63}\Z", database):
        raise Refused("a database is named by letters, digits and underscores", 422)
    return _driver(dialect, mandate_id, host, port, credential_ref, database=database)
