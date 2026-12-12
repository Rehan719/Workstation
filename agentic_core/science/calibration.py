"""W2309 (merged round G05; P10.10 clauses 1-4) - CLAIM SUPPORT IS CALIBRATED AGAINST PEOPLE'S LABELS, OR IT SAYS IT IS
NOT.

A LABELLED SET is read only from the data root (SET_REL; never the tree): {"items": [{"claim", "span", "label":
supports | partly | does_not | contradicts, "discipline", "labeller": a handle}]}; who supplied it is the Owner's record,
kept outside the tree. run() computes, per discipline and per label, how often the level-E deterministic check
(agentic_core/evidence/support.check) agrees with the people's label (consistent <-> supports or partly; inconsistent
<-> does_not or contradicts; not_assessable is counted as disagreement, never dropped), with a Wilson score interval
(95%) and the size. A discipline with fewer than MIN_SIZE items is "too small to report".

THE FILE docs/SCIENCE_CALIBRATION.json is GENERATED (generate(); scripts/science_calibrate.py) and carries the set's
digest, size, date and figures and the digest of its own figures; check() recomputes it from the set on this machine and
refuses a file whose figures were typed (its digest wrong, or figures with no set). With no set, every surface says
"uncalibrated" (figure_for). recall() measures retrieval recall only against a supplied list of known-relevant
records for a question, never an invented one: with no list it is "not measured".
"""
from __future__ import annotations

import datetime
import hashlib
import json
import math
import pathlib
from typing import Any, Dict, List, Optional

from agentic_core.config import data_path
from agentic_core.evidence import support

ROOT = pathlib.Path(__file__).resolve().parents[2]
RESULT = ROOT / "docs" / "SCIENCE_CALIBRATION.json"
SET_REL = "science/calibration_set.json"
LABELS = ("supports", "partly", "does_not", "contradicts")
AGREES = {"supports": "consistent", "partly": "consistent", "does_not": "inconsistent", "contradicts": "inconsistent"}
MIN_SIZE = 30
Z95 = 1.959963984540054
UNCALIBRATED = "uncalibrated"
TOO_SMALL = "too small to report"
NOT_MEASURED = "not measured"
GENERATOR = "scripts/science_calibrate.py"


class Refused(ValueError):
    pass


def wilson(k: int, n: int, z: float = Z95) -> Dict[str, float]:
    """The Wilson score interval for k of n (closed form)."""
    if n <= 0 or not 0 <= k <= n:
        raise Refused("a Wilson interval needs 0 <= k <= n and n > 0")
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return {"estimate": p, "low": max(0.0, mid - half), "high": min(1.0, mid + half), "level": 0.95 if z == Z95 else None}


def set_path() -> pathlib.Path:
    return pathlib.Path(data_path(SET_REL))


def load_set(path: Optional[pathlib.Path] = None) -> Optional[Dict[str, Any]]:
    """The labelled set, or None when there is none. A malformed set is refused, never read in part."""
    p = pathlib.Path(path) if path else set_path()
    if not p.exists():
        return None
    raw = p.read_bytes()
    try:
        doc = json.loads(raw.decode("utf-8"))
    except Exception:                                   # noqa: BLE001
        raise Refused("the labelled set is not UTF-8 JSON") from None
    items = doc.get("items") if isinstance(doc, dict) else None
    if not isinstance(items, list):
        raise Refused("the labelled set has no items list")
    for i, it in enumerate(items):
        if not isinstance(it, dict) or it.get("label") not in LABELS or not all(
                isinstance(it.get(k), str) and it[k].strip() for k in ("claim", "span", "discipline", "labeller")):
            raise Refused(f"item {i + 1} is not {{claim, span, label in {LABELS}, discipline, labeller}}")
    return {"items": items, "digest": hashlib.sha256(raw).hexdigest()}


