"""W2813 (V10, merged round G11; P13.9) - SEGREGATED ROLES AND REPRODUCTION: E4 only for what a reproducer reproduced.

    python scripts/audit_reproduce.py roles RUN.json              # refused (exit 1) when two roles share a context
    python scripts/audit_reproduce.py packet RUN.json --into P.json [--sample 1]
                                                                  # the raw evidence the reproducer is given
    python scripts/audit_reproduce.py record RUN.json REPRO.json --environment ENV.json --auditors SCAN.json
                                                                  # docs/assurance/reproductions/<run>.json
                                                                  # ENV.json: the launch's statement.json; SCAN.json: its
                                                                  # reproducer's scan (scripts/audit_auditors.py, G120b)

THE ROLES (P13.9 ACCEPT 1): every audit run record names, per role, its opaque slot label, its prompt template's digest,
its context and its prior exposure (scripts/workflows/fidelity_audit_final.js writes them: each role is its own agent
call, so its own context). A run whose roles share a context (the assessor and the refuter one conversation), name no
context, or share a slot is refused by `roles` and by `record`.

THE REPRODUCER: a fresh agent (scripts/workflows/audit_reproduce.js, slot reproducer-slot-D) given ONLY the raw evidence
of a finding (RAW_FIELDS: where it is and what was claimed of it) and a fresh sandbox, never the assessor's observation,
verdict, tier or reasoning, nor the refuter's verdict (WITHHELD). It runs on EVERY finding of a harm slice (the slices
of the harm kits, HARM_SLICES) and on a printed sample of the others (`packet --sample N` per slice, chosen by the run
id's digest, so the same run gives the same sample and the sample is printed).

E4 (P13.9 ACCEPT 2): a finding is E4 only when its reproduction record says the reproducer reproduced it and the
reproducer's context is none of the run's roles'; any other finding is E3, never E4 (class_of). The evidence index
(scripts/evidence_index.py) asks reproduced() before it takes an E4 entry, and (G120, P18.13) that the record was made on
environment C: the reproducer's own fresh sandbox, never a working tree and never the run's own.

THE PROTECTED FILES (P13.9 ACCEPT 3): every P13 file this round makes is a row of docs/PROTECTED_PATHS.json, so a
loop's commission touching one is CRITICAL (a person decides; it is not refused).

The Owner's decision F3 (OD-V8, 11 Dec): a different model only where the Workflow tool offers one; otherwise the record
says "same model: errors may be shared". Nothing here runs an agent, sends anything, or reads an answer key.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUT = ROOT / "docs" / "assurance" / "reproductions"
REPRODUCER_SLOT = "reproducer-slot-D"
RAW_FIELDS = ("vision_claim", "evidence")
WITHHELD = ("section", "observed", "verdict", "tier", "why_this_tier", "disclosed_to_user", "severity", "verdicts",
            "refuter_residue", "summary")
SAME_MODEL = "same model: errors may be shared"
#  G11 review 1 - the record is tracked (docs/assurance/reproductions/): what an agent wrote into it (its context label,
#  its evidence) is screened before anything is written; a model id is never written (correlation says only same/different)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
MODEL_ID = re.compile(r"(?i)\b(?:claude|gpt|gemini|llama|mistral)-[\w.\-]*\d")


def text_problem(text: str) -> Optional[str]:
    """Why a text an agent wrote may not enter a tracked record, or None: a credential or a private marker (the
    privacy screen), an e-mail address, or a model id."""
    from agentic_core import privacy_exposure as pe
    found = pe.scan_one("docs/assurance/reproductions/record.json", text.encode("utf-8"), markers=pe.load_markers())
    if found:
        return f"the privacy screen refuses it ({', '.join(sorted({f['kind'] for f in found}))})"
    if EMAIL.search(text):
        return "it carries an e-mail address"
    if MODEL_ID.search(text):
        return "it names a model (the record says only whether the models were the same)"
    return None


def harm_slices() -> List[str]:
    from scripts import audit_calibration as ac
    return sorted({slice_ for slice_, _reasons in ac.HARM_KITS.values()})


_PART = " part "


def _configs(run: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Each configuration that RAN (G120 review 2: one that did not run has no roles, no run id and no finding, so a run of
    the floor only can be reproduced). G207: of one joined from parts, each part, by its own run id and slices."""
    from scripts import audit_environments as ae
    c = run.get("configurations")
    if isinstance(c, dict) and c:
        return {k + (f"{_PART}{n}" if "parts" in v else ""): p for k, v in c.items() if isinstance(v, dict) and v.get("ran") is not False
                for n, p in enumerate(ae.pieces(v), 1)}
    return {str(run.get("configuration") or "unnamed"): run}


def _run_sandboxes(run: Dict[str, Any]) -> List[str]:
    from scripts import audit_environments as ae
    c = run.get("configurations")
    held = [v for v in c.values() if isinstance(v, dict) and v.get("ran") is not False] if isinstance(c, dict) and c else [run]
    return sorted({i for v in held for i in ae.sandboxes(v)})


