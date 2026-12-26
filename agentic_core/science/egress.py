"""W2304 (merged round SC03, P10.5 clauses 1-6) - THE ONE GATE AN OUTSIDE SCHOLARLY REQUEST LEAVES THROUGH.

Retrieval of published records (Crossref, Europe PMC, and the providers the Owner adds) is not a model and is not
AI_ALLOW_EXTERNAL: it is the platform's one non-model outbound path, behind its own setting, SCHOLARLY_RETRIEVAL, read
here and only here (retrieval_on), at each call, false unless the machine says exactly "true". The setting is the
Owner's, set on the machine (docs/DEPLOYMENT.md); no tracked file sets it. A key or an allowed host is never admission.

ADMISSION, IN THIS ORDER (admitted(provider) -> (bool, the fixed sentence of the first that fails)):
  1. the setting is off on this machine;
  2. the provider has no row: a "retrieval, not a model" row of docs/PERMITTED_USE.json (W2001, read whole and strictly
     by agentic_core/ai/use_register.py) and its operating row of docs/SCHOLARLY_PROVIDERS.json;
  3. the Owner's dated decision is not in the PERMITTED_USE row (admission true with admission_decision {by "the
     Owner", on a date}: use_register refuses the file otherwise);
  4. the terms row the PERMITTED_USE row names (docs/SOURCES.json, its id in the row's terms as sources_row) is not
     current (status current, read within the register's review_days) or permits nothing, or the operating row's base
     host is not one of that row's hosts;
  5. the provider's circuit is open;
  6. the day's cap of requests (the operating row's platform_daily) is reached.
SCHOLARLY_PROVIDERS.json holds operating figures only (its base address, operations, rates, caps, timeouts, the size
cap, the circuit's figures, whether an abstract may be stored, full text), keyed by the PERMITTED_USE row's id; it never
holds terms or admission (the consolidation of 4 Dec, section h).

request(provider, operation, params, priority, user=..., principal=...) IS THE ONLY FUNCTION THAT SENDS. Before
anything is sent: admission (above); the hold (the holds register's row "scholarly retrieval and the Science Discover
and Verify tabs", asked with holds.is_open for the person on the call, or, for a scheduled request, the job's principal
(N04) - a scheduled request with no principal is refused); the class of what is sent, declared and checked by
agentic_core/ai/data_class.py's preflight (a query is a person's words: person_entered; undeclared or a class kept on
the platform is not sent); the operation and every parameter checked against the operating row (each parameter's kind:
a text from an allowlist of characters, an integer in its range, a DOI, a PMCID, a cursor, one word of a list; never
"://", "@", a line end, a host or an address, and never a URL from a caller); full text only where the row says so and
the request asks. The address is the row's base and the operation's path template, each part checked and quoted.
Sent with httpx: connect, read (per chunk) and total time limits; redirects followed by hand, only to the row's own
hosts over https; the body streamed and decoded (gzip included), cut and refused past the row's size cap.
REVIEW 1 (2026-12-06): the setting is the exact word "true"; a query the platform's one rule keeps (care or health, a
child, the person's legal matter, religious content: data_class.why_kept) is refused with KEPT_TOPIC whatever class is
declared; a host is a DNS name (no address literal, no single label); the host is resolved once and every address must
be public, and the connection is pinned to it (TLS still checked against the name); no proxy, netrc or certificate
path is read from the environment (trust_env False); a redirect is read by httpx's own parser, with no userinfo of any
kind; gzip is inflated here with the cap applied as it is produced, and any other encoding is refused; httpx's own
request log (which carries the whole address, the query with it) is silenced while this module sends. A key, where a
row needs one (auth key_from_secret), is read from the environment at the call (the machine's secret store fills it at
boot, never the tree), sent in a header to the row's hosts only, never logged and never in an answer; an exception is
said by its class only, so no address or key reaches a message.

RATES. A token bucket per provider in this process (platform_rps), interactive requests before scheduled ones (a
scheduled request waits while an interactive one is waiting); a request that would wait longer than the row's
max_wait_s is refused, never queued without end. A 429 or 503 sets the bucket's next time to its Retry-After (bounded by
the row's retry_after_max_s) and counts as a failure. The daily count is kept in data/science/egress_counts.json (counts
only: provider, day, number; read strictly under its store_lock: a file that cannot be read whole sends nothing).
THE CIRCUIT per provider is the platform's circuit breaker (agentic_core/organism/self_healing.py's SelfHealingSystem),
one instance per provider with the row's figures, not the heartbeat's: its state is in this process's memory and a
restart closes it (the status says so).

LOG. Each request and each refusal is a fact in the UEG: provider, operation, outcome, HTTP status, bytes, duration and
priority; never the query, a parameter, an address or a key (the person's own manifest keeps the query).
"""
from __future__ import annotations

import datetime
import ipaddress
import json
import logging
import os
import pathlib
import re
import socket
import threading
import time
import unicodedata
import urllib.parse
import zlib
from contextlib import closing as _closing
from typing import Any, Dict, Optional, Tuple

import httpx

ROOT = pathlib.Path(__file__).resolve().parents[2]
PROVIDERS = ROOT / "docs" / "SCHOLARLY_PROVIDERS.json"
SOURCES = ROOT / "docs" / "SOURCES.json"
SETTING = "SCHOLARLY_RETRIEVAL"
HOLD_WHAT = "scholarly retrieval and the Science Discover and Verify tabs"
HOLD_ID = "H46"               # written by w2304's part 2: the next free id at apply time, the row found by HOLD_WHAT
PRIORITIES = ("interactive", "scheduled")
RETRIEVAL_TYPE = "retrieval, not a model"

#  the fixed sentences: each refusal says one of these, and nothing of what was asked
OFF = "retrieval is off on this machine"
NO_ROW = "no provider of that name is listed for retrieval"
NO_DECISION = "the Owner has not decided on this provider: it is not admitted"
REGISTERS_UNREAD = "the permitted-use registers could not be read whole, so no provider is admitted"
TERMS_NOT_CURRENT = "the provider's terms are not read as current, or permit nothing: it is not admitted"
HOST_OUTSIDE = "the provider's address is not one of the hosts its terms row names: it is not admitted"
CIRCUIT_OPEN = "the provider failed repeatedly and is resting (its circuit is open): nothing is sent"
DAILY_CAP = "the day's cap of requests to this provider is reached: nothing more is sent today"
OP_DAILY_CAP = ("the day's cap of this operation of the source is reached (or it declares none): nothing more is sent "
                "today")
COUNTS_UNREAD = "the request counts could not be read whole, so nothing is sent"
HELD = "built, held from the public, ON for review-access accounts"
NO_PRINCIPAL = "a scheduled request names no principal, so nothing is sent"
NO_OPERATION = "that operation is not one this provider's row lists"
BAD_PARAM = "a parameter was refused: {why}"
FULL_TEXT_NO = "full text is not fetched: {why}"
NO_KEY = "the provider's key is not set on this machine, so nothing is sent"
WAIT_TOO_LONG = "the platform's own rate for this provider would make this request wait too long: nothing is sent"
CUT = "the answer was larger than the provider's size cap, so it was cut and refused"
TOO_SLOW = "the answer took longer than the provider's time limit, so it was refused"
REDIRECT_REFUSED = "the provider redirected outside its own hosts, so the redirect was not followed"
NOT_JSON = "the provider's answer could not be read as JSON"
UNAVAILABLE = "the provider could not be reached ({what})"
RATE_LIMITED = "the provider asked for a pause (HTTP {status}); the next request waits {wait} seconds"
#  review 1 (2026-12-06): the one rule's screens (agentic_core/ai/data_class.py why_kept) keep a query in; an address
#  that is not public is never connected to; an encoding this gate does not decode itself is refused
KEPT_TOPIC = ("the search names care or health, a child, a legal matter or a religious question, which this platform "
              "does not send to an outside service: nothing was sent")
NOT_PUBLIC = "the provider's host did not resolve to public internet addresses only, so nothing was sent"
ENCODING = "the provider's answer was in an encoding this gate does not read, so it was refused"
STATUS_ON_RESTART = ("the circuits and the per-second bucket are kept in this process's memory: a restart closes every "
                     "circuit; the daily counts, the time of each provider's last request and any pause a provider asked "
                     "for are kept on the data disk, so a restart neither refills a bucket past the platform's rate nor "
                     "ends a pause early (review 2)")

_LOCK = threading.Lock()
_COND = threading.Condition(_LOCK)
_BUCKETS: Dict[str, Dict[str, float]] = {}
_WAITING = {"interactive": 0}
_CIRCUITS: Dict[str, Any] = {}
_TRANSPORT: Optional[httpx.BaseTransport] = None    # None: httpx's own (tests put a MockTransport here)
_clock = time.monotonic
_sleep = time.sleep
_wall = time.time                                   # review 2: the persisted pace is in wall-clock seconds


