"""THE SHAPES ATS's RECORDS ARE KEPT IN, VERSIONED, ONE MODULE (W2106, P8.7 clause 1; merged round G06).

Each shape names its id field, its version, the scopes it may carry (platform, owner, entity), its timestamps, its
provenance and a migration note. A shape with no consumer in the round that adds it is not added (P8.7 clause 1), so
this module holds the shapes G06 reads and writes, and names the others by reference only:

  OperationalIncident      agentic_core/ops/incidents.py (one per service and failure class while open)
  TechnicalProblem         agentic_core/ops/incidents.py (a recurring class; "fixed in tree, not deployed" is a state)
  DiagnosticEvidence       agentic_core/ops/diagnosis.py (one piece of evidence for or against a candidate cause)
  DiagnosticHypothesis     agentic_core/ops/diagnosis.py (a candidate cause, its evidence and its word of certainty)
  StoreSnapshot            agentic_core/ops/snapshots.py (the ONE snapshot format: integration I8 of rounds v2; BM-18's
                           bundle and BM-19's restore input are built on it, G37)
  ErasureJournalEntry      agentic_core/auth/erase_person.py (the ONE erasure journal: integration I7)
  DrillRecord              scripts/ops_drill.py (labelled synthetic, never counted in a scorecard)

  BY REFERENCE (their own modules keep them; nothing here re-declares them): SupportTicket (agentic_core/support,
  P8.1), AlertEvent (agentic_core/ops/alerts.py, W2104), ServiceHealthObservation (agentic_core/ops/observations.py,
  W2103), ServiceDependency (agentic_core/ops/inventory.py, W2102).
  NOT ADDED (no consumer yet): RemediationProposal, RemediationExecution, RecoveryRunbook, NotificationDelivery -
  each comes with the round that first reads it (A06's executions are agentic_core/ops/approvals.py's records).

  G18 (A07 W2112 + W2113, A09 W2116 + W2117) adds the shapes it reads and writes:
  VerificationResult           agentic_core/ops/verify.py (a person's, never the proposer's or the executor's)
  SupportKnowledgeRecord       agentic_core/ops/knowledge.py (a candidate until another person accepts it)
  TechnicalImprovementProposal agentic_core/ops/problems.py (a reproduction package, filed as a commission; no code)
  EntitySupportConsent         agentic_core/ops/federation.py (an entity owner's dated consent for one incident)
  EntityFixOffer               agentic_core/ops/actions.py (a fix verified on the platform, offered to one entity)

PROVENANCE is the envelope every record carries: {"by": who or what wrote it (an account id, never a name; or a module
name), "via": the writer (route, command, job kind, intake source), "at": UTC instant, "request_id": the request's id
when there was one (W2103), "made_up": true for a made-up record}. No person's words are part of it.

check(shape, record) answers the problems of a record against its shape ([] when none); a writer checks before it
writes and refuses a record out of shape. Reading a record of an older version names its migration note.
"""
from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional

SCOPES = ("platform", "owner", "entity")
_ID = re.compile(r"^[a-z]{2,4}-[0-9a-f]{12}$")
_INSTANT = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

