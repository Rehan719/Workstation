"""W2315 (merged round G25, SC08; P10.16 clauses 1-3) - THE EVIDENCE ATLAS: ONE GRAPH OVER THE RECORDS, PROVENANCE ON
EVERY EDGE, NOTHING INFERRED UNLABELLED.

graph(owner, vsb, scope, id) computes, ON READ, with networkx (never stored: there is no second database), a graph over
the caller's own records in one scope:
  scope "collection"  the sources a library collection holds (library.py);
  scope "review"      the records of a review run's latest version (review.py);
  scope "dossier"     the sources a dossier drew on (dossier.py).
NODES are sources and claims. An EDGE is a recorded P10.4 link (claims.py: a claim linked to a span of a source), drawn
from the claim to the span's source, carrying the link's id, relation, made_by and date; or a provider's citation
relation where one is RECORDED in the store (none is recorded yet: no provider here offers one that is kept, and the
answer says so). Every edge resolves to its record: an edge whose link, claim, span or source is not in the caller's
store, or is in another scope, is REFUSED (listed with its reason, never drawn).

An edge the platform did not record (co-citation: two sources one claim links to) is drawn only when asked
(cocitation=True), each one labelled COCITATION_SAID. The TABLE is the same edges as rows (an accessible view), built
from the one edge list, so the table equals the graph. Nothing here claims a knowledge graph or a cause."""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional

from agentic_core.science import evidence

SCOPES = ("collection", "review", "dossier")
COCITATION_SAID = "computed: co-citation, not a stated relation"
CITATIONS_SAID = ("no provider citation relation is recorded in this store, so none is drawn (a provider's citations "
                  "are drawn only where one is recorded)")
WHAT_THIS_IS = ("a graph over your own records, computed when you asked: each edge is a recorded link with who or what "
                "made it and when; it is not a knowledge graph and says nothing of cause")
EDGE_FIELDS = ("id", "from", "to", "kind", "relation", "made_by", "at", "record")


def _sources_in(owner_id, scope_vsb, doc: Dict[str, Any], scope: str, rid: str) -> List[str]:
    if scope == "collection":
        from agentic_core.science import library
        col = library.collection(owner_id, scope_vsb, rid)
        return list(col.get("source_ids") or [])
    if scope == "review":
        from agentic_core.science import review
        r = review._find(doc, rid, doc.get("owner_id"), scope_vsb, owner_only=True)
        return sorted(review._latest(r).get("records") or {})
    from agentic_core.science import dossier
    return list(dossier.get(owner_id, scope_vsb, rid).get("source_ids") or [])


def _made_by(m: Any) -> str:
    if not isinstance(m, dict):
        return "not recorded"
    if m.get("kind") == "person":
        return "a person (" + ("the one person, sign-in off" if m.get("account") is None else str(m["account"])) + ")"
    if m.get("kind") == "check":
        return f"a check ({m.get('name')})"
    return f"a model ({m.get('served_by')}), automated"


def edges_of(doc: Dict[str, Any], sources: List[str], scope_vsb) -> Dict[str, Any]:
    """The recorded edges touching SOURCES, each resolved to its record; an edge that does not resolve is refused."""
    want = set(sources)
    drawn, refused = [], []
    for lid, x in sorted((doc.get("links") or {}).items()):
        if not isinstance(x, dict):
            continue
        span = (doc.get("spans") or {}).get(x.get("span_id"))
        claim = (doc.get("claims") or {}).get(x.get("claim_id"))
        sid = span.get("source_id") if isinstance(span, dict) else None
        if sid is not None and sid not in want:
            continue
        why = None
        if not isinstance(claim, dict):
            why = "its claim is not a record of your store"
        elif not isinstance(span, dict):
            why = "its span is not a record of your store"
        elif not isinstance((doc.get("sources") or {}).get(sid), dict):
            why = "its span's source is not a record of your store"
        elif any((r or {}).get("vsb_id") != scope_vsb for r in (x, claim, span)) and scope_vsb is not evidence.ANY:
            why = "it is in another scope"
        elif x.get("id") != lid or not x.get("at") or not isinstance(x.get("made_by"), dict):
            why = "it carries no made_by or date"
        if why:
            if sid is not None or claim is not None:
                refused.append({"record": lid, "why": why})
            continue
        drawn.append({"id": lid, "from": claim["id"], "to": sid, "kind": "link", "relation": x.get("relation"),
                      "made_by": _made_by(x.get("made_by")), "at": x.get("at"), "record": f"link {lid}",
                      "span_id": span["id"], "automated": bool(x.get("automated"))})
    for cid, c in sorted((doc.get("citations") or {}).items()):
        if not isinstance(c, dict) or not ({c.get("from"), c.get("to")} & want):
            continue
        ok = all(isinstance((doc.get("sources") or {}).get(c.get(k)), dict) for k in ("from", "to"))
        if not ok or not c.get("said_by") or not c.get("at"):
            refused.append({"record": cid, "why": "a citation relation whose sources, sayer or date are not recorded"})
            continue
        drawn.append({"id": cid, "from": c["from"], "to": c["to"], "kind": "citation", "relation": "cites",
                      "made_by": f"a provider ({c['said_by']})", "at": c["at"], "record": f"citation {cid}"})
    return {"drawn": drawn, "refused": refused}


