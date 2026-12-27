"""NAMED PRODUCTS, OFFLINE, ON FIXTURES; ROUND TRIPS WITH THE SEPARATE ERP AND CRM (W3117, merged round G39 BM-16;
P16.19, P16.20).

THE PROFILES (agentic_core/migration/profiles/<product>.json, one per named product): each is a mapping profile in
BM-05's language (spec.py: every export's spec sealed with its version and digest) for that product's export files,
with:
  fixture_basis  exactly one of the two wordings the recorded-fixture kit allows (recorded.basis_refusal): "read from
                 <where> on <date>" or "from memory; the export shape is unverified". The proxy refused the vendors'
                 documentation, so every profile here says the second. Any other wording is refused (P16.19 clause 1);
  verified       "not verified against the live service", word for word;
  built_on       that it was built on fixtures only (integration_tests/fixtures/migration/products/, written by the
                 fixture maker from invented records; the separate services' recordings for the ERP and the CRM).
No account, API call or vendor sandbox was used; nothing is fetched.

A PROFILE'S RUN (run): each export landed through the staging zones (screens, quarantine, raw), normalised and
validated by its spec, each validated record imported by execute.upsert, then every record of the upload accounted in
the fidelity ledger with exactly one disposition: imported records operational, a record the spec or the rules held
for a person unresolved, a record refused by field failed. ZERO UNACCOUNTED: the ledger refuses an identity with no
disposition, so a run that returns has accounted every record it read.

THE CUSTOMER_IMPORT CLASS IS KEPT. Every run and round trip runs declared customer_import (ai/data_class.py), so any
model call inside one is refused by the gateway: none of it reaches a model. THE FIELD REFUSALS (field_refusal, also
over every spec line: spec_field_refusal): a credential field or value (crosswalk.secret_refusal), a pay field
(salary, pay, rate, wage and their spellings), a performance field (a score, rating, appraisal, ranking) and
religious content (the religious-content screen) are refused, naming the field and never its value.

THE ROUND TRIP (roundtrip; P16.20): over the separate services' adapters (agentic_core/adapters/twenty.py and
erpnext.py, on their recordings; no service code imported), the synthetic company and contacts are exported, imported
through the run above, re-exported through BM-18's bundle (migration/bundle.py, A08's snapshot format), and the
canonical forms compared record by record: the re-exported values must equal what the profile maps from the source,
exactly, and every field that differs from the source must be explained by a line of the profile (dropped, renamed,
normalised, written), recorded with its disposition and the line's id. A difference no line explains is UNACCOUNTED:
the round trip is refused and the record says so. The bundle's server copy is removed once read.

EXPORTS ARE INJECTION-SAFE: export_table writes the imported records of one export as CSV or XLSX through G16's
neutraliser (screens.export_csv, screens.export_xlsx): a cell a spreadsheet could read as a formula is written as text.

ISOLATION. Every read and write is the mandate's: a run, a round trip and a table are the representative's (fidelity
and the bundle check it again), a read is crosswalk.reach's (the representative, or an administrator under a current
grant on the customer business); another person's mandate is "no such mandate", exactly as an unknown id.

THE RECORD (data/migrations/<mandate_id>/products.json): runs and round trips by id, holding ids, counts, field names
from the profile, the platform's own source references, line ids and canonical digests keyed under the mandate's key;
never a value of a record. Erased through the one journal (erase_person.SUBJECT_HOOKS "migrations/products"): one
subject's difference rows become tombstones, the whole mandate's every row; the replay does it again after a restore.

No machine decides or cuts over: nothing here writes the authority register, posts to a ledger or approves anything.
Nothing here calls a model, sets a switch, reaches the network or deletes an entity."""
from __future__ import annotations

import datetime
import hashlib
import io
import json
import pathlib
import re
import tempfile
import uuid
import zipfile
from typing import Any, Dict, Iterable, List, Optional, Tuple

from agentic_core.migration import field_words as FW, mandate as M