#  G65 (FU-1188's source record of 2026-12-18; P6.6 clause 5) - THE SOURCE-FETCH LANE. A source the platform keeps a
#  SELECTION of (a stored copy of named entries, by reference) is fetched through this same gate, in a lane of its own:
#  its operating row says "lane": "source_fetch"; its own setting, SOURCE_FETCH, is read here and only here, at each
#  call, false unless the machine says exactly "true" (no tracked file sets it); its rows are never admitted by the
#  scholarly lane (request) nor a scholarly row by this one (fetch_source). fetch_source sends NO person's words: every
#  parameter is a whole number or one word of a list, never text, so the one rule's screens have nothing to read.
SCHOLARLY_LANE = "scholarly"
SOURCE_LANE = "source_fetch"
SOURCE_SETTING = "SOURCE_FETCH"
SOURCE_OFF = "source fetching is off on this machine"
SOURCE_PARAMS_ONLY = "a source fetch sends only whole numbers and words of a list, never text"
SOURCE_LEARNER = "a source is never fetched at a learner's request or in a learner-facing process"
SOURCE_DATA_CLASS = "platform_metadata"


class Refusal(Exception):
    """A request not sent (or an answer refused), with its fixed sentence and kind."""

    def __init__(self, kind: str, said: str):
        super().__init__(said)
        self.kind, self.said = kind, said


# ── the setting ───────────────────────────────────────────────────────────────────────────────────────────────────
def retrieval_on() -> bool:
    """The Owner's setting, read at each call: True only for the exact word "true" - lower case, nothing around it, as
    deploy/gcp/startup.sh passes it (review 1, 2026-12-06: "TRUE", "True " or " true" leave it off; fail closed)."""
    return os.environ.get(SETTING) == "true"


def source_fetch_on() -> bool:
    """G65 - the Owner's setting for the source-fetch lane, read at each call: True only for the exact word "true"."""
    return os.environ.get(SOURCE_SETTING) == "true"


def lane_of(op_row: Any) -> str:
    """The operating row's lane: "source_fetch" where it says so, the scholarly lane otherwise."""
    return SOURCE_LANE if isinstance(op_row, dict) and op_row.get("lane") == SOURCE_LANE else SCHOLARLY_LANE


# ── the rows ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _strict(path: pathlib.Path) -> Any:
    from agentic_core.ai.use_register import _no_constant, _strict_object
    return json.loads(path.read_bytes().decode("utf-8"), object_pairs_hook=_strict_object, parse_constant=_no_constant)


def operating_rows() -> Dict[str, Dict[str, Any]]:
    """docs/SCHOLARLY_PROVIDERS.json's rows by id (raises when it cannot be read whole)."""
    d = _strict(PROVIDERS)
    rows = d.get("rows") if isinstance(d, dict) else None
    if not isinstance(rows, list) or not all(isinstance(r, dict) and isinstance(r.get("id"), str) for r in rows):
        raise ValueError("SCHOLARLY_PROVIDERS.json has no rows")
    out = {r["id"]: r for r in rows}
    if len(out) != len(rows):
        raise ValueError("SCHOLARLY_PROVIDERS.json gives an id twice")
    return out


