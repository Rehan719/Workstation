"""A VERIFICATION REQUEST, AND A SEALED RECORD TAKEN BACK BY ITS DIGEST (G119a, P18.12 clause 3; FU-3200).

ivva.request writes a request: the commit it is for (40 hexadecimal characters), the slices, the packet's digest and its
kind (assess, refute, reproduce or tester_pass). The packet is a list of tracked files the verifier reads; it carries
requirements, never completion claims and never an answer: a packet listing an answer file (a calibration's answer key
or holdout, evidence_index's ANSWER_POINTERS) or a completion-claim file (builders' notes, blinds, reviews, the plan's
generated status, the follow-up register, a fidelity run's verdicts) is refused at the start and again in the runner
(FU-3087 ACCEPT 7). The request is PREPARED: a separate verification session is started only by the Owner, never by
IVVA and never in the session that built the work (the Owner's decision 7 of 24 Dec 2026). Only digests are kept.

ivva.ingest takes a sealed record back by its sha256 digest: the record's bytes are read from the agency's returns
folder (data_path("ivva", "returns", "<digest>.json")) and must hash to the digest named; its class is kept as stated
only when its record kind may carry it (scripts/evidence_index.py CLASS_FROM: E4 only from a reproduction, E5 a
calibration result, E6-E7 the Owner's outside document), and is otherwise refused. It approves, signs and decides
nothing; an outcome below E4 says "not independently verified".

This module holds the rules the server reads at a person's start (validate); the reading of the packet's files and of a
returned record is the worker's (agentic_core/ivva/worker.py), on a development machine.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List

from agentic_core.ivva.evidence import COMMIT

KINDS = ("assess", "refute", "reproduce", "tester_pass")
SLICE = re.compile(r"[A-Za-z0-9_.:-]{1,60}")
DIGEST = re.compile(r"[0-9a-f]{64}")
PACKET_CAP = 40
ANSWER_FILES = ("docs/audit_kits/", "docs/AUDIT_CALIBRATION.json", "docs/AUDIT_HOLDOUT_COMMITMENTS.json")
COMPLETION_CLAIMS = (re.compile(r"\.notes\.md$"), re.compile(r"\.blinds\.md$"), re.compile(r"(?i)review"),
                     re.compile(r"^docs/FOLLOWUPS\.json$"), re.compile(r"^docs/ASSURANCE_(GRAPH\.json|COVERAGE\.md)$"),
                     re.compile(r"^docs/fidelity_runs/"), re.compile(r"^docs/TESTER_PASSES\.json$"),
                     re.compile(r"^docs/(FABLE_DELIVERY_PROMPT|WORKSTATION_IDBO_LIVING_PLAN)\.md$"))
#  record kind -> the classes it may carry (scripts/evidence_index.py CLASS_FROM, read here as text: the scripts folder
#  is not on the release machine)
MAY_CARRY = {"assertion": ("E0",), "inspection": ("E1",), "guard": ("E2",), "fidelity_run_record": ("E1", "E3"),
             "tester_pass_record": ("E3",), "ops_drill": ("E3",), "calibration_result": ("E3", "E5"),
             "reproduction": ("E3", "E4"), "external_document": ("E6", "E7")}


class RequestRefused(ValueError):
    """A request or an ingest refused, and why; nothing was written."""


def packet_problems(packet: Any) -> List[str]:
    if not isinstance(packet, list) or not packet or len(packet) > PACKET_CAP:
        return [f"a packet lists between 1 and {PACKET_CAP} tracked files"]
    out = []
    for f in packet:
        rel = str(f or "").replace("\\", "/").strip()
        if not rel or rel.startswith(("/", "~", "..")) or ".." in rel.split("/") or ":" in rel:
            out.append(f"{rel[:80]!r} is not a path inside the repository")
        elif rel.startswith(ANSWER_FILES[0]) or rel in ANSWER_FILES[1:]:
            out.append(f"{rel[:80]} is an answer file: a packet never carries an answer")
        elif any(p.search(rel) for p in COMPLETION_CLAIMS):
            out.append(f"{rel[:80]} is a completion claim: a packet carries requirements, never a claim that work "
                       f"is done")
    return out


def validate(spec: Dict[str, Any]) -> Dict[str, Any]:
    """The request as kept (ids, the commit, the kind, the slices, the packet's paths), or RequestRefused."""
    kind = spec.get("kind")
    if kind not in KINDS:
        raise RequestRefused(f"a request's kind is one of {', '.join(KINDS)}")
    commit = spec.get("commit")
    if not isinstance(commit, str) or not COMMIT.fullmatch(commit):
        raise RequestRefused("a request names the exact commit it is for (40 hexadecimal characters)")
    slices = spec.get("slices")
    if not isinstance(slices, list) or not slices or len(slices) > 20 or \
            not all(isinstance(s, str) and SLICE.fullmatch(s) for s in slices):
        raise RequestRefused("a request names between 1 and 20 slices, each an id")
    probs = packet_problems(spec.get("packet"))
    if probs:
        raise RequestRefused("the packet is refused: " + "; ".join(probs[:4]))
    return {"kind": kind, "commit": commit, "slices": list(slices),
            "packet": [str(f).replace("\\", "/").strip() for f in spec["packet"]]}
