"""THE ONE RECORDED-FIXTURE ADAPTER KIT (integration I12 of rounds v2; merged round G39, OS-07a W3016 first).

One kit for every adapter that runs offline against what an outside thing answered, or is believed to answer: the
separate-service kit (agentic_core/adapters/service.py, OS-07a) uses it now, and MCP-E01's connector kit (merged
round G23, not built yet) is to use the same one (its recordings, its replay, its basis words), never a second.

A RECORDING is JSON {kit, service, marker, basis, verified, licence_boundary, exchanges}:
  kit               "recorded-fixture/1";
  marker            MARKER, word for word: it was made by the fixture maker from invented records only
                    (integration_tests/fixtures/migration/make.py); a recording without it is refused;
  basis             exactly one of the two wordings (basis_refusal): "read from <where> on <YYYY-MM-DD>", or
                    "from memory; the export shape is unverified". Any other wording is refused;
  verified          NOT_VERIFIED, word for word: no recording here was checked against the live service;
  exchanges         [{method, path, query: [[name, value], ...], status, body}], at most EXCHANGES_MOST.
A recording read with parse_float=Decimal keeps every figure as exact text: no binary float reaches a caller.

THE REPLAY (Replay) answers a request only from its recording, matched on method, path and the query's pairs in
order of name; an unrecorded request is refused (Unrecorded), never guessed and never sent anywhere. It keeps the
list of what was asked (calls), so a guard reads exactly which endpoints an adapter used.

THE MADE-UP-DATA SCREEN (synthetic_refusal; P15.18 clause 2, P16.19 clause 2): a value is synthetic only when every
email address in it is at a reserved domain (example.com, example.org, example.net or a reserved top-level name), every
phone number in a phone field (and every number shaped like a UK mobile anywhere) is in a range reserved for drama, every
word of a person-name field is a word of the fixture name list (FIRST_NAMES, LAST_NAMES) and every company field is a
name of the fixture company list (COMPANIES). Anything else is "a person's record" and is refused, naming the field and
never its value. It guards against an accident (a real record in a fixture or an answer), not a determined forger.

Nothing here reaches the network, calls a model, sets a switch or writes a file."""
from __future__ import annotations

import json
import pathlib
import re
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional, Tuple

KIT = "recorded-fixture/1"
MARKER = "synthetic: made up by the fixture maker from invented records; no real person, business, address or account"
NOT_VERIFIED = "not verified against the live service"
FROM_MEMORY = "from memory; the export shape is unverified"
READ_FROM = re.compile(r"^read from (?P<where>\S{1,300}) on (?P<date>\d{4}-\d{2}-\d{2})\Z")
BASIS_WORDINGS = ("read from <where> on <YYYY-MM-DD>", FROM_MEMORY)
EXCHANGES_MOST = 500
RECORDING_BYTES_MOST = 8 * 1024 * 1024
METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")

#  THE FIXTURE NAME LIST: the only words a person-name field of a fixture may hold, and the only companies. Invented
#  for the fixtures; the surnames are made-up words, so no pair names a real person, and each company says it is made up
FIRST_NAMES = ("Ardelo", "Bexima", "Corvane", "Delphix", "Elowyn", "Faradel", "Gwenmar", "Hollan", "Isomir",
               "Jorvelle", "Kestra", "Lunetta", "Morvah", "Nerith", "Orlaith", "Pemberly")
LAST_NAMES = ("Samplewood", "Mockridge", "Fixtureby", "Testerton", "Placeholt", "Exampleson", "Dummerfield",
              "Madeupson", "Inventley", "Fictionsby", "Notrealton", "Synthwick")
COMPANIES = ("Samplewood Joinery Ltd (made up)", "Mockridge Cycles Ltd (made up)", "Fixtureby Foods Ltd (made up)",
             "Placeholt Prints Ltd (made up)", "Exampleson Logistics Ltd (made up)",
             "Notrealton Gardens Ltd (made up)")
RESERVED_DOMAINS = ("example.com", "example.org", "example.net")
RESERVED_TLDS = (".example", ".test", ".invalid", ".localhost")
#  Ofcom's numbers for drama: mobile 07700 900000-900999, and the 01632 960xxx and 020 7946 0xxx ranges
RESERVED_PHONES = ("07700900", "01632960", "02079460")
PERSON_WORDS_IGNORED = ("mailto", "cn")
EMAIL = re.compile(r"[A-Za-z0-9._%+'-]{1,64}@([A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63})+)")
# a record id a service hands back (a UUID) is no phone number: its hex groups can hold 07 and nine digits by chance
RECORD_UUID = re.compile(r"(?<![0-9A-Fa-f])[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}(?![0-9A-Fa-f])")
UK_MOBILE = re.compile(r"(?<![\d])(?:\+44\s?|0)7\d{3}[\s-]?\d{3}[\s-]?\d{3}(?![\d])")
PHONE_WORDS = ("phone", "tel", "mobile", "fax", "telephone", "cell")
PHONE_DIGITS_LEAST = 7