def _use_row(provider: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """(the PERMITTED_USE row, None) or (None, why)."""
    from agentic_core.ai import use_register
    reg = use_register.registers()
    if not reg.get("ok"):
        return None, REGISTERS_UNREAD
    row = reg["uses"]["rows"].get(provider)
    if not isinstance(row, dict) or row.get("type") != RETRIEVAL_TYPE:
        return None, NO_ROW
    return row, None


def sources_row_id(use_row: Dict[str, Any]) -> Optional[str]:
    """The SOURCES.json row the PERMITTED_USE row's terms name (sources_row), when exactly one is named."""
    named = {t.get("sources_row") for t in use_row.get("terms") or [] if isinstance(t, dict) and t.get("sources_row")}
    return next(iter(named)) if len(named) == 1 else None


def decided(use_row: Dict[str, Any]) -> bool:
    dec = use_row.get("admission_decision")
    if not (use_row.get("admission") is True and isinstance(dec, dict) and dec.get("by") == "the Owner"
            and isinstance(dec.get("on"), str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", dec["on"])):
        return False
    try:                                    # review 1: a decision dated after today is not one yet
        return datetime.date.fromisoformat(dec["on"]) <= datetime.date.today()
    except ValueError:
        return False


def terms_current(srow: Optional[Dict[str, Any]], review_days: int, today: Optional[datetime.date] = None) -> bool:
    if not isinstance(srow, dict) or srow.get("status") != "current":
        return False
    permits = srow.get("permits")
    if not isinstance(permits, list) or not [p for p in permits if isinstance(p, str) and p.strip()]:
        return False
    try:
        age = ((today or datetime.date.today()) - datetime.date.fromisoformat(str(srow.get("read_on")))).days
    except ValueError:
        return False
    return 0 <= age <= review_days


#  review 1 (2026-12-06) - a host is a DNS name of ASCII labels ending in a word: never an address literal (IPv4, IPv6),
#  never a single label ("localhost"), never a trailing dot. A row edited by hand to name one admits and reaches nothing.
_DNS_NAME = re.compile(r"(?=.{4,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}")


def dns_name(host: Any) -> Optional[str]:
    h = str(host or "")
    return h if h.isascii() and _DNS_NAME.fullmatch(h) else None


def base_host(op_row: Dict[str, Any]) -> Optional[str]:
    raw = str(op_row.get("base") or "")
    u = urllib.parse.urlsplit(raw)
    if (u.scheme != "https" or not u.hostname or u.port or u.path not in ("", "/") or u.query or u.fragment
            or "@" in u.netloc or u.netloc != u.hostname):
        return None
    return dns_name(u.hostname)


def _terms(use_row: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], int]:
    d = _strict(SOURCES)
    rid = sources_row_id(use_row)
    srow = next((r for r in d.get("rows") or [] if isinstance(r, dict) and r.get("id") == rid), None) if rid else None
    return srow, int(d.get("review_days") or 90)


#  G152 (FU-3013, the Owner's reading sitting of 26 Dec 2026) - WHAT A TERMS ROW PERMITS IS READ BY ITS WORDS. The two
#  rows' permits are written no wider than the providers' own quoted words, and neither permits an abstract or a full
#  text: an abstract in an answer is dropped in request(), before any caller sees it, unless the row permits it in these
#  words; a full text is not asked for unless the row permits it. Whether a provider's METADATA may be kept is
#  permits_keeping's "metadata" (Crossref: yes; Europe PMC: no, a question for the provider or a professional).
PERMIT_ABSTRACT = "show an abstract to the person who asked"
PERMIT_FULL_TEXT = "fetch an open-access article's full text under its own licence"
KEEP_METADATA = "metadata"
ABSTRACT_KEYS = ("abstract", "abstractText")
ABSTRACT_DROPPED = {"dropped": "an abstract was in the answer; this provider's terms row does not permit it here"}


def permits(provider: Any, words: str) -> bool:
    """Whether the provider's terms row (docs/SOURCES.json) lists WORDS among what it permits. Not read whole: no."""
    try:
        use, _why = _use_row(provider)
        srow = _terms(use)[0] if use else None
        return isinstance(srow, dict) and words in (srow.get("permits") or [])
    except Exception:                           # noqa: BLE001 - a register not read whole permits nothing
        return False


def metadata_may_be_kept(provider: Any) -> bool:
    """Whether a record's bibliographic metadata may be kept on the data disk: the Owner's dated decision, and the terms
    row listing KEEP_METADATA in permits_keeping. The row's age is not asked here (admitted() asked it before the
    request that brought the record). Not read whole: no."""
    try:
        use, _why = _use_row(provider)
        srow = _terms(use)[0] if use and decided(use) else None
        return isinstance(srow, dict) and KEEP_METADATA in (srow.get("permits_keeping") or [])
    except Exception:                           # noqa: BLE001
        return False


def without_abstracts(data: Any) -> Any:
    """The answer with every abstract taken out, ABSTRACT_DROPPED left where one was (so "it has one" is still known)."""
    if isinstance(data, dict):
        return {k: (dict(ABSTRACT_DROPPED) if k in ABSTRACT_KEYS and v not in (None, "") else without_abstracts(v))
                for k, v in data.items()}
    if isinstance(data, list):
        return [without_abstracts(v) for v in data]
    return data


KEEPABLE = ("abstract", "full_text")


def may_keep(provider: Any, kind: Any) -> bool:
    """Review 2 - whether text of KIND ("abstract" or "full_text") a provider returned may be KEPT on the data disk (the
    evidence store's span text). Showing it to the person who asked needs neither of these; keeping it needs both:
    the operating row allows it (abstract_may_be_stored true; full_text oa_licensed_only) AND the provider's terms row
    (docs/SOURCES.json, the one its PERMITTED_USE row names) is read, current, permits something and lists KIND in its
    permits_keeping, with the Owner's dated decision in the PERMITTED_USE row. Anything not read whole keeps nothing.
    As shipped neither terms row lists either kind (G152: Crossref's lists its metadata only, Europe PMC's nothing), so
    no abstract and no full text is kept."""
    if kind not in KEEPABLE or not isinstance(provider, str):
        return False
    try:
        op = operating_rows().get(provider) or {}
        if kind == "abstract" and op.get("abstract_may_be_stored") is not True:
            return False
        if kind == "full_text" and op.get("full_text") != "oa_licensed_only":
            return False
        use, _why = _use_row(provider)
        if use is None or not decided(use):
            return False
        srow, review_days = _terms(use)
        if srow is None or not terms_current(srow, review_days):
            return False
        keeps = srow.get("permits_keeping")
        return isinstance(keeps, list) and kind in keeps
    except Exception:                           # noqa: BLE001 - a register not read whole keeps nothing
        return False


# ── the circuit (the platform's breaker, one instance per provider with the row's figures) ───────────────────────────
def _breaker(provider: str, op_row: Dict[str, Any]):
    from agentic_core.organism.self_healing import SelfHealingSystem
    c = op_row.get("circuit") or {}
    figures = (int(c.get("failures") or 3), float(c.get("window_s") or 120), float(c.get("cooldown_s") or 300))
    with _LOCK:
        held = _CIRCUITS.get(provider)
        if held is None or held[0] != figures:
            held = (figures, SelfHealingSystem(failure_threshold=figures[0], window_seconds=figures[1],
                                               recovery_timeout=figures[2]))
            _CIRCUITS[provider] = held
        return held[1]


def circuit_state(provider: str) -> str:
    """The circuit's state as read, without admitting a probe: closed, open, or half_open."""
    held = _CIRCUITS.get(provider)
    if held is None:
        return "closed"
    sh = held[1]
    with sh._lock:
        c = sh._circuits.get(f"scholarly:{provider}")
        return "closed" if c is None else c.state.lower()


# ── the daily counts (counts only) ────────────────────────────────────────────────────────────────────────────────
def counts_path() -> pathlib.Path:
    from agentic_core.config import data_path
    return data_path("science/egress_counts.json")


def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def _read_counts() -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    d = read_json_strict(counts_path(), {"days": {}}, dict)
    pace = d.setdefault("pace", {})
    if not isinstance(d.get("days"), dict) or not all(
            isinstance(v, dict) and all(isinstance(n, int) and n >= 0 for n in v.values()) for v in d["days"].values()) \
            or set(d) != {"days", "pace"} or not isinstance(pace, dict) or not all(
            isinstance(v, dict) and set(v) <= {"last_sent", "not_before"} and all(
                isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x < 1e11 for x in v.values())
            for v in pace.values()):
        from agentic_core.config import StoreUnavailable
        raise StoreUnavailable(counts_path(), "not a record of counts")
    return d


def count_today(provider: str) -> int:
    return int(_read_counts()["days"].get(_today(), {}).get(provider, 0))


def _take_count(provider: str, cap: int) -> bool:
    """One more request today, under the store's lock; False when the cap is reached (nothing written). Review 2: the
    time of the request is kept beside the count (the pace a restarted process starts from)."""
    from agentic_core.config import atomic_write_json, store_lock
    path = counts_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(path):
        d = _read_counts()
        day = d["days"].setdefault(_today(), {})
        if int(day.get(provider, 0)) >= cap:
            return False
        day[provider] = int(day.get(provider, 0)) + 1
        d["pace"].setdefault(provider, {})["last_sent"] = float(_wall())
        for old in sorted(d["days"])[:-7]:                 # a week of days is kept, counts only
            del d["days"][old]
        atomic_write_json(path, d)
    return True


# ── admission ─────────────────────────────────────────────────────────────────────────────────────────────────────
def admitted(provider: Any, lane: str = SCHOLARLY_LANE) -> Tuple[bool, str]:
    """(True, "admitted") or (False, the fixed sentence of the first reason, in the module's order). G65: `lane` is the
    row's lane (its operating row's "lane"; none is the scholarly lane): the scholarly lane needs SCHOLARLY_RETRIEVAL,
    the source-fetch lane needs SOURCE_FETCH, and a row is admitted only in its own lane."""
    if not (retrieval_on() if lane == SCHOLARLY_LANE else lane == SOURCE_LANE and source_fetch_on()):
        return False, OFF if lane == SCHOLARLY_LANE else SOURCE_OFF
    if not isinstance(provider, str) or not re.fullmatch(r"[a-z0-9_]{1,64}", provider):
        return False, NO_ROW
    use, why = _use_row(provider)
    if use is None:
        return False, why
    try:
        op = operating_rows().get(provider)
    except (OSError, ValueError, UnicodeDecodeError):
        return False, REGISTERS_UNREAD
    if op is None or lane_of(op) != lane:
        return False, NO_ROW
    if not decided(use):
        return False, NO_DECISION
    try:
        srow, review_days = _terms(use)
    except (OSError, ValueError, UnicodeDecodeError):
        return False, REGISTERS_UNREAD
    if not terms_current(srow, review_days):
        return False, TERMS_NOT_CURRENT
    host = base_host(op)
    if host is None or host not in [dns_name(str(h).lower()) for h in srow.get("hosts") or []]:
        return False, HOST_OUTSIDE
    if circuit_state(provider) == "open":
        held = _CIRCUITS.get(provider)
        sh = held[1]
        with sh._lock:
            c = sh._circuits.get(f"scholarly:{provider}")
            resting = c is not None and time.monotonic() - c.last_failure <= sh._recovery
        if resting:
            return False, CIRCUIT_OPEN
    try:
        if count_today(provider) >= int((op.get("rate_limit") or {}).get("platform_daily") or 0):
            return False, DAILY_CAP
    except Exception:                           # noqa: BLE001 - StoreUnavailable and any unreadable count
        return False, COUNTS_UNREAD
    return True, "admitted"


def _hosts(provider: str) -> list:
    use, _ = _use_row(provider)
    srow, _ = _terms(use) if use else (None, 0)
    return [h for h in (dns_name(str(x).lower()) for x in (srow or {}).get("hosts") or []) if h]


# ── the parameters ────────────────────────────────────────────────────────────────────────────────────────────────
_TEXT_OK = re.compile(r"[\w \-.,'\"()?*+]+", re.UNICODE)
_HOSTLIKE = re.compile(r"(?i)(?<![\w-])[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:[a-z]{2,24})(?![\w-])")
_DOI_OK = re.compile(r"10\.\d{4,9}/[A-Za-z0-9\-._;()/:<>\[\]]{1,200}")


def _param(kind: str, value: Any, name: str) -> str:
    """The value as it is sent, or BAD_PARAM. Every kind refuses a line end, "://", "@" and anything not plain."""
    if isinstance(value, bool) or value is None:
        raise Refusal("refused", BAD_PARAM.format(why=f"{name} has no value of its kind"))
    s = unicodedata.normalize("NFC", str(value))
    if any(c in s for c in "\r\n\t\x00@") or "://" in s or "%" in s or "\\" in s:
        raise Refusal("refused", BAD_PARAM.format(why=f"{name} carries a line end, an address or a character not taken"))
    if kind == "text":
        if not (1 <= len(s) <= 300) or not _TEXT_OK.fullmatch(s) or any(unicodedata.category(c) == "Cf" for c in s):
            raise Refusal("refused", BAD_PARAM.format(why=f"{name} is 1 to 300 letters, digits, spaces and plain marks"))
        #  review 2: a word that mixes look-alike alphabets (a Cyrillic or Greek letter inside a Latin word) is refused:
        #  it reads as one word to a provider and as none to the one rule's screens
        if mixed_script(s):
            raise Refusal("refused", BAD_PARAM.format(why=f"{name} mixes alphabets inside a word"))
        #  review 2: a provider's wildcard ("insul*", "insul?n") names a word no screen can read, so none is sent; a
        #  question mark is taken only as the last character of the text
        if "*" in s or "?" in s.rstrip("?"):
            raise Refusal("refused", BAD_PARAM.format(why=f"{name} carries a wildcard (* or ? inside the words)"))
        if _HOSTLIKE.search(s) or re.search(r"\d+\.\d+\.\d+\.\d+", s):
            raise Refusal("refused", BAD_PARAM.format(why=f"{name} names a host or an address"))
        return s
    if kind.startswith("int:"):
        #  G67 (FU-2884): "int:LO-HI+A|B" also takes the named ids A, B exactly as written (the source's entry "75a"),
        #  and nothing else beyond the range: no other suffix, case or padding
        rng, _plus, extra = kind[4:].partition("+")
        if extra and s in extra.split("|"):
            return s
        lo, hi = (int(x) for x in rng.split("-"))
        if not re.fullmatch(r"[0-9]{1,6}", s) or not lo <= int(s) <= hi:
            raise Refusal("refused", BAD_PARAM.format(why=f"{name} is a whole number from {lo} to {hi}" + (
                f" or one of {extra.replace('|', ', ')}" if extra else "")))
        return str(int(s))
    if kind == "doi":
        from agentic_core.science.evidence import Refused, normalise_doi
        if not s.isascii():
            raise Refusal("refused", BAD_PARAM.format(why=f"{name} is a DOI in plain ASCII (no look-alike letters)"))
        try:
            d = normalise_doi(s)
        except Refused:
            d = None
        if not d or not _DOI_OK.fullmatch(d) or ".." in d:
            raise Refusal("refused", BAD_PARAM.format(why=f"{name} is not a DOI"))
        return d
    if kind == "pmcid":
        if not re.fullmatch(r"PMC[0-9]{1,12}", s.upper()):
            raise Refusal("refused", BAD_PARAM.format(why=f"{name} is PMC and digits"))
        return s.upper()
    if kind == "cursor":
        if not re.fullmatch(r"[A-Za-z0-9+/=*_\-]{1,400}", s):
            raise Refusal("refused", BAD_PARAM.format(why=f"{name} is a provider's cursor"))
        return s
    if kind.startswith("enum:"):
        if s not in kind[5:].split("|"):
            raise Refusal("refused", BAD_PARAM.format(why=f"{name} is one of {kind[5:].replace('|', ', ')}"))
        return s
    raise Refusal("refused", BAD_PARAM.format(why=f"{name}'s kind is not one this gate checks"))


def build(op_row: Dict[str, Any], operation: str, params: Dict[str, Any]) -> Tuple[str, Dict[str, str], Dict[str, Any]]:
    """(the address, the query, the operation) from the row's base and the operation's template; every part checked."""
    ops = op_row.get("operations") or {}
    spec = ops.get(operation) if isinstance(ops, dict) else None
    if not isinstance(spec, dict):
        raise Refusal("refused", NO_OPERATION)
    if not isinstance(params, dict):
        raise Refusal("refused", BAD_PARAM.format(why="the parameters are a mapping of names to values"))
    path_kinds, query_kinds = spec.get("path_params") or {}, spec.get("query") or {}
    unknown = sorted(set(params) - set(path_kinds) - set(query_kinds))
    if unknown:
        raise Refusal("refused", BAD_PARAM.format(why="a parameter this operation does not take"))
    missing = [n for n in list(path_kinds) + list(spec.get("required") or []) if params.get(n) in (None, "")]
    if missing:
        raise Refusal("refused", BAD_PARAM.format(why="a parameter this operation needs is not given"))
    path = str(spec.get("path") or "")
    for name, kind in path_kinds.items():
        path = path.replace("{" + name + "}", urllib.parse.quote(_param(kind, params[name], name), safe=""))
    if "{" in path or not path.startswith("/") or "//" in path or ".." in path:
        raise Refusal("refused", NO_OPERATION)
    query = {str(k): str(v) for k, v in (spec.get("fixed") or {}).items()}
    for name, kind in query_kinds.items():
        if params.get(name) not in (None, ""):
            query[name] = _param(kind, params[name], name)
    base = base_host(op_row)
    if base is None:
        raise Refusal("refused", HOST_OUTSIDE)
    return f"https://{base}{path}", query, spec


# ── the bucket ────────────────────────────────────────────────────────────────────────────────────────────────────
def _wait_turn(provider: str, op_row: Dict[str, Any], priority: str) -> None:
    rl = op_row.get("rate_limit") or {}
    rate = max(0.01, float(rl.get("platform_rps") or 1))
    cap = max(1.0, rate)
    longest = float(op_row.get("max_wait_s") or 10)
    started = _clock()
    seed = None if provider in _BUCKETS else _seed(provider, rate, cap, float(op_row.get("retry_after_max_s") or 30))
    with _COND:
        if priority == "interactive":
            _WAITING["interactive"] += 1
        try:
            while True:
                now = _clock()
                b = _BUCKETS.setdefault(provider, seed or {"tokens": cap, "at": now, "not_before": 0.0})
                b["tokens"] = min(cap, b["tokens"] + (now - b["at"]) * rate)
                b["at"] = now
                ahead = priority == "scheduled" and _WAITING["interactive"] > 0
                need = max(b["not_before"] - now, 0.0 if b["tokens"] >= 1 else (1 - b["tokens"]) / rate)
                if not ahead and need <= 0:
                    b["tokens"] -= 1
                    return
                if now - started + max(need, 0.05) > longest:
                    raise Refusal("rate_limited", WAIT_TOO_LONG)
                _COND.release()
                try:
                    _sleep(max(need, 0.05))
                finally:
                    _COND.acquire()
        finally:
            if priority == "interactive":
                _WAITING["interactive"] -= 1
            _COND.notify_all()


def _pause(provider: str, seconds: float) -> None:
    with _LOCK:
        b = _BUCKETS.setdefault(provider, {"tokens": 0.0, "at": _clock(), "not_before": 0.0})
        b["not_before"] = max(b["not_before"], _clock() + seconds)
    #  review 2: the pause a provider asked for is kept on the data disk, so a restart does not end it early
    from agentic_core.config import atomic_write_json, store_lock
    path = counts_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(path):
        d = _read_counts()
        p = d["pace"].setdefault(provider, {})
        p["not_before"] = max(float(p.get("not_before") or 0.0), float(_wall()) + seconds)
        atomic_write_json(path, d)


def _seed(provider: str, rate: float, cap: float, bound: float = 30.0) -> Dict[str, float]:
    """Review 2 - a provider's bucket as this process first holds it, from the pace kept on the data disk: tokens only
    for the time since the last request sent (at the platform's rate, never above the cap), and any pause the provider
    asked for still running (never longer than the row's retry_after_max_s from now, so a wall clock set back does not
    hold a provider for days). A restart therefore never refills a bucket or ends a pause early. A counts file that
    cannot be read whole sends nothing (COUNTS_UNREAD)."""
    try:
        p = _read_counts()["pace"].get(provider) or {}
    except Exception:                           # noqa: BLE001 - StoreUnavailable and any unreadable count
        raise Refusal("refused", COUNTS_UNREAD) from None
    now, mono = float(_wall()), _clock()
    last = p.get("last_sent")
    tokens = cap if last is None else min(cap, max(0.0, (now - float(last)) * rate))
    return {"tokens": tokens, "at": mono,
            "not_before": mono + min(bound, max(0.0, float(p.get("not_before") or 0.0) - now))}


def _retry_after(resp: httpx.Response, bound: float) -> float:
    raw = str(resp.headers.get("retry-after") or "").strip()
    try:
        secs = float(raw) if re.fullmatch(r"\d{1,6}(\.\d+)?", raw) else 1.0
    except ValueError:
        secs = 1.0
    return max(0.0, min(secs, bound))


# ── the log (counts and kinds only) ───────────────────────────────────────────────────────────────────────────────
def _fact(provider: Any, operation: Any, outcome: str, priority: Any, status: Optional[int] = None, size: int = 0,
          ms: int = 0) -> None:
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "science.retrieval", "provider": str(provider)[:64], "operation": str(operation)[:64],
                         "outcome": outcome, "status": status, "bytes": int(size), "duration_ms": int(ms),
                         "priority": priority if priority in PRIORITIES else "unknown"})
    except Exception:                           # noqa: BLE001 - a fact not written never stops or sends anything
        pass