def graph(owner_id, vsb_id, scope: str, rid: str, *, cocitation: bool = False) -> Dict[str, Any]:
    """The atlas of one scope's records: nodes, edges (each with made_by and date), the table of the same edges, the
    refused edges with their reasons, and co-citation only when asked (labelled)."""
    import networkx as nx
    if scope not in SCOPES:
        raise evidence.Refused("bad_scope", f"the atlas's scope is one of {', '.join(SCOPES)}")
    scope_vsb = evidence.check_scope(owner_id, vsb_id) if vsb_id is not None else evidence.ANY
    doc = evidence.read(owner_id)
    sources = [s for s in _sources_in(owner_id, scope_vsb, doc, scope, rid) if s in (doc.get("sources") or {})]
    got = edges_of(doc, sources, scope_vsb)
    g = nx.MultiDiGraph()
    for sid in sources:
        s = doc["sources"][sid]
        g.add_node(sid, kind="source", label=((s.get("title") or {}).get("value") or sid))
    for e in got["drawn"]:
        if e["from"] not in g:
            c = doc["claims"].get(e["from"]) or {}
            g.add_node(e["from"], kind="claim", label=c.get("text") or e["from"])
        if e["to"] not in g:                            # G63 (FU-2767): a cited work kept by the hop, outside the scope
            s = (doc.get("sources") or {}).get(e["to"]) or {}
            g.add_node(e["to"], kind="source", label=((s.get("title") or {}).get("value") or e["to"]))
        g.add_edge(e["from"], e["to"], key=e["id"], **{k: e.get(k) for k in EDGE_FIELDS if k not in ("from", "to")})
    computed = []
    if cocitation:
        claims = {}
        for e in got["drawn"]:
            if e["kind"] == "link":
                claims.setdefault(e["from"], set()).add(e["to"])
        pairs = {}
        for cid, ss in claims.items():
            ss = sorted(ss)
            for i, a in enumerate(ss):
                for b in ss[i + 1:]:
                    pairs.setdefault((a, b), []).append(cid)
        for (a, b), via in sorted(pairs.items()):
            computed.append({"id": f"co:{a}:{b}", "from": a, "to": b, "kind": "computed", "relation": "co-citation",
                             "made_by": "this atlas, on request", "at": evidence._now(), "record": None,
                             "label": COCITATION_SAID, "via_claims": via})
    edges = [{"id": k, "from": u, "to": v, **{f: d.get(f) for f in EDGE_FIELDS if f not in ("id", "from", "to")}}
             for u, v, k, d in g.edges(keys=True, data=True)]
    edges += computed
    nodes = [{"id": n, "kind": d["kind"], "label": str(d["label"])[:300]} for n, d in g.nodes(data=True)]
    table = [{"from": e["from"], "to": e["to"], "kind": e["kind"], "relation": e["relation"], "made_by": e["made_by"],
              "at": e["at"], "record": e["record"], "label": e.get("label")} for e in edges]
    return {"scope": scope, "id": rid, "nodes": nodes, "edges": edges, "table": table, "refused": got["refused"],
            "computed_on_request": bool(cocitation), "citations": CITATIONS_SAID if not any(
                e["kind"] == "citation" for e in edges) else "provider citation relations drawn where recorded",
            "what_this_is": WHAT_THIS_IS, "stored": False}


def check(atlas: Dict[str, Any], owner_id) -> List[str]:
    """Every drawn edge resolves to a record of the owner's store and the table equals the graph: the defects, [] when
    none (the guard's reading, and the route's before it answers)."""
    doc = evidence.read(owner_id)
    bad = []
    for e in atlas["edges"]:
        if e["kind"] == "computed":
            if e.get("label") != COCITATION_SAID or e.get("record") is not None:
                bad.append(f"{e['id']}: a computed edge not labelled as computed")
            continue
        rec = (doc.get("links") if e["kind"] == "link" else doc.get("citations") or {}).get(e["id"])
        if not isinstance(rec, dict):
            bad.append(f"{e['id']}: no record")
    rows = [{k: e.get(k) for k in ("from", "to", "kind", "relation", "made_by", "at", "record")} for e in atlas["edges"]]
    table = [{k: r.get(k) for k in ("from", "to", "kind", "relation", "made_by", "at", "record")}
             for r in atlas["table"]]
    if rows != table:
        bad.append("the table is not the graph's edges")
    return bad


def copy_of(atlas: Dict[str, Any]) -> Dict[str, Any]:
    return copy.deepcopy(atlas)
