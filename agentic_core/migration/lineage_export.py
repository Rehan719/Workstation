"""LINEAGE EVENTS IN THEIR OWN ENVIRONMENT, THROUGH THE PROCESS (BM-26, W3127; merged round G60; P16.37).

AN EXPORT OF THE ONE LINEAGE RECORD TYPE (integration I15). The fidelity ledger's lineage (migration/fidelity.py,
LINEAGE_TYPE, the one type OS-08a's records reuse) is written out here as OpenLineage-shaped run events: to_event()
takes one record of the one type (check_lineage first) and gives {eventType, eventTime, producer, run, job, inputs,
outputs}, ids and keyed digests only, as the record holds them. It is plain JSON built with the standard library: the
lineage-event library is never imported into the product's process (its module, openlineage, is named by the worker
lock locks/worker/openlineage.txt, so ext_runner's finder refuses it), and the product's lock is byte-identical
(clause 1). The specification's schema URL is left out of each event: no outside host is named here.

NOTHING IS EMITTED TO ANY OUTSIDE HOST (clause 2). There is no transport here: export() returns the events to its
caller and writes nothing; this module imports no network module (a static guard). The library's own run (an offline
evaluation of these events against the ledger's own lineage export) happens only in its own pinned environment, behind
ext_runner's subprocess boundary with the network none, through evaluate().

A LEAD UNTIL A PERSON PROMOTES IT (clause 3). The library enters through the continual update process: a lead
(lead_library_openlineage), its licence checked (Apache-2.0, permissive, from memory: the Owner's search records it),
an offline evaluation, and a person's promotion (capability_lifecycle.promote: capability.promote, a person's exact
approval). evaluate() is refused, before anything is started, while WORKER_OPENLINEAGE is off (a protected setting,
among contain.SWITCHES), while its lock is pending (the Owner's pin, at a Sitting) or while the lead is not promoted
(service.worker_refusal, read at every call). The export itself never needs the library.

Nothing here calls a model, sets a switch, writes a file, deletes anything or reaches the network."""
from __future__ import annotations

import hashlib
from typing import Any, Dict, List

from agentic_core.adapters import service as SV
from agentic_core.migration import fidelity as F

WORKER = "openlineage"
PRODUCER = "workstation-lineage-export/1"
NAMESPACE = "workstation"
EVENT_KEYS = ("eventType", "eventTime", "producer", "run", "job", "inputs", "outputs")


class Refused(ValueError):
    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


def _run_id(activity_id: str) -> str:
    """A stable UUID-shaped run id from the activity's id (a digest: the same record gives the same id)."""
    h = hashlib.sha256(f"workstation-lineage|{activity_id}".encode("utf-8")).hexdigest()
    return f"{h[:8]}-{h[8:12]}-5{h[13:16]}-a{h[17:20]}-{h[20:32]}"


def to_event(rec: Any) -> Dict[str, Any]:
    """One record of the ONE lineage type as an OpenLineage-shaped run event (ids and digests only)."""
    try:
        rec = F.check_lineage(rec)
    except F.Refused as e:
        raise Refused(str(e)) from None
    act = rec["activity"]
    return {"eventType": "COMPLETE", "eventTime": str(act.get("at") or ""), "producer": PRODUCER,
            "run": {"runId": _run_id(str(act.get("id") or "")),
                    "facets": {"workstation_agent": {"kind": str(rec["agent"].get("kind") or ""),
                                                     "id": str(rec["agent"].get("id") or "")}}},
            "job": {"namespace": NAMESPACE, "name": str(act.get("kind") or "activity")},
            "inputs": [{"namespace": NAMESPACE, "name": u} for u in rec["used"]],
            "outputs": [{"namespace": NAMESPACE, "name": g} for g in rec["wasGeneratedBy"]]}


def export(mandate_id: str, ledger_ids: List[str], user: Any) -> Dict[str, Any]:
    """The ledgers' lineage as run events, reached as the ledger itself is (fidelity.lineage: the representative, or
    an administrator under a current grant). Returned only: nothing is written and nothing is sent."""
    events = []
    for lid in ledger_ids:
        try:
            events.append(to_event(F.lineage(mandate_id, lid, user)))
        except F.Refused as e:
            raise Refused(str(e), getattr(e, "status", 422)) from None
    w = SV.WORKERS[WORKER]
    return {"api": "lineage-export/1", "events": events, "emitted_to": "nothing: returned to the caller only",
            "library": {"lead": w.lead_id, "state": SV.lead_state(w), "switch": w.switch}}


def evaluate(events: List[Dict[str, Any]], *, seconds: float = 30.0) -> Dict[str, Any]:
    """The library's offline evaluation of exported events in its own environment (ext_runner, network none). Refused
    before anything is started unless the switch is on, the lock pinned and the lead promoted by a person."""
    w = SV.WORKERS[WORKER]
    why = SV.worker_refusal(w)
    if why:
        raise Refused(why, 403)
    if not isinstance(events, list) or not all(isinstance(e, dict) and tuple(e) == EVENT_KEYS for e in events):
        raise Refused("only this module's own exported events are evaluated")
    from agentic_core.lab import ext_runner as X
    try:
        return X.run(WORKER, {"op": "evaluate", "events": events}, seconds=seconds)
    except X.Refused as e:
        raise Refused(f"{e}", 403) from None
