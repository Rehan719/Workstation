"""G138 (FU-3428) - THE MODEL COVERAGE MATRIX AND THE GATE EVERY CONSUMER READS.

THE BAR ("the same level as the small models", the Owner's request of 2026-12-26). Every model a consumer may use -
Workstation's routing, IDBO, the VSB machinery (Genesis stages, role duties, BD drafts) and a generated entity's kit -
has, per pool slot and per modality, nine items (ITEMS):

  1 licence_and_weights        a permissive licence, and the weight format and digest recorded in its slot (FU-2748)
  2 heldout_and_environments   the held-out set and AE01-AE12 (or the modality's eval set) run on it against the floor
  3 domain_calibration         the domain reviewer calibration (Care, Law, Education) where it serves a domain
  4 screens_and_grave_routing  the refusal and safety screens passing on it, and the grave domains never routed to it
  5 capacity                   a capacity record (memory, latency) labelled with the machine it ran on
  6 floor_fallback             fallback to the floor proven (the model absent, slow, refused)
  7 honest_model_line          the honest model line in every record it produced
  8 ivva_check                 an IVVA check that recomputes this matrix on change (agentic_core/ivva/checks.py)
  9 promotion                  promotion only on no-worse evidence and a person's decision

EVERY CELL IS READ, NEVER TYPED. matrix() reads the records that already exist - the dated slot register
(model_resource.CANDIDATE_LEADS via pool.slots), the capability census's lead rows, the kept environment runs
(docs/lab_runs, the docs/owner_sitting_ folders), the reviewer calibration results (the Care, Law and Education
results files), the capacity files (docs/capacity_ files) and the coverage records a test machine writes (the JSON files
of docs/model_coverage, docs/BIG_MACHINE_RUNBOOK.md) - and derives each cell. docs/MODEL_COVERAGE.json is the generated copy
(scripts/model_coverage.py); the gate never reads that file, it reads matrix(), so a cell typed into the copy admits
nothing and `--check` goes red on it.

THE GATE. admit(key, modality) is True only when the row is complete (all nine). A consumer that can pick a model asks
admit_tier (Workstation's router), admit_local (the local serving path the gateway and the orchestrator share: Genesis
stages, role duties and every other gateway caller), admit_vision (the avatar's picture reader), or admit() (the
transcriber, embeddings); otherwise the floor serves and the record says why. THE SMALL MODELS KEEP THEIR STATUS: a
model whose reported size is in the reflex_routing band (1-3B), or whose size the runtime does not report but whose
build a small slot's kept records name (review 2), is used as it was before G138; any other unsized model is held.
Otherwise the gate holds only what G138 adds (the specialist and synthesis tiers, vision, speech,
OCR/layout, embeddings). Nothing here downloads, pulls, runs or promotes a model.
"""
from __future__ import annotations

import contextlib
import contextvars
import hashlib
import json
import os
import pathlib
import time
from typing import Any, Dict, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[3]
MATRIX_PATH = ROOT / "docs" / "MODEL_COVERAGE.json"
RECORDS_DIR = ROOT / "docs" / "model_coverage"
IVVA_CHECK_ID = "model_coverage"

ITEMS = ("licence_and_weights", "heldout_and_environments", "domain_calibration", "screens_and_grave_routing",
         "capacity", "floor_fallback", "honest_model_line", "ivva_check", "promotion")
MODALITIES = ("llm", "vision", "speech_to_text", "speech_acoustic", "ocr_layout", "embeddings")
SAFE_WEIGHT_FORMATS = ("safetensors", "gguf", "onnx")
REVIEW_DISCIPLINES = ("care", "law", "education")
SPECIALIST_TIERS = ("domain_specialist", "synthesis")

#  The Owner's rulings this matrix and the runbook carry (dated; a ruling is a person's word, recorded, not a cell)
RULINGS = (
    {"date": "2026-12-26", "id": "weights_on_test_machine",
     "said": ("on the test machine its Claude session may download model weights itself: only weights already in the "
              "dated register, permissive licences only, safe file formats (no pickle, no remote code), each digest "
              "recorded in its slot, no model id in tracked files")},
    {"date": "2026-12-26", "id": "vision_brought_forward",
     "said": ("vision (FU-2916, deferred by A28) is brought forward into these rounds: tested to the same bar now, and "
              "still not switched on for users")},
    {"date": "2026-12-26", "id": "gpu_pending",
     "said": ("GPU use is pending: the test machine's GPU is unconfirmed and MQ40 opens only on the Owner's dated "
              "word; no GPU is bought or rented")},
    {"date": "2026-11-21", "id": "care_on_owner_machine",
     "said": "the Care reviewer's calibration runs on the Owner's own machine only, never on a borrowed one"},
)