def _answer(ok: bool, kind: str, said: str, **more: Any) -> Dict[str, Any]:
    return {"ok": ok, "kind": kind, "said": said, **more}


# ── review 1 (2026-12-06): the one rule's screens, the addresses connected to, and httpx's own log ─────────────────
_LOOKALIKE_SCRIPTS = {"LATIN", "CYRILLIC", "GREEK", "ARMENIAN", "CHEROKEE", "COPTIC"}
#  the Greek letters that pass for Latin ones; a Greek letter science writes beside Latin ones ("μmol", "βcell") is not
_GREEK_LOOKALIKE = set("ΑΒΕΖΗΙΚΜΝΟΡΤΥΧαικνορτυχ")


def mixed_script(text: Any) -> bool:
    """Review 2 - whether any word of TEXT (letters between non-letters, read after NFKC) holds letters of two of the
    alphabets whose letters look alike (Latin, Cyrillic, Armenian, Cherokee, Coptic, and Greek's look-alike letters):
    "іnsulin" with a Cyrillic first letter is one; "μmol", "α-synuclein" (two words) and a word wholly in one alphabet
    are not."""
    s = unicodedata.normalize("NFKC", str(text))
    for word in re.findall(r"[^\W\d_]+", s):
        scripts = set()
        for c in word:
            try:
                first = unicodedata.name(c).split(" ", 1)[0]
            except ValueError:
                return True
            if first in _LOOKALIKE_SCRIPTS and (first != "GREEK" or c in _GREEK_LOOKALIKE):
                scripts.add(first)
        if len(scripts) > 1:
            return True
    return False


