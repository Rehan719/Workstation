"""W2324 (SC13, merged round G11; P10.21) - GATE 4 FOR ANY SCIENCE INSTRUMENT, AND THE INSTRUMENT RECORD FORMAT.

GATE 4 (the Owner's ruling MQ9 of 4 Dec 2026): a Science instrument is cleared only by three things, in this order:
  1. its INSTRUMENT DESIGN RECORD, docs/instruments/<NAME>.json, holding the eighteen DESIGN_FIELDS (question,
     existing capabilities considered, new function, inputs and outputs, method, architecture, dependencies with
     licences, resource envelope, permissions, risks, limits, verification, acceptance, failure, recovery, rollback,
     approver, status), what the instrument IS and IS NOT, and its claim-correction ledger
     (docs/instruments/<NAME>_CLAIMS.json);
  2. a Change Control change of type instrument_design, HIGH tier (Board ratification), filed by
     `python scripts/instrument_record.py file NAME`; its description names the record's digest. Approving that change
     clears NOTHING: it is a review of the design, and no review, Board or AI clears an instrument;
  3. the Owner's dated CLEARANCE RECORD, written only by the Owner's command on the machine (the W1728 pattern):
     `python -m agentic_core.owner_records instrument-clearance release --instrument NAME --change CCA-ID --attest ...`,
     bound to the record's digest and the change. No route, page, tester, reviewer or AI writes it: nothing under
     agentic_core/api imports owner_records, and the reader here refuses a store or record the command did not write
     (holds._owner_records: the store kept by the platform's user, every attestation the Owner's yes, the writer's name).
A design record edited after its clearance has another digest, so it is no longer cleared (cleared() reads the digest
of the record as it is now). The gate is generic (clause 6): any later Science instrument is a record in the same
folder and is cleared the same way; nothing here names CUS but the default of explore_view().

NOTHING OF AN INSTRUMENT IS BUILT BEFORE ITS CLEARANCE (P10.21; the census below): no route has a path segment naming an
uncleared instrument. The Owner's ruling of 6 Dec ~18:05 ("No holds for build rounds including for SC14") placed SC14 as
a build round before the audit, its own acceptance record standing for the clearance; that meeting of the ruling and
this gate is G33's (merged round), and this module only reads: a record not cleared by the Owner reads "not cleared".

THE CLAIM-CORRECTION LEDGER: each proposed claim with its corrected status (CORRECTED_STATUSES), the source of the
correction and the wording a surface must use. A figure a rejected or refused row carries (FIGURES_REFUSED) is never
shown by a surface: surface_census() reads the page code and the backend for it.

V09 (W2811, the same round) registers the platform's EXISTING instruments (attack censuses, contrast census, review-cell
calibrations, drills...) in this format as kind "registered" (REGISTERED_FIELDS: intended use, limits, invalidation),
instead of a second registry. A registered instrument is not a science instrument and passes no Gate 4.

Nothing here sets a switch, sends anything, writes a clearance, or approves anything.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
from typing import Any, Dict, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[2]
FOLDER = ROOT / "docs" / "instruments"

KIND_DESIGN = "science-instrument-design"
KIND_REGISTERED = "registered"
DESIGN_FIELDS = ("question", "existing_capabilities_considered", "new_function", "inputs_and_outputs", "method",
                 "architecture", "dependencies_with_licences", "resource_envelope", "permissions", "risks", "limits",
                 "verification", "acceptance", "failure", "recovery", "rollback", "approver", "status")
DESIGN_KEYS = frozenset(("kind", "name", "about", "is", "is_not", "claims_ledger") + DESIGN_FIELDS)
IS = "a Science-domain Instrument composed through the Instrument Cell and the fabric"
IS_NOT = ("an entity", "an organism", "a platform", "a sovereign AI", "a fabric", "a governance body",
          "a Chief, Board or CEO", "a physical research system")
STATUS = "design recorded; not cleared; nothing built"
#  G33 (merged round; W2325, W2326): the Owner's ruling of 6 Dec (~18:05) placed SC14's increments as a build round
#  before the audit; they are built and HELD behind this gate, so a record whose increments are built says so (the one
#  other status a record may carry): nothing of them runs or is shown until the Owner's clearance
STATUS_BUILT_HELD = "design recorded; not cleared; increments built and held, nothing of them shown"
STATUSES = (STATUS, STATUS_BUILT_HELD)
APPROVER = "the Owner alone, by a dated clearance record written by their command on the machine (Gate 4)"
#  P10.21's NOT: none of these is a dependency of a science instrument
REFUSED_DEPENDENCIES = ("qpu", "quantum hardware", "hpc", "cloud", "laboratory", "lab equipment", "instrument control")

REGISTERED_FIELDS = ("kind", "name", "what", "intended_use", "limits", "invalidation", "sources", "guards",
                     "built_by")

CORRECTED_STATUSES = ("known relationship", "bounded comparison", "hypothesis", "context-specific", "unresolved",
                      "target", "fabricated - rejected", "metaphor", "unsupported", "refused", "out of scope")
NEVER_SHOWN = ("fabricated - rejected", "refused")
CLAIM_KEYS = frozenset(("claim", "corrected_status", "source_of_correction", "wording", "figures"))

CHANGE_TYPE = "instrument_design"
CHANGE_TITLE = "[instrument] design record - {name}"
CLEARANCE_KIND = "instrument-clearance"
CLEARANCE_STORE = "owner_instrument_clearances.json"
CLEARANCE_FIELDS = ("instrument", "change")
CLEARANCE_ATTESTATIONS = {
    "design_record_read_whole": "the Owner has read the instrument's design record whole, its eighteen fields and "
                                "its claim-correction ledger, at the digest this record names",
    "nothing_claimed_beyond_the_ledger": "no surface of the instrument will say more than its ledger's wording allows",
}
_NAME = re.compile(r"^[A-Z][A-Z0-9_]{1,31}\Z")


class NotARecord(ValueError):
    """A design record, a registered instrument or a ledger that is not whole, and why."""


def _read(path: pathlib.Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as why:
        raise NotARecord(f"{path.name} could not be read whole as JSON ({type(why).__name__})") from None


def record_path(name: str) -> pathlib.Path:
    if not isinstance(name, str) or not _NAME.match(name):
        raise NotARecord(f"{name!r} is not an instrument's name (capitals, digits and _, as its file is named)")
    return FOLDER / f"{name}.json"


def names(kind: Optional[str] = None) -> List[str]:
    """Every instrument record in the folder (a ledger is not one), optionally of one kind, sorted."""
    out = []
    for p in sorted(FOLDER.glob("*.json")) if FOLDER.is_dir() else []:
        if p.stem.endswith("_CLAIMS"):
            continue
        rec = _read(p)
        if kind is None or (isinstance(rec, dict) and rec.get("kind") == kind):
            out.append(p.stem)
    return out


def _text(v: Any) -> bool:
    return isinstance(v, str) and bool(v.strip())


def design_problems(rec: Any, name: str) -> List[str]:
    """Each way a design record is not one Gate 4 can read (P10.21 clauses 1 and 2)."""
    if not isinstance(rec, dict):
        return [f"{name}: a design record is one JSON object"]
    out = []
    if rec.get("kind") != KIND_DESIGN or rec.get("name") != name:
        out.append(f"{name}: kind {KIND_DESIGN!r} and its own name are its first fields")
    extra = sorted(set(rec) - DESIGN_KEYS)
    if extra:
        out.append(f"{name}: keys that are not a design record's: {', '.join(extra)}")
    for f in DESIGN_FIELDS:
        v = rec.get(f)
        if not (_text(v) or (isinstance(v, list) and v and all(isinstance(x, (str, dict)) for x in v))):
            out.append(f"{name}: the field {f} is missing or empty")
    if rec.get("is") != IS:
        out.append(f"{name}: it states what it is: {IS!r}")
    if tuple(rec.get("is_not") or ()) != IS_NOT:
        out.append(f"{name}: it states each thing it is not: {', '.join(IS_NOT)}")
    if rec.get("status") not in STATUSES:
        out.append(f"{name}: its status reads {STATUS!r} or {STATUS_BUILT_HELD!r} (a record never says it is "
                   f"cleared: only the Owner's clearance record does)")
    if rec.get("approver") != APPROVER:
        out.append(f"{name}: its approver is {APPROVER!r}")
    for d in rec.get("dependencies_with_licences") or []:
        if not (isinstance(d, dict) and _text(d.get("name")) and _text(d.get("licence"))):
            out.append(f"{name}: each dependency names itself and its licence")
            continue
        low = (d["name"] + " " + d.get("what", "")).lower()
        if any(re.search(r"\b" + re.escape(r) + r"\b", low) for r in REFUSED_DEPENDENCIES):
            out.append(f"{name}: a dependency P10.21 refuses (QPU, HPC, cloud or a laboratory): {d['name']}")
    if rec.get("claims_ledger") != f"docs/instruments/{name}_CLAIMS.json":
        out.append(f"{name}: its claims_ledger is docs/instruments/{name}_CLAIMS.json")
    return out


def ledger_problems(ledger: Any, name: str) -> List[str]:
    """Each way a claim-correction ledger is not one (P10.21 clause 3)."""
    if not (isinstance(ledger, dict) and ledger.get("instrument") == name and isinstance(ledger.get("claims"), list)
            and ledger["claims"]):
        return [f"{name}_CLAIMS: a ledger names its instrument and holds its claims"]
    out = []
    for i, c in enumerate(ledger["claims"]):
        if not isinstance(c, dict) or set(c) - CLAIM_KEYS:
            out.append(f"{name}_CLAIMS #{i}: a row is claim, corrected_status, source_of_correction, wording, figures")
            continue
        if c.get("corrected_status") not in CORRECTED_STATUSES:
            out.append(f"{name}_CLAIMS #{i}: {c.get('corrected_status')!r} is not a corrected status")
        for k in ("claim", "source_of_correction", "wording"):
            if not _text(c.get(k)):
                out.append(f"{name}_CLAIMS #{i}: {k} is missing")
        figs = c.get("figures", [])
        if not isinstance(figs, list) or not all(_text(f) for f in figs):
            out.append(f"{name}_CLAIMS #{i}: figures is a list of the exact figures the claim carries")
        elif c.get("corrected_status") in NEVER_SHOWN:
            for f in figs:
                if f.lower() in str(c.get("wording", "")).lower():
                    out.append(f"{name}_CLAIMS #{i}: the wording a surface must use repeats the refused figure")
    return out


def registered_problems(rec: Any, name: str) -> List[str]:
    """V09 (W2811): a platform instrument registered in this format, with intended use, limits and invalidation."""
    if not isinstance(rec, dict) or rec.get("kind") != KIND_REGISTERED or rec.get("name") != name:
        return [f"{name}: a registered instrument names kind {KIND_REGISTERED!r} and its own name"]
    out = []
    if set(rec) != set(REGISTERED_FIELDS):
        out.append(f"{name}: a registered instrument holds exactly {', '.join(REGISTERED_FIELDS)}")
    for f in ("what", "intended_use", "limits", "invalidation", "built_by"):
        if not _text(rec.get(f)):
            out.append(f"{name}: {f} is missing")
    for f in ("sources", "guards"):
        if not (isinstance(rec.get(f), list) and rec[f] and all(_text(x) for x in rec[f])):
            out.append(f"{name}: {f} lists at least one")
    for s in rec.get("sources") or []:
        if _text(s) and not (ROOT / s.split("#", 1)[0]).exists():
            out.append(f"{name}: its source {s} is not in the tree")
    return out


def check(root: Optional[pathlib.Path] = None) -> List[str]:
    """Every record of the folder read and checked: designs with their ledgers, and registered instruments."""
    folder = (root / "docs" / "instruments") if root else FOLDER
    out: List[str] = []
    if not folder.is_dir():
        return ["docs/instruments/ is not in the tree"]
    for p in sorted(folder.glob("*.json")):
        if p.stem.endswith("_CLAIMS"):
            if not (folder / (p.stem[:-7] + ".json")).exists():
                out.append(f"{p.name}: a ledger with no design record")
            continue
        try:
            rec = _read(p)
        except NotARecord as why:
            out.append(str(why))
            continue
        kind = rec.get("kind") if isinstance(rec, dict) else None
        if kind == KIND_DESIGN:
            out += design_problems(rec, p.stem)
            lp = folder / f"{p.stem}_CLAIMS.json"
            try:
                out += ledger_problems(_read(lp), p.stem) if lp.exists() else [f"{p.stem}: no claims ledger"]
            except NotARecord as why:
                out.append(str(why))
        elif kind == KIND_REGISTERED:
            out += registered_problems(rec, p.stem)
        else:
            out.append(f"{p.name}: kind is {KIND_DESIGN!r} or {KIND_REGISTERED!r}")
    return out


def load_design(name: str) -> Dict[str, Any]:
    rec = _read(record_path(name))
    problems = design_problems(rec, name)
    if problems:
        raise NotARecord("; ".join(problems))
    return rec


def load_ledger(name: str) -> Dict[str, Any]:
    ledger = _read(FOLDER / f"{name}_CLAIMS.json")
    problems = ledger_problems(ledger, name)
    if problems:
        raise NotARecord("; ".join(problems))
    return ledger


def design_digest(name: str) -> str:
    """The sha256 of the design record AND its ledger as read (canonical JSON, so a line ending changes nothing): the
    digest the Change Control change names and the Owner's clearance binds to."""
    both = {"design": load_design(name), "ledger": load_ledger(name)}
    return hashlib.sha256(json.dumps(both, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
                          .encode("utf-8")).hexdigest()


def change_title(name: str) -> str:
    return CHANGE_TITLE.format(name=name)


def change_description(name: str) -> str:
    #  the record is named by its instrument and digest, not by its path: the folder is a protected path, and a body
    #  naming one is CRITICAL (W2005), where Gate 4 files the design as HIGH (Board ratification)
    return (f"Gate 4 design record of the Science instrument {name} (its design record and claim-correction ledger), "
            f"digest {design_digest(name)}. A review of the design only: approving this change clears nothing; the "
            f"Owner's dated clearance record alone clears the instrument (P10.21, MQ9).")


def clearance_path():
    from agentic_core.config import data_path
    return data_path(CLEARANCE_STORE)


def clearance_fields(body: Dict[str, Any]) -> Dict[str, Any]:
    """A clearance's own fields (the reader's check that a record is whole): the instrument and the change."""
    if not isinstance(body, dict) or set(body) != set(CLEARANCE_FIELDS):
        raise ValueError("a clearance names the instrument and the change, and nothing else")
    if not (isinstance(body["instrument"], str) and _NAME.match(body["instrument"])):
        raise ValueError("a clearance names an instrument by its record's name")
    if not (isinstance(body["change"], str) and re.match(r"^cca-[0-9a-f]{10}\Z", body["change"])):
        raise ValueError("a clearance names its Change Control change (cca-<10 hex>)")
    return {k: body[k] for k in CLEARANCE_FIELDS}


def clearance_records() -> List[Dict[str, Any]]:
    """The Owner's clearance records, read whole through the reader of the Owner's release records (raises when the
    store is not one the Owner's command keeps, or a record is not exactly what it writes: the caller clears nothing)."""
    from agentic_core import holds as H
    return H._owner_records(clearance_path(), CLEARANCE_KIND, "design_digest", clearance_fields,
                            CLEARANCE_ATTESTATIONS)


def change_problem(cca_id: str, name: str, digest: str) -> Optional[str]:
    """Why a change is not this design's Gate 4 filing, or None: an instrument_design change, HIGH or above, titled
    for the instrument, its description naming the digest, and still in play: not rejected, withdrawn, superseded by a
    later filing of the same record, or in any other closed status (G11 follow-up). Read at the Owner's record and again
    by cleared(), so a filing rejected or withdrawn after the clearance clears nothing either."""
    from agentic_core.api import change_control as cc
    if not cc._valid_cca_id(str(cca_id or "")):
        return f"{cca_id!r} is not a change id"
    c = cc._load_change(cca_id)
    if not isinstance(c, dict):
        return f"no change {cca_id} is recorded"
    if c.get("change_type") != CHANGE_TYPE or c.get("title") != change_title(name):
        return f"{cca_id} is not the {name} design record's filing ({CHANGE_TYPE}, {change_title(name)!r})"
    if cc._TIER_RANK.get(cc.effective_tier(c), 0) < cc._TIER_RANK["HIGH"]:
        return f"{cca_id} is filed below HIGH"
    if digest not in str(c.get("description") or ""):
        return f"{cca_id} names another digest of the record: file it again for the record as it is now"
    st = c.get("status") or "submitted"
    if st not in LIVE_FILING_STATUSES:
        said = {"rejected": "the Board rejected it", "withdrawn": "it was withdrawn",
                "superseded": "a later filing replaced it"}.get(st, f"its status is {st!r}")
        return (f"{cca_id} is not a live filing ({said}): a clearance cannot rest on it. File the design again "
                f"(python scripts/instrument_record.py file {name}) and clear that filing if you still want to")
    later = _later_filing(cc, c, name, digest)
    if later:
        return (f"{cca_id} is superseded: {later} is a later filing of the same record. Clear that one, or file "
                f"the design again if you want to")
    return None


#  G11 follow-up - a clearance rests only on a filing still in play: submitted, under review, approved or implemented
#  (approval is not needed and clears nothing). Rejected, withdrawn, superseded or any other status is refused.
LIVE_FILING_STATUSES = frozenset(("submitted", "under_review", "approved", "implemented"))


def _later_filing(cc: Any, c: Dict[str, Any], name: str, digest: str) -> Optional[str]:
    """The id of a later live filing of this record at this digest, which supersedes c, or None. Later is a strictly
    later submitted_at (two filings in the same second supersede neither: no order is guessed)."""
    mine = str(c.get("submitted_at") or "")
    for p in sorted(cc._CCA_STORE.glob("*.json")):
        if p.stem == c.get("cca_id") or not cc._valid_cca_id(p.stem):
            continue
        o = cc._load_change(p.stem)
        if not (isinstance(o, dict) and o.get("change_type") == CHANGE_TYPE and o.get("title") == change_title(name)
                and digest in str(o.get("description") or "")
                and (o.get("status") or "submitted") in LIVE_FILING_STATUSES):
            continue
        if str(o.get("submitted_at") or "") > mine:
            return str(o.get("cca_id") or p.stem)
    return None


def cleared(name: str) -> bool:
    """Whether the Owner's latest clearance record for this record AS IT IS NOW is a release naming a change that is
    its Gate 4 filing. Anything unread, unknown or not whole reads not cleared (fail closed)."""
    try:
        digest = design_digest(name)
        from agentic_core import holds as H
        latest = H._latest(clearance_records(), "design_digest").get(digest)
    except Exception:                                   # noqa: BLE001 - a gate that cannot read clears nothing
        return False
    if not latest or latest.get("action") != "release" or latest.get("instrument") != name:
        return False
    try:
        return change_problem(latest.get("change"), name, digest) is None
    except Exception:                                   # noqa: BLE001
        return False


def status(name: str) -> str:
    """The sentence a surface reads: the record's own status, or that the Owner cleared it."""
    try:
        rec = load_design(name)
    except NotARecord:
        return f"no design record for {name}: nothing is cleared or built"
    return (f"design recorded; cleared by the Owner's dated record at digest {design_digest(name)[:12]}"
            if cleared(name) else rec["status"])


def explore_view(name: str = "CUS") -> Dict[str, Any]:
    """What the Science Hub's Explore tab shows for an instrument (P10.21 clause 5; the page is G15's, merged plan):
    the status sentence, and the ledger's rejected and refused rows by the wording a surface must use."""
    ledger = load_ledger(name)
    return {"instrument": name, "status": status(name), "cleared": cleared(name),
            "rejected_and_refused": [{"claim_status": c["corrected_status"], "wording": c["wording"]}
                                     for c in ledger["claims"] if c["corrected_status"] in NEVER_SHOWN]}


def figures_refused(name: str = "CUS") -> List[str]:
    """Every figure a rejected or refused claim carries: no surface shows one."""
    return sorted({f for c in load_ledger(name)["claims"] if c["corrected_status"] in NEVER_SHOWN
                   for f in c.get("figures", [])})


SURFACE_ROOTS = ("apps/workstation-superapp/src", "agentic_core")
_SKIP = ("/node_modules/", "/__pycache__/", ".test.", "/tests/")


def surface_census(name: str = "CUS", root: Optional[pathlib.Path] = None) -> List[str]:
    """Each file of the page code or the backend that shows a refused figure (path and figure; P10.21 ACCEPT)."""
    root = root or ROOT
    figs = [f.lower() for f in figures_refused(name)]
    out = []
    for top in SURFACE_ROOTS:
        for p in sorted((root / top).rglob("*")):
            rel = p.relative_to(root).as_posix()
            if not p.is_file() or p.suffix not in (".py", ".ts", ".tsx", ".js", ".json", ".md") or \
                    any(s in "/" + rel for s in _SKIP):
                continue
            try:
                low = p.read_text(encoding="utf-8", errors="ignore").lower()
            except OSError:
                continue
            out += [f"{rel}: {f}" for f in figs if f in low]
    return out


_ROUTE = re.compile(r"""@\w+\.(?:get|post|put|patch|delete|api_route|websocket)\(\s*["']([^"']*)["']""")
_PREFIX = re.compile(r"""APIRouter\([^)]*prefix\s*=\s*["']([^"']*)["']""")


def routes_naming(name: str, root: Optional[pathlib.Path] = None) -> List[str]:
    """Every route path (a router's prefix joined with a decorator's path) with a segment naming the instrument, in
    any case (P10.21 ACCEPT: no CUS route exists until the clearance)."""
    root = root or ROOT
    want = name.lower()
    out = []
    for p in sorted((root / "agentic_core").rglob("*.py")):
        try:
            src = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        prefixes = _PREFIX.findall(src) or [""]
        for path in _ROUTE.findall(src):
            for pre in prefixes:
                full = (pre + path) or "/"
                if want in [s.lower() for s in re.split(r"[/{}\-_.]", full) if s]:
                    out.append(f"{p.relative_to(root).as_posix()}: {full}")
    return sorted(set(out))
