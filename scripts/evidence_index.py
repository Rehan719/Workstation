"""W2804 (V10, merged round G11; P13.4) - THE ONE EVIDENCE INDEX, WITH KINDS; CLASSES E0-E7.

    python scripts/evidence_index.py add --record-kind KIND --pointer PATH[#PART] --class E2 --says "..." --by W####
    python scripts/evidence_index.py verify [--write]   # recompute each live entry's digest; a mismatch is invalidated
    python scripts/evidence_index.py check              # exit 1: a chain broken, a live entry's digest moved, a rule
    python scripts/evidence_index.py kinds              # the index's kinds and where each one's entries live

ONE INDEX, THREE KINDS (integration I10 of the merged plan, rounds_v2): the PLATFORM kind is the tracked, append-only
docs/assurance/EVIDENCE_INDEX.json, pointers and sha256 digests to named existing outputs, never copies; the ENTITY
kind is V07's runtime store (agentic_core/assurance/entity.py, data_path("vsb_assurance")), read one entity at a time by
its id, E0-E3 only (P13.12); the SCIENCE kind is SC02's runtime evidence store (agentic_core/science/evidence.py), read
one owner at a time. The entity and science kinds are READ through their own modules' readers and never copied into the
tracked file: a person's records and an entity's evidence stay runtime data, isolated and erasable where they are.
`entries(kind, ...)` gives every kind's entries in one shape {kind, id, class, sha256, pointer}.

THE CLASSES (labels, never scores, never summed; P13.4): E0 assertion (a document says so), E1 inspection (code read
and cited at a commit), E2 automated check (a guard driven red by a blind and green), E3 executed observation (a run on a
sandbox with its own request log; tester passes; drills), E4 reproduced (a reproducer agent with only the raw evidence
and a fresh sandbox reproduced it: scripts/audit_reproduce.py's records, P13.9), E5 calibrated (a passing calibration
AND a passing holdout on the same fingerprint), E6 independent human professional review (an outside document the Owner
recorded), E7 recognised certification or regulatory evidence (the Owner's outside document of a certifying kind). A
claim's strength is the weakest class on its argument's critical path (scripts/assurance_graph.py computes it).

THE RULES (P13.4 ACCEPT):
  (1) a digest mismatch invalidates: an entry whose pointer's digest moved counts for nothing at once (current()),
      and `verify --write` APPENDS an invalidation naming the entry and the two digests; nothing is edited or
      removed (`check` lists the moved entries not yet invalidated; it fails only on a broken rule);
  (2) a person's detail is refused: an entry whose text the privacy screen (agentic_core/privacy_exposure.py) flags,
      that carries an e-mail address, a field naming a person, or a pointer into the data root, a home folder or an
      environment file, is refused before anything is written;
  (3) E4 and above come only from their record kinds (CLASS_FROM): E4 a reproduction record, E5 a calibration result
      with its holdout on the same fingerprint, E6 and E7 the Owner's outside-document record (E7 for a certifying
      kind only); a lower record kind claiming them is refused. G120 (P18.13): E3 of a counted audit run only when it
      was taken on environment B, E4 only when reproduced on environment C (docs/assurance/ENVIRONMENTS.json; a record
      rooted in a working tree is neither), and E5 only once the Owner's BURN MARK is on the holdout it rests on
      (docs/AUDIT_HOLDOUT_COMMITMENTS.json, burned: digests and a date only), never a word in the results file;
  (4) append-only: each entry carries the sha256 of the one before (a chain from GENESIS); `check` fails on a broken
      chain, and on any committed entry changed or removed (read from git at HEAD).
Nothing here sets a switch, sends anything, or puts a calibration or holdout answer in the tree (an entry is a pointer
and a digest; a calibration's answer key is never a pointer: ANSWER_POINTERS).
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

INDEX = ROOT / "docs" / "assurance" / "EVIDENCE_INDEX.json"
REL_INDEX = "docs/assurance/EVIDENCE_INDEX.json"
GENESIS = "0" * 64
#  G120 review 1 - where the audit writes its records; one anywhere else (a copy, a typed file) is not the audit's
RUNS_DIR = "docs/fidelity_runs/"
REPRO_DIR = "docs/assurance/reproductions/"
RESULTS = "docs/AUDIT_CALIBRATION_RESULTS.json"
CLASSES = {
    "E0": "assertion: a document or page says so",
    "E1": "inspection: the code was read and cited (file and line at a commit)",
    "E2": "automated check, guarded: a test driven red by a blind and green",
    "E3": "executed observation: a run on a sandbox with the app's own request log and stored effects",
    "E4": "reproduced: a second agent with only the raw evidence reproduced it in a fresh sandbox",
    "E5": "calibrated: produced or checked by an instrument with a passing calibration AND holdout on the same "
          "fingerprint",
    "E6": "independent human professional review: an outside document the Owner recorded",
    "E7": "recognised certification or regulatory evidence: the Owner's outside document of a certifying kind",
}
#  each platform record kind: the classes it may carry, and the named outputs it points to (P13.4's list)
CLASS_FROM: Dict[str, Dict[str, Any]] = {
    "assertion": {"classes": ("E0",), "points_to": "a tracked document"},
    "inspection": {"classes": ("E1",), "points_to": "a tracked source file (path#line) cited at a commit"},
    "guard": {"classes": ("E2",), "points_to": "a test file (path#test name) whose blind went red"},
    "fidelity_run_record": {"classes": ("E1", "E3"), "points_to": "docs/fidelity_runs/"},
    "tester_pass_record": {"classes": ("E3",), "points_to": "docs/TESTER_PASSES.json (once it holds a recorded run)"},
    "ops_drill": {"classes": ("E3",), "points_to": "a drill record file (scripts/ops_drill.py run: records, ran true); "
                                                   "the catalogue docs/OPS_DRILLS.json is not one"},
    "attack_census": {"classes": ("E2",), "points_to": "docs/ATTACK_CENSUS.json (G07 makes it)"},
    "dependency_record": {"classes": ("E1", "E2"), "points_to": "docs/DEPENDENCY_AUDIT.json"},
    "sbom": {"classes": ("E1", "E2"), "points_to": "docs/CAPABILITY_CENSUS.json (the SBOM rows, G04)"},
    "calibration_result": {"classes": ("E3", "E5"), "points_to": "docs/AUDIT_CALIBRATION_RESULTS.json#<fingerprint>"},
    "reproduction": {"classes": ("E3", "E4"), "points_to": "docs/assurance/reproductions/<run>.json#<finding>"},
    "external_document": {"classes": ("E6", "E7"), "points_to": "owner_records:external-document#<digest>"},
}
CERTIFYING_KINDS = ("certificate", "certification", "registration", "conformity", "regulatory")
KINDS = {
    "platform": "docs/assurance/EVIDENCE_INDEX.json (tracked, append-only; this script writes it)",
    "entity": "agentic_core/assurance/entity.py: data_path('vsb_assurance')/<vsb_id>.json (runtime; one entity at a "
              "time, E0-E3; V07)",
    "science": "agentic_core/science/evidence.py: data_path('science/evidence/<owner key>.json') (runtime; one owner "
               "at a time; SC02)",
}
#  a pointer never names these: runtime data (a person's), a home folder, secrets, or a calibration's answer key
REFUSED_POINTERS = (re.compile(r"^(data|DATA)/"), re.compile(r"(^|/)\.env"), re.compile(r"^(/home/|/root/|~|[A-Za-z]:)"),
                    re.compile(r"(^|/)secrets?/"))
ANSWER_POINTERS = ("docs/audit_kits/", "docs/AUDIT_CALIBRATION.json", "docs/AUDIT_HOLDOUT_COMMITMENTS.json")
PERSON_FIELDS = re.compile(r"(?i)\b(name|email|e-mail|phone|address|account|user|person)\b")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
ENTRY_KEYS = ("seq", "id", "kind", "record_kind", "pointer", "sha256", "class", "says", "added", "by", "prev")
INVALIDATION_KEYS = ("seq", "id", "kind", "invalidates", "reason", "added", "by", "prev")


class Refused(ValueError):
    """An entry not added, and why."""


def _canon(x: Any) -> bytes:
    return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def entry_digest(e: Dict[str, Any]) -> str:
    return hashlib.sha256(_canon(e)).hexdigest()


def empty() -> Dict[str, Any]:
    return {"about": ("W2804 (V10, merged round G11; P13.4): the platform kind of the one evidence index (I10). "
                      "Append-only pointers and sha256 digests to named existing outputs, never copies; classes E0-E7 "
                      "are labels, never scores, never summed. Written only by scripts/evidence_index.py; each entry "
                      "names the one before (prev). The entity and science kinds are read at runtime from their own "
                      "stores and are never written here."),
            "classes": CLASSES, "record_kinds": {k: {"classes": list(v["classes"]), "points_to": v["points_to"]}
                                                 for k, v in CLASS_FROM.items()},
            "kinds": KINDS, "entries": []}


def load(path: Path = INDEX) -> Dict[str, Any]:
    if not path.exists():
        return empty()
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or not isinstance(doc.get("entries"), list):
        raise Refused(f"{path.name} is not the evidence index")
    return doc


def save(doc: Dict[str, Any], path: Path = INDEX) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


# ── the pointer and its digest ─────────────────────────────────────────────────────────────────────────────────────
def _file_of(pointer: str) -> str:
    return pointer.split("#", 1)[0]


def pointer_problem(pointer: Any) -> Optional[str]:
    if not isinstance(pointer, str) or not pointer.strip():
        return "an entry points at something"
    if pointer.startswith("owner_records:external-document#"):
        return None if re.fullmatch(r"owner_records:external-document#[0-9a-f]{64}", pointer) else \
            "an outside document is pointed at by its digest only"
    f = _file_of(pointer)
    if any(rx.search(f) for rx in REFUSED_POINTERS) or ".." in f.split("/"):
        return "a pointer into runtime data, a home folder or secrets is refused (a person's data never enters the index)"
    if f.startswith(ANSWER_POINTERS):
        return "a calibration kit, holdout or answer key is never a pointer of the index"
    return None


def digest_of(pointer: str, root: Path = ROOT) -> Optional[str]:
    """The sha256 of what the pointer names now, or None when it is not there. An outside document's digest is its
    record's own (it must be recorded and current: holds.document_records)."""
    if pointer.startswith("owner_records:external-document#"):
        want = pointer.split("#", 1)[1]
        try:
            from agentic_core import holds as H
            rec = H._latest(H.document_records(), "digest").get(want)
            today = time.strftime("%Y-%m-%d", time.gmtime())
            return want if rec and H.document_current(rec, today) else None
        except Exception:                               # noqa: BLE001 - unread: no digest, so it is invalidated
            return None
    p = root / _file_of(pointer)
    if not p.is_file():
        return None
    if GUARD_POINTER.fullmatch(pointer):                # G120: one guard's own text, not its whole file's
        text = guard_source(p, pointer.split("#", 1)[1])
        return hashlib.sha256(text.encode("utf-8")).hexdigest() if text else None
    return hashlib.sha256(p.read_bytes()).hexdigest()


