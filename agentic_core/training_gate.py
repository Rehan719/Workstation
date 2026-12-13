"""OS-08a (W3020; P15.19 in part, merged round G29) - THE TRAINING-DATA GATE AND THE LINEAGE RECORDS.

THE RULE (the Owner's rulings: MQ41; OD-O6 "outside-model output is never used as training data"; the 18:05 ruling
that builds the mechanisms): no customer's data, no person's data, no child's data and no barred class (data_class.BARRED:
care_health, children_education, customer_import, incident_data, legal_matter, religious_content) is ever used to
TRAIN, TUNE or EVALUATE a model. Only synthetic data the platform or a test made, or data explicitly licensed AND
consented for training under a PERMITTED_USE row that admits it, passes; and the output of an outside model never does
(PERMITTED_USE native_model_training_data stays barred: Commercial Terms D.4(a)). THE GATE FAILS CLOSED: an item that
does not say what it is, a class this platform does not know, an unreadable PERMITTED_USE register, or anything else it
cannot read is refused, and nothing is recorded or used.

  admit(use, items, model_ref, by)   the gate. Each item is {digest (sha256 hex of its bytes), provenance, made_by,
                                     subject [data classes it touches], and for licensed data licence_ref (a PERMITTED_USE
                                     row of type "training data", status permitted) and consent_ref}. Admitted: one
                                     lineage record of the ONE type (agentic_core/migration/fidelity.py lineage_record,
                                     integration I15 shared with BM-08's fidelity digests) is appended to
                                     data/training_lineage.json under its lock and returned. Refused: Refused, naming the
                                     item's index and why, never its content; nothing is written.
  record_evaluation_use(ev)          an evaluation (capability_lifecycle.record_evaluation) is a use: both arms' runs
                                     (synthetic, checked by evaluate) are recorded through admit("evaluate", ...).
  derived_record(...)                a derived model's record (LoRA, merging, distillation are OS-08b-d, after launch):
                                     its slot, its parents' digests, method, the data manifest's lineage, the licence
                                     inherited as the STRICTEST parent's (research-only stays research-only) and its data
                                     classes. It is refused without an admitted lineage record of a train or tune use,
                                     with an outside teacher, or naming a model by anything but a slot. A derived model
                                     is a LEAD: it is held from the pool (pool.held: MQ41) and never in use without a
                                     person's promotion (P15.9).

Nothing here trains, tunes, merges, distils or downloads a model, reaches the network, sets a switch, approves or
promotes anything, or keeps any item's content: ids and digests only."""
from __future__ import annotations

import datetime
import json
import pathlib
import re
import uuid
from typing import Any, Dict, Iterable, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[1]
PERMITTED_USE = ROOT / "docs" / "PERMITTED_USE.json"
STORE = "training_lineage.json"
USES = ("train", "tune", "evaluate")
#  the only provenances that pass; every other word (outside_model, person, customer, child, scraped, unknown, ...) and a
#  missing one is refused
ADMITTED_PROVENANCE = ("synthetic", "licensed_consented")
#  who may make synthetic data: the platform's own generator or a test; never a model outside the platform
SYNTHETIC_MAKERS = ("platform_generator", "test", "lab_fixture")
OUTSIDE_MODEL_BAR = "native_model_training_data"
#  a person's, a customer's or an entity's records (person_entered, customer_import, entity_metadata) and every
#  barred class (data_class.BARRED) are refused; the rest of data_class.CLASSES are the platform's own words
PERSON_CLASSES = ("person_entered", "customer_import", "entity_metadata")
TRAINING_ROW_TYPE = "training data"
DERIVED_METHODS = ("lora", "task_arithmetic", "ties", "dare", "slerp", "distillation")
SLOT = re.compile(r"^lead_[a-z0-9_\-]{1,72}$")       # a slot (lead_model_<n>) or a lead id: never a model's name
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
ITEM_KEYS = ("digest", "provenance", "made_by", "subject", "licence_ref", "consent_ref", "about_a_person",
             "about_a_child")


class Refused(ValueError):
    """Nothing was used, recorded or written."""


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def barred_classes() -> Dict[str, str]:
    from agentic_core.ai import data_class as _dc
    return dict(_dc.BARRED)


def _known_classes() -> set:
    from agentic_core.ai import data_class as _dc
    return set(_dc.CLASSES)


def _permitted_rows() -> Dict[str, Dict[str, Any]]:
    """PERMITTED_USE read whole, by id; Refused when it cannot be (the gate fails closed). The outside-model bar must
    stand: a register in which native_model_training_data is anything but barred is not read as admitting anything."""
    try:
        doc = json.loads(PERMITTED_USE.read_text(encoding="utf-8"))
        rows = {str(r["id"]): r for r in doc["rows"] if isinstance(r, dict) and r.get("id")}
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Refused(f"the permitted-use register could not be read whole ({type(e).__name__}): the gate fails "
                      "closed and nothing is used") from None
    if (rows.get(OUTSIDE_MODEL_BAR) or {}).get("status") != "barred":
        raise Refused(f"the permitted-use row {OUTSIDE_MODEL_BAR} is not barred: the gate fails closed and nothing is "
                      "used until the bar stands again")
    return rows