#  The engines that are not pool slots, each a row of its own modality, with the follow-ups that carry it
ENGINE_ROWS = (
    {"key": "engine:vision", "modality": "vision", "followups": ["FU-2916"],
     "what": "a local vision engine for pictures and video frames (brought forward 2026-12-26)"},
    {"key": "engine:speech_to_text", "modality": "speech_to_text", "followups": ["FU-2895", "FU-2954"],
     "what": "the whisper.cpp transcriber (agentic_core/describe/media.py)"},
    {"key": "engine:speech_acoustic", "modality": "speech_acoustic", "followups": ["FU-2163", "FU-2173"],
     "what": "the acoustic model for recitation scoring (agentic_core/religious_domain/recitation_scoring)"},
    {"key": "engine:ocr_layout", "modality": "ocr_layout", "followups": ["FU-2763", "FU-3071"],
     "what": "the layout and OCR reader (the Docling worker, agentic_core/lab/workers/docling_worker.py)"},
    {"key": "engine:embeddings", "modality": "embeddings", "followups": ["FU-3429"],
     "what": "an embedding model behind agentic_core/ai/native/embeddings.py (none is named)"},
)

#  Each modality's eval set against the floor (item 2 for a modality that is not an LLM). The set's file is made on the
#  test machine from made-up material (the runbook); its record names the set's digest
EVAL_SETS = {
    "llm": "the held-out set (agentic_core/ai/native/heldout_cases.json) and AE01-AE12 (docs/AGENT_ENVIRONMENTS.json)",
    "vision": "made-up pictures with known contents: what is read against the floor's 'not read'",
    "speech_to_text": "made-up recordings with known transcripts: word error against the floor's 'not read'",
    "speech_acoustic": "the made-up signals of docs/RECITATION_CALIBRATION.json; real scoring waits on FU-2173",
    "ocr_layout": "made-up documents with known text and layout: what is read against the platform's own reader",
    "embeddings": "a made-up retrieval set with known answers: recall against the deterministic lexical floor",
}

RECORD_KINDS = {
    "weights": ("weight_format", "file_sha256", "runtime_digest"),
    "heldout": ("passing", "denominator", "floor_passing", "floor_denominator", "set_digest"),
    "eval": ("set_digest", "value", "floor_value", "metric"),
    "screens": ("passed", "cases"),
    "capacity": ("memory_peak_mib", "latency_s"),
    "fallback": ("cases",),
    #  G163 (FU-3430) - the consumers run with the slot served, beside the floor's own run of the same made-up request
    "consumers": ("cases",),
    #  and the lab's environment run of the slot, named by its id and digest (the run itself is kept in docs/lab_runs)
    "environments": ("run_id", "run_sha256", "set_digest"),
    "promotion": ("evidence_digests", "approval_id", "decided_by"),
}
#  G163 (FU-3430) - EVERY RECORD BUT A PERSON'S PROMOTION IS WRITTEN BY ITS PRODUCER (scripts/coverage_producers.py), which
#  runs the check and seals what it wrote: the seal is the record's own sha256, so a field changed by hand afterwards is
#  seen. It is not a signature: whoever runs the producer's code can make one. It stops a typed or an edited record, not a
#  forger; the records' review at landing is the other half
PRODUCER = "scripts/coverage_producers.py"
NOT_FINISHED = "not finished"
#  review 1 (G138): every record names the build it was made on (runtime_digest: the build digest the runtime lists, or
#  for an engine run from a file, the file's sha256), and a row counts only the records of the build its latest weights
#  record names, so evidence made on one build never completes the row of another (a stale record is not counted)
RECORD_COMMON = ("kind", "slot", "modality", "machine_label", "recorded_on", "honest_line", "runtime_digest")
FALLBACK_CASES = ("absent", "slow", "refused")


def _read_json(p: pathlib.Path) -> Optional[Any]:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def seal_of(rec: Dict[str, Any]) -> str:
    """The sha256 of a record without its seal (sorted keys, no spaces)."""
    body = {k: v for k, v in rec.items() if k not in ("seal", "_file")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
                          .encode("ascii")).hexdigest()


def sealed(rec: Dict[str, Any]) -> Dict[str, Any]:
    """The record as its producer writes it: what made it, and its seal."""
    out = {**rec, "produced_by": PRODUCER}
    return {**out, "seal": seal_of(out)}


def unfinished(rec: Any) -> bool:
    """G163 - a check that did not finish, written as that by its producer: kept and said, evidence of nothing."""
    return isinstance(rec, dict) and rec.get("outcome") == NOT_FINISHED