def screen_forms(texts: Any) -> list:
    """Review 2 - the forms of each text the one rule's screens read, so a spelling does not pass what the word would
    not: as given; NFKC and case-folded; with accents taken off; with every mark a space; with a mark inside a word
    taken out ("ins-ulin", "in.sulin"); and each word without a plural ending ("insulins", "diabetes" -> "diabete")."""
    out = []
    for raw in texts:
        t = str(raw)
        #  W2901 (MCP-A01): the two steps live in agentic_core/ai/data_class.py (kept_text_form is built from them);
        #  read back here unchanged in behaviour
        from agentic_core.ai import data_class as _dc2901
        f = _dc2901.folded_form(t)
        bare = _dc2901.marks_off(f)
        spaced = re.sub(r"[\W_]+", " ", bare).strip()
        joined = re.sub(r"(?<=\w)[-.'\u2019_/+](?=\w)", "", bare)
        words = spaced.split()
        one_s = " ".join(re.sub(r"(?<=\w{3})s$", "", w) for w in words)
        one_es = " ".join(re.sub(r"(?<=\w{3})es$", "", w) for w in words)
        for form in (t, f, bare, spaced, joined, one_s, one_es):
            if form and form not in out:
                out.append(form)
    return out


def topic_kept(texts: Any) -> bool:
    """Whether the platform's one rule (agentic_core/ai/data_class.py why_kept: the religious-content screen, a child or
    a children's stage of education, care and health material, the own-case legal screen) keeps any of `texts` on the
    platform. Review 1 (the builder's decision 3 reversed): a query declared person_entered is still the person's words,
    and a search naming care, health, a child, their legal matter or a religious question is NOT sent to an outside
    provider, whatever is declared. Nothing passes it yet: a later screen (SC04's hazard screen) may be built to pass a
    query the rule keeps, and until one is, the gate refuses with KEPT_TOPIC. A screen that cannot run keeps it in."""
    try:
        from agentic_core.ai import data_class as _dc
        return _dc.why_kept("science", *screen_forms(texts)) is not None
    except Exception:                           # noqa: BLE001 - not read is not known to be clear
        return True


_getaddrinfo = socket.getaddrinfo               # the system's resolver (a test puts a fake here; no lookup in a test)


def public_addresses(host: str) -> list:
    """The addresses `host` resolves to now, each a public internet address, or Refusal(NOT_PUBLIC): none, or any one
    loopback, private, link-local, shared, reserved, multicast or unspecified (an IPv4 address mapped into IPv6 read
    as its IPv4). The connection is then made to the first of these (pinned: a second lookup cannot rebind it)."""
    try:
        infos = _getaddrinfo(host, 443, 0, socket.SOCK_STREAM)
    except (OSError, UnicodeError):
        raise Refusal("unavailable", NOT_PUBLIC) from None
    out = []
    for info in infos:
        try:
            a = ipaddress.ip_address(str(info[4][0]).split("%", 1)[0])
        except (ValueError, IndexError, TypeError):
            raise Refusal("refused", NOT_PUBLIC) from None
        m = getattr(a, "ipv4_mapped", None)
        a = m or a
        if not a.is_global or a.is_multicast or a.is_private or a.is_loopback or a.is_link_local or a.is_reserved:
            raise Refusal("refused", NOT_PUBLIC)
        if str(a) not in out:
            out.append(str(a))
    if not out:
        raise Refusal("refused", NOT_PUBLIC)
    return out


_SENDING = threading.local()


class _QuietWhileSending(logging.Filter):
    """httpx logs each request's whole address at INFO ("HTTP Request: GET https://...?query=..."), the person's words
    with it: while this module sends, httpx's and httpcore's records are dropped (review 1)."""

    def filter(self, record: logging.LogRecord) -> bool:
        return not getattr(_SENDING, "on", False)


for _name in ("httpx", "httpcore"):
    _lg = logging.getLogger(_name)
    if not any(type(f).__name__ == "_QuietWhileSending" for f in _lg.filters):
        _lg.addFilter(_QuietWhileSending())


# ── the sender ────────────────────────────────────────────────────────────────────────────────────────────────────
def _who(user: Any, principal: Any, priority: str):
    if priority == "scheduled":
        if not isinstance(principal, dict) or not (principal.get("user_id") or principal.get("username")):
            raise Refusal("refused", NO_PRINCIPAL)
        return principal
    return user


def hold_found() -> bool:
    """Whether the register's one row with this hold's `what` is HOLD_ID (a register not read whole finds nothing)."""
    from agentic_core import holds
    try:
        hits = [k for k, r in holds.rows().items() if isinstance(r, dict) and r.get("what") == HOLD_WHAT]
    except Exception:                           # noqa: BLE001 - a register not read opens nothing
        return False
    return hits == [HOLD_ID]


def hold_open(who: Any) -> bool:
    """The hold, found by its `what`, asked for this account (a register not read whole opens nothing). Review 1: the
    status route asks hold_found() and holds.is_open itself, so a review account's use is counted once per view."""
    from agentic_core import holds
    return hold_found() and holds.is_open("H46", who)


def request(provider: str, operation: str, params: Dict[str, Any], priority: str = "interactive", *, user: Any = None,
            principal: Any = None, full_text: bool = False, data_class: Optional[str] = None) -> Dict[str, Any]:
    """The one function that sends. Answers {ok, kind, said, ...}: kind answered (with json or text, status, bytes),
    refused, rate_limited, unavailable, malformed or empty; never raises for a refusal."""
    started = _clock()
    try:
        if priority not in PRIORITIES:
            raise Refusal("refused", "a request is interactive or scheduled")
        if not retrieval_on():
            raise Refusal("refused", OFF)
        #  W3304 (G19, integration I5) - the one admission order's outbound rule: the Owner's stop of all outward
        #  protocol work (interop/stop.py, scope "all") stops this gate too
        from agentic_core.interop import admit as _admit3304
        _why3304 = _admit3304.outbound_refusal()
        if _why3304:
            raise Refusal("refused", _why3304)
        who = _who(user, principal, priority)
        from agentic_core.auth import core as _core
        if isinstance(who, dict) and _core.is_child_account(who):
            raise Refusal("refused", HELD)
        if not hold_open(who):
            raise Refusal("refused", HELD)
        ok, why = admitted(provider)
        if not ok:
            raise Refusal("refused", why)
        from agentic_core.ai import data_class as _dc
        pre = _dc.preflight(f"scholarly:{provider}", data_class)
        if not pre.get("send"):
            raise Refusal("refused", pre.get("why") or "not sent: no data class was declared")
        op_row = operating_rows()[provider]
        url, query, spec = build(op_row, operation, params)
        if topic_kept(list(query.values()) + [urllib.parse.unquote(url.split("/", 3)[-1])]):   # review 2: unquoted
            raise Refusal("refused", KEPT_TOPIC)
        #  W2307 (G05; P10.8 clause 2) - the hazardous-research screen over what would be sent, BEFORE it is sent. It
        #  fails closed: with no pattern file configured nothing is sent (hazard.NOT_CONFIGURED); a refusal sends nothing
        from agentic_core.science import hazard as _hz2307
        _scr = _hz2307.screen(list(query.values()) + [urllib.parse.unquote(url.split("/", 3)[-1])], "query_plan")
        if _scr["outcome"] != "not_refused":
            raise Refusal("refused", _scr["said"])
        if spec.get("full_text"):
            if op_row.get("full_text") != "oa_licensed_only":
                raise Refusal("refused", FULL_TEXT_NO.format(why="this provider's row does not allow it"))
            if full_text is not True:
                raise Refusal("refused", FULL_TEXT_NO.format(why="the request did not ask for full text"))
            if not permits(provider, PERMIT_FULL_TEXT):                                       # G152 (FU-3013)
                raise Refusal("refused", FULL_TEXT_NO.format(why="the provider's terms row does not permit it"))
        headers = {"Accept": str(spec.get("accept") or "application/json")}
        hosts = _hosts(provider)
        if (op_row.get("auth") or "none") == "key_from_secret":
            key = os.environ.get(str(op_row.get("key_env") or ""), "")
            if not key or not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{1,40}", str(op_row.get("key_header") or "")):
                raise Refusal("refused", NO_KEY)
            headers[str(op_row["key_header"])] = key
        elif op_row.get("auth") not in (None, "none"):
            raise Refusal("refused", NO_KEY)
        _wait_turn(provider, op_row, priority)
        sh = _breaker(provider, op_row)
        if sh.is_open(f"scholarly:{provider}"):
            raise Refusal("refused", CIRCUIT_OPEN)
        rl = op_row.get("rate_limit") or {}
        if not _take_count(provider, int(rl.get("platform_daily") or 0)):
            raise Refusal("refused", DAILY_CAP)
        out = _send(provider, op_row, url, query, headers, hosts, spec, sh, priority)
        #  G152 (FU-3013) - dropped here, at the one gate: no adapter, page, store or caller of the raw bytes sees one
        if "json" in out and not permits(provider, PERMIT_ABSTRACT):
            out["json"], out["raw"] = without_abstracts(out["json"]), None
        _fact(provider, operation, out["kind"], priority, out.get("status"), out.get("bytes", 0),
              int((_clock() - started) * 1000))
        return out
    except Refusal as r:
        _fact(provider, operation, r.kind, priority, None, 0, int((_clock() - started) * 1000))
        return _answer(False, r.kind, r.said)
    except Exception as exc:                    # noqa: BLE001 - said by its class only: no address or key in a message
        _fact(provider, operation, "unavailable", priority, None, 0, int((_clock() - started) * 1000))
        return _answer(False, "unavailable", UNAVAILABLE.format(what=exc.__class__.__name__))


