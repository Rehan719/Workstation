"""THE BLUEPRINT OF AN ESTABLISHED BUSINESS'S MIGRATION (W3111, BM-10; merged round G38; P16.13): ITS DIGEST BINDS ITS
APPROVALS, AND A CHANGE VOIDS THEM.

A blueprint is the plan a person approves before a restricted customer entity is made (agentic_core/api/genesis.py's
established pathway): {areas, sources, specs, crosswalk_rules, authority_plan, equivalence, graph, rehearsal_plan,
rpo_rto, mode, target}. Its digest is the JCS sha256 of that body (ops/approvals.digest: RFC 8785).

  * A VERSION is appended, never rewritten (propose): {version, doc, digest, made_at, by}.
  * AN APPROVAL NAMES THE DIGEST IT APPROVED (approve): a person - the mandate's current representative, never a model,
    a loop principal, the biobus or an MCP client (spec.person_refusal) - approves exactly the current digest, typed back
    by its value; an approval of any other digest is refused (409).
  * A CHANGE VOIDS EVERY APPROVAL (clause 1): a new version appends a "voided" event for each approval of an earlier
    digest; approved() answers only an approval of the CURRENT digest, so an approval is never carried across a change.
  * DISCOVERY READS ONLY THE MANDATE'S SOURCES (discover): per area {inspected, found, blind_spots} from the mandate's
    own staging inspections; a source the mandate does not name is refused before anything is read (no scanning).
  * MODES: shadow (the default) and progressive; hybrid, complete, historical and entity-to-entity selectable, each a
    blueprint field with its own rule (MODES).
  * TARGETS: new (the mandate's new business), existing (the representative's own entity), a parent with subsidiaries
    (each subsidiary a child entity of its own: its own profile, nothing of the parent's copied) and a group (the same
    shape: a parent and its member businesses, each its own entity).

The store: data/migrations/<mandate_id>/blueprint.json, the mandate's record (reached as a customer entity's records
are: crosswalk.reach). It holds plan fields, digests, account ids of approvers and business names as stated: never a
customer's record. Nothing here calls a model, sets a switch, reaches the network or deletes anything."""
from __future__ import annotations

import datetime
from typing import Any, Dict, List, Optional

from agentic_core.migration import mandate as M

API = "blueprint/1"
FIELDS = ("areas", "sources", "specs", "crosswalk_rules", "authority_plan", "equivalence", "graph", "rehearsal_plan",
          "rpo_rto", "mode", "target")
MODES = {
    "shadow": "the default: the source stays the system of record; Workstation holds a read-only shadow",
    "progressive": "functions move one at a time through the authority register (each a person's cutover)",
    "hybrid": "named functions stay at the source (federated) while others move; the plan names each",
    "complete": "every function is planned to move; a rehearsal plan is required before any approval",
    "historical": "records arrive as history only: nothing is operational and no function moves",
    "entity-to-entity": "records move from one entity of this install to another the representative owns",
}
DEFAULT_MODE = "shadow"
TARGETS = ("new", "existing", "parent_with_subsidiaries", "group")
SUBSIDIARIES_MOST = 20
NAME_MOST = 120
AREAS_MOST = 60
VOIDED = "voided: the blueprint changed after this approval (an approval names the digest it approved)"


class Refused(ValueError):
    def __init__(self, msg: str, status: int = 422):
        super().__init__(msg)
        self.status = status


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _path(mandate_id: str):
    return M.zone_path(mandate_id, "blueprint.json")


def _new() -> Dict[str, Any]:
    return {"api": API, "versions": [], "approvals": [], "events": []}


def _read(mandate_id: str) -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    return read_json_strict(_path(mandate_id), _new, expect=dict)