def item_refusal(item: Any, rows: Optional[Dict[str, Dict[str, Any]]] = None) -> Optional[str]:
    """Why one manifest item may not be used to train, tune or evaluate a model, or None. Never names its content."""
    if not isinstance(item, dict):
        return "the item is not a record that says what it is"
    extra = sorted(set(item) - set(ITEM_KEYS))
    if extra:
        return f"the item carries fields the gate does not read ({', '.join(extra[:3])}): it is refused, not guessed"
    if not _HEX64.match(str(item.get("digest") or "")):
        return "the item names no sha256 digest of its bytes"
    prov = str(item.get("provenance") or "")
    maker = str(item.get("made_by") or "")
    if "outside" in prov or "external" in prov or "outside" in maker or "external" in maker or "hosted" in maker:
        return (f"an outside model's output is never training data (PERMITTED_USE {OUTSIDE_MODEL_BAR} is barred: "
                "Commercial Terms D.4(a))")
    if prov not in ADMITTED_PROVENANCE:
        return (f"its provenance is {prov or 'not said'}: only synthetic data, or data explicitly licensed and "
                "consented for training, passes")
    if item.get("about_a_child") is not False or item.get("about_a_person") is not False:
        return "the item does not say it is about no person and no child (about_a_person and about_a_child false)"
    subject = item.get("subject")
    if not isinstance(subject, list):
        return "the item does not list the data classes it touches (subject: [], or the classes)"
    barred, known = barred_classes(), _known_classes()
    for c in subject:
        c = str(c)
        if c in barred:
            return f"it touches the barred class {c}: never used to train, tune or evaluate a model"
        if c in PERSON_CLASSES:
            return f"it touches {c}: a person's, a customer's or an entity's records are never training data"
        if c not in known:
            return f"it names a class this platform does not know ({c[:40]}): refused, never guessed"
    if prov == "synthetic":
        if maker not in SYNTHETIC_MAKERS:
            return (f"synthetic data is made by the platform's generator or a test ({', '.join(SYNTHETIC_MAKERS)}), "
                    f"not by {maker[:40] or 'no one named'}")
        return None
    #  licensed and consented: a PERMITTED_USE row of type "training data", permitted, and a consent reference
    rows = _permitted_rows() if rows is None else rows
    row = rows.get(str(item.get("licence_ref") or ""))
    if not row or row.get("type") != TRAINING_ROW_TYPE or row.get("status") != "permitted":
        return ("licensed data passes only under a PERMITTED_USE row of type 'training data' that is permitted; "
                "none names it")
    if not str(item.get("consent_ref") or "").strip():
        return "licensed data passes only with its consent recorded (consent_ref)"
    #  review 1 (G29) - WHO MARKS DATA LICENSED AND CONSENTED IS A PERSON, WITH A RECORD: the row itself (edited by the
    #  Owner through a round) names who changed it and lists the consent records it admits; a consent_ref the caller
    #  wrote and no row records is a word, not a consent
    if not str(row.get("changed_by") or "").strip():
        return "the training-data row names no person who recorded it (changed_by): refused, never assumed"
    consents = row.get("consent_refs")
    if not isinstance(consents, list) or str(item.get("consent_ref")) not in {str(c) for c in consents}:
        return "its consent_ref is not one the training-data row records (consent_refs): refused, never assumed"
    return None


def _store_path() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path(STORE))


def uses() -> List[Dict[str, Any]]:
    from agentic_core.config import read_json_strict
    return [x for x in read_json_strict(_store_path(), [], expect=list) if isinstance(x, dict)]


def _append(rec: Dict[str, Any]) -> Dict[str, Any]:
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    p = _store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        before = read_json_strict(p, [], expect=list)
        atomic_write_json(p, list(before) + [rec])
    return rec