class Refused(ValueError):
    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


class Unrecorded(Refused):
    """The replay holds no answer to this request: nothing was sent anywhere, and nothing is guessed."""


def basis_refusal(text: Any) -> Optional[str]:
    """Why a fixture's basis is not one of the two allowed wordings, or None (P16.19 clause 1)."""
    if not isinstance(text, str):
        return "a fixture's basis is text: one of the two allowed wordings"
    if text == FROM_MEMORY:
        return None
    m = READ_FROM.match(text)
    if m:
        import datetime
        try:
            datetime.date.fromisoformat(m.group("date"))
            return None
        except ValueError:
            return "a basis read from a page names a real date (YYYY-MM-DD)"
    return (f"a fixture's basis is \"read from <where> on <date>\" or \"{FROM_MEMORY}\", and nothing else: "
            f"{text[:60]!r} is neither")


def _canonical_query(query: Any) -> List[List[str]]:
    if query in (None, {}, []):
        return []
    pairs = list(query.items()) if isinstance(query, dict) else list(query)
    out = []
    for p in pairs:
        if not (isinstance(p, (list, tuple)) and len(p) == 2):
            raise Refused("a query is a list of [name, value] pairs")
        out.append([str(p[0]), str(p[1])])
    return sorted(out)


def check_recording(doc: Any) -> Dict[str, Any]:
    """A recording, refused unless it is the kit's own shape, carries the marker, says its basis in one of the two
    wordings and says it was not verified against the live service."""
    if not isinstance(doc, dict) or doc.get("kit") != KIT:
        raise Refused(f"a recording is the kit's own ({KIT})")
    if doc.get("marker") != MARKER:
        raise Refused("a recording without the synthetic marker is refused: only the fixture maker's are read")
    why = basis_refusal(doc.get("basis"))
    if why:
        raise Refused(why)
    if doc.get("verified") != NOT_VERIFIED:
        raise Refused(f"a recording says \"{NOT_VERIFIED}\"")
    if not isinstance(doc.get("service"), str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,40}", doc["service"]):
        raise Refused("a recording names its service")
    ex = doc.get("exchanges")
    if not isinstance(ex, list) or not ex or len(ex) > EXCHANGES_MOST:
        raise Refused(f"a recording holds 1 to {EXCHANGES_MOST} exchanges")
    seen = set()
    for e in ex:
        if not isinstance(e, dict) or e.get("method") not in METHODS or not isinstance(e.get("path"), str) \
                or not e["path"].startswith("/") or not isinstance(e.get("status"), int):
            raise Refused("an exchange is {method, path, query, status, body}")
        k = (e["method"], e["path"], json.dumps(_canonical_query(e.get("query"))))
        if k in seen:
            raise Refused("two exchanges answer the same request")
        seen.add(k)
    return doc


def load(path: Any) -> Dict[str, Any]:
    """A recording read from a file (bounded), figures kept as exact text, and checked."""
    p = pathlib.Path(path)
    if not p.is_file() or p.stat().st_size > RECORDING_BYTES_MOST:
        raise Refused("no such recording, or one larger than the kit reads", 404)
    try:
        doc = json.loads(p.read_bytes().decode("utf-8"), parse_float=Decimal, parse_constant=lambda c: None)
    except (ValueError, UnicodeDecodeError):
        raise Refused("a recording is JSON text") from None
    return check_recording(_exact(doc))


def _exact(v: Any) -> Any:
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, list):
        return [_exact(x) for x in v]
    if isinstance(v, dict):
        return {k: _exact(x) for k, x in v.items()}
    return v


class Replay:
    """A transport that answers only from a recording. calls: every (method, path) asked, in order."""

    def __init__(self, recording: Dict[str, Any]):
        self.recording = check_recording(recording)
        self.calls: List[Tuple[str, str]] = []
        self._by = {(e["method"], e["path"], json.dumps(_canonical_query(e.get("query")))): e
                    for e in recording["exchanges"]}

    def request(self, method: str, path: str, query: Any = None) -> Tuple[int, Any]:
        self.calls.append((str(method), str(path)))
        e = self._by.get((str(method), str(path), json.dumps(_canonical_query(query))))
        if e is None:
            raise Unrecorded(f"no recorded answer to {str(method)[:8]} {str(path)[:80]} with that query: nothing was "
                             f"sent, and nothing is guessed", 404)
        return e["status"], json.loads(json.dumps(e.get("body")))


# ── the synthetic screen ─────────────────────────────────────────────────────────────────────────────────────────

