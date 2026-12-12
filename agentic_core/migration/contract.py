"""THE SOURCE CONTRACT (W3105, merged round G16 BM-04; P16.5): EMPTY IS NEVER "COULD NOT INSPECT".

One internal, versioned contract every migration source keeps (a Python protocol, not a platform). Version
CONTRACT_VERSION ("contract/1"); a source declaring any other is refused.

THE FOURTEEN OPERATIONS (OPERATIONS): describe, authorise, discover, capabilities, schema, estimate, snapshot,
read_batch, read_attachment, read_changes, checkpoint, health, revoke, close.

WHAT A SOURCE DECLARES, read by admit() before any operation is called:
  * contract     CONTRACT_VERSION exactly;
  * capabilities every one of CAPABILITIES, each True or False (snapshot, incremental, attachments, schema, estimate,
                 revoke): an operation that needs a capability the source did not declare True is REFUSED by call()
                 (NEEDS), never attempted;
  * limitations  a non-empty list of plain sentences saying what the source cannot see or do: a source with no
                 limitations section is refused (a source that claims none is a source that has not said).

INSPECTION (P16.5 clause 1). Each object a source discovers is an Inspection {object, inspected, reason, records}:
inspected True (read whole: records is the count), False (not read: the reason says why) or None (not known: the
reason says why). An object that was not inspected is NEVER reported empty: Inspection refuses records for an object
not inspected, and state() says "empty" only for an object inspected whole with nothing in it. check_report() refuses a
report that says otherwise.

Batches are iterators of dicts, each with its source_ref and its byte size, never whole files in memory.

Nothing here reads a file, calls a model, sets a switch or reaches the network."""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

CONTRACT_VERSION = "contract/1"
OPERATIONS = ("describe", "authorise", "discover", "capabilities", "schema", "estimate", "snapshot", "read_batch",
              "read_attachment", "read_changes", "checkpoint", "health", "revoke", "close")
CAPABILITIES = ("snapshot", "incremental", "attachments", "schema", "estimate", "revoke")
#  the capability an operation needs; an operation not named here needs none
NEEDS = {"snapshot": "snapshot", "read_batch": "snapshot", "read_attachment": "attachments",
         "read_changes": "incremental", "schema": "schema", "estimate": "estimate", "revoke": "revoke"}
STATES = ("inspected", "empty", "not inspected", "not known")
NO_ANTIVIRUS = "deterministic screens; no antivirus engine"


class Refused(ValueError):
    """A source or an operation refused by the contract; the message is a fixed sentence (no path, no value)."""

    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


class Inspection(dict):
    """One object's inspection: {object, inspected, reason, records}. An object not inspected carries no count."""

    def __init__(self, obj: str, inspected: Optional[bool], reason: str, records: Optional[int] = None, **extra: Any):
        if inspected not in (True, False, None):
            raise Refused("inspected is true, false or null")
        if not isinstance(reason, str) or not reason.strip():
            raise Refused("an inspection says its reason")
        if inspected is not True and records is not None:
            raise Refused("an object that was not inspected has no count: it is never reported empty")
        if inspected is True and (not isinstance(records, int) or isinstance(records, bool) or records < 0):
            raise Refused("an object inspected whole says how many records it holds")
        super().__init__(object=str(obj)[:200], inspected=inspected, reason=reason[:300], records=records, **extra)
        self["state"] = state(self)


def state(insp: Dict[str, Any]) -> str:
    """"empty" ONLY for an object inspected whole with no record; "not inspected" and "not known" otherwise."""
    if insp.get("inspected") is True:
        return "empty" if insp.get("records") == 0 else "inspected"
    if insp.get("inspected") is False:
        return "not inspected"
    return "not known"


def check_report(rows: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Every row of a discovery report checked: a row that says empty (or carries a count) for an object that was not
    inspected is refused, and so is a row with no reason."""
    out = []
    for r in rows:
        if not isinstance(r, dict) or r.get("inspected") not in (True, False, None) or not r.get("reason"):
            raise Refused("a report row says whether its object was inspected, with the reason")
        if r.get("inspected") is not True and (r.get("records") is not None or r.get("state") == "empty"):
            raise Refused("an object that was not inspected is reported empty: refused")
        if r.get("state", state(r)) != state(r):
            raise Refused("a report row's state does not follow from its inspection")
        out.append(r)
    return out


def declaration(source: Any) -> Dict[str, Any]:
    """The source's declaration (describe()), read and checked: version, capabilities, limitations."""
    try:
        d = source.describe()
    except Exception as e:                              # noqa: BLE001 - a source that cannot describe itself is refused
        raise Refused(f"the source could not describe itself ({type(e).__name__})") from None
    if not isinstance(d, dict):
        raise Refused("a source describes itself as an object")
    if d.get("contract") != CONTRACT_VERSION:
        raise Refused(f"a source keeps {CONTRACT_VERSION}; another contract version is refused")
    caps = d.get("capabilities")
    if not isinstance(caps, dict) or set(caps) != set(CAPABILITIES) or not all(v in (True, False) for v in caps.values()):
        raise Refused(f"a source declares each capability ({', '.join(CAPABILITIES)}) true or false")
    lim = d.get("limitations")
    if not isinstance(lim, list) or not lim or not all(isinstance(x, str) and x.strip() for x in lim):
        raise Refused("a source with no limitations section is refused: it says what it cannot see or do")
    return d


def admit(source: Any) -> Dict[str, Any]:
    """A source admitted to the contract: its declaration checked and every operation present. Returns the
    declaration."""
    d = declaration(source)
    missing = [op for op in OPERATIONS if not callable(getattr(source, op, None))]
    if missing:
        raise Refused(f"a source answers every operation of {CONTRACT_VERSION}; missing: {', '.join(missing)}")
    return d


def call(source: Any, op: str, *args: Any, **kwargs: Any) -> Any:
    """One operation, through the contract: the declaration read NOW (never cached), an operation outside the contract
    refused, and an operation whose capability the source did not declare true refused before it is attempted."""
    if op not in OPERATIONS:
        raise Refused(f"not an operation of {CONTRACT_VERSION}")
    d = admit(source)
    need = NEEDS.get(op)
    if need is not None and d["capabilities"].get(need) is not True:
        raise Refused(f"the source does not declare the capability {need!r}; {op} is refused")
    out = getattr(source, op)(*args, **kwargs)
    if op == "discover":
        return check_report(out)
    return out