def learner_facing_process() -> bool:
    """G65 - whether this process serves learners: the web application is loaded in it (agentic_core.app_mvp, which
    uvicorn serves). A source is fetched only by a command run on the development worker or the server, never here."""
    import sys
    return "agentic_core.app_mvp" in sys.modules


def fetch_source(provider: str, operation: str, params: Dict[str, Any], *, principal: Any) -> Dict[str, Any]:
    """G65 - the source-fetch lane's one function that sends: one entry of a kept selection, by reference. The same
    answers as request(). In order: never in a learner-facing process; SOURCE_FETCH exactly "true"; the one admission
    order's outbound rule (the Owner's stop of everything); a principal named (the person who ran the command), never a
    child's account; admission in this lane (the PERMITTED_USE row with the Owner's dated decision, the terms row current
    and naming the base host, the circuit, the day's cap); the data class (platform metadata: a reference); every
    parameter a whole number or a word of a list. The key, where the row needs one, is read from the environment at the
    call and sent in its header to the row's hosts only; it is never logged, kept or said."""
    started = _clock()
    try:
        if learner_facing_process():
            raise Refusal("refused", SOURCE_LEARNER)
        if not source_fetch_on():
            raise Refusal("refused", SOURCE_OFF)
        from agentic_core.interop import admit as _admit_g65
        _why = _admit_g65.outbound_refusal()
        if _why:
            raise Refusal("refused", _why)
        who = _who(None, principal, "scheduled")
        from agentic_core.auth import core as _core
        if _core.is_child_account(who):
            raise Refusal("refused", SOURCE_LEARNER)
        ok, why = admitted(provider, SOURCE_LANE)
        if not ok:
            raise Refusal("refused", why)
        from agentic_core.ai import data_class as _dc
        pre = _dc.preflight(f"source:{provider}", SOURCE_DATA_CLASS)
        if not pre.get("send"):
            raise Refusal("refused", pre.get("why") or "not sent: no data class was declared")
        op_row = operating_rows()[provider]
        spec0 = (op_row.get("operations") or {}).get(operation)
        if isinstance(spec0, dict):
            kinds = list((spec0.get("path_params") or {}).values()) + list((spec0.get("query") or {}).values())
            if [k for k in kinds if not (str(k).startswith("int:") or str(k).startswith("enum:"))]:
                raise Refusal("refused", SOURCE_PARAMS_ONLY)
        url, query, spec = build(op_row, operation, params)
        headers = {"Accept": str(spec.get("accept") or "application/json")}
        #  G65 review 1: the operating row's base host only, never the other hosts its terms row names (the
        #  publisher's own site among them)
        hosts = [h for h in _hosts(provider) if h == base_host(op_row)]
        if not hosts:
            raise Refusal("refused", HOST_OUTSIDE)
        if (op_row.get("auth") or "none") == "key_from_secret":
            key = os.environ.get(str(op_row.get("key_env") or ""), "")
            if not key or not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{1,40}", str(op_row.get("key_header") or "")):
                raise Refusal("refused", NO_KEY)
            headers[str(op_row["key_header"])] = key
        elif op_row.get("auth") not in (None, "none"):
            raise Refusal("refused", NO_KEY)
        _wait_turn(provider, op_row, "scheduled")
        sh = _breaker(provider, op_row)
        if sh.is_open(f"scholarly:{provider}"):
            raise Refusal("refused", CIRCUIT_OPEN)
        #  G65 review 2: each operation of a source carries its own day's cap (its "daily"), counted apart from the
        #  provider's, so the gate itself, not only its caller, bounds what is read in a day (no more topics' text than
        #  the selector's core topics); an operation that declares none is refused
        op_cap = spec.get("daily")
        if not (isinstance(op_cap, int) and not isinstance(op_cap, bool) and op_cap >= 1) or not _take_count(
                f"{provider}:{operation}", op_cap):
            raise Refusal("refused", OP_DAILY_CAP)
        if not _take_count(provider, int((op_row.get("rate_limit") or {}).get("platform_daily") or 0)):
            raise Refusal("refused", DAILY_CAP)
        out = _send(provider, op_row, url, query, headers, hosts, spec, sh, "scheduled", follow=False)
        _fact(provider, operation, out["kind"], "scheduled", out.get("status"), out.get("bytes", 0),
              int((_clock() - started) * 1000))
        return out
    except Refusal as r:
        _fact(provider, operation, r.kind, "scheduled", None, 0, int((_clock() - started) * 1000))
        return _answer(False, r.kind, r.said)
    except Exception as exc:                    # noqa: BLE001 - said by its class only: no address or key in a message
        _fact(provider, operation, "unavailable", "scheduled", None, 0, int((_clock() - started) * 1000))
        return _answer(False, "unavailable", UNAVAILABLE.format(what=exc.__class__.__name__))


def _next_hop(current: httpx.URL, location: str, hosts: list) -> Optional[httpx.URL]:
    """The redirect's next address, or None when it may not be followed. Review 1: read by httpx's own parser (the one
    that sends), from plain printable ASCII with no backslash; https, the default port, and no user or password of any
    kind (":pw@" included). Its host is then checked by _send's loop, as every hop's is (a host the terms row names, by
    its raw ASCII name)."""
    if not location or not re.fullmatch(r"[\x21-\x7e]{1,2000}", location) or "\\" in location:
        return None
    try:
        nxt = current.join(location)
        nxt.raw_host.decode("ascii")
    except Exception:                           # noqa: BLE001 - an address httpx cannot read is not followed
        return None
    if nxt.scheme != "https" or nxt.port is not None or nxt.userinfo:
        return None
    return nxt


def _decoded(resp: httpx.Response, cap: int, started: float, total: float, sh, ep: str):
    """The answer's body decoded here (identity or gzip only), never more than `cap` bytes produced (review 1: httpx's
    own decoder inflates a whole received chunk before a caller sees it, so a small gzip bomb could fill memory first).
    Answers bytes, or a refusal answer."""
    enc = [e.strip().lower() for e in str(resp.headers.get("content-encoding") or "").split(",") if e.strip()]
    if enc not in ([], ["identity"], ["gzip"]):
        sh.record_failure(ep)
        return _answer(False, "refused", ENCODING, status=resp.status_code)
    inflate = zlib.decompressobj(16 + zlib.MAX_WBITS) if enc == ["gzip"] else None
    body, received = bytearray(), 0
    try:
        #  the raw bytes as received (resp.stream; iter_raw refuses a body a test's response already read): never
        #  httpx's own decoding
        for chunk in resp.stream:
            received += len(chunk)
            if inflate is None:
                body += chunk
            else:
                body += inflate.decompress(chunk, cap + 1 - len(body))
                if inflate.unconsumed_tail:
                    body += b"x"                     # more would come out: past the cap
            if len(body) > cap or received > cap:
                sh.record_failure(ep)
                return _answer(False, "refused", CUT, status=resp.status_code, bytes=len(body))
            if _clock() - started > total:
                sh.record_failure(ep)
                return _answer(False, "unavailable", TOO_SLOW, status=resp.status_code)
        if inflate is not None:
            body += inflate.flush(cap + 1 - len(body))
            if len(body) > cap:
                sh.record_failure(ep)
                return _answer(False, "refused", CUT, status=resp.status_code, bytes=len(body))
    except zlib.error:
        sh.record_failure(ep)
        return _answer(False, "malformed", ENCODING, status=resp.status_code)
    return bytes(body)


