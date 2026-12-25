"""A VERIFICATION REQUEST, AND A SEALED RECORD TAKEN BACK BY ITS DIGEST (G119a, P18.12 clause 3; FU-3200).

ivva.request writes a request: the commit it is for (40 hexadecimal characters), the slices, the packet's digest and its
kind (assess, refute, reproduce or tester_pass). The packet is a list of tracked files the verifier reads; it carries
requirements, never completion claims and never an answer: a packet listing an answer file (a calibration's answer key,
holdout or results, the tester set: scripts/tester_sandbox.py ANSWER_FILES) or a completion-claim file (builders' notes,
blinds, reviews, the plan's generated status, the follow-up register, a fidelity run's verdicts) is refused at the start
and again in the runner (FU-3087 ACCEPT 7). The request is PREPARED: a separate verification session is started only by
the Owner, never by IVVA and never in the session that built the work (the Owner's decision 7 of 24 Dec 2026). Only
digests are kept.

ivva.ingest takes a sealed record back by its sha256 digest: the record's bytes are read from the agency's returns
folder (data_path("ivva", "returns", "<digest>.json")) and must hash to the digest named; its class is kept as stated
only when its record kind may carry it (scripts/evidence_index.py CLASS_FROM, read by the worker: E4 only from a
reproduction, E5 a calibration result, E6-E7 the Owner's outside document), and is otherwise refused. It approves, signs
and decides nothing; an outcome below E4 says "not independently verified".

This module holds the rules the server reads at a person's start (validate); the reading of the packet's files and of a
returned record is the worker's (agentic_core/ivva/worker.py), on a development machine.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, List, Optional

from agentic_core.ivva.evidence import COMMIT

KINDS = ("assess", "refute", "reproduce", "tester_pass")
SLICE = re.compile(r"[A-Za-z0-9_.:-]{1,60}")
DIGEST = re.compile(r"[0-9a-f]{64}")
PACKET_CAP = 40
#  the audit's answer files: scripts/tester_sandbox.py ANSWER_FILES, their one tuple, read here as text because the
#  scripts folder is not in the release image; a guard holds the two equal (test_g119a review 2), so a path added there
#  is refused here too (G119a review 2: three of the eleven were held here, so a packet could carry a calibration's
#  results, the tester set or an instrument's holdouts)
ANSWER_FILES = (
    "docs/AUDIT_CALIBRATION.json", "docs/audit_kits", "docs/AUDIT_CALIBRATION_RESULTS.json",
    "docs/AUDIT_HOLDOUT_COMMITMENTS.json", "docs/TESTER_CALIBRATION.json", "docs/TESTER_PASSES.json",
    "docs/TESTER_PASS_REPORT.md", "docs/fidelity_runs", "docs/instruments/AUDIT_CALIBRATION_KITS.json",
    "docs/instruments/AUDIT_HOLDOUTS.json", "docs/instruments/TESTER_CALIBRATION.json",
)
COMPLETION_CLAIMS = (re.compile(r"\.notes\.md$"), re.compile(r"\.blinds\.md$"), re.compile(r"(?i)review"),
                     re.compile(r"^docs/FOLLOWUPS\.json$"), re.compile(r"^docs/ASSURANCE_(GRAPH\.json|COVERAGE\.md)$"),
                     re.compile(r"^docs/fidelity_runs/"), re.compile(r"^docs/TESTER_PASSES\.json$"),
                     re.compile(r"^docs/(FABLE_DELIVERY_PROMPT|WORKSTATION_IDBO_LIVING_PLAN)\.md$"))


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
        elif any(rel == a or rel.startswith(a + "/") for a in ANSWER_FILES):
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
    out = {"kind": kind, "commit": commit, "slices": list(slices),
           "packet": [str(f).replace("\\", "/").strip() for f in spec["packet"]]}
    checks = spec.get("checks")
    if checks is not None:                              # G119b - what the session is asked to check
        from agentic_core.ivva import checks as C
        if not isinstance(checks, list) or not checks or not all(C.registered(c) for c in checks):
            raise RequestRefused("a request's checks are registered IVVA checks")
        out["checks"] = list(checks)
    if spec.get("verifier_session") is not None:        # G119b - kept as its digest only
        d = session_digest(spec["verifier_session"])
        if d is None:
            raise RequestRefused("a verification session is named by its session id (session_ and letters or digits)")
        out["verifier_session_digest"] = d
    elif spec.get("verifier_session_digest") is not None:   # the kept request read again by the worker
        if not DIGEST.fullmatch(str(spec["verifier_session_digest"])):
            raise RequestRefused("a verification session is kept as its sha256 digest")
        out["verifier_session_digest"] = spec["verifier_session_digest"]
    return out


# ── G119b (P18.12 part 2; FU-3207): the request for a separate verification session, which the Owner starts ──────
#  Decision 7 of 24 Dec 2026: IVVA asks for a separate verification session as a REQUEST the Owner starts - never by
#  itself, and never in the session that built the work. The request (prepared by the worker from a person's start, never
#  by a trigger) carries what to check, the exact commit and the packet's digest (free of completion claims, above), and
#  the digests of the sessions that built the work (read from the commits' own trailers at preparation). A request that
#  names one of them as its verifier is refused, and so is the Owner's record of starting one.
SESSION = re.compile(r"session_[A-Za-z0-9]{6,80}")
BUILDERS_UNREAD = ("refused: the sessions that built the work could not be read from its commits here, so no "
                   "verification session is recorded for it (decision 7: never the session that built it). Nothing "
                   "was recorded.")
BUILDER = ("refused: the verification session named is the session that built the work; a separate session verifies "
           "it, never the one that built it (decision 7). Nothing was recorded.")


def session_digest(text: Any) -> Optional[str]:
    """sha256 of the ONE session id a text names (a bare id, or a trailer's value ending in one), case folded; None
    when it names none, or more than one (G119b review 1: a text naming the builder's session beside another, or the
    builder's id in another case, is not a separate session)."""
    m = {x.lower() for x in SESSION.findall(str(text or ""))}
    return hashlib.sha256(m.pop().encode("ascii")).hexdigest() if len(m) == 1 else None


def record_session_start(run_id: Any, session: Any, who: str = "the Owner, at the machine") -> Dict[str, Any]:
    """The Owner's record that they started the separate verification session a prepared request asks for. IVVA never
    calls this and never starts a session. Raises RequestRefused (nothing written)."""
    from agentic_core.auth import entity_service as es, loop_principals
    from agentic_core.ivva import agency as A
    import os
    if es.acting() is not None or loop_principals.acting() is not None or os.environ.get("WORKSTATION_IVVA_RUN"):
        raise RequestRefused("refused: a verification session is started by the Owner, never by IVVA, a service "
                             "identity or a machine (decision 7). Nothing was recorded.")
    run = A.run_of(run_id)
    if run is None or run.get("kind") != "request":
        raise RequestRefused("no request of IVVA's has that id")
    if (run.get("started_by") or {}).get("kind") != "person":
        raise RequestRefused("refused: a request for a verification session is a person's start, never a trigger's")
    if run.get("state") != "prepared":
        raise RequestRefused(f"the request is {run.get('state')!r}, not prepared: nothing to start")
    d = session_digest(session)
    if d is None:
        raise RequestRefused("a verification session is named by its session id (session_ and letters or digits)")
    req = run.get("request") or {}
    if req.get("built_in_read") is not True:
        raise RequestRefused(BUILDERS_UNREAD)
    if d in (req.get("built_in") or []):
        raise RequestRefused(BUILDER)
    rec = {"by": who, "session_digest": d, "at": A._now(), "commit": req.get("commit")}
    A._update(run["id"], state="session started", session_started=rec)
    return rec
