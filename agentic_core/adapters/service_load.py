"""THE MADE-UP-RECORD LOADER for the separate services (merged round G68; FU-2845, P15.18; docs/OWNER_SITTINGS.md act 8).

The one writer into a separate service, used once by the Owner before the live run, so that the adapters have made-up
records to read. It writes the fixture maker's load file (integration_tests/fixtures/services/load/<service>.json,
made by integration_tests/fixtures/migration/make.py: invented records only, every address at example.invalid)
through the service's own write API, and nothing else:

- UNDER THE SAME RULES AS THE LIVE READS: refused inside a contained process, with the service's switch anything but
  exactly "true", and for any host but the literal 127.0.0.1 or ::1 (service.live_refusal), read again before every
  request; the credential is the live-only one (service._authorization: read from this process's environment per
  request, sent only to that loopback literal, never after a redirect, never stored, printed or put in a refusal);
- ONLY THE NAMED WRITES: WRITES lists the (method, path) pairs per service; any other, and any path the service's row
  refuses (service.SERVICES[...].refused), is refused before anything is asked;
- ONLY MADE-UP RECORDS: every body passes the kit's synthetic screen and every address in it is at a name ending
  ".invalid", and every web address in it is https on example.com or example.org (or a name under them, the names
  reserved for examples; G69: the Owner's sitting of 2026-12-21 got 400 for a domain with no scheme and a .invalid
  name), or the whole load is refused before the first write;
- G69: WHEN THE SERVICE REFUSES A WRITE (any 4xx), the refusal names the error answer's FIELD NAMES, and its error codes
  and messages only when they hold no value of the record written, no address, no long run of digits and nothing of
  the credential (each other one is counted as withheld): never a record's contents, never the credential. G75 (the
  Owner's sitting D of 2026-12-22): a code is said only as one plain token; a MESSAGE is said only when it also names a
  field of the service's own schema that the loader knows (a field name of the request it sent, or of the service's
  migration profile), so a message naming no known field is withheld and counted however plain it looks;
- IT CHECKS FIRST AND STOPS: before writing it reads what the service holds (through the adapter's own read endpoints)
  and writes only into a service that holds none of the kinds it loads ("empty"); one that holds exactly the maker's
  records already is left as it is ("already loaded", nothing written); anything else (a record the maker did not
  make, or a part of the maker's) is refused, by kind and count only, and nothing is written. The ERP's company and
  chart are the setup wizard's: the company must be exactly the maker's and every account the journals name must
  exist, or it is refused before any write.

It prints and returns counts, kinds and status codes only: never a value of a record or of the credential. It never
deletes, updates or reads a record beyond the check. Nothing here calls a model or sets a switch."""
from __future__ import annotations

import json
import os
import pathlib
import re
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.adapters import recorded as R
from agentic_core.adapters import service as S

ROOT = pathlib.Path(__file__).resolve().parents[2]
LOAD_DIR = ROOT / "integration_tests" / "fixtures" / "services" / "load"
LOAD_KIT = "made-up-load/1"
WRITES: Dict[str, Tuple[Tuple[str, str], ...]] = {
    "twenty": (("POST", "/rest/companies"), ("POST", "/rest/people")),
    "erpnext": (("POST", "/api/resource/Customer"), ("POST", "/api/resource/Journal Entry")),
}
EMPTY, LOADED = "empty", "already loaded"
REFUSE_NOT_MAKERS = ("the service holds {what}: the loader writes only into a service holding none of the kinds it "
                     "loads, or exactly the maker's; nothing was written")
#  G69 (the Owner's sitting of 2026-12-21): a new Twenty workspace comes with demo people, companies and opportunities,
#  which the check reads as records the maker did not make; act 8 removes or soft-deletes them first
TWENTY_DEMO = (" (a new Twenty workspace comes with demo people, companies and opportunities: remove or soft-delete "
               "them first, as docs/OWNER_SITTINGS.md act 8 says, then check again)")
#  G69 - the only web addresses a load may hold: https on the names reserved for examples (RFC 2606)
URL = re.compile(r"(?i)\b([a-z][a-z0-9+.-]{0,15})://([^/\s?#\"']{1,253})")
URL_DOMAINS = ("example.com", "example.org")
HOST_NAME = re.compile(r"[a-z0-9-]{1,63}(?:\.[a-z0-9-]{1,63})+")
BARE_DOMAIN = re.compile(r"(?:[A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,63}(?:[/:?#\\].*)?", re.S)
REFUSE_URL = ("every web address the loader writes is https on example.com or example.org (or a name under them); "
              "nothing was written")