#  G69 (the Owner's laptop sitting of 2026-12-21, FU-2884) - AN OPERATION MAY CARRY ITS OWN SIZE CAP. The first page of
#  a book's entries (100 entries, each with its Arabic and English texts) was larger than the provider's 200000 bytes.
#  An operation's own max_bytes replaces the row's for that operation only, and only when it is a whole number from 1 to
#  OP_MAX_BYTES_CEILING; any other value is ignored (the row's cap stands), so a mistyped figure never widens a cap.
OP_MAX_BYTES_CEILING = 4_000_000


def response_cap(op_row: Dict[str, Any], spec: Optional[Dict[str, Any]]) -> int:
    """The most bytes one answer of this operation may hold: the operation's own max_bytes when it is a whole number from
    1 to OP_MAX_BYTES_CEILING, else the operating row's (2000000 when the row names none)."""
    own = (spec or {}).get("max_bytes") if isinstance(spec, dict) else None
    if isinstance(own, int) and not isinstance(own, bool) and 1 <= own <= OP_MAX_BYTES_CEILING:
        return own
    return int(op_row.get("max_bytes") or 2_000_000)


def _send(provider, op_row, url, query, headers, hosts, spec, sh, priority="interactive",
          follow: bool = True) -> Dict[str, Any]:
    t = op_row.get("timeouts") or {}
    connect, read, total = float(t.get("connect_s") or 5), float(t.get("read_s") or 15), float(t.get("total_s") or 30)
    cap = response_cap(op_row, spec)
    bound = float(op_row.get("retry_after_max_s") or 30)
    ep = f"scholarly:{provider}"
    started = _clock()
    headers = {**headers, "Accept-Encoding": "gzip"}
    #  review 1: trust_env is False - no proxy, netrc or certificate path is taken from the environment, so nothing an
    #  environment variable names sees the person's words; the connection goes to the provider's own address, pinned
    _SENDING.on = True
    try:
        with httpx.Client(transport=_TRANSPORT, follow_redirects=False, trust_env=False,
                          timeout=httpx.Timeout(connect=connect, read=read, write=read, pool=connect)) as client:
            target = httpx.URL(url, params=query)
            for _hop in range(4):
                host = target.raw_host.decode("ascii").lower()
                if host not in hosts or not dns_name(host):               # every hop, the first included
                    sh.record_failure(ep)
                    return _answer(False, "refused", REDIRECT_REFUSED)
                send_to, ext, hop_headers = target, {}, dict(headers)
                if _TRANSPORT is None:
                    #  resolved once here, every address public, and the connection made to the first of them: the
                    #  name is kept for TLS (sni_hostname, so the certificate is checked against it) and for Host
                    ip = public_addresses(host)[0]
                    send_to = target.copy_with(host=ip)
                    ext = {"sni_hostname": host}
                    hop_headers["Host"] = host
                try:
                    #  sent and read as a stream by build_request and send(stream=True): the census of model calls
                    #  (evidence.model_fed_writers) reads a call named "stream" as a model's, and this sends no model anything
                    with _closing(client.send(client.build_request("GET", send_to, headers=hop_headers,
                                                                   extensions=ext), stream=True)) as resp:
                        if resp.status_code in (301, 302, 303, 307, 308):
                            #  G65 review 1: the source-fetch lane follows NO redirect (follow False): its key, in a
                            #  header, would otherwise go wherever the answer points among the terms row's hosts
                            nxt = _next_hop(target, str(resp.headers.get("location") or ""), hosts) if follow else None
                            if nxt is None:
                                sh.record_failure(ep)
                                return _answer(False, "refused", REDIRECT_REFUSED, status=resp.status_code)
                            target = nxt
                            #  review 2: each hop is one more request to the provider: it waits its turn in the
                            #  bucket and takes a count of the day's cap like the first
                            _wait_turn(provider, op_row, priority)
                            if not _take_count(provider, int((op_row.get("rate_limit") or {}).get("platform_daily") or 0)):
                                return _answer(False, "refused", DAILY_CAP)
                            continue
                        if resp.status_code in (429, 503):
                            wait = _retry_after(resp, bound)
                            _pause(provider, wait)
                            sh.record_failure(ep)
                            return _answer(False, "rate_limited", RATE_LIMITED.format(status=resp.status_code,
                                                                                      wait=round(wait, 1)),
                                           status=resp.status_code)
                        body = _decoded(resp, cap, started, total, sh, ep)
                        if isinstance(body, dict):
                            return body
                        status = resp.status_code
                except httpx.TimeoutException:
                    sh.record_failure(ep)
                    return _answer(False, "unavailable", TOO_SLOW)
                except httpx.HTTPError as exc:
                    sh.record_failure(ep)
                    return _answer(False, "unavailable", UNAVAILABLE.format(what=exc.__class__.__name__))
                raw = bytes(body)
                if status == 404:
                    sh.record_success(ep)
                    return _answer(False, "empty", "the provider holds no record of that", status=status,
                                   bytes=len(raw), raw=raw)
                if status >= 500 or status != 200:
                    sh.record_failure(ep)
                    return _answer(False, "unavailable", UNAVAILABLE.format(what=f"HTTP {status}"), status=status,
                                   bytes=len(raw))
                if spec.get("returns") == "text":
                    sh.record_success(ep)
                    return _answer(True, "answered", "answered", status=status, bytes=len(raw), raw=raw,
                                   text=raw.decode("utf-8", "replace"))
                try:
                    from agentic_core.ai.use_register import _no_constant, _strict_object
                    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_strict_object,
                                      parse_constant=_no_constant)
                except (UnicodeDecodeError, ValueError, RecursionError):
                    sh.record_failure(ep)
                    return _answer(False, "malformed", NOT_JSON, status=status, bytes=len(raw))
                sh.record_success(ep)
                return _answer(True, "answered", "answered", status=status, bytes=len(raw), raw=raw, json=data)
            sh.record_failure(ep)
            return _answer(False, "refused", REDIRECT_REFUSED)
    finally:
        _SENDING.on = False


# ── the status (an administrator's and the review accounts') ─────────────────────────────────────────────────────
def status() -> Dict[str, Any]:
    """The setting, each provider's admission and its reason, its bucket, today's count and its circuit."""
    try:
        rows = operating_rows()
    except (OSError, ValueError, UnicodeDecodeError):
        rows = {}
    providers = []
    for pid, op in sorted(rows.items()):
        if lane_of(op) != SCHOLARLY_LANE:           # G65: a source-fetch row is not a scholarly provider
            continue
        ok, why = admitted(pid)
        try:
            today = count_today(pid)
        except Exception:                       # noqa: BLE001
            today = None
        b = _BUCKETS.get(pid) or {}
        providers.append({"provider": pid, "admitted": ok, "why": why, "count_today": today,
                          "daily_cap": (op.get("rate_limit") or {}).get("platform_daily"),
                          "bucket_tokens": round(float(b["tokens"]), 2) if b else None,
                          "circuit": circuit_state(pid), "circuit_figures": op.get("circuit")})
    return {"setting": SETTING, "on": retrieval_on(),
            "said": ("scholarly retrieval is its own setting, off unless the Owner sets it on this machine, separate "
                     "from AI_ALLOW_" + "EXTERNAL; each provider also needs the Owner's dated decision and a current "
                     "terms row"),
            "providers": providers, "memory": STATUS_ON_RESTART}


