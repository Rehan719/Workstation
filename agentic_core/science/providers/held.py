"""G33 (merged round; W2322, P10.17 clause 1) - THE SECOND PROVIDER SET IS HELD, NEVER FETCHED.

OpenAlex, NCBI E-utilities (PubMed), arXiv and ClinicalTrials.gov are added by P10.6's adapter contract
(agentic_core/science/providers/__init__.py: DECLARED, search, the RECORD shape, the join), but NONE OF THEM IS A LIVE
OUTSIDE CONNECTION. Each answers only from a HELD COPY: a file of the provider's own response shape that the Owner
obtained themselves, outside the platform, put in the data root (science/held/<provider>/<file>) and recorded by their
own command on the machine:

    python -m agentic_core.owner_records science-held-source release --provider openalex --held works.json \\
        --licence "the licence as the Owner read it" \\
        --attest licence_read=yes:YYYY-MM-DD --attest obtained_outside_the_platform=yes:YYYY-MM-DD

That record binds the provider, the file's name, the sha256 of its bytes and the licence the Owner read (the
provider's licence is RECORDED with every held copy, and every record read from it carries it). This module opens no
socket, names no provider host, and imports nothing that sends: no adapter here calls the egress gate.

ADMISSION, IN THIS ORDER (state(provider) -> {admitted, why, files}):
  1. the provider is one of PROVIDERS;
  2. its terms row of docs/SOURCES.json is present (the row records what is known of the licence, and what may be
     KEPT: permits_keeping; a row not read keeps nothing but the metadata);
  3. the Owner's held-source records read whole (holds._owner_records: kept by the platform's user, each record exactly
     what owner_records writes, every attestation the Owner's yes); a store not read whole admits nothing;
  4. at least one recorded file is present as a plain file (not a link), within MAX_FILE_BYTES, whose bytes hash to
     the digest recorded. A file changed after its record, or withdrawn, is not read.
A held copy is as old as the Owner's file: every answer says "held copy recorded <date>", never "current".

SEARCH. The compiled query of P10.7 (search.compile_query) is read here, deterministically: each word outside a group
must appear, a group "(a OR b)" needs one of its alternatives, every alternative's words must all appear; matched on
whole words, case and accents folded, in the record's title and abstract (or a trial's titles and summary). No model
matches anything. At most rows x MAX_PAGES matches are returned, and a search that matched more says so.

Nothing here decides, approves or edits: it reads the Owner's file and answers records."""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import pathlib
import re
import stat as _stat
import unicodedata
from typing import Any, Callable, Dict, List, Optional

from agentic_core.science.providers import MAX_PAGES, not_searched, searched

ROOT = pathlib.Path(__file__).resolve().parents[3]
SOURCES = ROOT / "docs" / "SOURCES.json"
#  each held provider: its terms row in docs/SOURCES.json and the form of its held file
PROVIDERS: Dict[str, Dict[str, str]] = {
    "openalex": {"row": "openalex-data-licence", "form": "json", "name": "OpenAlex"},
    "ncbi": {"row": "ncbi-eutilities-terms", "form": "json", "name": "NCBI E-utilities (PubMed)"},
    "arxiv": {"row": "arxiv-metadata-licence", "form": "xml", "name": "arXiv"},
    "ctgov": {"row": "clinicaltrials-gov-terms", "form": "json", "name": "ClinicalTrials.gov"},
}
#  who says a held record's fields (each adapter's BY) -> its provider here
SAYERS = {"openalex": "openalex", "pubmed": "ncbi", "arxiv": "arxiv", "clinicaltrials.gov": "ctgov"}
HELD_DIR = ("science", "held")
HELD_KIND = "science-held-source"
HELD_STORE = "owner_science_held_sources.json"
HELD_FIELDS = ("provider", "file", "licence")
HELD_FP = "held_digest"
HELD_ATTESTATIONS = {
    "licence_read": "the Owner read the provider's licence and terms and holds this file under them; the licence "
                    "recorded here is the one they read",
    "obtained_outside_the_platform": "the Owner obtained this file themselves, outside the platform: the platform "
                                     "fetched nothing and connected to no provider",
}
MAX_FILE_BYTES = 20_000_000
#  G33 review 1: what reading an item not of the provider's shape raises (a held copy is untrusted)
UNSHAPED = (AttributeError, TypeError, ValueError, KeyError, IndexError, RecursionError)
MAX_ITEMS = 5000
_FILE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}\.(?:json|xml)\Z")
HELD_SAID = "answered from the Owner's held copy recorded {at}; nothing was fetched and no provider was asked"