#  G120 (P18.13 clause 5) - a guard is pointed at by its name, and its digest is of that test alone: a record of it goes
#  stale when the guard itself is edited, renamed or removed, never because another test joined its file
GUARD_POINTER = re.compile(r"integration_tests/[A-Za-z0-9_]+\.py#test_[A-Za-z0-9_]+")
_FILES: Dict[tuple, str] = {}


def guard_source(path: Path, name: str) -> Optional[str]:
    """The text of the one top-level test of this name in the file, or None (none, or more than one)."""
    st = path.stat()
    key = (str(path), st.st_mtime_ns, st.st_size)
    if key not in _FILES:
        _FILES.clear()
        _FILES[key] = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    text = _FILES[key]
    found = list(re.finditer(rf"(?m)^(?:async )?def {re.escape(name)}\(", text))
    if len(found) != 1:
        return None
    start = found[0].start()
    for end in [m.start() for m in re.compile(r"(?m)^[A-Za-z_@]").finditer(text, start + 1)] + [len(text)]:
        piece = text[start:end]
        try:
            ast.parse(piece)                            # a line at the margin inside a string does not end the test
        except SyntaxError:
            continue
        return piece.rstrip() + "\n"
    return None


# ── G11 review 1: an E3 entry points at a run that happened ─────────────────────────────────────────────────────────
def _executed(record_kind: str, pointer: str, root: Path) -> bool:
    """E3 is an executed observation: the record pointed at holds at least one run that happened. An empty ledger (the
    tester passes before any pass) or a catalogue of drills (what would be run, not a record of a run) is none."""
    try:
        doc = json.loads((root / _file_of(pointer)).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if record_kind == "tester_pass_record":
        return isinstance(doc, dict) and bool(doc.get("passes") or doc.get("calibrations") or doc.get("live"))
    if record_kind == "ops_drill":
        recs = doc.get("records") if isinstance(doc, dict) else doc
        return isinstance(recs, list) and any(isinstance(r, dict) and r.get("ran") is True for r in recs)
    #  G120 review 1 - and the audit's own records: each where the audit writes it, holding what it says happened
    f, part = _file_of(pointer), pointer.partition("#")[2]
    if record_kind == "fidelity_run_record":
        configs = doc.get("configurations") if isinstance(doc, dict) else None
        ran = [c for c in configs.values() if isinstance(c, dict) and c.get("ran") is True] if isinstance(
            configs, dict) else []
        return f.startswith(RUNS_DIR) and bool(ran) and all(any(
            isinstance(s, dict) and s.get("status") == "ok" for s in c.get("slices") or []) for c in ran)
    if record_kind == "calibration_result":
        return f == RESULTS and isinstance(doc, list) and any(
            isinstance(r, dict) and r.get("dry") is not True and not r.get("not_counted")
            and isinstance(r.get("fingerprint"), dict) and r["fingerprint"].get("digest") == part for r in doc)
    if record_kind == "reproduction":
        return f.startswith(REPRO_DIR) and isinstance(doc, dict) and doc.get("kind") == "reproduction" and any(
            isinstance(x, dict) and x.get("finding") == part for x in doc.get("results") or [])
    return True


# ── G120 (P18.13): where an audit record was taken, and the Owner's burn mark ─────────────────────────────────────────
def _record(pointer: str, root: Path) -> Any:
    try:
        return json.loads((root / _file_of(pointer)).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def environment_problem(record_kind: str, cls: str, pointer: str, root: Path) -> Optional[str]:
    """Why an audit run's record (E3) or a reproduction's (E3, E4) was not taken where it must be, or None."""
    from scripts import audit_environments as ae
    doc = _record(pointer, root)
    if record_kind == "fidelity_run_record" and cls == "E3" and isinstance(doc, dict):
        if ae.rooted_in_worktree(doc):
            return "E3 only for a record taken on environment B: this one is rooted in a working tree"
        configs = doc.get("configurations")
        if isinstance(configs, dict):
            ran = [c for c in configs.values() if isinstance(c, dict) and c.get("ran") is True]
            if not ran or any(c.get("counted") is not True for c in ran):
                return "E3 only for a counted run: a configuration of this record is not marked counted"
            bad = ae.run_problems(doc)
            if bad:
                return "E3 only for a counted record taken on environment B: " + "; ".join(bad)
    if record_kind == "calibration_result" and cls == "E3" and not any(
            auditors_kept(r) for r in _on(pointer, root)):
        return "E3 only for a calibration whose auditors' own transcripts were scanned and are clean (G120b)"
    if record_kind == "reproduction" and cls in ("E3", "E4") and isinstance(doc, dict):
        bad = ae.reproduction_problems(doc) or _reproduced_runs_problems(doc, root)
        if bad:
            return f"{cls} only for a reproduction made on environment C: " + "; ".join(bad)
    return None


def _on(pointer: str, root: Path) -> List[Dict[str, Any]]:
    """The results entries on the pointer's fingerprint."""
    doc, fp = _record(pointer, root), pointer.partition("#")[2]
    return [r for r in doc if isinstance(r, dict) and isinstance(r.get("fingerprint"), dict)
            and r["fingerprint"].get("digest") == fp] if isinstance(doc, list) else []


def auditors_kept(r: Dict[str, Any]) -> bool:
    """G120b (P18.13) - whether a calibration's or a holdout's auditors are shown to have kept to the sandbox: the signed
    scan of their transcripts, of that run, clean ("not known" is not clean)."""
    from scripts import audit_auditors as aa
    return not aa.scan_problems(r.get("auditors"), "calibration", r.get("measured_commit"), run_id=r.get("run_id"))


def _reproduced_runs_problems(rec: Dict[str, Any], root: Path) -> List[str]:
    """G120 review 1 - a reproduction is of runs that happened: each run id it names is a configuration of a counted run
    record this index would take, at the commit it measured, and none of those runs' own sandboxes was the reproducer's
    (read from the runs, not only from the reproduction's word)."""
    from scripts import audit_environments as ae
    at: Dict[str, List[str]] = {}                            # G207: a run's id, or a part's -> every sandbox of that configuration
    for p in sorted((root / RUNS_DIR).glob("*.json")):
        rel = RUNS_DIR + p.name
        doc = _record(rel, root)
        if isinstance(doc, dict) and isinstance(doc.get("configurations"), dict) and \
                doc.get("measured_commit") == rec.get("measured_commit") and \
                class_problem("fidelity_run_record", "E3", rel, root) is None:
            at.update({v["run_id"]: ae.sandboxes(c) for c in doc["configurations"].values() if isinstance(c, dict) and c.get("ran") is True
                       for v in ae.pieces(c) if isinstance(v.get("run_id"), str)})
    ids = rec.get("run_ids")
    if not isinstance(ids, list) or not ids or any(not isinstance(i, str) or i not in at for i in ids):
        return ["it names no counted run recorded in docs/fidelity_runs/ at its commit, so nothing was reproduced"]
    if rec["environment"].get("sandbox_id") in {s for i in ids for s in at[i]}:
        return ["it was made in the run's own sandbox: the reproducer's sandbox is fresh"]
    return []


def burn_marked(pointer: str, root: Path) -> bool:
    """Whether a passing holdout on the pointer's fingerprint rests on a commitment the Owner has BURNED: the results
    entry names its commitment by digest, and the commitments file (read whole, digests and dates only) carries that
    commitment's burn mark. Anything unread or unnamed is no burn mark. G120 review 1: the order is the Owner's
    procedure's - committed, then calibrated and the holdout scored, then burned - so a commitment made after the
    calibration, or a burn dated before the score, supports nothing."""
    from scripts import audit_mutations as am
    results = _record(pointer, root)
    try:
        doc = am.load_commitments(root / "docs" / "AUDIT_HOLDOUT_COMMITMENTS.json")
    except (OSError, ValueError):
        return False
    if "#" not in pointer or not isinstance(results, list) or am.validate_commitments(doc):
        return False
    fp = pointer.split("#", 1)[1]
    from scripts import audit_calibration as ac               # G210: a later one that failed takes an earlier pass away
    on = [r for r in ac.not_failed_since(results) if isinstance(r, dict) and r.get("passed") is True and r.get("dry") is not True
          and not r.get("not_counted") and isinstance(r.get("fingerprint"), dict)
          and r["fingerprint"].get("digest") == fp and auditors_kept(r) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(r.get("date")))]
    calibrated = max((r["date"] for r in on if r.get("kind") != am.RESULT_KIND), default="")
    burnt = {b["seed_sha256"]: b["burned_on"] for b in doc.get("burned") or []}
    return any(r.get("kind") == am.RESULT_KIND and r.get("commitment_sha256") == am.commitment_digest(c)
               and c["made_on"] <= calibrated and c["made_on"] <= r["date"] <= burnt.get(c["seed_sha256"], "")
               for c in doc.get("commitments") or [] for r in on)


# ── rule (3): E4 and above come only from their record kinds ───────────────────────────────────────────────────────
def _e5_supported(pointer: str, root: Path) -> bool:
    """A passing, counted (not dry) calibration AND a passing holdout on the same fingerprint digest (the pointer's
    part after #), both in the results file the pointer names, and neither followed there by one of its kind that failed (G210)."""
    if "#" not in pointer or _file_of(pointer) != RESULTS:      # G120 review 1: a copy or a typed file supports none
        return False
    fp = pointer.split("#", 1)[1]
    from scripts import audit_calibration as ac
    try:
        results = json.loads((root / _file_of(pointer)).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    on = [r for r in ac.not_failed_since(results) if isinstance(r, dict) and isinstance(r.get("fingerprint"), dict)
          and r["fingerprint"].get("digest") == fp and r.get("passed") is True and r.get("dry") is not True
          and not r.get("not_counted") and ac.fingerprint_digest(r["fingerprint"]) == fp]
    return any(r.get("kind") == "holdout" for r in on) and any(r.get("kind") != "holdout" for r in on)


def _reproduced(pointer: str, root: Path) -> bool:
    """The reproduction record names the finding (the pointer's part after #) as reproduced by a reproducer whose
    context is none of the run's assessor's or refuter's (scripts/audit_reproduce.py writes it)."""
    if "#" not in pointer:
        return False
    try:
        rec = json.loads((root / _file_of(pointer)).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    from scripts import audit_reproduce as ar
    return ar.reproduced(rec, pointer.split("#", 1)[1])


def class_problem(record_kind: str, cls: str, pointer: str, root: Path = ROOT) -> Optional[str]:
    if cls not in CLASSES:
        return f"{cls!r} is not a class (E0-E7)"
    spec = CLASS_FROM.get(record_kind)
    if spec is None:
        return f"{record_kind!r} is not a record kind of the index ({', '.join(CLASS_FROM)})"
    if cls not in spec["classes"]:
        return (f"a {record_kind} carries {', '.join(spec['classes'])} only; {cls} comes only from "
                + ", ".join(k for k, v in CLASS_FROM.items() if cls in v["classes"]))
    if cls == "E3" and not _executed(record_kind, pointer, root):
        return "E3 only for a record of a run that happened (an empty ledger or a drill catalogue is none)"
    if cls == "E4" and not _reproduced(pointer, root):
        return "E4 only for a finding its reproduction record says a reproducer reproduced (otherwise E3)"
    if cls == "E5" and not _e5_supported(pointer, root):
        return "E5 only with a passing calibration AND a passing holdout on the same fingerprint"
    if cls == "E5":                                         # G120b: and each by its own auditors, scanned and clean
        kept = [r for r in _on(pointer, root) if r.get("passed") is True and auditors_kept(r)]
        cal, held = ({r["auditors"]["launch_id"] for r in kept if (r.get("kind") == "holdout") is h} for h in (False, True))
        if not cal or not held or cal & held:
            return ("E5 only when the calibration's and the holdout's auditors were each launched and scanned, and are clean "
                    "(scripts/audit_auditors.py)")
    if cls == "E5" and not burn_marked(pointer, root):
        return ("E5 only once the Owner's burn mark is on the holdout it rests on (docs/AUDIT_HOLDOUT_COMMITMENTS.json): "
                "this one has none")
    why = environment_problem(record_kind, cls, pointer, root)
    if why:
        return why
    if record_kind == "external_document":
        try:
            from agentic_core import holds as H
            rec = H._latest(H.document_records(), "digest").get(pointer.split("#", 1)[1])
        except Exception:                               # noqa: BLE001
            rec = None
        if not rec:
            return "an outside document is indexed only once the Owner has recorded it (owner_records)"
        certifying = any(k in str(rec.get("doc_kind") or "").lower() for k in CERTIFYING_KINDS)
        if (cls == "E7") != certifying:
            return "E7 only for a certifying kind of outside document; any other outside document is E6"
    return None


# ── rule (2): a person's detail is refused ─────────────────────────────────────────────────────────────────────────
def person_problem(fields: Dict[str, Any]) -> Optional[str]:
    from agentic_core import privacy_exposure as pe
    text = json.dumps(fields, ensure_ascii=False)
    found = pe.scan_one(REL_INDEX, text.encode("utf-8"), markers=pe.load_markers())
    if found:
        return f"the privacy screen refuses it ({', '.join(sorted({f['kind'] for f in found}))})"
    if EMAIL.search(text):
        return "an e-mail address is a person's detail"
    extra = [k for k in fields if k not in ENTRY_KEYS]
    if any(PERSON_FIELDS.search(k) for k in extra) or extra:
        return f"an entry holds only its own fields, never {', '.join(extra)}"
    return None


# ── append-only ────────────────────────────────────────────────────────────────────────────────────────────────────
def _append(doc: Dict[str, Any], body: Dict[str, Any]) -> Dict[str, Any]:
    entries = doc["entries"]
    prev = entry_digest(entries[-1]) if entries else GENESIS
    seq = len(entries) + 1
    e = {"seq": seq, "id": "ev-" + hashlib.sha256(_canon({**body, "seq": seq, "prev": prev})).hexdigest()[:12],
         **body, "prev": prev}
    entries.append(e)
    return e


def add(doc: Dict[str, Any], record_kind: str, pointer: str, cls: str, says: str, by: str,
        root: Path = ROOT, added: Optional[str] = None) -> Dict[str, Any]:
    """Append one platform entry after every rule; raises Refused and appends nothing otherwise."""
    for why in (pointer_problem(pointer), class_problem(record_kind, cls, pointer, root)):
        if why:
            raise Refused(why)
    #  G119b (FU-3208): or IVVA, whose intake reads the audit's records in (agentic_core/ivva/audit_intake.py)
    if not re.fullmatch(r"(W\d{3,}[a-z]?|G\d{2,3}|IVVA)", str(by or "")):
        raise Refused("an entry names the round that added it (W#### or G##), or IVVA")
    says = str(says or "").strip()
    if not says or len(says) > 300:
        raise Refused("an entry says in one line (at most 300 characters) what it evidences")
    digest = digest_of(pointer, root)
    if digest is None:
        raise Refused(f"{pointer} is not there to digest")
    body = {"kind": "platform", "record_kind": record_kind, "pointer": pointer, "sha256": digest, "class": cls,
            "says": says, "added": added or time.strftime("%Y-%m-%d", time.gmtime()), "by": by}
    why = person_problem({**body, "seq": 0, "id": "", "prev": ""})
    if why:
        raise Refused(why)
    return _append(doc, body)


def invalidated(doc: Dict[str, Any]) -> Dict[str, str]:
    return {e["invalidates"]: e["id"] for e in doc["entries"] if "invalidates" in e}


def live(doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    gone = invalidated(doc)
    return [e for e in doc["entries"] if "invalidates" not in e and e["id"] not in gone]


def verify(doc: Dict[str, Any], by: str = "G11", root: Path = ROOT, write: bool = False) -> List[Dict[str, Any]]:
    """Rule (1): each live entry whose pointer's digest moved (or is gone) gets an APPENDED invalidation."""
    out = []
    for e in live(doc):
        now = digest_of(e["pointer"], root)
        if now != e["sha256"]:
            reason = (f"digest mismatch: recorded {e['sha256'][:12]}, now "
                      + (now[:12] if now else "not there"))
            out.append({"invalidates": e["id"], "reason": reason})
            if write:
                _append(doc, {"kind": "invalidation", "invalidates": e["id"], "reason": reason,
                              "added": time.strftime("%Y-%m-%d", time.gmtime()), "by": by})
    return out


def _committed(rel: str = REL_INDEX, root: Path = ROOT) -> Optional[List[Dict[str, Any]]]:
    try:
        r = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=str(root), capture_output=True, text=True,
                           encoding="utf-8", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    try:
        return json.loads(r.stdout).get("entries") or []
    except ValueError:
        return None


def check(doc: Dict[str, Any], root: Path = ROOT, committed: Optional[List[Dict[str, Any]]] = None) -> List[str]:
    """Every rule read over the whole index: the chain, the shape, the classes, a person's detail, and the committed
    entries unchanged (append-only). A moved digest is not a broken rule: current() counts it for nothing."""
    out = []
    prev = GENESIS
    ids = set()
    for i, e in enumerate(doc.get("entries") or []):
        keys = INVALIDATION_KEYS if e.get("kind") == "invalidation" else ENTRY_KEYS
        if not isinstance(e, dict) or tuple(sorted(e)) != tuple(sorted(keys)):
            out.append(f"entry {i + 1}: not an entry of the index (its fields)")
            prev = entry_digest(e) if isinstance(e, dict) else prev
            continue
        if e["seq"] != i + 1 or e["prev"] != prev:
            out.append(f"entry {i + 1} ({e.get('id')}): the chain is broken (an entry was changed, removed or moved)")
        prev = entry_digest(e)
        if e["kind"] == "invalidation":
            if e["invalidates"] not in ids:
                out.append(f"entry {i + 1}: invalidates {e['invalidates']}, which no earlier entry is")
        else:
            for why in (pointer_problem(e["pointer"]), person_problem(e),
                        class_problem(e["record_kind"], e["class"], e["pointer"], root)):
                if why:
                    out.append(f"entry {i + 1} ({e['id']}): {why}")
        ids.add(e["id"])
    if committed is None:
        committed = _committed(root=root) or []
    if (doc.get("entries") or [])[:len(committed)] != committed:
        out.append("a committed entry was changed or removed: the index is append-only")
    return out


def current(doc: Dict[str, Any], root: Path = ROOT) -> List[Dict[str, Any]]:
    """The live entries whose pointer's digest is still the recorded one: the only ones any reader counts. An entry
    whose digest moved counts for nothing at once, before `verify --write` appends its invalidation (fail closed)."""
    return [e for e in live(doc) if digest_of(e["pointer"], root) == e["sha256"]]


# ── the other kinds, read where they live ──────────────────────────────────────────────────────────────────────────
def entries(kind: str, doc: Optional[Dict[str, Any]] = None, vsb_id: Optional[str] = None,
            owner_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """One kind's entries in the index's one shape. entity: ONE entity's own evidence (its id; the caller has passed
    that entity's owner check, as its record route does); science: ONE owner's sources and spans (their account id,
    None with sign-in off). Read through the stores' own readers; nothing is copied or written."""
    if kind == "platform":
        return [{"kind": "platform", "id": e["id"], "class": e["class"], "sha256": e["sha256"],
                 "pointer": e["pointer"]} for e in current(doc if doc is not None else load())]
    if kind == "entity":
        from agentic_core.assurance import entity as ent
        out = []
        for i, e in enumerate(ent.evidence(vsb_id)):
            if isinstance(e, dict) and e.get("class") in ent.EVIDENCE_CLASSES:
                out.append({"kind": "entity", "id": f"{vsb_id}#{i}", "class": e["class"],
                            "sha256": hashlib.sha256(_canon(e)).hexdigest(), "pointer": f"vsb_assurance/{vsb_id}#{i}"})
        return out
    if kind == "science":
        from agentic_core.science import evidence as sev
        doc_ = sev.read(owner_id)
        out = []
        for m in ("sources", "spans"):
            for rid, r in sorted((doc_.get(m) or {}).items()):
                out.append({"kind": "science", "id": rid, "class": "E0",
                            "sha256": str((r or {}).get("raw_digest") or hashlib.sha256(_canon(r)).hexdigest()),
                            "pointer": f"science/evidence#{rid}"})
        return out
    raise Refused(f"{kind!r} is not a kind of the index ({', '.join(KINDS)})")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python scripts/evidence_index.py", description=__doc__.split("\n")[0])
    ap.add_argument("action", choices=("add", "verify", "check", "kinds"))
    ap.add_argument("--record-kind")
    ap.add_argument("--pointer")
    ap.add_argument("--class", dest="cls")
    ap.add_argument("--says")
    ap.add_argument("--by", default="G11")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.action == "kinds":
        print(json.dumps({"kinds": KINDS, "classes": CLASSES}, indent=1))
        return 0
    doc = load()
    if a.action == "check":
        if not doc.get("entries"):
            #  W749's census (the fix of PR 479's CI): an index holding no entry has no chain to break, which is
            #  nothing examined, never a whole index
            print(f"REFUSING: {REL_INDEX} holds no entry, so the check examined nothing (not a pass)")
            return 2
        problems = check(doc)
        for p in problems:
            print(p)
        for m in verify(doc):
            print(f"not counted until invalidated (verify --write): {m['invalidates']}: {m['reason']}")
        print(f"{len(problems)} problem(s)" if problems else f"evidence index whole: {len(doc['entries'])} entries")
        return 1 if problems else 0
    if a.action == "verify":
        moved = verify(doc, by=a.by, write=a.write)
        for m in moved:
            print(f"{m['invalidates']}: {m['reason']}" + (" (invalidation appended)" if a.write else ""))
        if a.write and moved:
            save(doc)
        return 0
    try:
        e = add(doc, a.record_kind, a.pointer, a.cls, a.says, a.by)
    except Refused as why:
        print(f"Refused, and nothing was added: {why}")
        return 2
    save(doc)
    print(json.dumps(e, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
