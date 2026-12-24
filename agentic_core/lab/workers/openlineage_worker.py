"""BM-26 (W3127; P16.37) - THE LINEAGE LIBRARY'S ADAPTER (round G102; FU-2978): the offline evaluation of the ledger's
own lineage export, loaded by file path only by agentic_core/lab/_ext_child.py in the lineage library's own worker
environment (locks/worker/openlineage.txt), under the sandbox block with the network none. It is never imported by the
product (the worker-only finder refuses `openlineage`), and the product's lock and image never hold the library.

Written against openlineage-python 1.56.0 (the version G102's run pins on the runner, .github/heavy/; its classes are
the generated ones of openlineage.client.event_v2 and its serialiser openlineage.client.serde.Serde). The library is
asked to BUILD each exported event from its own classes (its own validators read the event time, the run id and the
producer) and to SERIALISE it, nothing else: no client, no transport, no configuration file is read, nothing is
emitted. handle({op: "evaluate", events}) answers, by event, whether the library took it whole, the step it refused at
(the part's name and the error's class, never its message, which can quote a value), and the key paths its own
serialisation ADDS to or LEAVES OUT of the export (names only, never a value): the specification's schema URL is one
of the paths the library adds, which is how G102 decides it (the export leaves it out; the library, where an event is
built with it, fills in its own). ctypes is made unavailable to it first (see handle). The standard library only at
module level."""

EVENT_KEYS = ("eventType", "eventTime", "producer", "run", "job", "inputs", "outputs")
EVENTS_MOST = 500


def _paths(obj, prefix=""):
    """Every key path of a JSON value, list items as [] (names only)."""
    out = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{prefix}.{k}" if prefix else str(k)
            out.add(p)
            out |= _paths(v, p)
    elif isinstance(obj, list):
        for v in obj:
            out |= _paths(v, prefix + "[]")
    return out


def _one(ev, lib):
    step = "the event's shape"
    try:
        if not isinstance(ev, dict) or tuple(ev) != EVENT_KEYS:
            raise ValueError("not an exported event")
        step = "run"
        facets = {}
        for name, body in ((ev["run"] or {}).get("facets") or {}).items():
            facets[str(name)] = lib["RunFacet"]().with_additional_properties(**dict(body))
        run = lib["Run"](runId=ev["run"]["runId"], facets=facets)
        step = "job"
        job = lib["Job"](namespace=ev["job"]["namespace"], name=ev["job"]["name"])
        step = "inputs"
        ins = [lib["InputDataset"](namespace=d["namespace"], name=d["name"]) for d in ev["inputs"]]
        step = "outputs"
        outs = [lib["OutputDataset"](namespace=d["namespace"], name=d["name"]) for d in ev["outputs"]]
        step = "eventType"
        kind = lib["RunState"](ev["eventType"])
        step = "the event (eventTime, producer)"
        built = lib["RunEvent"](eventType=kind, eventTime=ev["eventTime"], producer=ev["producer"], run=run, job=job,
                                inputs=ins, outputs=outs)
        step = "serialisation"
        as_lib = lib["Serde"].to_dict(built)
    except Exception as e:                          # noqa: BLE001 - the step and the class only, never the message
        return {"valid": False, "step": step, "error": e.__class__.__name__}
    mine, theirs = _paths(ev), _paths(as_lib)
    return {"valid": True, "added_by_library": sorted(theirs - mine), "left_out_by_library": sorted(mine - theirs)}


def handle(request):
    if not isinstance(request, dict) or request.get("op") != "evaluate":
        raise ValueError("the one operation is evaluate")
    events = request.get("events")
    if not isinstance(events, list) or not events or len(events) > EVENTS_MOST:
        raise ValueError(f"1 to {EVENTS_MOST} exported events")
    import importlib.metadata
    import sys
    #  ctypes is made unavailable before the library is imported (G102, found on Linux under Python 3.12): the
    #  sandbox block refuses native code through ctypes in any case, and on Linux ctypes' own import is refused as a
    #  PermissionError, which python-dateutil's Windows zone module (reached through the library's event-time check)
    #  does not catch; as an ImportError it falls back without it, as it does on any machine without ctypes
    if "ctypes" not in sys.modules:
        sys.modules["ctypes"] = None
    from openlineage.client.event_v2 import InputDataset, Job, OutputDataset, Run, RunEvent, RunState
    from openlineage.client.facet_v2 import RunFacet
    from openlineage.client.serde import Serde
    lib = {"InputDataset": InputDataset, "Job": Job, "OutputDataset": OutputDataset, "Run": Run,
           "RunEvent": RunEvent, "RunState": RunState, "RunFacet": RunFacet, "Serde": Serde}
    results = [_one(ev, lib) for ev in events]
    return {"events": len(results), "valid": sum(1 for r in results if r["valid"]), "results": results,
            "library_version": importlib.metadata.version("openlineage-python")}