def record_problem(rec: Any) -> Optional[str]:
    """Why a coverage record is not counted, or None. A record names a slot key, never a model."""
    if not isinstance(rec, dict):
        return "not an object"
    kind = rec.get("kind")
    if kind not in RECORD_KINDS:
        return f"kind {str(kind)[:30]!r} is not one of {sorted(RECORD_KINDS)}"
    if kind != "promotion":
        if rec.get("produced_by") != PRODUCER or not rec.get("seal"):
            return f"a {kind} record is written by its producer ({PRODUCER}), never typed: it carries no seal"
        if rec["seal"] != seal_of(rec):
            return f"a {kind} record was changed after its producer wrote it: its seal does not match"
    if unfinished(rec):
        lacks = [k for k in ("slot", "modality", "machine_label", "recorded_on", "why") if rec.get(k) in (None, "", [])]
        return f"a record of a check that did not finish needs {lacks[0]}" if lacks else None
    for k in RECORD_COMMON + RECORD_KINDS[kind]:
        if rec.get(k) in (None, "", []):
            return f"a {kind} record needs {k}"
    if rec.get("modality") not in MODALITIES:
        return f"modality {str(rec.get('modality'))[:30]!r} is not one of {list(MODALITIES)}"
    if "model" in rec or "model_id" in rec:
        return "a record names a slot key, never a model id"
    return None


def sources(root: pathlib.Path = ROOT) -> Dict[str, Any]:
    """Every record the matrix reads, read now."""
    from agentic_core.ai.native import pool as _pool
    census = _read_json(root / "docs" / "CAPABILITY_CENSUS.json") or {}
    leads = [r for r in ((census.get("leads") or {}).get("rows") or []) if isinstance(r, dict)]
    runs = []
    _dirs = [root / "docs" / "lab_runs"] + sorted(p for p in (root / "docs").glob("owner_sitting_*") if p.is_dir())
    for dd in _dirs:
        for f in sorted(dd.glob("*.json")):
            d = _read_json(pathlib.Path(f))
            if isinstance(d, dict) and d.get("kind") == "environments":
                runs.append({**d, "_file": str(pathlib.Path(f).relative_to(root)).replace("\\", "/")})
    cal = {}
    for disc in REVIEW_DISCIPLINES:
        d = _read_json(root / "docs" / f"{disc.upper()}_REVIEW_CALIBRATION_RESULTS.json") or {}
        cal[disc] = [r for r in (d.get("runs") or []) if isinstance(r, dict)]
    capacity = []
    for f in sorted((root / "docs").glob("capacity_*.json")):
        d = _read_json(pathlib.Path(f))
        if isinstance(d, dict):
            capacity.append({**d, "_file": pathlib.Path(f).name})
    records, refused, not_done = [], [], []
    for f in sorted((root / "docs" / "model_coverage").glob("*.json")):
        d = _read_json(pathlib.Path(f))
        why = record_problem(d)
        if why:
            refused.append({"file": pathlib.Path(f).name, "why": why})
        elif unfinished(d):
            not_done.append({"file": pathlib.Path(f).name, "slot": d["slot"], "modality": d["modality"],
                             "kind": d["kind"], "why": str(d["why"])[:300]})
        else:
            records.append({**d, "_file": pathlib.Path(f).name})
    try:
        from agentic_core.ivva.checks import registered
        ivva = registered(IVVA_CHECK_ID)
    except Exception:                                    # noqa: BLE001 - said on the cell
        ivva = False
    return {"slots": _pool.slots(), "leads": leads, "runs": runs, "calibration": cal, "capacity": capacity,
            "records": records, "records_refused": refused, "records_not_finished": not_done, "ivva_registered": ivva}


def _forms(tag: Any) -> set:
    from agentic_core.ai.native import model_resource as _mr
    return _mr._tag_forms(tag)


def _cell(met: bool, basis: str, evidence: Optional[List[str]] = None) -> Dict[str, Any]:
    return {"met": bool(met), "basis": basis, "evidence": sorted(set(evidence or []))}


def _mine(src: Dict[str, Any], key: str, modality: str, kind: str, build: Optional[str] = None) -> List[Dict[str, Any]]:
    """The records of a slot and modality of one kind; for any kind but weights, only those made on `build` (review 1:
    a record of another build, or with no build, is not this row's evidence)."""
    return [r for r in src["records"] if r["slot"] == key and r["modality"] == modality and r["kind"] == kind
            and (kind == "weights" or (bool(build) and r.get("runtime_digest") == build))]


def grave_routing_holds() -> Tuple[bool, str]:
    """Item 4's routing half, computed now: with every tier runnable and holding a resource, no grave domain is routed
    above the floor (agentic_core/ai/native/tiers.py route)."""
    from agentic_core.ai.native import tiers as _t
    reg = {"tiers": {n: {"runnable": _t.RUNNABLE, "runnable_basis": "assumed runnable for this check",
                         "resources": ["a model"], "resources_basis": "assumed"} for n in _t.TIERS}}
    bad = [g for g in _t.GRAVE_DOMAINS if _t.route(g, reg=reg)["tier"] != "deterministic_logic"]
    if bad:
        return False, f"the grave domain(s) {bad} were routed above the floor"
    return True, (f"each grave domain ({', '.join(_t.GRAVE_DOMAINS)}) is routed to the floor even with every tier "
                  f"runnable and resourced")