def admit(use: str, items: Iterable[Any], *, model_ref: str, by: str) -> Dict[str, Any]:
    """The gate: one lineage record for an admitted use, appended and returned; Refused otherwise (nothing written)."""
    from agentic_core.migration import fidelity as _fid
    from agentic_core.ops.approvals import digest
    if use not in USES:
        raise Refused(f"a use is one of {', '.join(USES)}")
    if not SLOT.match(str(model_ref or "")):
        raise Refused("the model a use is for is named by its slot or lead id, never a model's name")
    if not str(by or "").strip():
        raise Refused("a use names what made it (a kind: the lab, a test, the Owner's command)")
    items = list(items or [])
    if not items:
        raise Refused("an empty manifest is not a use: nothing is recorded")
    rows = None
    for i, it in enumerate(items):
        if isinstance(it, dict) and it.get("provenance") == "licensed_consented" and rows is None:
            rows = _permitted_rows()
        why = item_refusal(it, rows if rows is not None else {})
        if why:
            raise Refused(f"item {i} is refused: {why}. Nothing was used or recorded (the gate fails closed)")
    _permitted_rows()                                      # the bar stands, or nothing is used
    manifest = [{"digest": it["digest"], "provenance": it["provenance"], "subject": sorted(map(str, it["subject"]))}
                for it in items]
    use_id = f"use-{uuid.uuid4().hex[:12]}"
    rec = _fid.lineage_record(
        {"id": str(model_ref), "kind": f"a model's {use}", "manifest_digest": digest(manifest),
         "data_classes": sorted({c for m in manifest for c in m["subject"]}),
         "provenances": sorted({m["provenance"] for m in manifest})},
        {"id": use_id, "kind": use, "at": _now(), "gate": "agentic_core/training_gate.py admit (W3020)"},
        {"id": str(by)[:80], "kind": "process"},
        [f"data:{m['digest']}" for m in manifest],
        [f"{use}:{model_ref}"])
    return _append(rec)


def record_evaluation_use(ev: Dict[str, Any]) -> Dict[str, Any]:
    """An evaluation of a lead against its incumbent (both arms synthetic: capability_lifecycle.evaluate refuses any
    other) recorded as a use of its two runs' evidence digests."""
    digests = [str(d) for d in (ev.get("evidence_digests") or [])]
    #  review 1 (G29) - the evaluation says its arms were synthetic (capability_lifecycle.evaluate stamps it, inside the
    #  digest); one that does not is not recorded as synthetic: refused
    if ev.get("data") != "synthetic" or ev.get("calibrated") is not True:
        raise Refused("an evaluation's use is recorded only when it says both arms ran on synthetic, calibrated data "
                      "(capability_lifecycle.evaluate): this one does not, so nothing is used or recorded")
    if len(digests) != 2:
        raise Refused("an evaluation's use names both arms' evidence digests")
    items = [{"digest": d, "provenance": "synthetic", "made_by": "lab_fixture", "subject": [],
              "about_a_person": False, "about_a_child": False} for d in digests]
    return admit("evaluate", items, model_ref=str(ev.get("lead_id") or ""), by="the lab's evaluation (W3005)")


def derived_record(*, slot: str, parents: List[Dict[str, Any]], method: str, lineage: Dict[str, Any],
                   teacher: Optional[str] = None) -> Dict[str, Any]:
    """A derived model's record: a LEAD, held from the pool and never in use before a person promotes it."""
    from agentic_core import capability_lifecycle as CL
    from agentic_core.migration import fidelity as _fid
    if not SLOT.match(str(slot or "")):
        raise Refused("a derived model is named by a slot or lead id, never a model's name")
    if method not in DERIVED_METHODS:
        raise Refused(f"the method is one of {', '.join(DERIVED_METHODS)}")
    if not parents or not all(isinstance(p, dict) and _HEX64.match(str(p.get("digest") or "")) for p in parents):
        raise Refused("a derived model names each parent by its sha256 digest")
    try:
        _fid.check_lineage(lineage)
    except _fid.Refused as r:
        raise Refused(f"a derived model without its lineage record is refused: {r}") from None
    act = lineage.get("activity") or {}
    if act.get("kind") not in ("train", "tune") or not any(str(u).startswith("data:") for u in lineage["used"]):
        raise Refused("a derived model's lineage is an admitted train or tune use of a data manifest")
    admitted = {str((u.get("activity") or {}).get("id")) for u in uses() if isinstance(u.get("activity"), dict)}
    if str(act.get("id")) not in admitted:
        raise Refused("the lineage record is not one the gate admitted (not in the lineage store)")
    if method == "distillation":
        if not re.match(r"^lead_model_\d+$", str(teacher or "")):
            raise Refused("distillation's teacher is a local slot only (lead_model_<n>): an outside model never "
                          "teaches (MQ41)")
    licence = CL.stricter(*[str(p.get("licence_class") or "unknown") for p in parents])
    return {"slot": slot, "kind": "model", "derived": method, "derived_from": [p["digest"] for p in parents],
            "teacher": teacher, "licence_class": licence,
            "licence_basis": "the strictest parent's class governs (research-only stays research-only)",
            "commercial_use": CL.LICENCE_CLASSES[licence]["commercial_use"],
            "data_classes": list((lineage.get("entity") or {}).get("data_classes") or []),
            "lineage": {"activity": act.get("id"), "manifest_digest": (lineage.get("entity") or {}).get(
                "manifest_digest")},
            "disposition": "lead", "in_use": False,
            "said": ("a lead: held from the pool (MQ41) and never in use before a person promotes it "
                     "(capability.promote, P15.9)")}