NO_PROVIDER = "no held provider of that name"
NO_ROW = "the provider's terms row is not in docs/SOURCES.json, so its held copy is not read"
RECORDS_UNREAD = "the Owner's held-source records could not be read whole, so no held copy is read"
NO_COPY = "no held copy is recorded by the Owner for this provider, so nothing was searched"
CHANGED = "its bytes are not the ones the Owner recorded (changed, missing, a link, or too large): not read"


class Refused(ValueError):
    pass


def held_path(provider: str, name: str = "") -> pathlib.Path:
    from agentic_core.config import data_path
    return data_path(*HELD_DIR, provider, name) if name else data_path(*HELD_DIR, provider)


def store_path() -> pathlib.Path:
    from agentic_core.config import data_path
    return data_path(HELD_STORE)


def held_fields(body: Dict[str, Any]) -> Dict[str, Any]:
    """A held-source record's own fields (the reader's check that a record is whole): provider, file, licence."""
    if not isinstance(body, dict) or set(body) != set(HELD_FIELDS):
        raise ValueError("a held-source record names the provider, the file and the licence, and nothing else")
    if body["provider"] not in PROVIDERS:
        raise ValueError(f"the provider is one of {', '.join(PROVIDERS)}")
    if not (isinstance(body["file"], str) and _FILE.match(body["file"])):
        raise ValueError("the file is a name in the provider's held folder (letters, digits, . _ -; .json or .xml)")
    lic = body["licence"]
    if not (isinstance(lic, str) and lic.strip() and len(lic) <= 200 and "\n" not in lic):
        raise ValueError("the licence is the words the Owner read, on one line, at most 200 characters")
    return {k: body[k] for k in HELD_FIELDS}


def records() -> List[Dict[str, Any]]:
    """The Owner's held-source records, read whole (raises when not: the caller admits nothing)."""
    from agentic_core import holds as H
    return H._owner_records(store_path(), HELD_KIND, HELD_FP, held_fields, HELD_ATTESTATIONS)


def _read_bytes(path: pathlib.Path) -> Optional[bytes]:
    """The file's bytes when it is a plain file (not a link, in no linked folder below the data root) within the cap;
    else None."""
    try:
        for p in [path] + list(path.parents)[:3]:
            if os.path.islink(p):
                return None
        st = os.lstat(path)
        if not _stat.S_ISREG(st.st_mode) or st.st_size > MAX_FILE_BYTES:
            return None
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
        fd = os.open(str(path), flags)
        with os.fdopen(fd, "rb") as fh:
            data = fh.read(MAX_FILE_BYTES + 1)
        return data if len(data) <= MAX_FILE_BYTES else None
    except OSError:
        return None


def digest_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def subject(action: str, given: Dict[str, Any]) -> Dict[str, Any]:
    """What the Owner's command records (owner_records' kind science-held-source): the file's digest as it is on
    the machine now, with the provider, the file's name and the licence the Owner read. Refused (ValueError) when the
    file is not a plain file in the provider's held folder."""
    fields = held_fields(given)
    data = _read_bytes(held_path(fields["provider"], fields["file"]))
    if data is None:
        raise ValueError(f"science/held/{fields['provider']}/{fields['file']} is not a plain file of at most "
                         f"{MAX_FILE_BYTES} bytes in the data root: put the copy there first")
    records()                                            # a store not read whole: nothing is added to it
    return {HELD_FP: digest_of(data), **fields}