def _words(name: str) -> List[str]:
    w = re.sub(r"([a-z])([A-Z])", r"\1_\2", str(name))
    return [x for x in re.split(r"[^a-z0-9]+", w.lower()) if x]


def email_refusal(text: str) -> Optional[str]:
    for m in EMAIL.finditer(text):
        dom = m.group(1).lower().rstrip(".")
        if dom in RESERVED_DOMAINS or dom.endswith(RESERVED_TLDS) or any(dom.endswith("." + d)
                                                                         for d in RESERVED_DOMAINS):
            continue
        return "an email address at a domain that is not reserved for examples"
    return None


def _digits(text: str) -> str:
    d = re.sub(r"[^\d+]", "", text)
    if d.startswith("+44"):
        d = "0" + d[3:]
    elif d.startswith("44") and len(d) == 12:
        d = "0" + d[2:]
    return d.lstrip("+")


def phone_refusal(text: str, *, phone_field: bool = False) -> Optional[str]:
    cands = [m.group(0) for m in UK_MOBILE.finditer(RECORD_UUID.sub(" ", text))]
    if phone_field and len(re.findall(r"\d", text)) >= PHONE_DIGITS_LEAST:     # a country code alone is no number
        cands.append(text)
    for c in cands:
        d = _digits(c)
        if len(d) == 10 and d[:1] in "1237":
            d = "0" + d
        if not d.startswith(RESERVED_PHONES):
            return "a phone number outside the ranges reserved for drama"
    return None


def person_refusal(text: Any) -> Optional[str]:
    """Why a person-name value is not made of the fixture name list's words, or None."""
    if text in (None, ""):
        return None
    s = EMAIL.sub(" ", str(text))
    allowed = {w.lower() for w in FIRST_NAMES + LAST_NAMES} | set(PERSON_WORDS_IGNORED)
    for w in re.findall(r"[^\W\d_]+", s):
        if w.lower() not in allowed:
            return "a name that is not on the fixture name list"
    return None


def company_refusal(text: Any) -> Optional[str]:
    if text in (None, "") or text in COMPANIES:
        return None
    return "a company that is not on the fixture company list"


def _path_of(path: str, key: str) -> str:
    return f"{path}.{key}" if path else key


def synthetic_refusal(value: Any, person_fields: Iterable[str] = (), company_fields: Iterable[str] = (),
                      path: str = "") -> Optional[str]:
    """Why this value holds what looks like a person's record (see the module's words), or None. A field is named by
    its key or its dotted path; the field is named in the answer, its value never."""
    pf, cf = set(person_fields), set(company_fields)
    if isinstance(value, dict):
        for k, v in value.items():
            p = _path_of(path, str(k))
            in_pf = any(p == f or p.endswith("." + f) for f in pf)
            in_cf = any(p == f or p.endswith("." + f) for f in cf)
            if isinstance(v, (str, int)) and not isinstance(v, bool):
                s = str(v)
                if in_pf:
                    why = person_refusal(s)
                    if why:
                        return f"{p[:60]}: {why}"
                if in_cf:
                    why = company_refusal(s)
                    if why:
                        return f"{p[:60]}: {why}"
                why = email_refusal(s) or phone_refusal(s, phone_field=any(w in PHONE_WORDS for w in _words(k)))
                if why:
                    return f"{p[:60]}: {why}"
            elif isinstance(v, list) and v and all(isinstance(x, str) for x in v) and in_pf:
                for x in v:
                    why = person_refusal(x)
                    if why:
                        return f"{p[:60]}: {why}"
                why = synthetic_refusal(v, pf, cf, p)
                if why:
                    return why
            else:
                why = synthetic_refusal(v, pf, cf, p)
                if why:
                    return why
        return None
    if isinstance(value, list):
        for x in value:
            why = synthetic_refusal(x, pf, cf, path)
            if why:
                return why
        return None
    if isinstance(value, str):
        why = email_refusal(value) or phone_refusal(value)
        return f"{path[:60] or 'a value'}: {why}" if why else None
    return None


def text_refusals(text: str) -> List[str]:
    """Every reason a fixture file's whole text holds what looks like a person's contact details (the raw scan)."""
    out = []
    why = email_refusal(text)
    if why:
        out.append(why)
    why = phone_refusal(text)
    if why:
        out.append(why)
    return out


def flat(value: Any, path: str = "") -> Dict[str, Any]:
    """A nested record as {dotted path: leaf} (lists of objects indexed): the form the screen and the guards read."""
    out: Dict[str, Any] = {}
    if isinstance(value, dict):
        for k, v in value.items():
            out.update(flat(v, _path_of(path, str(k))))
    elif isinstance(value, list) and value and all(isinstance(x, dict) for x in value):
        for i, x in enumerate(value):
            out.update(flat(x, _path_of(path, str(i))))
    else:
        out[path] = value
    return out