def _write(mandate_id: str, doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    p = _path(mandate_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, doc)


def _lock(mandate_id: str):
    from agentic_core.config import store_lock
    p = _path(mandate_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    return store_lock(p)


def digest(body: Dict[str, Any]) -> str:
    from agentic_core.ops.approvals import digest as _jcs
    return _jcs(body)


def _person(mandate_id: Any, by: Any) -> Dict[str, Any]:
    """The mandate and its representative as a person; anyone else meets the unknown id; a machine is refused."""
    from agentic_core.auth import owner_ids
    from agentic_core.auth.core import auth_enabled
    from agentic_core.migration.spec import person_refusal
    if not M.valid_id(mandate_id):
        raise Refused("no such mandate", 404)
    try:
        rec = M.current(mandate_id)
    except M.VersionRewritten:
        raise Refused("no such mandate", 404) from None
    if rec is None or not M.is_representative(by, rec):
        raise Refused("no such mandate", 404)
    why = person_refusal(by)
    if why:
        raise Refused(why, 403)
    return {"rec": rec, "who": {"account_id": owner_ids.account_id_of(by) if auth_enabled() else None,
                                "signin": "on" if auth_enabled() else "off"}}


def _names(v: Any, what: str, most: int) -> List[str]:
    if not isinstance(v, list) or len(v) > most or not all(isinstance(x, str) and x.strip() and len(x) <= NAME_MOST
                                                            for x in v):
        raise Refused(f"{what} is a list of at most {most} names of at most {NAME_MOST} characters")
    return [x.strip() for x in v]


def _acyclic(graph: Dict[str, Any]) -> None:
    seen: Dict[str, int] = {}

    def visit(n: str) -> None:
        if seen.get(n) == 1:
            raise Refused("the blueprint's graph has a cycle: refused when it is made")
        if seen.get(n) == 2:
            return
        seen[n] = 1
        for a in (graph.get(n) or {}).get("after") or []:
            if a not in graph:
                raise Refused(f"the graph names a predecessor it does not hold ({str(a)[:40]})")
            visit(a)
        seen[n] = 2
    for n in graph:
        visit(n)


def _checked(doc: Any, rec: Dict[str, Any]) -> Dict[str, Any]:
    """The blueprint's body, each field of its shape; the sources a subset of the mandate's; the target the mandate's."""
    if not isinstance(doc, dict):
        raise Refused("a blueprint is an object of its fields")
    extra = sorted(set(doc) - set(FIELDS))
    if extra:
        raise Refused(f"a blueprint holds its fields only; not part of it: {', '.join(x[:30] for x in extra)}")
    last = rec["versions"][-1]["doc"]
    named = {s.get("source_id") for s in last.get("sources") or [] if isinstance(s, dict)}
    out: Dict[str, Any] = {}
    out["areas"] = _names(doc.get("areas") or [], "areas", AREAS_MOST)
    srcs = doc.get("sources") if doc.get("sources") is not None else sorted(x for x in named if x)
    srcs = _names(srcs, "sources", 50)
    off = [s for s in srcs if s not in named]
    if off:
        raise Refused("a blueprint's sources are the mandate's own: a source the mandate does not name is refused", 403)
    out["sources"] = srcs
    for k in ("specs", "crosswalk_rules", "authority_plan", "equivalence", "rehearsal_plan"):
        v = doc.get(k, [])
        if not isinstance(v, list) or len(v) > 200:
            raise Refused(f"{k} is a list (at most 200 entries)")
        out[k] = v
    g = doc.get("graph") or {}
    if not isinstance(g, dict) or not all(isinstance(x, dict) for x in g.values()):
        raise Refused("graph is {step: {after: [...]}}")
    _acyclic(g)
    out["graph"] = g
    rr = doc.get("rpo_rto") or {}
    if not isinstance(rr, dict) or set(rr) - {"rpo_minutes", "rto_minutes"} or not all(
            isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 525600 for v in rr.values()):
        raise Refused("rpo_rto is {rpo_minutes, rto_minutes}, whole minutes")
    out["rpo_rto"] = rr
    mode = doc.get("mode") or DEFAULT_MODE
    if mode not in MODES:
        raise Refused(f"the mode is one of {', '.join(MODES)}")
    out["mode"] = mode
    t = doc.get("target") or {}
    want = (last.get("entity_target") or {}).get("kind")
    kind = t.get("kind") if isinstance(t, dict) else None
    if kind not in TARGETS:
        raise Refused(f"the target is one of {', '.join(TARGETS)}")
    if (want == "existing") != (kind == "existing"):
        raise Refused("the blueprint's target is the mandate's own: an existing entity's mandate targets it, a new "
                      "business's mandate a new entity (alone, with subsidiaries, or as a group)")
    tgt: Dict[str, Any] = {"kind": kind}
    if kind in ("parent_with_subsidiaries", "group"):
        tgt["subsidiaries"] = _names(t.get("subsidiaries") or [], "subsidiaries", SUBSIDIARIES_MOST)
        if not tgt["subsidiaries"]:
            raise Refused("a parent with subsidiaries, or a group, names at least one subsidiary")
    elif set(t) - {"kind"}:
        raise Refused("a single target names its kind only (the mandate names the business)")
    out["target"] = tgt
    #  each mode's own rule
    if mode == "complete" and not out["rehearsal_plan"]:
        raise Refused("a complete migration needs a rehearsal plan before it can be approved")
    if mode == "entity-to-entity" and kind != "existing":
        raise Refused("an entity-to-entity migration moves records into an existing entity the representative owns")
    if mode == "historical" and out["authority_plan"]:
        raise Refused("a historical migration moves no function: its authority plan is empty")
    return out


def propose(mandate_id: str, doc: Any, *, by: Any) -> Dict[str, Any]:
    """A new version of the blueprint. Every approval of an earlier digest is voided (an appended event each)."""
    got = _person(mandate_id, by)
    M.refuse_if_exited(M.entity_of(got["rec"]))
    body = _checked(doc, got["rec"])
    d = digest(body)
    with M.acting(mandate_id, Refused, lambda: _person(mandate_id, by), by), _lock(mandate_id):
        bp = _read(mandate_id)
        if bp["versions"] and bp["versions"][-1]["digest"] == d:
            return view_doc(bp)
        for i, a in enumerate(bp["approvals"]):
            if a.get("digest") != d and not any(e.get("event") == "voided" and e.get("approval") == i
                                                for e in bp["events"]):
                bp["events"].append({"event": "voided", "approval": i, "at": _now(), "why": VOIDED})
        bp["versions"].append({"version": len(bp["versions"]) + 1, "doc": body, "digest": d, "made_at": _now(),
                               "by": got["who"]})
        _write(mandate_id, bp)
        return view_doc(bp)


def approve(mandate_id: str, digest_typed: Any, *, by: Any) -> Dict[str, Any]:
    """A person's approval of exactly the current digest (typed back); any other digest is refused (409)."""
    got = _person(mandate_id, by)
    M.refuse_if_exited(M.entity_of(got["rec"]))
    with M.acting(mandate_id, Refused, lambda: _person(mandate_id, by), by), _lock(mandate_id):
        bp = _read(mandate_id)
        if not bp["versions"]:
            raise Refused("there is no blueprint to approve", 409)
        cur = bp["versions"][-1]
        if digest_typed != cur["digest"]:
            raise Refused("an approval names the digest it approves: the digest given is not the current blueprint's "
                          "(it changed, or it was mistyped); nothing was approved", 409)
        a = {"digest": cur["digest"], "version": cur["version"], "by": got["who"], "at": _now()}
        bp["approvals"].append(a)
        _write(mandate_id, bp)
        return view_doc(bp)


def _voided(bp: Dict[str, Any]) -> set:
    return {e.get("approval") for e in bp.get("events") or [] if e.get("event") == "voided"}


def approved(mandate_id: str) -> Optional[Dict[str, Any]]:
    """The approval in force: one of the CURRENT digest, never voided. None otherwise (a change voids them all)."""
    bp = _read(mandate_id)
    if not bp["versions"]:
        return None
    live = in_force(bp)
    return dict(bp["approvals"][live[-1]]) if live else None


def in_force(bp: Dict[str, Any]) -> List[int]:
    """The approvals in force in a blueprint document in hand, by their place in it (approvals are appended only)."""
    if not bp.get("versions"):
        return []
    cur, gone = bp["versions"][-1]["digest"], _voided(bp)
    return [i for i, a in enumerate(bp.get("approvals") or []) if a.get("digest") == cur and i not in gone]


def current(mandate_id: str) -> Optional[Dict[str, Any]]:
    bp = _read(mandate_id)
    return dict(bp["versions"][-1]) if bp["versions"] else None


def view_doc(bp: Dict[str, Any]) -> Dict[str, Any]:
    cur = bp["versions"][-1] if bp["versions"] else None
    gone = _voided(bp)
    return {"api": API, "current": cur, "versions": len(bp["versions"]),
            "approvals": [{"version": a.get("version"), "digest": a.get("digest"), "at": a.get("at"),
                           "state": ("voided" if i in gone else
                                     "in force" if cur and a.get("digest") == cur["digest"] else "voided")}
                          for i, a in enumerate(bp["approvals"])],
            "modes": MODES}


def view(mandate_id: str) -> Dict[str, Any]:
    return view_doc(_read(mandate_id))


# ── discovery: the mandate's own sources only ─────────────────────────────────────────────────────────────────────

def discover(mandate_id: str, areas: Any, sources: Any = None, *, by: Any) -> Dict[str, Any]:
    """Per area {inspected, found, blind_spots}, read from the mandate's own staging inspections. A source the mandate
    does not name is refused before anything is read: discovery never scans."""
    got = _person(mandate_id, by)
    last = got["rec"]["versions"][-1]["doc"]
    named = sorted({s.get("source_id") for s in last.get("sources") or [] if isinstance(s, dict) and s.get("source_id")})
    asked = named if sources is None else _names(sources, "sources", 50)
    off = [s for s in asked if s not in named]
    if off:
        raise Refused("discovery reads only the mandate's own sources: a source it does not name is refused, and "
                      "nothing was read", 403)
    from agentic_core.migration import staging
    seen = staging.inspections(mandate_id)
    out = []
    for area in _names(areas, "areas", AREAS_MOST):
        word = area.lower()
        hit = [i for i in seen if word in str(i.get("object") or "").lower()]
        read = [i for i in hit if i.get("inspected") is True]
        out.append({"area": area, "inspected": [str(i.get("object"))[:80] for i in read],
                    "found": sum(int(i.get("records") or 0) for i in read),
                    "blind_spots": ([f"not inspected: {str(i.get('object'))[:80]} ({str(i.get('reason'))[:120]})"
                                     for i in hit if i.get("inspected") is not True]
                                    or ([] if read else ["not inspected: no object of the mandate's own sources was "
                                                         "read for this area"]))})
    return {"mandate_id": mandate_id, "sources_read": asked, "areas": out,
            "basis": "the mandate's own staging inspections; nothing else was read"}