def _row(provider: str) -> Optional[Dict[str, Any]]:
    try:
        doc = json.loads(SOURCES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    want = PROVIDERS[provider]["row"]
    return next((r for r in doc.get("rows") or [] if isinstance(r, dict) and r.get("id") == want), None)


def may_keep(provider: str, what: str) -> bool:
    """Whether the provider's terms row, as read, lets this platform KEEP `what` ("abstract", "full_text") of a held
    record: only a row read and current that lists it in permits_keeping (a row not read keeps metadata only)."""
    r = _row(provider) if provider in PROVIDERS else None
    return bool(r and r.get("status") == "current" and what in (r.get("permits_keeping") or []))


def state(provider: str) -> Dict[str, Any]:
    """Admission of a held provider (see the module's words): {admitted, why, files, licence_row}."""
    if provider not in PROVIDERS:
        return {"admitted": False, "why": NO_PROVIDER, "files": []}
    row = _row(provider)
    if row is None:
        return {"admitted": False, "why": NO_ROW, "files": [], "licence_row": PROVIDERS[provider]["row"]}
    base = {"licence_row": row["id"], "row_status": row.get("status"),
            "licence_named": row.get("licence_named"), "provider_name": PROVIDERS[provider]["name"]}
    try:
        from agentic_core import holds as H
        latest = H._latest(records(), HELD_FP)
    except Exception:                                   # noqa: BLE001 - a store not read whole admits nothing
        return {"admitted": False, "why": RECORDS_UNREAD, "files": [], **base}
    files = []
    for fp, r in latest.items():
        if r.get("action") != "release" or r.get("provider") != provider:
            continue
        data = _read_bytes(held_path(provider, r["file"]))
        ok = data is not None and digest_of(data) == fp
        files.append({"file": r["file"], "digest": fp, "licence": r["licence"], "recorded_at": r["at"],
                      "read": ok, "said": HELD_SAID.format(at=r["at"]) if ok else CHANGED})
    files.sort(key=lambda f: (f["recorded_at"], f["file"]))
    if not any(f["read"] for f in files):
        return {"admitted": False, "why": NO_COPY, "files": files, **base}
    return {"admitted": True, "why": None, "files": files, **base}


def copies(provider: str) -> List[Dict[str, Any]]:
    """Each admitted held copy of the provider: {file, digest, licence, recorded_at, data} (the bytes hashed are the
    bytes returned)."""
    st = state(provider)
    out = []
    for f in st["files"] if st["admitted"] else []:
        if not f["read"]:
            continue
        data = _read_bytes(held_path(provider, f["file"]))
        if data is not None and digest_of(data) == f["digest"]:
            out.append({**{k: f[k] for k in ("file", "digest", "licence", "recorded_at")}, "data": data})
    return out


# ── the query, read here ───────────────────────────────────────────────────────────────────────────────────────────
def fold(text: Any) -> str:
    t = unicodedata.normalize("NFKD", str(text or "")).casefold()
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " " + " ".join(re.findall(r"[0-9a-z]+", t)) + " "


def groups(query: str) -> List[List[List[str]]]:
    """The compiled query as groups of alternatives, each alternative its folded words: a group matches when one
    alternative's words all appear; a record matches when every group does."""
    out: List[List[List[str]]] = []
    for m in re.finditer(r"\(([^()]*)\)|([^\s()]+)", str(query or "")):
        if m.group(1) is not None:
            alts = [fold(a).split() for a in re.split(r"\s+OR\s+", m.group(1)) if fold(a).split()]
            if alts:
                out.append(alts)
        elif m.group(2) != "OR" and fold(m.group(2)).split():
            out.append([fold(m.group(2)).split()])
    return out


def matches(gs: List[List[List[str]]], text: str) -> bool:
    if not gs:
        return False
    t = fold(text)
    return all(any(all(f" {w} " in t for w in alt) for alt in g) for g in gs)


def _at() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def search(provider: str, items_of: Callable[[bytes], List[Any]], text_of: Callable[[Any], str],
           record_of: Callable[[Any, str, str], Dict[str, Any]], plan: Dict[str, Any]) -> Dict[str, Any]:
    """One held provider's search over its admitted copies, in the RECORD shape of the adapter contract."""
    st = state(provider)
    if not st["admitted"]:
        return not_searched({"kind": "unavailable", "said": st["why"]})
    rows = plan.get("rows", 20)
    rows = rows if type(rows) is int and 1 <= rows <= 50 else 20
    gs = groups(plan.get("query") or "")
    found, matched, said_at = [], 0, []
    for c in copies(provider):
        try:
            items = items_of(c["data"])
        except Refused as why:
            return not_searched({"kind": "malformed", "said": f"the held copy {c['file']} could not be read: {why}"})
        for it in items[:MAX_ITEMS]:
            #  G33 review 1: a held copy is untrusted - an item whose fields are not of the provider's shape (a list
            #  where a map is read, a number where a list is) refuses the copy as malformed, never a crash
            try:
                hit = matches(gs, text_of(it))
                rec = record_of(it, c["recorded_at"], c["licence"]) if hit and len(found) < rows * MAX_PAGES \
                    else None
            except UNSHAPED:
                return not_searched({"kind": "malformed",
                                     "said": f"the held copy {c['file']} could not be read: an item is not of "
                                             f"the provider's shape"})
            if hit:
                matched += 1
                if rec is not None:
                    rec["held"] = {"file": c["file"], "digest": c["digest"], "recorded_at": c["recorded_at"]}
                    found.append(rec)
        said_at.append(c["recorded_at"])
    out = searched(found, matched, min(MAX_PAGES, max(1, -(-len(found) // rows))), matched > len(found))
    out["held"] = HELD_SAID.format(at=max(said_at)) if said_at else None
    return out


def json_items(data: bytes, *path: str) -> List[Any]:
    """The list at PATH of a held JSON copy (a copy that is not JSON, or holds no such list, is refused)."""
    try:
        doc = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise Refused("it is not UTF-8 JSON") from None
    for k in path:
        doc = doc.get(k) if isinstance(doc, dict) else None
    if not isinstance(doc, list):
        raise Refused(f"it holds no list at {'.'.join(path) or 'its top'}")
    return [x for x in doc if isinstance(x, dict)]


def xml_root(data: bytes):
    """A held XML copy parsed with no document type and no entity declared (refused otherwise: nothing in a held file
    expands or reaches outside it)."""
    import xml.etree.ElementTree as ET
    import xml.parsers.expat as _expat
    head = data[:4096].lower()
    if b"<!doctype" in data.lower() or b"<!entity" in data.lower() or b"<!element" in head:
        raise Refused("it declares a document type or an entity, which a held copy may not")
    #  G33 review 1: the byte test above reads only an ASCII-compatible copy; a copy in UTF-16 (which the parser reads,
    #  with or without a byte-order mark) hides its declarations from it. The parser itself is asked first, in
    #  whatever encoding the copy is: any document type or entity declaration refuses the copy before it is parsed.
    class _Declared(Exception):
        pass

    def _refuse(*_a):
        raise _Declared()
    pre = _expat.ParserCreate()
    pre.StartDoctypeDeclHandler = _refuse
    pre.EntityDeclHandler = _refuse
    pre.UnparsedEntityDeclHandler = _refuse
    pre.ElementDeclHandler = _refuse
    pre.ExternalEntityRefHandler = _refuse
    try:
        pre.Parse(data, True)
    except _Declared:
        raise Refused("it declares a document type or an entity, which a held copy may not") from None
    except _expat.ExpatError:
        raise Refused("it is not well-formed XML") from None
    try:
        return ET.fromstring(data)
    except ET.ParseError:
        raise Refused("it is not well-formed XML") from None


def status() -> Dict[str, Any]:
    """Every held provider's admission, its copies (names, digests, licence, when recorded) and its row; no bytes."""
    return {"providers": {p: state(p) for p in PROVIDERS},
            "never": "no held provider connects to anything: each answers only from the Owner's recorded copy"}