SHAPES: Dict[str, Dict[str, Any]] = {
    "OperationalIncident": {
        "version": 1, "id_prefix": "inc", "consumer": "agentic_core/ops/incidents.py",
        "required": ("id", "version", "scope", "service", "failure_class", "severity", "priority", "state",
                     "opened_at", "updated_at", "events", "transitions", "provenance", "record_version"),
        "timestamps": ("opened_at", "updated_at", "state_since"),
        "migration": "version 1 (G06): the first; a later version names what it adds and how a version 1 reads",
    },
    "TechnicalProblem": {
        "version": 1, "id_prefix": "prb", "consumer": "agentic_core/ops/incidents.py",
        "required": ("id", "version", "scope", "service", "failure_class", "state", "opened_at", "updated_at",
                     "incidents", "transitions", "provenance", "record_version"),
        "timestamps": ("opened_at", "updated_at"),
        "migration": "version 1 (G06): the first",
    },
    "DiagnosticEvidence": {
        "version": 1, "id_prefix": "evd", "consumer": "agentic_core/ops/diagnosis.py",
        "required": ("id", "version", "level", "kind", "for_cause", "says", "source", "at"),
        "timestamps": ("at",),
        "migration": "version 1 (G06): the first",
    },
    "DiagnosticHypothesis": {
        "version": 1, "id_prefix": "hyp", "consumer": "agentic_core/ops/diagnosis.py",
        "required": ("id", "version", "cause", "certainty", "evidence_for", "evidence_against", "proposed_by"),
        "timestamps": (),
        "migration": "version 1 (G06): the first",
    },
    "StoreSnapshot": {
        "version": 1, "id_prefix": "snp", "consumer": "agentic_core/ops/snapshots.py",
        "required": ("id", "version", "format", "taken_at", "files", "omitted", "chains", "verification",
                     "provenance", "said"),
        "timestamps": ("taken_at",),
        "migration": "version 1 (G06): the ONE snapshot format (I8); BM-18 (the bundle) and BM-19 (restore) read it",
    },
    "ErasureJournalEntry": {
        "version": 1, "id_prefix": "erj", "consumer": "agentic_core/auth/erase_person.py",
        "required": ("id", "version", "event", "at", "provenance"),
        "timestamps": ("at",),
        "migration": "version 1 (G06): the ONE erasure journal (I7)",
    },
    "DrillRecord": {
        "version": 1, "id_prefix": "drl", "consumer": "scripts/ops_drill.py",
        "required": ("id", "version", "drill", "label", "ran", "machine", "at"),
        "timestamps": ("at",),
        "migration": "version 1 (G06): the first",
    },
    "VerificationResult": {
        "version": 1, "id_prefix": "vrf", "consumer": "agentic_core/ops/verify.py",
        "required": ("id", "version", "subject", "subject_id", "checks", "outcome", "verifier", "at", "provenance"),
        "timestamps": ("at",),
        "migration": "version 1 (G18): the first",
    },
    "SupportKnowledgeRecord": {
        "version": 1, "id_prefix": "kno", "consumer": "agentic_core/ops/knowledge.py",
        "required": ("id", "version", "scope", "status", "symptoms", "causes", "procedure", "evidence_refs",
                     "incident", "verification", "proposed_by", "review_date", "provenance", "record_version"),
        "timestamps": ("accepted_at", "deprecated_at"),
        "migration": "version 1 (G18): the first",
    },
    "TechnicalImprovementProposal": {
        "version": 1, "id_prefix": "tip", "consumer": "agentic_core/ops/problems.py",
        "required": ("id", "version", "problem", "package", "at", "provenance"),
        "timestamps": ("at",),
        "migration": "version 1 (G18): the first",
    },
    "EntitySupportConsent": {
        "version": 1, "id_prefix": "cns", "consumer": "agentic_core/ops/federation.py",
        "required": ("id", "version", "vsb_id", "incident", "by", "at", "expires_at"),
        "timestamps": ("at", "expires_at", "withdrawn_at"),
        "migration": "version 1 (G18): the first",
    },
    "EntityFixOffer": {
        "version": 1, "id_prefix": "fix", "consumer": "agentic_core/ops/actions.py",
        "required": ("id", "version", "vsb_id", "fix", "action_id", "state", "at", "transitions"),
        "timestamps": ("at",),
        "migration": "version 1 (G18): the first",
    },
}
BY_REFERENCE = {"SupportTicket": "agentic_core/support/tickets.py (P8.1)",
                "AlertEvent": "agentic_core/ops/alerts.py (W2104)",
                "ServiceHealthObservation": "agentic_core/ops/observations.py (W2103)",
                "ServiceDependency": "agentic_core/ops/inventory.py (W2102)"}
NOT_ADDED = ("RemediationProposal", "RemediationExecution", "RecoveryRunbook", "NotificationDelivery")


def now_iso(t: Optional[float] = None) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() if t is None else t))


def new_id(shape: str) -> str:
    import uuid
    return f"{SHAPES[shape]['id_prefix']}-{uuid.uuid4().hex[:12]}"


def provenance(by: Any, via: str, at: Optional[str] = None, synthetic: bool = False) -> Dict[str, Any]:
    """The envelope a record carries: who or what wrote it (an account id or a module, never a name), through what,
    when, the request's id when there was one, and whether it is made up."""
    rid = None
    try:
        from agentic_core.ops.observations import current_request_id
        rid = current_request_id()
    except Exception:                                   # noqa: BLE001 - no request: none
        rid = None
    return {"by": str(by)[:120] if by is not None else "unknown", "via": str(via)[:120], "at": at or now_iso(),
            "request_id": rid, "made_up": bool(synthetic)}


def check(shape: str, record: Any) -> List[str]:
    """The record's problems against its shape ([] when none)."""
    s = SHAPES.get(shape)
    if s is None:
        return [f"{shape} is not a shape this module keeps"]
    if not isinstance(record, dict):
        return [f"a {shape} is an object"]
    out = [f"{shape} lacks {k}" for k in s["required"] if k not in record]
    if "version" in record and record.get("version") != s["version"]:
        out.append(f"{shape} version {record.get('version')!r} is not {s['version']} ({s['migration']})")
    rid = record.get("id")
    if "id" in s["required"] and not (isinstance(rid, str) and _ID.match(rid)
                                      and rid.startswith(s["id_prefix"] + "-")):
        out.append(f"{shape}'s id is {s['id_prefix']}-<12 hex>")
    if "scope" in record and record.get("scope") not in SCOPES:
        out.append(f"{shape}'s scope is one of {', '.join(SCOPES)}")
    for k in s["timestamps"]:
        v = record.get(k)
        if v is not None and not (isinstance(v, str) and _INSTANT.match(v)):
            out.append(f"{shape}'s {k} is a UTC instant written YYYY-MM-DDTHH:MM:SSZ")
    prov = record.get("provenance")
    if "provenance" in s["required"] and not (isinstance(prov, dict) and {"by", "via", "at"} <= set(prov)):
        out.append(f"{shape}'s provenance names by, via and at")
    return out