#  G69 - an error answer's parts that may be said: key names that are plain identifiers, and the values of these keys
ERROR_KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,40}")
ERROR_SAID_KEYS = ("statusCode", "status", "error", "errors", "code", "errorCode", "type", "message", "messages")
ERROR_TEXT = re.compile(r"[A-Za-z0-9 _.,:;()'\"\[\]/-]{1,200}")
#  G75 - the keys whose values are messages (said only when naming a known field), and the shape of a code said alone
ERROR_MESSAGE_KEYS = ("message", "messages", "errors")
ERROR_CODE = re.compile(r"[A-Za-z0-9_.-]{1,60}")
FIELD_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]{3,40}")
PROFILES_DIR = ROOT / "agentic_core" / "migration" / "profiles"


class Refused(S.Refused):
    pass


def load_file(service: str, path: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """The fixture maker's load file, refused unless it is the maker's own and holds made-up records only."""
    p = pathlib.Path(path or LOAD_DIR / f"{service}.json")
    if not p.is_file():
        raise Refused("no load file for this service: run the fixture maker (make.py write)", 404)
    doc = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or doc.get("kit") != LOAD_KIT or doc.get("marker") != R.MARKER \
            or doc.get("service") != service or not isinstance(doc.get("writes"), list) or not doc["writes"]:
        raise Refused("a load file is the fixture maker's own (its kit, its marker, its service)")
    svc = S.get(service)
    for w in doc["writes"]:
        why = write_refusal(svc, w.get("method"), w.get("path"))
        if why:
            raise Refused(why, 403)
        why = body_refusal(svc, w.get("body"))
        if why:
            raise Refused(why, 422)
    return doc


def write_refusal(svc: S.Service, method: Any, path: Any) -> Optional[str]:
    p = str(path or "")
    for r in svc.refused:
        if p == r or p.startswith(r.rstrip("/") + "/") or p.lower().startswith(r.lower()):
            return S.REFUSE_REFUSED.format(path=p[:80], why=svc.refused_why)
    if (str(method), p) not in WRITES.get(svc.name, ()):
        return S.REFUSE_PATH.format(method=str(method)[:8], path=p[:80])
    return None


def body_refusal(svc: S.Service, body: Any) -> Optional[str]:
    """Why this body is not made-up records only, or None: the kit's screen, and every address at a .invalid name."""
    if not isinstance(body, dict):
        return "a write's body is one record"
    why = R.synthetic_refusal(body, svc.person_fields, svc.company_fields)
    if why:
        return f"synthetic data only: {why}; nothing was written"
    text = json.dumps(body, ensure_ascii=False)
    for m in R.EMAIL.finditer(text):
        if not m.group(1).lower().endswith(".invalid"):
            return "every address the loader writes is at example.invalid; nothing was written"
    for m in URL.finditer(text):
        host = m.group(2).split(":")[0].lower()
        #  review 1 of G69: the host is plain letters, digits, hyphens and dots only (a backslash or a %-escape in it
        #  is read by URL parsers as the end of the host, so "evil.net\\.example.com" names evil.net)
        if m.group(1) != "https" or "@" in m.group(2) or not HOST_NAME.fullmatch(host) or not any(
                host == d or host.endswith("." + d) for d in URL_DOMAINS):
            return REFUSE_URL
    for v in _leaves(body):
        if isinstance(v, str) and (BARE_DOMAIN.fullmatch(v.strip()) or re.search(r"(?<![a-z]:)//", v)):
            return REFUSE_URL           # a domain name with no scheme (with or without a path), or a "//host" address
    return None


def _leaves(v: Any) -> List[Any]:
    if isinstance(v, dict):
        return [x for k in v for x in _leaves(v[k])]
    if isinstance(v, list):
        return [x for i in v for x in _leaves(i)]
    return [v]


def _secret_in(text: str, secret: str) -> bool:
    """Review 1 of G69: whether TEXT holds any 6-character run of the credential, or a 6+ letter-or-digit word found in
    it (a word that runs past the credential's part, "xx" + part, is caught by the first test)."""
    if not secret:
        return False
    if any(secret[i:i + 6] in text for i in range(max(0, len(secret) - 5))) or secret in text:
        return True
    return any(t in secret for t in re.findall(r"[A-Za-z0-9]{6,}", text))


def _record_words(body: Any) -> set:
    return {w.lower() for v in _leaves(body) if isinstance(v, (str, int)) and not isinstance(v, bool)
            for w in re.findall(r"[A-Za-z0-9]{4,}", str(v))}


def _error_keys(v: Any, out: set, depth: int = 0) -> None:
    if depth > 6:
        return
    if isinstance(v, dict):
        for k, x in v.items():
            if isinstance(k, str) and ERROR_KEY.fullmatch(k):
                out.add(k)
            _error_keys(x, out, depth + 1)
    elif isinstance(v, list):
        for x in v[:50]:
            _error_keys(x, out, depth + 1)


def _sayable(text: str, body: Any, secret: str) -> bool:
    """Whether one error code or message may be printed: plain short text holding no word of the record written (a
    word of 4 or more letters or digits from any of its values), no address, no run of 5 digits and nothing of the
    credential."""
    if not ERROR_TEXT.fullmatch(text) or "@" in text or "://" in text or re.search(r"[0-9]{5}", text):
        return False
    if _secret_in(text, secret):
        return False
    low = text.lower()
    if any(w in low for w in _record_words(body)):
        return False
    #  review 1 of G75: a value or the credential split across words or punctuation ("77 00 90 01 20", "ard elo .mo",
    #  "tk_Zq 9Xw2L m8Rt4") is found with every character but letters and digits taken out of both sides; and a whole
    #  value of 3 or more characters is withheld in a code as in a message
    flat = _squash(text)
    if any(len(v) >= 4 and v in flat for v in (_squash(str(x)) for x in _leaves(body)
                                                if isinstance(x, (str, int)) and not isinstance(x, bool))):
        return False
    sq = _squash(secret)
    if sq and any(sq[i:i + 6] in flat for i in range(max(1, len(sq) - 5))):
        return False
    return not any(v in low for v in _record_values(body))


def _squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _body_keys(v: Any, out: set, depth: int = 0) -> None:
    if depth > 6:
        return
    if isinstance(v, dict):
        for k, x in v.items():
            if isinstance(k, str) and FIELD_WORD.fullmatch(k) and not k.startswith("$"):
                out.add(k)
            _body_keys(x, out, depth + 1)
    elif isinstance(v, list):
        for x in v[:50]:
            _body_keys(x, out, depth + 1)


def known_fields(svc: S.Service, body: Any) -> set:
    """G75: the field names of the service's schema the loader knows: every key of the request it sent, and every field
    its migration profile reads from the service's export (a line's field or from, and the person and company fields;
    never a name a line renames it to, nor a rule's: those are the platform's). Names of 4 to 41 identifier characters
    only."""
    out: set = set()
    _body_keys(body, out)
    try:
        prof = json.loads((PROFILES_DIR / f"{svc.name}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        prof = {}
    for e in (prof.get("exports") or []) if isinstance(prof, dict) else []:
        if not isinstance(e, dict):
            continue
        spec = e.get("spec") if isinstance(e.get("spec"), dict) else {}
        names = list(e.get("person_fields") or []) + list(e.get("company_fields") or [])
        for ln in list(spec.get("lines") or []):
            if isinstance(ln, dict):
                names += [ln.get(k) for k in ("field", "from")]
        out |= {n for n in names if isinstance(n, str) and FIELD_WORD.fullmatch(n)}
    return out


def _record_values(body: Any) -> List[str]:
    return [str(v).strip().lower() for v in _leaves(body)
            if isinstance(v, (str, int, float)) and not isinstance(v, bool) and len(str(v).strip()) >= 3]


def _message_sayable(text: str, body: Any, secret: str, fields: set) -> bool:
    """G75: a message is said only when it is sayable (see _sayable), names a known field of the service's schema and
    holds no value of the record sent (a whole value of 3 or more characters, or a word of one)."""
    if not _sayable(text, body, secret):
        return False
    low = text.lower()
    if any(v in low for v in _record_values(body)):
        return False
    return any(w in fields for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text))


def error_detail(svc: S.Service, answer: Any, body: Any) -> str:
    """What may be said of a service's error answer to one write: its field names, and its codes and messages that
    hold no record value (see _sayable); the others counted as withheld. Never a value of the record or the
    credential."""
    if not isinstance(answer, (dict, list)):
        return "the error answer is not JSON (no detail)"
    found: set = set()
    _error_keys(answer, found)
    secret = os.environ.get(svc.credential_env or "", "") if svc.credential_env else ""
    #  review 1 of G69: a field name is said only when it holds no word of the record and nothing of the credential
    #  (an answer may key its errors by the value refused); the others are counted
    words = _record_words(body)
    keys = {k for k in found if not _secret_in(k, secret) and not any(w in k.lower() for w in words)}
    keys_withheld = len(found) - len(keys)
    said: List[str] = []
    withheld = 0
    fields = known_fields(svc, body)

    def ok(k: str, text: str) -> bool:
        #  G75: a code is one plain token; a message (or a code that is not one token) must name a known field
        if k not in ERROR_MESSAGE_KEYS and ERROR_CODE.fullmatch(text):
            return _sayable(text, body, secret)
        return _message_sayable(text, body, secret, fields)

    def visit(v: Any, depth: int = 0) -> None:
        nonlocal withheld
        if depth > 6:
            return
        if isinstance(v, dict):
            for k, x in v.items():
                if k in ERROR_SAID_KEYS and isinstance(x, (str, int)) and not isinstance(x, bool):
                    if ok(k, str(x)):
                        said.append(f"{k} {str(x)}")
                    else:
                        withheld += 1
                elif k in ERROR_SAID_KEYS and isinstance(x, list) and all(isinstance(i, str) for i in x):
                    for i in x[:10]:
                        if ok(k, i):
                            said.append(f"{k}: {i}")
                        else:
                            withheld += 1
                else:
                    visit(x, depth + 1)
        elif isinstance(v, list):
            for x in v[:50]:
                visit(x, depth + 1)
    visit(answer)
    secret = ""
    parts = [f"the error answer's fields: [{', '.join(sorted(keys)[:30]) or '(none)'}]"]
    if said:
        parts.append("its codes and messages: " + "; ".join(said[:10]))
    if keys_withheld:
        parts.append(f"{keys_withheld} field name(s) withheld (they may hold a record's values or the credential)")
    if withheld:
        parts.append(f"{withheld} message(s) withheld (they may hold a record's values, or name no field the loader "
                     "knows)")
    return "; ".join(parts)


class Writer:
    """The loader's transport: POST only, to the named writes, on the live rules (see the module's words)."""

    def __init__(self, svc: S.Service, host: str = "127.0.0.1", port: Optional[int] = None):
        why = S.live_refusal(svc, host)
        if why:
            raise Refused(why, 403)
        self.svc, self.host, self.port = svc, str(host), int(port or svc.port)
        if not 0 < self.port < 65536:
            raise Refused("a port is 1 to 65535", 422)
        self.writes: List[Tuple[str, str, int]] = []

    def post(self, path: str, body: Dict[str, Any]) -> Any:
        why = write_refusal(self.svc, "POST", path) or body_refusal(self.svc, body)
        if why:
            raise Refused(why, 403)
        why = S.live_refusal(self.svc, self.host)            # read again at every write
        if why:
            raise Refused(why, 403)
        status, answer = S._live(self.svc, self.host, self.port, "POST", path, None, body)
        self.writes.append(("POST", path, int(status)))
        if status not in (200, 201):
            detail = f"; {error_detail(self.svc, answer, body)}" if 400 <= int(status) < 500 else ""
            raise Refused(f"the service answered {int(status)} to POST {path}: the load stopped after "
                          f"{len(self.writes) - 1} write(s){detail}", 502)
        return answer


def _twenty_state(client: S.Client, doc: Dict[str, Any]) -> str:
    from agentic_core.adapters import twenty as TW
    try:
        people = TW._pages(client, "/rest/people", "people")
        companies = TW._pages(client, "/rest/companies", "companies")
    except S.Refused as e:
        if str(e).startswith("synthetic data only"):     # G69: the workspace's demo records read as a person's
            raise Refused(str(e) + TWENTY_DEMO, e.status) from None
        raise
    if not people and not companies:
        return EMPTY
    exp = doc["expect"]
    names = sorted(str(c.get("name")) for c in companies)
    emails = sorted(str(((p.get("emails") or {}).get("primaryEmail")) or "").lower() for p in people)
    if names == sorted(exp["companies"]) and emails == sorted(exp["people"]):
        return LOADED
    other = sum(1 for n in names if n not in exp["companies"]) + sum(1 for e in emails if e not in exp["people"])
    what = (f"{other} record(s) the fixture maker did not make" if other else
            f"part of the maker's records ({len(companies)} companies, {len(people)} people)")
    raise Refused(REFUSE_NOT_MAKERS.format(what=what) + TWENTY_DEMO, 409)


def _erpnext_state(client: S.Client, doc: Dict[str, Any]) -> str:
    from agentic_core.adapters import erpnext as EN
    exp = doc["expect"]
    companies = EN._resource(client, "Company", ("name",))
    if [c.get("name") for c in companies] != [exp["company"]]:
        raise Refused(f"the service holds {len(companies)} company(ies), not exactly the maker's one: make it in the "
                      "setup wizard as act 8 says; nothing was written", 409)
    flt = [["company", "=", exp["company"]]]
    accounts = {str(a.get("name")) for a in EN._resource(client, "Account", ("name",), flt)}
    missing = [a for a in exp["accounts"] if a not in accounts]
    if missing:
        raise Refused(f"the company's chart lacks {len(missing)} account(s) the journals name ("
                      + ", ".join(missing) + "): choose the standard chart in the setup wizard; nothing was written",
                      409)
    customers = sorted(str(c.get("name")) for c in EN._resource(client, "Customer", ("name",)))
    gl = EN._resource(client, "GL Entry", ("name", "voucher_no", "remarks"), flt)
    if not customers and not gl:
        return EMPTY
    tagged = {str(e.get("voucher_no")) for e in gl if doc["tag"] in str(e.get("remarks") or "")}
    untagged = sum(1 for e in gl if doc["tag"] not in str(e.get("remarks") or ""))
    if customers == sorted(exp["customers"]) and not untagged and len(tagged) == exp["journal_entries"]:
        return LOADED
    other = sum(1 for c in customers if c not in exp["customers"]) + untagged
    what = (f"{other} record(s) the fixture maker did not make" if other else
            f"part of the maker's records ({len(customers)} customers, {len(tagged)} journal entries)")
    raise Refused(REFUSE_NOT_MAKERS.format(what=what), 409)


def state(service: str, host: str = "127.0.0.1", port: Optional[int] = None,
          doc: Optional[Dict[str, Any]] = None) -> str:
    """EMPTY or LOADED; refused for anything else (see the module's words). Reads only."""
    svc = S.get(service)
    doc = doc or load_file(service)
    client = S.Client(svc, live=True, host=host, port=port)
    return {"twenty": _twenty_state, "erpnext": _erpnext_state}[service](client, doc)


def _resolve(v: Any, ids: Dict[str, str]) -> Any:
    if isinstance(v, dict):
        if set(v) == {"$ref"}:
            if v["$ref"] not in ids:
                raise Refused("a load refers to a record not written before it", 422)
            return ids[v["$ref"]]
        return {k: _resolve(x, ids) for k, x in v.items()}
    if isinstance(v, list):
        return [_resolve(x, ids) for x in v]
    return v


def _new_id(answer: Any) -> Optional[str]:
    """The id the service gave a written record: the CRM answers {data: {createX: {id}}}, the ERP {data: {name}}
    (both from memory)."""
    data = (answer or {}).get("data") if isinstance(answer, dict) else None
    if isinstance(data, dict):
        if isinstance(data.get("id"), str):
            return data["id"]
        inner = [x for x in data.values() if isinstance(x, dict)]
        if len(inner) == 1 and isinstance(inner[0].get("id"), str):
            return inner[0]["id"]
        if isinstance(data.get("name"), str):
            return data["name"]
    return None


def load(service: str, host: str = "127.0.0.1", port: Optional[int] = None,
         path: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """Check, then write the maker's records (only into an empty service). Returns counts and the state only."""
    svc = S.get(service)
    doc = load_file(service, path)
    writer = Writer(svc, host, port)                          # refused here, before the check reads anything
    st = state(service, host, port, doc)
    if st == LOADED:
        return {"service": service, "state": LOADED, "written": 0}
    ids: Dict[str, str] = {}
    for w in doc["writes"]:
        answer = writer.post(w["path"], _resolve(w["body"], ids))
        if w.get("ref"):
            got = _new_id(answer)
            if not got:
                raise Refused(f"the service gave no id for a written record: the load stopped after "
                              f"{len(writer.writes)} write(s)", 502)
            ids[w["ref"]] = got
    return {"service": service, "state": "loaded", "written": len(writer.writes),
            "by_path": {p: sum(1 for _, q, _s in writer.writes if q == p) for _, p in WRITES[service]}}


def ports_refusal(resolved: Any) -> List[str]:
    """Every published port of a resolved compose file (docker compose config --format json) that is not bound to a
    loopback literal, named by service and container port only; [] when every one is. A host network is refused."""
    out: List[str] = []
    services = (resolved or {}).get("services") if isinstance(resolved, dict) else None
    if not isinstance(services, dict) or not services:
        return ["the file is not a resolved compose file (docker compose config --format json)"]
    for name, sv in sorted(services.items()):
        sv = sv if isinstance(sv, dict) else {}
        if str(sv.get("network_mode") or "") == "host":
            out.append(f"{name}: the host's network (every port the service opens is on every address)")
        for p in sv.get("ports") or []:
            if not isinstance(p, dict):
                out.append(f"{name}: a port in short form (resolve it with docker compose config --format json)")
                continue
            if str(p.get("host_ip") or "") not in S.LOOPBACK_LITERALS:
                out.append(f"{name}: port {p.get('target')} is published on every address, not 127.0.0.1")
    return out