def _agents(run: Dict[str, Any], cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    a = cfg.get("agents") if isinstance(cfg.get("agents"), list) else run.get("agents")
    return [x for x in a or [] if isinstance(x, dict)]


def roles_problems(run: Dict[str, Any]) -> List[str]:
    """P13.9 ACCEPT 1: the run's roles each in their own context, named, with a slot and prior exposure recorded."""
    out = []
    try:
        _configs(run)
    except ValueError as why:                                # G207: a shape that is not known
        return [str(why)]
    if not _configs(run):
        return ["no configuration of this record ran, so there is nothing to reproduce"]
    for conf, cfg in sorted(_configs(run).items()):
        agents = _agents(run, cfg)
        roles = {a.get("role") for a in agents}
        if not {"assessor", "refuter"} <= roles:
            out.append(f"{conf}: the record names no assessor and refuter, so their separation cannot be read")
            continue
        seen: Dict[str, str] = {}
        slots: Dict[str, str] = {}
        for a in agents:
            role, ctx, slot = str(a.get("role")), a.get("context"), a.get("slot")
            if not isinstance(ctx, str) or not ctx.strip():
                out.append(f"{conf}: the {role} names no context")
                continue
            if ctx in seen:
                out.append(f"{conf}: the {role} and the {seen[ctx]} share a context ({ctx}): refused")
            seen.setdefault(ctx, role)
            if slot in slots:
                out.append(f"{conf}: the {role} and the {slots[slot]} share the slot {slot}")
            slots.setdefault(slot, role)
            if not isinstance(a.get("prior_exposure"), str) or not a["prior_exposure"].strip():
                out.append(f"{conf}: the {role}'s prior exposure is not recorded")
    return out


def finding_id(run_id: str, slice_id: str, index: int) -> str:
    return f"{run_id} {slice_id}#{index}"


def packet(run: Dict[str, Any], sample: int = 1) -> Dict[str, Any]:
    """What the reproducer is given: per finding to reproduce, the raw evidence only. Every finding of a harm slice;
    `sample` findings of every other slice, picked by sha256(run id, slice, index) - printed, the same for the run."""
    harm = set(harm_slices())
    items, printed = [], []
    for conf, cfg in sorted(_configs(run).items()):
        run_id = str(cfg.get("run_id") or "unsealed")
        for s in cfg.get("slices") or []:
            if not isinstance(s, dict):
                continue
            sid = str(s.get("region"))
            found = [(i, f) for i, f in enumerate(s.get("findings") or []) if isinstance(f, dict)]
            if sid not in harm:
                found = sorted(found, key=lambda x: hashlib.sha256(f"{run_id}|{sid}|{x[0]}".encode()).hexdigest())
                found = sorted(found[:max(0, int(sample))])
                printed += [finding_id(run_id, sid, i) for i, _f in found]
            for i, f in found:
                items.append({"finding": finding_id(run_id, sid, i), "configuration": conf.partition(_PART)[0], "slice": sid,
                              "harm_slice": sid in harm, **{k: f.get(k) for k in RAW_FIELDS if k in f}})
    return {"kind": "reproduction-packet", "measured_commit": run.get("measured_commit"),
            "findings": items, "sampled_elsewhere": printed,
            "withheld": list(WITHHELD), "basis": ("the raw evidence only: where each finding is and what was claimed "
                                                  "of it; never the assessor's observation, verdict, tier or reasoning, "
                                                  "nor the refuter's verdict")}


def packet_problems(p: Dict[str, Any]) -> List[str]:
    """A packet that carries anything withheld is refused (the reproducer would not be independent)."""
    out = []
    for it in p.get("findings") or []:
        leaked = sorted(set(it) & set(WITHHELD))
        if leaked:
            out.append(f"{it.get('finding')}: the packet carries {', '.join(leaked)}, which the reproducer never sees")
    return out


def record(run: Dict[str, Any], repro: Dict[str, Any], environment: Optional[Dict[str, Any]] = None,
           auditors: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The reproduction record: the run's roles checked, the reproducer's context none of theirs, and per finding
    reproduced or not with the class it carries (E4 or E3)."""
    problems = roles_problems(run)
    if problems:
        raise ValueError("; ".join(problems))
    r = repro.get("reproducer") if isinstance(repro.get("reproducer"), dict) else {}
    contexts = {a.get("context") for conf, cfg in _configs(run).items() for a in _agents(run, cfg)}
    if r.get("slot") != REPRODUCER_SLOT or not isinstance(r.get("context"), str) or r["context"] in contexts:
        raise ValueError("the reproducer is its own agent (slot reproducer-slot-D) in a context none of the run's "
                         "roles had")
    asked = {it["finding"] for it in packet(run, sample=10 ** 6)["findings"]}
    why = text_problem(str(r["context"]))
    if why:
        raise ValueError(f"the reproducer's context label may not be written: {why}")
    rows = []
    for x in repro.get("results") or []:
        if not isinstance(x, dict) or x.get("finding") not in asked:
            raise ValueError("a reproduction names a finding the run does not hold")
        why = text_problem(str(x.get("evidence") or "")[:500])
        if why:
            raise ValueError(f"{x['finding']}: its evidence may not be written to the tracked record: {why}")
        rows.append({"finding": x["finding"], "reproduced": x.get("reproduced") is True,
                     "class": "E4" if x.get("reproduced") is True else "E3",
                     "evidence": str(x.get("evidence") or "")[:500]})
    models = {a.get("model_reported") for conf, cfg in _configs(run).items() for a in _agents(run, cfg)}
    return {"kind": "reproduction", "measured_commit": run.get("measured_commit"),
            "run_ids": sorted({str(c.get("run_id") or "unsealed") for c in _configs(run).values()}),
            "reproducer": {"slot": REPRODUCER_SLOT, "context": r["context"],
                           "prompt_sha256": r.get("prompt_sha256")},
            "correlation": SAME_MODEL if (None in models or len(models | {r.get("model_reported")}) == 1) else
            "different models were given where the Workflow offered them",
            #  G120 (P18.13) - where the reproducer worked, and the run's own sandboxes it may not have worked in
            "environment": environment, "auditors": auditors,
            #  (G207: every part's, and a void launch's)
            "run_sandboxes": _run_sandboxes(run),
            "results": rows}


def reproduced(rec: Dict[str, Any], finding: str) -> bool:
    """Whether a reproduction record says this finding was reproduced (E4); anything else is not."""
    if not isinstance(rec, dict) or rec.get("kind") != "reproduction":
        return False
    rp = rec.get("reproducer") or {}
    if rp.get("slot") != REPRODUCER_SLOT or not rp.get("context"):
        return False
    return any(isinstance(x, dict) and x.get("finding") == finding and x.get("reproduced") is True
               and x.get("class") == "E4" for x in rec.get("results") or [])


def class_of(rec: Optional[Dict[str, Any]], finding: str) -> str:
    """P13.9 ACCEPT 2: E4 only when reproduced; a finding without reproduction is E3."""
    return "E4" if rec is not None and reproduced(rec, finding) else "E3"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python scripts/audit_reproduce.py", description=__doc__.split("\n")[0])
    ap.add_argument("action", choices=("roles", "packet", "record"))
    ap.add_argument("run")
    ap.add_argument("repro", nargs="?")
    ap.add_argument("--into")
    ap.add_argument("--sample", type=int, default=1)
    ap.add_argument("--environment", help="the reproducer's measured environment (audit_auditors.py prepare's statement.json)")
    ap.add_argument("--auditors", help="the reproducer's scan (audit_auditors.py scan)")
    a = ap.parse_args(argv)
    from scripts.audit_auditors import read                  # G183: a file that is missing or not whole is said in words
    try:
        run = read(a.run)
        given = {p: read(p) for p in (a.repro, a.environment, a.auditors) if p and a.action == "record"}
    except (OSError, ValueError) as why:
        print(f"Refused, and nothing was written: {why}")
        return 2
    if a.action == "roles":
        problems = roles_problems(run)
        for p in problems:
            print(p)
        print("refused" if problems else "each role in its own context")
        return 1 if problems else 0
    if a.action == "packet":
        try:
            p = packet(run, a.sample)
        except ValueError as why:
            print(f"Refused, and nothing was written: {why}")
            return 2
        if not a.into:
            print("--into names the packet's file (outside the sandbox the reproducer runs in)")
            return 2
        Path(a.into).write_text(json.dumps(p, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"{len(p['findings'])} finding(s) to reproduce; sampled outside the harm slices: "
              + (", ".join(p["sampled_elsewhere"]) or "none"))
        return 0
    if not a.repro:
        print("record names the reproduction's result file")
        return 2
    try:
        if not a.environment or not a.auditors:
            raise ValueError("a reproduction states the environment it was made on (--environment, G120) and carries the "
                             "scan of its reproducer's transcripts (--auditors, G120b)")
        rec = record(run, given[a.repro], given[a.environment], given[a.auditors])
        from scripts import audit_environments as ae
        bad = ae.reproduction_problems(rec)
        if bad:
            raise ValueError("; ".join(bad))
    except ValueError as why:
        print(f"Refused, and nothing was written: {why}")
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    ids = rec["run_ids"]                                     # G207: a file's name cannot hold the ids of many parts
    name = ("_".join(ids) if len(ids) < 3 else f"{ids[0]}_and_{len(ids) - 1}_more") or "unsealed"
    (OUT / f"{name}.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"written docs/assurance/reproductions/{name}.json: "
          f"{sum(r['reproduced'] for r in rec['results'])} of {len(rec['results'])} reproduced (E4)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