def _figures(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for disc in sorted({it["discipline"] for it in items}):
        its = [it for it in items if it["discipline"] == disc]
        if len(its) < MIN_SIZE:
            out[disc] = {"size": len(its), "said": TOO_SMALL, "min_size": MIN_SIZE}
            continue
        agree = [support.check(it["claim"], it["span"])["outcome"] == AGREES[it["label"]] for it in its]
        per_label = {}
        for lab in LABELS:
            idx = [a for a, it in zip(agree, its) if it["label"] == lab]
            per_label[lab] = ({"size": len(idx), "agreed": sum(idx), **wilson(sum(idx), len(idx))} if idx else
                              {"size": 0, "said": "no items with this label"})
        out[disc] = {"size": len(its), "agreed": sum(agree), **wilson(sum(agree), len(its)), "per_label": per_label}
    return out


def _digest(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def run(path: Optional[pathlib.Path] = None, today: Optional[str] = None) -> Dict[str, Any]:
    s = load_set(path)
    if s is None:
        body = {"state": UNCALIBRATED, "set_digest": None, "size": 0, "date": None, "disciplines": {},
                "said": "no labelled set is supplied on this machine, so claim support is uncalibrated everywhere"}
    else:
        body = {"state": "computed", "set_digest": s["digest"], "size": len(s["items"]),
                "date": today or datetime.date.today().isoformat(), "disciplines": _figures(s["items"]),
                "said": "agreement of the level-E deterministic check with people's labels, per discipline"}
    body["check"] = "agentic_core/evidence/support.check (level E, deterministic)"
    body["generated_by"] = GENERATOR
    body["figures_digest"] = _digest({k: body[k] for k in ("state", "set_digest", "size", "disciplines")})
    return body


def generate(path: Optional[pathlib.Path] = None, out: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    body = run(path)
    (pathlib.Path(out) if out else RESULT).write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    return body


def check(path: Optional[pathlib.Path] = None, result: Optional[pathlib.Path] = None) -> List[str]:
    """[] when the result file is what generate() would write from the set here; else each problem."""
    try:
        have = json.loads((pathlib.Path(result) if result else RESULT).read_text(encoding="utf-8"))
    except Exception:                                   # noqa: BLE001
        return ["the result file could not be read"]
    probs = []
    if have.get("generated_by") != GENERATOR:
        probs.append("the result file does not say it was generated")
    if have.get("figures_digest") != _digest({k: have.get(k) for k in ("state", "set_digest", "size", "disciplines")}):
        probs.append("the figures do not match their digest: typed, not generated")
    want = run(path)
    if have.get("set_digest") != want["set_digest"]:
        probs.append("the result names a set that is not the one on this machine" if have.get("set_digest") else
                     "figures with no set")
    elif have.get("disciplines") != want["disciplines"]:
        probs.append("the figures are not what the set gives")
    return probs


_CHECKED: Dict[str, Any] = {"v": None}


def figure_for(discipline: str, result: Optional[Dict[str, Any]] = None, *, path: Optional[pathlib.Path] = None,
               result_path: Optional[pathlib.Path] = None) -> str:
    """What a surface says about level E's calibration for one discipline. A `result` passed in is one run() made in
    this process; with none, the generated file is read and (review 2, G05) a figure is said only when check() finds
    it is what the labelled set on this machine gives: its own digest is a plain sha256 anyone can recompute, so a
    typed figure with a recomputed digest would otherwise be shown."""
    if result is None:
        rp = pathlib.Path(result_path) if result_path else RESULT
        try:
            raw = rp.read_bytes()
            result = json.loads(raw.decode("utf-8"))
            sp = pathlib.Path(path) if path else set_path()
            key = (hashlib.sha256(raw).hexdigest(), hashlib.sha256(sp.read_bytes()).hexdigest() if sp.exists() else None)
        except Exception:                               # noqa: BLE001
            return UNCALIBRATED
        held = _CHECKED["v"]
        if held is None or held[0] != key:
            held = (key, not check(path, rp))
            _CHECKED["v"] = held
        if not held[1]:
            return UNCALIBRATED
    if result.get("state") != "computed":
        return UNCALIBRATED
    #  review 1 (G05): figures are said only from a file that says it was generated and whose figures match their own
    #  digest; a typed figure reads as uncalibrated
    if result.get("generated_by") != GENERATOR or result.get("figures_digest") != _digest(
            {k: result.get(k) for k in ("state", "set_digest", "size", "disciplines")}) or not result.get("set_digest"):
        return UNCALIBRATED
    d = (result.get("disciplines") or {}).get(discipline)
    if not d:
        return UNCALIBRATED
    if d.get("said") == TOO_SMALL:
        return f"{UNCALIBRATED} ({TOO_SMALL}: {d['size']} items, at least {MIN_SIZE} needed)"
    return (f"agreement {d['estimate']:.2f} with people's labels (95% interval {d['low']:.2f}-{d['high']:.2f}, "
            f"{d['size']} items)")


def recall(retrieved_ids: List[str], known_relevant: Optional[List[str]]) -> Dict[str, Any]:
    """Recall against a supplied list only; "not measured" with none."""
    if not known_relevant:
        return {"state": NOT_MEASURED, "said": "recall not measured: no list of known-relevant records was supplied"}
    known = set(known_relevant)
    found = len(known & set(retrieved_ids))
    return {"state": "measured", "found": found, "size": len(known), **wilson(found, len(known)),
            "said": f"{found} of {len(known)} known-relevant records retrieved"}