API = "products/1"
PROFILES_DIR = pathlib.Path(__file__).resolve().parent / "profiles"
PROFILE_KEYS = {"profile", "product", "kind", "source", "fixture_basis", "verified", "built_on", "exports", "note"}
EXPORT_KEYS = {"export", "file", "object_type", "person_fields", "company_fields", "spec"}
KINDS = ("accounting", "crm", "commerce", "office", "messaging", "project", "knowledge", "code", "erp")
BUILT_ON = "built on fixtures only (invented records); no account, API call or vendor sandbox was used"
SERVICE_SOURCES = ("service:twenty", "service:erpnext")
PROFILE_NAME = re.compile(r"^[a-z][a-z0-9_]{1,40}\Z")
FILE_NAME = re.compile(r"^[A-Za-z0-9_-]{1,60}(?:/[A-Za-z0-9_.-]{1,80}){0,2}\.[a-z]{2,6}\Z")
DISPOSITIONS = ("dropped by the profile", "renamed by the profile", "normalised by the profile",
                "written by the profile")
UNACCOUNTED = "unaccounted: no line of the profile explains this difference"
#  the field refusals: the ONE pay and performance list (migration/field_words.py, merged round G89 FU-2847), read
#  by BM-11's people writer too (org/imported_people.py), its digits drawn like letters read as letters (FU-2850)
PAY_WORDS, PERFORMANCE_WORDS = FW.PAY_WORDS, FW.PERFORMANCE_WORDS
PAY_STEMS, PERFORMANCE_STEMS, LOOKALIKES = FW.PAY_STEMS, FW.PERFORMANCE_STEMS, FW.LOOKALIKES
PAY_REFUSED = "a pay field is never imported ({name}): pay history arrives only as finance records (BM-12)"
PERFORMANCE_REFUSED = "no performance score or inference is imported ({name})"
RELIGIOUS_REFUSED = "religious content is never imported into a business's records ({name})"
#  review 1 of G39: a field named for a person's religion (its value is religious content whatever it says), and the
#  stems read inside a glued name ("basesalary", "performancescore", "userpassword"): long enough to name only these
RELIGIOUS_WORDS = ("religion", "religions", "religious", "faith", "faiths", "denomination", "worship", "creed",
                   "church", "mosque", "synagogue", "temple", "gurdwara", "sect")
RELIGIOUS_STEMS = ("religio", "denomination")
SECRET_STEMS = ("password", "passwd", "passphrase", "apikey", "privatekey", "accesstoken", "authtoken", "secretkey")
ERASED = "(erased)"


class Refused(ValueError):
    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


class Unaccounted(Refused):
    """A round trip found a difference no line of the profile explains; its record says which."""

    def __init__(self, record: Dict[str, Any]):
        n = sum(len(e["unaccounted"]) for e in record["exports"])
        super().__init__(f"the round trip has {n} difference(s) no line of the profile explains ({UNACCOUNTED})", 409)
        self.record = record


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ── the field refusals ───────────────────────────────────────────────────────────────────────────────────────────

_field_words = FW.field_words
_folded = FW.folded


def name_refusal(name: Any) -> Optional[str]:
    """Why a field of this name is never imported (a credential, a pay, a performance or a religion field), or None.
    Read by its words and, for the long stems, inside a glued name; case, look-alike letters and invisible characters
    do not hide one (review 1 of G39)."""
    from agentic_core.migration.crosswalk import _secret_name
    n = str(name)
    kind = FW.pay_or_performance(n)
    if kind == "pay":
        return PAY_REFUSED.format(name=n[:40])
    if kind == "performance":
        return PERFORMANCE_REFUSED.format(name=n[:40])
    for f in FW.readings(n):                            # G89 (FU-2850): "r3ligion", "p4ssword" read as letters
        words = _field_words(f)
        glued = re.sub(r"[^a-z0-9]+", "", f.lower())
        if any(w in RELIGIOUS_WORDS for w in words) or any(s in glued for s in RELIGIOUS_STEMS):
            return RELIGIOUS_REFUSED.format(name=n[:40])
    if _secret_name(n) or any(_secret_name(f) or any(s in re.sub(r"[^a-z0-9]+", "", f.lower()) for s in SECRET_STEMS)
                              for f in FW.readings(n)):
        return f"a field named like a password, hash or token is never imported ({n[:40]})"
    return None