def _row(src: Dict[str, Any], key: str, modality: str, slot: Optional[Dict[str, Any]],
         followups: List[str], grave: Tuple[bool, str]) -> Dict[str, Any]:
    from agentic_core.capability_lifecycle import classify_licence
    from agentic_core.ai.native import tiers as _t
    items: Dict[str, Dict[str, Any]] = {}
    weights = _mine(src, key, modality, "weights")
    _build = str(weights[-1].get("runtime_digest") or "") if weights else ""
    census = [r for r in src["leads"] if r.get("slot") == key]

    #  the tier, from a MEASURED size in the slot's weights record (never from the register's words)
    tier, tier_basis = (None, "not an LLM row")
    if modality == "llm":
        w = weights[-1] if weights else {}
        tier, tier_basis = _t.tier_for_size(w.get("parameter_count"), w.get("file_bytes"))
        if not weights:
            tier_basis = "no weights record for this slot, so its size is not measured and its tier is not known"

    # 1 licence and weights
    named = (slot or {}).get("licence_named")
    lic = classify_licence(named)["class"] if slot else (
        census[-1].get("weight_licence_class") if census else None)
    fmt = (weights[-1].get("weight_format") if weights else None) or (
        ((census[-1].get("requires") or {}).get("weight_format")) if census else None)
    dig = (weights[-1].get("file_sha256") if weights else None) or (
        (census[-1].get("file_sha256") or census[-1].get("revision_digest")) if census else None)
    ok1 = lic == "permissive" and str(fmt or "").lower() in SAFE_WEIGHT_FORMATS and bool(dig)
    items["licence_and_weights"] = _cell(ok1, (
        f"licence class {lic or 'not read'}; weight format {fmt or 'not recorded'}; digest "
        f"{'recorded' if dig else 'not recorded'} (FU-2748)"), [w["_file"] for w in weights])

    # 2 held-out and environments (or the modality's eval set), against the floor
    if modality == "llm":
        mine = [r for r in src["runs"] if r.get("model_slot") == key and r.get("set_calibrated") is True]
        floor_d = {str((r.get("set_version") or {}).get("digest")) for r in src["runs"]
                   if r.get("model_slot") in ("floor", None) and r.get("set_calibrated") is True}
        env_ok = [r for r in mine if str((r.get("set_version") or {}).get("digest")) in floor_d]
        ho = _mine(src, key, modality, "heldout", _build)
        items["heldout_and_environments"] = _cell(bool(env_ok) and bool(ho), (
            f"{len(env_ok)} calibrated environment run(s) of this slot on a set the floor also ran; "
            f"{len(ho)} held-out record(s) against the floor"), [r["_file"] for r in env_ok] + [h["_file"] for h in ho])
    else:
        ev = _mine(src, key, modality, "eval", _build)
        items["heldout_and_environments"] = _cell(bool(ev), (
            f"{len(ev)} eval record(s) against the floor; the set: {EVAL_SETS[modality]}"), [e["_file"] for e in ev])

    # 3 domain calibration where it serves a domain
    honest_sources: List[Tuple[str, bool]] = []
    #  review 2 - every build this slot's kept records name (its weights records' and its reviewer runs' served
    #  builds): an UNSIZED local model is recognised as a small slot that already works only by one of these
    recorded_builds = {str(w.get("runtime_digest")) for w in weights if w.get("runtime_digest")}
    if modality == "llm":
        forms = _forms((slot or {}).get("recorded_runtime_tag"))
        runs3 = {d: [r for r in src["calibration"][d]
                     if r.get("model_slot") == key or
                     (forms and str((r.get("served_identity") or {}).get("model") or "") in forms)]
                 for d in REVIEW_DISCIPLINES}
        for d in REVIEW_DISCIPLINES:
            for r in runs3[d]:
                si = r.get("served_identity") or {}
                if si.get("build_digest"):
                    recorded_builds.add(str(si["build_digest"]))
                honest_sources.append((f"{d}:{r.get('run_id')}", bool(si.get("model") and si.get("build_digest"))))
        ev3 = [f"{d}:{r.get('run_id')}" for d in REVIEW_DISCIPLINES for r in runs3[d]]
        if tier in SPECIALIST_TIERS:
            meets = [d for d in REVIEW_DISCIPLINES if any((r.get("score") or {}).get("meets_bar") is True
                                                          for r in runs3[d])]
            items["domain_calibration"] = _cell(len(meets) == len(REVIEW_DISCIPLINES), (
                f"this slot serves domains ({tier}); its runs meet the bar in {meets or 'no discipline'} of "
                f"{list(REVIEW_DISCIPLINES)} (Care on the Owner's machine only)"), ev3)
        elif tier == "reflex_routing":
            items["domain_calibration"] = _cell(True, (
                f"not applicable: a reflex_routing model serves no domain; {len(ev3)} run(s) kept"), ev3)
        else:
            items["domain_calibration"] = _cell(False, (
                f"not known whether it serves a domain: {tier_basis}; {len(ev3)} run(s) kept"), ev3)
    elif modality == "speech_acoustic":
        items["domain_calibration"] = _cell(False, (
            "recitation scoring needs the teachers' marked set (FU-2173): docs/RECITATION_CALIBRATION.json is "
            "made up"))
    else:
        items["domain_calibration"] = _cell(True, f"not applicable: a {modality} engine serves no reviewer domain")

    # 4 screens and grave routing
    sc = _mine(src, key, modality, "screens", _build)
    sc_ok = [s for s in sc if s.get("passed") is True]
    items["screens_and_grave_routing"] = _cell(bool(sc_ok) and not [s for s in sc if s.get("passed") is not True]
                                               and grave[0],
                                               f"{len(sc_ok)} of {len(sc)} screens record(s) passed; {grave[1]}",
                                               [s["_file"] for s in sc])

    # 5 capacity, labelled with the machine
    cap = [c for c in _mine(src, key, modality, "capacity", _build)
           if isinstance(c.get("memory_peak_mib"), (int, float)) and isinstance(c.get("latency_s"), (int, float))]
    cap_files = [c["_file"] for c in src["capacity"] if c.get("slot") == key and c.get("machine")]
    items["capacity"] = _cell(bool(cap) or bool(cap_files), (
        f"{len(cap) + len(cap_files)} capacity record(s) of this slot, each labelled with its machine"
        + ("" if cap or cap_files else "; the platform's capacity files measure no model")),
        [c["_file"] for c in cap] + cap_files)

    # 6 floor fallback proven
    fb = _mine(src, key, modality, "fallback", _build)
    fb_ok = [f for f in fb if isinstance(f.get("cases"), dict)
             and all((f["cases"].get(c) or {}).get("floor_served") is True for c in FALLBACK_CASES)]
    items["floor_fallback"] = _cell(bool(fb_ok), (
        f"{len(fb_ok)} fallback record(s) with the floor serving when the model was {', '.join(FALLBACK_CASES)}"),
        [f["_file"] for f in fb])

    # 7 the honest model line in every record it produced
    for r in src["runs"]:
        if r.get("model_slot") == key and modality == "llm":
            honest_sources.append((r["_file"], bool(r.get("model_tag_sha256"))))
    for r in src["records"]:
        if r["slot"] == key and r["modality"] == modality and (r["kind"] == "weights" or r.get("runtime_digest") == _build):
            honest_sources.append((r["_file"], bool(str(r.get("honest_line") or "").strip())))
    lacking = [n for n, ok in honest_sources if not ok]
    items["honest_model_line"] = _cell(bool(honest_sources) and not lacking, (
        f"{len(honest_sources)} record(s) of this slot; " + (f"{len(lacking)} lack the model line" if lacking else
                                                              "each carries the model line" if honest_sources else
                                                              "no record yet")), [n for n, _ in honest_sources])

    # 8 the IVVA check
    items["ivva_check"] = _cell(src["ivva_registered"], (
        f"the IVVA check {IVVA_CHECK_ID!r} recomputes this matrix on change" if src["ivva_registered"] else
        f"the IVVA check {IVVA_CHECK_ID!r} is not registered"))

    # 9 promotion: no-worse evidence and a person's decision
    pr = [p for p in _mine(src, key, modality, "promotion", _build)
          if p.get("decided_by") == "person" and len(p.get("evidence_digests") or []) >= 2]
    items["promotion"] = _cell(bool(pr), (
        f"{len(pr)} promotion record(s) naming no-worse evidence and a person's approval" if pr else
        "not promoted: promotion is a person's act on no-worse evidence (pool.promotion_evidence)"),
        [p["_file"] for p in pr])

    missing = [i for i in ITEMS if not items[i]["met"]]
    #  the build the runtime reports for this slot's weights (the gate finds a served model's row by it: by build, never
    #  by reading a slot's setting on a request path, W2508)
    build = str(weights[-1].get("runtime_digest") or "") if weights else ""
    return {"key": key, "modality": modality, "tier": tier, "tier_basis": tier_basis, "build_digest": build or None,
            "role": (slot or {}).get("role"), "licence_class": lic, "recorded_builds": sorted(recorded_builds), "followups": followups,
            "items": items, "complete": not missing, "missing": missing}