# ── W3304 (AP-05, P17.5; merged round G19): THE OUTBOUND PEER SENDER, through this one gate ─────────────────────────
#  Integration I5: every outbound HTTP to an agent-protocol peer leaves here, after agentic_core/interop/admit.py's one
#  admission order, and nowhere else. PeerSender.send takes ONLY an Admitted (outbound) and revalidates it immediately
#  BEFORE anything is sent (the stop, the peer's trust, the delegation and its approval read again). The address is the
#  peer row's endpoint (scheme, host, port) EXACTLY: a caller passes a path, never a URL, so a URL a peer's Agent Card
#  declares (its url, additional interfaces, OAuth token and authorization URLs, icon and documentation URLs) is never
#  fetched (card_refusal refuses a card naming another endpoint; nothing follows it). The host is a DNS name resolved
#  ONCE here (public_addresses: every address public; a private, loopback, link-local or metadata address refused, so a
#  rebinding name is refused) and the connection pinned to the first address with TLS checked against the name; no
#  redirect is ever followed (a 3xx is refused, so nothing leaves the row); the answer is capped at PEER_CAP (4 MB) and
#  PEER_SECONDS (30 s), read raw (identity encoding only), and is peer_material (agentic_core/ai/data_class.py).
#  THE LOOPBACK (the literal 127.0.0.1 or ::1 only, interop/admit.LOOPBACK) is allowed ONLY through the constructor's
#  loopback_for_tests, which only the tests pass (an AST guard: no environment variable or setting enables it), so
#  production never reaches a local unauthenticated service. Nothing here is called in this tree outside the tests: no
#  peer is operational (its PERMITTED_USE row waits for P17.38) and PEER_OUTBOUND is off.
PEER_CAP = 4 * 1024 * 1024
PEER_SECONDS = 30.0
_PEER_PATH = re.compile(r"/(?!/)[A-Za-z0-9._~!$&'()*+,;=:%/-]{0,511}")
CARD_URL_KEYS = ("url", "tokenUrl", "authorizationUrl", "refreshUrl", "iconUrl", "documentationUrl",
                 "openIdConnectUrl")


def _endpoint_of(row: Any) -> Optional[Tuple[str, str, int]]:
    ep = (row or {}).get("endpoint") if isinstance(row, dict) else None
    if not isinstance(ep, dict):
        return None
    s, h, p = ep.get("scheme"), ep.get("host"), ep.get("port")
    if s not in ("https", "http") or not isinstance(h, str) or isinstance(p, bool) or not isinstance(p, int) \
            or not 1 <= p <= 65535:
        return None
    return s, h.lower(), p


def _card_urls(v: Any, key: str = "") -> list:
    if isinstance(v, dict):
        return [u for k, x in v.items() for u in _card_urls(x, str(k))]
    if isinstance(v, list):
        return [u for x in v for u in _card_urls(x, key)]
    return [v] if isinstance(v, str) and (key in CARD_URL_KEYS or "://" in v) else []


def card_refusal(card: Any, row: Any) -> Optional[str]:
    """S-6: a peer's Agent Card naming any endpoint other than its row's (scheme, host, port) is refused, never
    followed; nothing in a card is ever fetched, the row's own endpoint included."""
    ep = _endpoint_of(row)
    if ep is None:
        return "refused: the peer row names no endpoint"
    for u in _card_urls(card):
        try:
            x = httpx.URL(u)
            port = x.port or (443 if x.scheme == "https" else 80)
            if (x.scheme, x.host.lower(), port) != ep:
                return "refused: the card names an endpoint other than the peer row's; it is not followed"
        except Exception:                               # noqa: BLE001 - a URL httpx cannot read is not followed
            return "refused: the card names an address this gate cannot read; it is not followed"
    return None


class PeerSender:
    """The one sender to a protocol peer. transport: a test's httpx transport (None: httpx's own). loopback_for_tests:
    the ONLY way the loopback is allowed, and only the tests pass it."""

    def __init__(self, transport: Optional[httpx.BaseTransport] = None, *, loopback_for_tests: bool = False):
        self._transport = transport
        self._loopback = loopback_for_tests is True

    def send(self, adm: Any, method: str, path: str, body: bytes = b"",
             headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        from agentic_core.ai import data_class as _dc
        from agentic_core.interop import admit as _admit, mesh_private as _mesh, peers as _peers
        if not isinstance(adm, _admit.Admitted) or adm.op.get("ingress") != "outbound":
            return _answer(False, "refused", "refused: nothing is sent to a peer without an outbound admission")
        if method not in ("GET", "POST") or not isinstance(path, str) or not _PEER_PATH.fullmatch(path):
            return _answer(False, "refused", "refused: a peer is sent a path on its own row's endpoint, never a URL")
        if not isinstance(body, (bytes, bytearray)):
            return _answer(False, "refused", "refused: a peer is sent the exact bytes admitted")
        #  review 1 of G19: the bytes sent ARE the act admitted. The admission's digest (the delegation's payload
        #  digest) is the sha256 of exactly these bytes, so an admission for one act never carries another body (a
        #  one-byte change is refused, as at the listener); peer material, fenced or marked, never leaves
        r = _admit.revalidate(adm, presented_peer=adm.peer_id, payload_digest=_admit.body_digest(bytes(body)))
        if r is not None:
            return _answer(False, "refused", f"refused: {r.step}: {r.why}")
        if _dc.peer_material_refusal(bytes(body).decode("utf-8", "replace")):
            return _answer(False, "refused", "refused: peer material is never sent onward; nothing was sent")
        row = _peers.peer(adm.peer_id)
        ep = _endpoint_of(row)
        if ep is None:
            return _answer(False, "refused", "refused: the peer row names no endpoint")
        scheme, host, port = ep
        hdrs = {k: v for k, v in (headers or {}).items() if isinstance(k, str) and isinstance(v, str)}
        ext: Dict[str, Any] = {}
        if host in _admit.LOOPBACK and not self._loopback:
            return _answer(False, "refused", "refused: the loopback is never a peer outside the tests")
        if _mesh.is_mesh(row):
            #  G94 (W3311, P17.12; FU-2876): every request to a mesh peer is signed HERE, over the exact bytes admitted
            #  (body, whose digest the admission holds), the path and the authority it is sent to, before any name is
            #  resolved; one that cannot be signed is refused, never sent unsigned. A caller's own headers of those
            #  names never replace them
            shown = f"[{host}]" if ":" in host else host
            authority = shown if port == (443 if scheme == "https" else 80) else f"{shown}:{port}"
            try:
                signed = _mesh.sign_outbound(row, method, path, authority, bytes(body))
            except _mesh.Refused as x:
                return _answer(False, "refused", str(x))
            ours = {k.lower() for k in signed} | {"host"}
            hdrs = {**{k: v for k, v in hdrs.items() if k.lower() not in ours}, **signed, "Host": authority}
        if host in _admit.LOOPBACK:
            target = f"{scheme}://{'[' + host + ']' if ':' in host else host}:{port}{path}"
        else:
            if scheme != "https" or not dns_name(host):
                return _answer(False, "refused", "refused: a peer is reached over https at a DNS name")
            try:
                ip = public_addresses(host)[0]                    # resolved ONCE, pinned
            except Refusal as x:
                _peers.record_failure(adm.peer_id)
                return _answer(False, "refused", x.said)
            target = f"https://{'[' + ip + ']' if ':' in ip else ip}:{port}{path}"
            ext["sni_hostname"] = host
            hdrs["Host"] = host if port == 443 else f"{host}:{port}"
        started = _clock()
        _SENDING.on = True
        try:
            with httpx.Client(transport=self._transport, follow_redirects=False, trust_env=False, verify=True,
                              timeout=httpx.Timeout(PEER_SECONDS)) as client:
                req = client.build_request(method, target, headers=hdrs, content=body or None, extensions=ext)
                with _closing(client.send(req, stream=True)) as resp:
                    if 300 <= resp.status_code < 400:
                        _peers.record_failure(adm.peer_id)
                        return _answer(False, "refused", "refused: a peer's redirect is never followed",
                                       status=resp.status_code)
                    enc = str(resp.headers.get("content-encoding") or "").strip().lower()
                    if enc not in ("", "identity"):
                        _peers.record_failure(adm.peer_id)
                        return _answer(False, "refused", ENCODING, status=resp.status_code)
                    got = bytearray()
                    for chunk in resp.stream:
                        got += chunk
                        if len(got) > PEER_CAP:
                            _peers.record_failure(adm.peer_id)
                            return _answer(False, "refused", CUT, status=resp.status_code, bytes=len(got))
                        if _clock() - started > PEER_SECONDS:
                            _peers.record_failure(adm.peer_id)
                            return _answer(False, "unavailable", TOO_SLOW, status=resp.status_code)
                    status = resp.status_code
        except httpx.HTTPError as exc:
            _peers.record_failure(adm.peer_id)
            return _answer(False, "unavailable", UNAVAILABLE.format(what=exc.__class__.__name__))
        finally:
            _SENDING.on = False
        if status >= 400:
            _peers.record_failure(adm.peer_id)
        _admit.evidence(adm, f"sent:{status}")
        raw = bytes(got)
        return _answer(status < 400, "answered" if status < 400 else "unavailable", "answered", status=status,
                       bytes=len(raw), data_class="peer_material", peer_material=raw,
                       fenced=_dc.peer_fenced(raw.decode("utf-8", "replace")))