def field_refusal(values: Any) -> Optional[str]:
    """Why a record is refused by field (at any depth), or None: a credential, pay or performance field, a value shaped
    like a secret, or religious content in any text value. Names the field, never its value."""
    from agentic_core.migration.crosswalk import secret_refusal
    from agentic_core.religious_domain.subject_screen import screen_religious_content

    def walk(v: Any, path: str) -> Optional[str]:
        if isinstance(v, dict):
            for k, x in v.items():
                why = name_refusal(k) if x not in (None, "", [], {}) else None
                if why:
                    return why
                why = walk(x, f"{path}.{k}" if path else str(k))
                if why:
                    return why
        elif isinstance(v, list):
            for x in v:
                why = walk(x, path)
                if why:
                    return why
        elif isinstance(v, str) and v.strip():
            if screen_religious_content(v).get("flagged"):
                return RELIGIOUS_REFUSED.format(name=(path or "a value")[:40])
        return None
    why = walk(values, "")
    if why:
        return why
    return secret_refusal(values)


def spec_field_refusal(spec_doc: Dict[str, Any]) -> Optional[str]:
    """Why a profile's spec carries a refused field forward, or None: an accepted line other than drop that reads or
    writes a credential, pay or performance field. Such a field may only be dropped, with its reason."""
    from agentic_core.migration import spec as S
    for ln in spec_doc.get("lines") or []:
        if ln.get("status", "accepted") != "accepted" or ln.get("op") == "drop":
            continue
        for f in S._read_fields(ln) + S._target_fields(ln):
            why = name_refusal(f)
            if why:
                return f"line {str(ln.get('line_id'))[:20]}: {why}"
    return None


# ── the profiles ─────────────────────────────────────────────────────────────────────────────────────────────────

def check_profile(p: Any) -> Dict[str, Any]:
    """A profile, refused unless its basis is one of the two wordings, it says it was not verified against the live
    service and built on fixtures, and every export's spec is sealed, in the language, and carries no refused field."""
    from agentic_core.adapters import recorded as R
    from agentic_core.migration import spec as S
    if not isinstance(p, dict) or set(p) - PROFILE_KEYS or not {"profile", "product", "kind", "source",
                                                                 "fixture_basis", "verified", "built_on",
                                                                 "exports"} <= set(p):
        raise Refused("a profile is {profile, product, kind, source, fixture_basis, verified, built_on, exports}")
    if not isinstance(p["profile"], str) or not PROFILE_NAME.match(p["profile"]):
        raise Refused("a profile names itself")
    why = R.basis_refusal(p["fixture_basis"])
    if why:
        raise Refused(f"profile {p['profile']}: {why}")
    if p["verified"] != R.NOT_VERIFIED:
        raise Refused(f"profile {p['profile']}: it says \"{R.NOT_VERIFIED}\"")
    if p["built_on"] != BUILT_ON:
        raise Refused(f"profile {p['profile']}: it says it was {BUILT_ON}")
    if p["kind"] not in KINDS:
        raise Refused(f"profile {p['profile']}: its kind is one of {', '.join(KINDS)}")
    if p["source"] != "file" and p["source"] not in SERVICE_SOURCES:
        raise Refused(f"profile {p['profile']}: its source is a file or one of {', '.join(SERVICE_SOURCES)}")
    ex = p["exports"]
    if not isinstance(ex, list) or not ex:
        raise Refused(f"profile {p['profile']}: it lists its exports")
    names = set()
    for e in ex:
        if not isinstance(e, dict) or set(e) != EXPORT_KEYS:
            raise Refused(f"profile {p['profile']}: an export is {{{', '.join(sorted(EXPORT_KEYS))}}}")
        if not isinstance(e["file"], str) or not FILE_NAME.match(e["file"]) or ".." in e["file"]:
            raise Refused(f"profile {p['profile']}: an export names its file plainly")
        if e["export"] in names:
            raise Refused(f"profile {p['profile']}: two exports share a name")
        names.add(e["export"])
        for k in ("person_fields", "company_fields"):
            if not isinstance(e[k], list) or not all(isinstance(x, str) and x for x in e[k]):
                raise Refused(f"profile {p['profile']}: {k} is a list of field names")
        try:
            S.check(e["spec"])
        except S.Refused as r:
            raise Refused(f"profile {p['profile']} export {e['export']}: {r}") from None
        why = spec_field_refusal(e["spec"])
        if why:
            raise Refused(f"profile {p['profile']} export {e['export']}: {why}")
    return p


def names() -> List[str]:
    return sorted(x.stem for x in PROFILES_DIR.glob("*.json"))