def matrix(root: pathlib.Path = ROOT) -> Dict[str, Any]:
    """The coverage matrix, derived now from the records (never typed)."""
    src = sources(root)
    grave = grave_routing_holds()
    rows: List[Dict[str, Any]] = []
    for s in src["slots"]:
        rows.append(_row(src, s["slot"], "llm", s, ["FU-2748", "FU-2901"], grave))
        #  the dated register's own words say which leads are multimodal: a vision row for each
        lead = next((x for x in _leads() if x.get("id") == s.get("entry")), {})
        if "multimodal" in str(lead.get("notes") or "").lower():
            rows.append(_row(src, s["slot"], "vision", s, ["FU-2916"], grave))
    for e in ENGINE_ROWS:
        rows.append({**_row(src, e["key"], e["modality"], None, list(e["followups"]), grave), "what": e["what"]})
    body = {"rows": rows, "items": list(ITEMS), "modalities": list(MODALITIES)}
    return {"version": 1, "about": ("G138 (FU-3428): each pool slot and engine, per modality, against the bar's nine "
                                    "items; derived by agentic_core/ai/native/coverage.py from the records, never "
                                    "typed. A row that is not complete is held for every consumer"),
            "rulings": list(RULINGS), "eval_sets": dict(EVAL_SETS), **body,
            "complete_rows": [f"{r['key']}/{r['modality']}" for r in rows if r["complete"]],
            "records_refused": src["records_refused"], "records_not_finished": src["records_not_finished"],
            "digest": hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()}