def load(name: Any) -> Dict[str, Any]:
    if not isinstance(name, str) or not PROFILE_NAME.match(name) or name not in names():
        raise Refused("no such profile", 404)
    try:
        p = json.loads((PROFILES_DIR / f"{name}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Refused(f"profile {name}: not read whole") from None
    check_profile(p)
    if p["profile"] != name:
        raise Refused(f"profile {name}: it names another profile")
    return p


def export_of(p: Dict[str, Any], export: str) -> Dict[str, Any]:
    e = next((x for x in p["exports"] if x["export"] == export), None)
    if e is None:
        raise Refused("no such export in this profile", 404)
    return e


# ── the fixture scan (P16.19 clause 2) ───────────────────────────────────────────────────────────────────────────

def read_records(name: str, data: bytes) -> List[Dict[str, Any]]:
    """The records G16's file reader reads from these bytes (a temporary copy, removed): what an import would read."""
    from agentic_core.migration.sources import files as F
    with tempfile.TemporaryDirectory(prefix="ws-g39-") as d:
        p = pathlib.Path(d) / pathlib.PurePosixPath(name).name
        p.write_bytes(data)
        out: List[Dict[str, Any]] = []
        for obj, sheet, why, _lim in F.objects_of(p, p.name):
            if why:
                raise Refused(f"{name}: the reader could not read it ({why})")
            insp, recs = F.read_object(p, p.name, obj, sheet, "scan")
            out.extend(recs)
        return out


def scan(export: Dict[str, Any], data: bytes) -> List[str]:
    """Every reason these fixture bytes look like a person's data: the raw text (addresses, phone numbers) and every
    record the reader reads (person and company fields against the fixture name list). Empty: synthetic."""
    from agentic_core.adapters import recorded as R
    text = data.decode("utf-8", "replace")
    out = [f"{export['file']}: {w}" for w in R.text_refusals(text)]
    try:
        recs = read_records(export["file"], data)
    except Refused as r:
        return out + [str(r)]
    if not recs:
        out.append(f"{export['file']}: the reader read no record (examined nothing)")
    for i, r in enumerate(recs):
        why = R.synthetic_refusal(r.get("values"), export["person_fields"], export["company_fields"])
        if why:
            out.append(f"{export['file']} record {i + 1}: {why}")
    return out


# ── the mandate's record ─────────────────────────────────────────────────────────────────────────────────────────

def _path(mandate_id: str) -> pathlib.Path:
    return M.zone_path(mandate_id, "products.json")


def _new() -> Dict[str, Any]:
    return {"api": API, "runs": {}, "roundtrips": {}}


def _read(mandate_id: str) -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    d = read_json_strict(_path(mandate_id), _new, expect=dict)
    for k, v in _new().items():
        d.setdefault(k, v)
    return d


def _write(mandate_id: str, doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    p = _path(mandate_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, doc)                       # the whole file, replaced (w1517)


def _lock(mandate_id: str):
    from agentic_core.config import store_lock
    return store_lock(_path(mandate_id))


def _keep(mandate_id: str, kind: str, rec: Dict[str, Any], by: Any) -> None:
    with M.acting(mandate_id, Refused, lambda: _representative(mandate_id, by), by), _lock(mandate_id):      # G193 (FU-3580)
        doc = _read(mandate_id)
        doc[kind][rec["id"]] = rec
        _write(mandate_id, doc)


def _who(by: Any) -> Dict[str, Any]:
    from agentic_core.migration import spec as S
    why = S.person_refusal(by)
    if why:
        raise Refused(why, 403)
    return {"user_id": str((by or {}).get("user_id") or "")[:80] if isinstance(by, dict) else ""}


def _representative(mandate_id: Any, by: Any) -> Dict[str, Any]:
    if not M.valid_id(mandate_id):
        raise Refused("no such mandate", 404)
    try:
        rec = M.current(mandate_id)
    except M.VersionRewritten:
        raise Refused("no such mandate", 404) from None
    if rec is None or not M.is_representative(by, rec):
        raise Refused("no such mandate", 404)
    _who(by)
    return rec


# ── a profile's run ──────────────────────────────────────────────────────────────────────────────────────────────

def _stated(profile: str, export: Dict[str, Any]) -> str:
    """The name an upload is landed under: unique per profile and export, keeping the file's extension."""
    base = pathlib.PurePosixPath(export["file"])
    return f"{profile}-{export['export']}{base.suffix}"


def _run_export(mandate_id: str, profile: str, e: Dict[str, Any], data: Optional[bytes], by: Any,
                landed_item: Optional[str] = None) -> Dict[str, Any]:
    from agentic_core.migration import execute as X, fidelity as FD, staging as ST
    if landed_item is None:
        item, p = ST.new_upload(mandate_id)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        landed = ST.land(mandate_id, item, _stated(profile, e), by=by)
    else:                                               # G44a (FU-2849): the representative's own upload, landed already
        item, landed = landed_item, ST.item_view(mandate_id, landed_item)
    doc = ST._read(mandate_id)
    refs = sorted(r for r, x in doc["records"].items() if x.get("item") == item)
    if landed.get("zone") != "raw" or not refs:
        raise Refused(f"export {e['export']}: the upload was not read into raw (its zone is {landed.get('zone')}); "
                      "nothing was imported", 409)
    objects = sorted({doc["records"][r].get("object") for r in refs})
    for obj in objects:
        ST.normalise(mandate_id, e["spec"], object_name=obj)
        ST.validate(mandate_id, e["spec"], object_name=obj)
    operational, failed, unresolved, refusals = [], [], [], []
    for ref in refs:
        z = ST.zone_of(mandate_id, ref)
        if z != "validated":
            unresolved.append(ref)
            continue
        values = ST.require_validated(mandate_id, ref).get("values") or {}
        why = field_refusal(values)
        if why:
            failed.append(ref)
            refusals.append({"source_ref": ref, "why": why[:200]})
            continue
        X.upsert(mandate_id, ref, values)
        operational.append(ref)
    led = FD.account(mandate_id, f"{profile}:{e['export']}", f"upload {item}", refs,
                     {"operational": operational, "failed": failed, "unresolved": unresolved}, by=by)
    return {"export": e["export"], "item": item, "records": len(refs), "imported": len(operational),
            "failed": len(failed), "unresolved": len(unresolved), "refusals": refusals,
            "ledger_id": led["ledger_id"], "unaccounted": led["count"] - sum(
                v["count"] for v in led["dispositions"].values()),
            "spec": {"spec_id": e["spec"]["spec_id"], "version": e["spec"]["version"], "digest": e["spec"]["digest"]}}


def run(mandate_id: str, profile: str, files: Dict[str, bytes], *, by: Any) -> Dict[str, Any]:
    """One profile's exports imported under the mandate and every record accounted (see the module's words). files:
    {export's file: bytes} (the fixtures, or an adapter's export). The representative only."""
    from agentic_core.ai import data_class as dc
    _representative(mandate_id, by)
    p = load(profile)
    missing = [e["file"] for e in p["exports"] if e["file"] not in (files or {})]
    if missing:
        raise Refused(f"profile {profile}: no bytes for {', '.join(missing[:4])}", 422)
    with dc.declared("customer_import"):
        exports = [_run_export(mandate_id, profile, e, files[e["file"]], by) for e in p["exports"]]
    rec = {"id": "pr-" + uuid.uuid4().hex[:16], "profile": profile, "basis": p["fixture_basis"],
           "verified": p["verified"], "at": _now(), "by": _who(by)["user_id"], "data_class": "customer_import",
           "exports": exports, "unaccounted": sum(e["unaccounted"] for e in exports)}
    _keep(mandate_id, "runs", rec, by)
    return rec


def run_uploads(mandate_id: str, profile: str, uploads: Any, *, by: Any) -> Dict[str, Any]:
    """G44a (FU-2849): the run above over files the representative uploaded already: {export: upload id}, every export
    of the profile named once. Each upload is this mandate's, past the screens (or released by a person), not erased,
    of the export's file kind, and read by no spec yet (each record still raw), so no record is imported twice."""
    from agentic_core.ai import data_class as dc
    from agentic_core.migration import staging as ST
    _representative(mandate_id, by)
    p = load(profile)
    want = [e["export"] for e in p["exports"]]
    if not isinstance(uploads, dict) or sorted(uploads) != sorted(want) or len(set(map(str, uploads.values()))) != len(want):
        raise Refused(f"a run of {profile} names one upload for each of its exports: {', '.join(want)}", 422)
    doc = ST._read(mandate_id)
    for e in p["exports"]:
        it = doc["items"].get(uploads[e["export"]]) if isinstance(uploads[e["export"]], str) else None
        if not isinstance(it, dict) or it.get("erased"):
            raise Refused(f"export {e['export']}: no such upload of this mandate", 409)
        if it.get("zone") != "raw":
            raise Refused(f"export {e['export']}: the upload is held in quarantine; a person releases it first", 409)
        if it.get("ext") != pathlib.PurePosixPath(e["file"]).suffix:
            raise Refused(f"export {e['export']}: the profile reads a {pathlib.PurePosixPath(e['file']).suffix} file", 422)
        if any(r.get("item") == it["item_id"] and r.get("zone") != "raw" for r in doc["records"].values()):
            raise Refused(f"export {e['export']}: the upload was read by a spec already; upload it again to run it", 409)
    with dc.declared("customer_import"):
        exports = [_run_export(mandate_id, profile, e, None, by, uploads[e["export"]]) for e in p["exports"]]
    rec = {"id": "pr-" + uuid.uuid4().hex[:16], "profile": profile, "basis": p["fixture_basis"],
           "verified": p["verified"], "at": _now(), "by": _who(by)["user_id"], "data_class": "customer_import",
           "exports": exports, "unaccounted": sum(e["unaccounted"] for e in exports)}
    _keep(mandate_id, "runs", rec, by)
    return rec


# ── the round trip ───────────────────────────────────────────────────────────────────────────────────────────────

def _lines_touching(spec_doc: Dict[str, Any], field: str) -> List[Dict[str, Any]]:
    from agentic_core.migration import spec as S
    return [ln for ln in spec_doc["lines"] if ln.get("status", "accepted") == "accepted"
            and (field in S._read_fields(ln) or field in S._target_fields(ln))]


def _disposition(line: Dict[str, Any], same_value: bool) -> str:
    op = line["op"]
    if op == "drop":
        return DISPOSITIONS[0]
    if op == "rename" and same_value:
        return DISPOSITIONS[1]
    if op in ("constant", "join", "split"):
        return DISPOSITIONS[3]
    return DISPOSITIONS[2]


def _same(a: Any, b: Any) -> bool:
    """Equal as canonical JSON: 0 and false, 1 and "1" are different values (a cast is a difference to explain)."""
    from agentic_core.migration.bundle import canonical
    return canonical(a) == canonical(b)


def compare(spec_doc: Dict[str, Any], source: Dict[str, Any], back: Dict[str, Any]) -> Dict[str, Any]:
    """One record's canonical forms: the source as the service gave it, and the record as the bundle re-exported it.
    The re-export must equal what the spec maps from the source, exactly; each field that differs from the source is
    given the disposition of the line that explains it, or is unaccounted."""
    from agentic_core.migration import spec as S
    expected = S.apply(spec_doc, source)["values"]
    unaccounted: List[Dict[str, Any]] = []
    for f in sorted(set(expected) | set(back)):
        if not _same(expected.get(f), back.get(f)) or (f in expected) != (f in back):
            unaccounted.append({"field": f, "why": "the re-export differs from what the profile maps from the source"})
    diffs: List[Dict[str, Any]] = []
    equal = 0
    explained_targets = set()
    for f in sorted(source):
        if f in back and _same(back[f], source[f]):
            equal += 1
            continue
        lines = _lines_touching(spec_doc, f)
        if not lines:
            unaccounted.append({"field": f, "why": UNACCOUNTED})
            continue
        first = lines[0]
        same = first["op"] == "rename" and first["to"] in back and _same(back[first["to"]], source[f])
        for ln in lines:
            explained_targets.update(S._target_fields(ln))
        diffs.append({"field": f, "disposition": _disposition(first, same), "lines": [ln["line_id"] for ln in lines]})
    for g in sorted(set(back) - set(source)):
        if g in explained_targets:
            continue
        lines = [ln for ln in spec_doc["lines"] if ln.get("status", "accepted") == "accepted"
                 and g in S._target_fields(ln)]
        if not lines:
            unaccounted.append({"field": g, "why": UNACCOUNTED})
            continue
        diffs.append({"field": g, "disposition": DISPOSITIONS[3], "lines": [ln["line_id"] for ln in lines]})
    return {"equal": equal, "differences": diffs, "unaccounted": unaccounted}


def _canonical_digest(mandate_id: str, rows: Iterable[Dict[str, Any]]) -> str:
    from agentic_core.migration import fidelity as FD
    from agentic_core.migration.bundle import canonical
    return FD.keyed(mandate_id, "canonical|" + canonical(list(rows)))


def _bundle_data(made: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The bundle's data partition rows, read from its zip (bounded), the server's copy removed once read."""
    path = pathlib.Path(made["path"])
    try:
        with zipfile.ZipFile(path) as z:
            info = z.getinfo("files/bundle/data.jsonl")
            if info.file_size > 64 * 1024 * 1024:
                raise Refused("the bundle's data partition is larger than a round trip reads", 413)
            raw = z.read(info)
    finally:
        path.unlink(missing_ok=True)
    return [json.loads(x) for x in raw.decode("utf-8").split("\n") if x.strip()]


def service_files(profile: str, recording: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, bytes]]:
    """A service profile's export, read through its adapter from the service's recording (the recorded transport
    only: no service is reached): (the adapter's export, {file: bytes})."""
    from agentic_core.adapters import erpnext, service, twenty
    p = load(profile)
    if p["source"] not in SERVICE_SOURCES:
        raise Refused("only a profile over a separate service has a round trip", 409)
    name = p["source"].split(":", 1)[1]
    adapter = {"twenty": twenty, "erpnext": erpnext}[name]
    client = service.Client(service.get(name), recording=recording)
    exported = adapter.export(client)
    return exported, adapter.files(exported)


def roundtrip(mandate_id: str, profile: str, recording: Dict[str, Any], *, by: Any,
              _back_hook: Any = None) -> Dict[str, Any]:
    """P16.20: export from the separate service (its recording), import through the run, re-export through BM-18's
    bundle, compare the canonical forms (see the module's words). Refused with Unaccounted (the record kept) when any
    difference is unexplained. The representative of a mandate for an existing business, who owns it, only."""
    from agentic_core.ai import data_class as dc
    from agentic_core.migration import bundle as B
    rec = _representative(mandate_id, by)
    vid = M.entity_of(rec)
    if not vid:
        raise Refused("a round trip re-exports a business's bundle: the mandate names no existing business", 409)
    p = load(profile)
    with dc.declared("customer_import"):
        _exported, files = service_files(profile, recording)
        ran = run(mandate_id, profile, files, by=by)
        made = B.export({"entity": vid}, by=by)
        data = _bundle_data(made)
        if _back_hook is not None:
            data = _back_hook(data)
        back_by_ref = {}
        for row in data:
            r = (row or {}).get("record") or {}
            if isinstance(r, dict) and isinstance(r.get("source_ref"), str):
                back_by_ref[r["source_ref"]] = r.get("values") or {}
        exports = []
        for e, done in zip(p["exports"], ran["exports"]):
            source_rows = json.loads(files[e["file"]].decode("utf-8"))
            from agentic_core.migration import staging as ST
            doc = ST._read(mandate_id)
            refs = sorted((r for r, x in doc["records"].items() if x.get("item") == done["item"]),
                          key=lambda r: int(r.rsplit(":", 1)[1]))
            diffs, unacc, equal, backs = [], [], 0, []
            for ref in refs:
                src = source_rows[int(ref.rsplit(":", 1)[1]) - 1]
                if ref not in back_by_ref:
                    unacc.append({"source_ref": ref, "field": "*", "why": "the record is not in the re-export"})
                    continue
                back = back_by_ref[ref]
                backs.append(back)
                c = compare(e["spec"], src, back)
                equal += c["equal"]
                diffs.extend({"source_ref": ref, **d} for d in c["differences"])
                unacc.extend({"source_ref": ref, **u} for u in c["unaccounted"])
            from agentic_core.migration import spec as S
            exports.append({"export": e["export"], "item": done["item"], "records": len(refs),
                            "fields_equal": equal, "differences": diffs, "unaccounted": unacc,
                            "source_canonical": _canonical_digest(
                                mandate_id, [S.apply(e["spec"], source_rows[int(r.rsplit(":", 1)[1]) - 1])["values"]
                                             for r in refs]),
                            "reexport_canonical": _canonical_digest(mandate_id, backs)})
    out = {"id": "rt-" + uuid.uuid4().hex[:16], "profile": profile, "run": ran["id"], "bundle": made["bundle_id"],
           "at": _now(), "by": _who(by)["user_id"], "exports": exports,
           "unaccounted": sum(len(x["unaccounted"]) for x in exports),
           "said": "canonical forms compared after export, import and re-export through the bundle; nothing was "
                   "sent to the service and nothing was cut over"}
    _keep(mandate_id, "roundtrips", out, by)
    if out["unaccounted"]:
        raise Unaccounted(out)
    return out


# ── reads and the injection-safe export ──────────────────────────────────────────────────────────────────────────

def record(mandate_id: str, user: Any) -> Dict[str, Any]:
    """The mandate's runs and round trips, to whoever may reach its records (crosswalk.reach)."""
    from agentic_core.migration import crosswalk as XW
    try:
        XW.reach(mandate_id, user, kind="migration_products")
    except XW.Refused as r:
        raise Refused(str(r), r.status) from None
    return _read(mandate_id)


def export_table(mandate_id: str, run_id: str, export: str, fmt: str, user: Any) -> Any:
    """The imported records of one export of one run, as CSV text or XLSX bytes, every cell through G16's
    neutraliser (a cell a spreadsheet could read as a formula is written as text). The representative only."""
    from agentic_core.migration import execute as X, screens as SC
    _representative(mandate_id, user)
    if fmt not in ("csv", "xlsx"):
        raise Refused("a table is csv or xlsx")
    r = _read(mandate_id)["runs"].get(run_id)
    done = next((e for e in (r or {}).get("exports") or [] if e["export"] == export), None)
    if done is None:
        raise Refused("no such run or export", 404)
    prefix = done["item"] + ":"
    rows = [v for v in X.written(mandate_id).values()
            if isinstance(v, dict) and str(v.get("source_ref") or "").startswith(prefix) and not v.get("erased")]
    rows.sort(key=lambda v: int(str(v["source_ref"]).rsplit(":", 1)[1]))
    header = sorted({k for v in rows for k in (v.get("values") or {})})
    cells = [[_cell((v.get("values") or {}).get(h)) for h in header] for v in rows]
    if fmt == "csv":
        return SC.export_csv(header, cells)
    return SC.export_xlsx(header, cells)


def _cell(v: Any) -> Any:
    if isinstance(v, (dict, list)):
        return json.dumps(v, sort_keys=True, ensure_ascii=False)
    return v


# ── erasure: a row of the one erasure journal's table ────────────────────────────────────────────────────────────

def erase_hook(mandate_id: str, source_refs: Optional[List[str]], who: Dict[str, Any], reason: str) -> int:
    """erase_person.SUBJECT_HOOKS "migrations/products": the round trips' difference rows naming the subject's source
    references (every row, for the whole mandate) become tombstones {source_ref, erased, tombstone}; refusal reasons
    likewise. Counts and ids stay. Run again by the replay, it counts only what a restore brought back."""
    from agentic_core.migration import staging as ST
    if not M.valid_id(mandate_id) or not _path(mandate_id).is_file():
        return 0
    refs = None if source_refs is None else set(source_refs)
    tomb = ST.tombstone(who, reason)
    with _lock(mandate_id):
        doc = _read(mandate_id)
        n = tombstone_doc(doc, refs, tomb)
        if n:
            _write(mandate_id, doc)
    return n


def tombstone_doc(doc: Dict[str, Any], refs: Optional[set], tomb: Dict[str, Any]) -> int:
    """The above on a products document in hand: the live store's, or a bundle's row a restore replays (G159)."""
    n = 0
    for kind, key in (("roundtrips", "differences"), ("roundtrips", "unaccounted"), ("runs", "refusals")):
        for rec in doc[kind].values():
            for e in rec.get("exports") or []:
                kept = []
                for row in e.get(key) or []:
                    hit = isinstance(row, dict) and (refs is None or row.get("source_ref") in refs)
                    if hit and not row.get("erased"):
                        row = {"source_ref": row.get("source_ref"), "erased": True, "tombstone": dict(tomb)}
                        n += 1
                    kept.append(row)
                e[key] = kept
    return n