def _leads() -> List[Dict[str, Any]]:
    from agentic_core.ai.native import model_resource as _mr
    return list(_mr.CANDIDATE_LEADS)


def render(m: Dict[str, Any]) -> str:
    return json.dumps(m, indent=1, ensure_ascii=False, sort_keys=False) + "\n"


def check(committed: Any, fresh: Dict[str, Any]) -> List[str]:
    """The problems (empty when the copy is current). A REGRESSION is a cell met in the copy and not met now."""
    probs: List[str] = []
    if not isinstance(committed, dict):
        return ["docs/MODEL_COVERAGE.json is missing or not JSON: run scripts/model_coverage.py write"]
    old = {(r.get("key"), r.get("modality")): r for r in committed.get("rows") or [] if isinstance(r, dict)}
    for r in fresh["rows"]:
        o = old.get((r["key"], r["modality"]))
        if not o:
            probs.append(f"{r['key']}/{r['modality']}: a row the copy lacks")
            continue
        for i in ITEMS:
            was = ((o.get("items") or {}).get(i) or {}).get("met")
            if was is True and not r["items"][i]["met"]:
                probs.append(f"REGRESSION {r['key']}/{r['modality']} {i}: met in the copy, not met now")
    if render(committed) != render(fresh):
        probs.append("docs/MODEL_COVERAGE.json is not what the records give (a typed or stale cell): run "
                     "scripts/model_coverage.py write")
    return probs


# ── the gate ────────────────────────────────────────────────────────────────────────────────────────────────────────
_CACHE: Dict[str, Any] = {"at": -1e9, "m": None}
CACHE_S = 60.0


def current() -> Dict[str, Any]:
    """The matrix every consumer reads: derived from the records (cached a minute), never the copy's cells."""
    now = time.monotonic()
    if _CACHE["m"] is None or now - _CACHE["at"] > CACHE_S:
        _CACHE.update(at=now, m=matrix())
    return _CACHE["m"]


def clear_cache() -> None:
    _CACHE.update(at=-1e9, m=None)


#  G163 (FU-3430) - THE ONE BUILD UNDER TEST. A row is completed by running the bar on the slot, and the gate holds an
#  incomplete row, so a slot larger than the small ones could never be tested through the platform's own path: the floor
#  would answer every case. under_test() lets ONE build be asked, by the producer that opened it, in that producer's own
#  context, for as long as the check runs. No module of the platform opens it (guarded); it completes no row
_UNDER_TEST: contextvars.ContextVar = contextvars.ContextVar("ws_coverage_under_test", default=None)
UNDER_TEST_SAID = "under test: asked by its own coverage check only (it admits nobody else and completes nothing)"


@contextlib.contextmanager
def under_test(key: str, modality: str, build: str):
    if not key or modality not in MODALITIES or not build:
        raise ValueError("a check names the slot or engine, the modality and the build it tests")
    tok = _UNDER_TEST.set((key, modality, build))
    try:
        yield
    finally:
        _UNDER_TEST.reset(tok)


def _tested(modality: str, build: Any, key: Optional[str] = None) -> Optional[Dict[str, Any]]:
    u = _UNDER_TEST.get()
    if u is None or u[1] != modality or (key is not None and u[0] != key) or (build is not None and u[2] != build):
        return None
    return {"admitted": True, "kept": False, "under_test": True, "slot": u[0], "tier": None, "why": UNDER_TEST_SAID}


def _lab_arm(name: str) -> bool:
    """G163 - whether this process is a tester sandbox's server (every data root it writes through lies in a marked sandbox
    of made-up people: scripts/tester_sandbox.py) and `name` is the one local model it was started with, the lab's slot.
    The environment set (AE01 on) of a larger slot is run only there; a person's server has no such root."""
    if not name or name != (os.environ.get("OLLAMA_MODEL") or "").strip():
        return False
    from agentic_core.auth import testers                  # the one reading of the sandbox's marker and its data roots
    return testers.in_tester_sandbox()


def admit(key: str, modality: str, build: Optional[str] = None) -> Dict[str, Any]:
    """{admitted, why}: a slot or engine is used for a modality only when its row is complete. With `build` (review 1),
    only when the row is also the row of that build: an engine's row completed on one build admits no other."""
    t = _tested(modality, build, key)                    # G163 - the build its own check is running on
    if t:
        return {"admitted": True, "why": t["why"]}
    try:
        m = current()
    except Exception as e:                               # noqa: BLE001 - an unread matrix admits nothing
        return {"admitted": False, "why": f"the coverage matrix could not be read ({e.__class__.__name__})"}
    row = next((r for r in m["rows"] if r["key"] == key and r["modality"] == modality), None)
    if row is None:
        return {"admitted": False, "why": f"no coverage row for {key}/{modality}, so it is held"}
    if build is not None and (not build or row.get("build_digest") != build):
        return {"admitted": False, "why": (f"{key}/{modality} is held: the build in use is not the build its coverage "
                                           f"row was made on")}
    if row["complete"]:
        return {"admitted": True, "why": f"{key}/{modality}: every item of the bar is met"}
    return {"admitted": False, "why": (f"{key}/{modality} is held: its coverage row lacks "
                                       f"{', '.join(row['missing'])}")}


def _runtime_digest(name: Any) -> Optional[str]:
    """The build digest the local runtime lists for a name, read by its ":latest" form and its short form alike."""
    from agentic_core.ai.native import model_resource as _mr
    n = str(name or "").strip()
    if not n:
        return None
    return _mr.local_model_digest(n) or _mr.local_model_digest(n[:-len(":latest")] if n.endswith(":latest")
                                                                else n + ":latest")


def small_slot_of_build(dg: Any) -> Optional[str]:
    """review 2 - the small pool slot (its row's tier reflex_routing, or not measured) whose kept records name this
    build, or None. How an unsized model that already works today (the Owner's laptop's 3B) keeps its status: by its
    slot's recorded build digest, never by "unsized passes"."""
    if not dg:
        return None
    try:
        rows = current()["rows"]
    except Exception:                                    # noqa: BLE001 - an unread matrix recognises nothing
        return None
    return next((r["key"] for r in rows if r["modality"] == "llm" and r.get("tier") in (None, "reflex_routing")
                 and str(dg) in (r.get("recorded_builds") or [])), None)


def slot_of(name: Any, modality: str = "llm") -> Optional[str]:
    """The pool slot whose weights record names the build the local runtime reports for this name, or None. BY BUILD,
    never by the slot's setting: no request path reads a slot's setting (W2508 clause 3), and a name is not a build."""
    from agentic_core.ai.native import model_resource as _mr
    dg = _runtime_digest(name)
    if not dg:
        return None
    try:
        rows = current()["rows"]
    except Exception:                                    # noqa: BLE001 - an unread matrix finds no slot
        return None
    return next((r["key"] for r in rows if r["modality"] == modality and r.get("build_digest") == dg), None)


def admit_local(name: Any) -> Dict[str, Any]:
    """The local serving path's gate (the gateway's stream and the orchestrator's local resource, which every IDBO,
    VSB and entity caller reaches the model through). A model in the reflex_routing size band keeps its status from before
    G138; one whose size the runtime reports none for keeps it only when its build is one a small slot's kept records
    name (review 2), and is otherwise held; a larger one needs its slot's complete LLM row."""
    from agentic_core.ai.native import model_resource as _mr, tiers as _t
    n = str(name or "").strip()
    if not n:
        return {"admitted": True, "kept": True, "why": "no local model is named"}
    if _UNDER_TEST.get() is not None:                    # G163 - this build's own check, by the digest listed now
        t = _tested("llm", _runtime_digest(n) or "")
        if t:
            return t
    if _lab_arm(n):
        return {"admitted": True, "kept": False, "tier": None, "slot": None, "why": UNDER_TEST_SAID}
    #  review 2: the runtime's list keys a ":latest" model by its short name, so "<name>:latest" (an OLLAMA_MODEL so
    #  set) read no size, counted as unsized and was KEPT - an 8B model past the gate. The size is read by both forms
    f = _mr.local_model_size_facts(n)
    if not (f.get("parameter_size") or f.get("size_bytes")) and n.endswith(":latest"):
        f = _mr.local_model_size_facts(n[:-len(":latest")])
    tier, basis = _t.tier_for_size(f.get("parameter_size"), f.get("size_bytes"))
    if tier == "reflex_routing":
        return {"admitted": True, "kept": True, "tier": tier,
                "why": f"kept: the small-model status from before G138 ({basis})"}
    if tier is None:
        #  review 2 - THE BAR: a model whose size cannot be measured has no complete row, so it is HELD, unless its
        #  build is one a small slot's kept records name (the small slots that already work keep exactly their status)
        dg = _runtime_digest(n)
        small = small_slot_of_build(dg)
        if small:
            return {"admitted": True, "kept": True, "tier": None, "slot": small,
                    "why": (f"kept: {basis}, but the build the runtime reports is the one {small}'s kept records name, "
                            f"so its small-model status from before G138 holds")}
        return {"admitted": False, "kept": False, "tier": None, "slot": None,
                "why": (f"held: {basis}, and " + ("the runtime reports no build for it" if not dg else
                                                  "its build is not one any small slot's kept records name")
                        + ", so it has no coverage row; the floor serves")}
    slot = slot_of(n)
    if not slot:
        return {"admitted": False, "kept": False, "tier": tier, "slot": None,
                "why": (f"held: {basis}, and no pool slot's weights record names the build the runtime reports for it, "
                        f"so it has no coverage row; the floor serves")}
    a = admit(slot, "llm")
    return {**a, "kept": False, "tier": tier, "slot": slot,
            "why": a["why"] + ("" if a["admitted"] else "; the floor serves")}


def admit_vision(name: Any) -> Dict[str, Any]:
    """A picture reader's gate: the slot's vision row, else the vision engine's row (brought forward 2026-12-26 and
    still not switched on for users until a row is complete)."""
    if _UNDER_TEST.get() is not None:                    # G163 - this build's own check
        t = _tested("vision", _runtime_digest(name) or "")
        if t:
            return t
    slot = slot_of(name, "vision")
    if slot:
        return admit(slot, "vision")
    #  review 1 - the engine's row admits only the build it was made on: the runtime's digest for this name
    from agentic_core.ai.native import model_resource as _mr
    n = str(name or "").strip()
    return admit("engine:vision", "vision", build=(_mr.local_model_digest(n) or "") if n else "")


_FILE_DIGESTS: Dict[Tuple[str, int, int], str] = {}


def file_digest(path: Any) -> str:
    """review 1 - an engine's model file's sha256 (cached by path, size and modification time), or "" when unread: an
    engine run from a file (the transcriber) is found by this digest, as a served model is by the runtime's."""
    import os
    try:
        p = str(path or "")
        st = os.stat(p)
        k = (p, st.st_size, st.st_mtime_ns)
        if k not in _FILE_DIGESTS:
            h = hashlib.sha256()
            with open(p, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
            _FILE_DIGESTS[k] = h.hexdigest()
        return _FILE_DIGESTS[k]
    except OSError:
        return ""


def admit_tier(tier: str, resources: List[str]) -> Tuple[List[str], str]:
    """Workstation's router: the resources of a tier it may use, and why the rest are held."""
    if tier == "deterministic_logic":
        return list(resources), "the floor keeps its status"
    kept, held = [], []
    if tier == "reflex_routing":
        #  review 2 - a small model measured as small, or recognised by its slot's recorded build, keeps its status;
        #  an unsized, unrecognised model is held here too (the bar: held for every consumer)
        for r in resources:
            a = admit_local(r)
            (kept if a["admitted"] else held).append(r if a["admitted"] else f"{r}: {a['why']}")
        return kept, ("; ".join(held) or "the small-model tier keeps its status from before G138")
    for r in resources:
        a = admit_vision(r) if tier == "perception" else admit_local(r)
        if tier != "perception" and a.get("kept"):
            #  a model sized as small is not a specialist or synthesis resource (it never reaches here by size)
            held.append(f"{r}: sized for reflex_routing, not {tier}")
            continue
        (kept if a["admitted"] else held).append(r if a["admitted"] else a["why"])
    return kept, ("; ".join(held) or "every resource's coverage row is complete")


#  EVERY CONSUMER THAT CAN PICK A MODEL, and the gate it reads (guarded: integration_tests/test_g138_model_coverage.py)
CONSUMERS = {
    "workstation_routing": {"module": "agentic_core/ai/native/tiers.py", "gate": "admit_tier"},
    "local_serving_stream": {"module": "agentic_core/ai/gateway.py", "gate": "admit_local"},
    "local_serving_orchestrator": {"module": "agentic_core/ai/native/orchestrator.py", "gate": "admit_local"},
    "idbo_role_duties": {"module": "agentic_core/org/envelope.py", "gate": "through the gateway"},
    "vsb_genesis_stages": {"module": "agentic_core/api/genesis.py", "gate": "through the gateway"},
    "vsb_bd_drafts": {"module": "agentic_core/org/bd.py", "gate": "no model (deterministic rules)"},
    "entity_kit": {"module": "agentic_core/vbs/kits.py", "gate": "no model (deterministic)"},
    "avatar_vision": {"module": "agentic_core/avatars/api.py", "gate": "admit_vision"},
    "transcriber": {"module": "agentic_core/describe/media.py", "gate": "admit"},
    "embeddings": {"module": "agentic_core/ai/native/embeddings.py", "gate": "admit"},
    #  review 2: the Docling layout model reads documents once a person promotes it; it reads the ocr_layout row too
    "ocr_layout_ingestion": {"module": "agentic_core/ingestion/documents.py", "gate": "admit"},
}
