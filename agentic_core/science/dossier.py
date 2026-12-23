"""W2320 (merged round G25, SC11; P10.14 clauses 1-3) - A DOSSIER IS ASSEMBLED FROM RECORDS IN EIGHT PARTS; THE
TRANSLATION PART IS ASSESSED APART, NEVER ADVICE.

make(owner, vsb, type, inputs) assembles a dossier of a type from docs/SCIENCE_DOSSIER_TYPES.json (thirteen variants of
ONE structure) from the caller's OWN records only: enquiries (enq-), review runs (rev-), library sources and collections
(src-, col-) and computations (run-), each read in the caller's store and scope (another account's id, or another
entity's, is answered exactly as one that names nothing). Nothing is searched, fetched or computed to make it.

THE EIGHT PARTS (PARTS), each drawn from the records:
  1 executive summary   sentences from the inputs' own records, each citing a span HELD in the store (an enquiry's
                        synthesis sentence; a review statement through its claims' links); a sentence whose span is not
                        held is WITHHELD and listed with why. Nothing is composed for it.
  2 foundations         the sources, each as recorded (title, venue, year, ids, origin, who said it).
  3 landscape           counts by year and by venue, computed from the sources' records.
  4 evidence            the claims linked to the sources' spans, each with its verification levels as recorded.
  5 mathematics and computation   the computations' run ids only (P10.18-P10.19).
  6 R&D opportunities   suggestions composed by the native model (the route hands a drafter), labelled
                        "suggestions composed by <served_by>, not findings"; on the floor, or from an outside model, none
                        is shown ("no suggestions composed on this machine").
  7 translation         regulatory, IP and commercial, each its own section carrying TRANSLATION_SAID: no provider for a
                        search of patents or regulations is admitted, so none was made and nothing is assessed.
  8 records             the manifests (retrievals and their evidence cutoff), the review versions and digests, the run ids.
Every text the dossier draws passes G05's screen (surface "dossier"; it fails closed: held while not configured), and a
suggestion passes it again as a model's draft. A dossier is a DELIVERABLE of kind science_dossier (api/deliverables.py
lists it as assembled from records, never composed there; its exports are the Science exports through the deliverables
route). It is kept in the caller's own Science store (map "dossiers"), versioned: making it again appends a version and
the one before stays as it was. Genesis may name a dossier id later (P10.24); nothing here creates an entity."""
from __future__ import annotations

import copy
import hashlib
import json
import pathlib
import re
import uuid
from collections import Counter
from typing import Any, Callable, Dict, List, Optional

from agentic_core.science import evidence, hazard

ROOT = pathlib.Path(__file__).resolve().parents[2]
TYPES_FILE = ROOT / "docs" / "SCIENCE_DOSSIER_TYPES.json"
KIND = "science_dossier"
PARTS = ("executive_summary", "foundations", "landscape", "evidence", "mathematics_and_computation",
         "rd_opportunities", "translation", "records")
PART_TITLES = {"executive_summary": "Executive summary", "foundations": "Foundations", "landscape": "Landscape",
               "evidence": "Evidence", "mathematics_and_computation": "Mathematics and computation",
               "rd_opportunities": "R&D opportunities", "translation": "Translation", "records": "Records"}
TRANSLATION_SECTIONS = ("regulatory", "intellectual_property", "commercial")
TRANSLATION_SAID = ("not legal, regulatory or investment advice; no search of patents or regulations was made")
SUGGESTIONS_SAID = "suggestions composed by {sb}, not findings"
NO_SUGGESTIONS = "no suggestions composed on this machine"
NOT_NATIVE = "suggestions are shown only when the native model composes them; this was served by {sb}, so none is shown"
COUNTS_SAID = "counts from these records"
WHAT_THIS_IS = ("A dossier assembled from your own records ({n} sources): each sentence cites a span held in your store "
                "or is withheld; nothing was searched, run or checked to make it; it is not advice and claims no "
                "review by anyone")
INPUT_KEYS = frozenset(("enquiry_ids", "review_ids", "source_ids", "collection_ids", "run_ids"))
INPUTS_MOST = 200
_DOS = re.compile(r"dos-[0-9a-f]{16}")
_CITE = re.compile(r"\[(spn-[0-9a-f]{16})\]")


class Refused(evidence.Refused):
    def __init__(self, detail: str):
        super().__init__("dossier", detail)


def types() -> List[Dict[str, Any]]:
    doc = json.loads(TYPES_FILE.read_text(encoding="utf-8"))
    return list(doc["types"])


def _type(tid: str) -> Dict[str, Any]:
    for t in types():
        if t["id"] == tid:
            return t
    raise Refused(f"the type is one of the declared list ({', '.join(t['id'] for t in types())})")


def _year(src: Dict[str, Any]) -> Optional[str]:
    for kind in ("published_print", "published_online", "posted"):
        d = (src.get("dates") or {}).get(kind)
        if isinstance(d, dict) and isinstance(d.get("value"), str) and d["value"][:4].isdigit():
            return d["value"][:4]
    return None


def _val(src: Dict[str, Any], k: str):
    v = src.get(k)
    return v.get("value") if isinstance(v, dict) else None


def _inputs(given: Any) -> Dict[str, List[str]]:
    if not isinstance(given, dict) or set(given) - INPUT_KEYS:
        raise Refused(f"a dossier's inputs are {', '.join(sorted(INPUT_KEYS))}")
    out = {}
    for k in sorted(INPUT_KEYS):
        v = given.get(k) or []
        if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
            raise Refused(f"{k} is a list of ids")
        out[k] = list(dict.fromkeys(v))
    if sum(len(v) for v in out.values()) > INPUTS_MOST:
        raise Refused(f"at most {INPUTS_MOST} inputs")
    if not any(out[k] for k in ("enquiry_ids", "review_ids", "source_ids", "collection_ids")):
        raise Refused("a dossier names at least one enquiry, review, library source or collection")
    return out


def _gather(owner_id, scope, doc: Dict[str, Any], inp: Dict[str, List[str]]) -> Dict[str, Any]:
    """The records the inputs name, each read in the caller's own store and scope (Unknown otherwise)."""
    from agentic_core.science import enquiry, library, review, runs
    got = {"enquiries": [], "reviews": [], "collections": [], "runs": [], "source_ids": []}

    def add(sid):
        if sid not in got["source_ids"]:
            got["source_ids"].append(sid)
    for eid in inp["enquiry_ids"]:
        e = enquiry.get(owner_id, scope, eid)
        got["enquiries"].append(e)
        for it in (e.get("answer") or {}).get("verified") or []:
            add(it.get("source_id"))
    for rid in inp["review_ids"]:
        r = review._find(doc, rid, doc.get("owner_id"), scope, owner_only=True)
        v = review._latest(r)
        got["reviews"].append((r, v))
        inc = [sid for sid in v.get("records") or {} if review.final(v, sid).get("decision") == "include"]
        for sid in inc:
            add(sid)
    for cid in inp["collection_ids"]:
        col = library.collection(owner_id, scope, cid)
        got["collections"].append(col)
        for sid in col.get("source_ids") or []:
            add(sid)
    for sid in inp["source_ids"]:
        evidence.find(doc, "source", sid, scope)
        add(sid)
    for run_id in inp["run_ids"]:
        got["runs"].append(runs.get(owner_id, scope, run_id))
    got["source_ids"] = [s for s in got["source_ids"] if isinstance(s, str) and s in (doc.get("sources") or {})]
    return got


def _summary(doc, got) -> Dict[str, Any]:
    spans = doc.get("spans") or {}
    shown, withheld = [], []
    for e in got["enquiries"]:
        for s in ((e.get("answer") or {}).get("synthesis") or {}).get("sentences") or []:
            sent = str(s.get("sentence") or "")
            cites = list(s.get("cites") or _CITE.findall(sent))
            missing = [c for c in cites if not isinstance(spans.get(c), dict)]
            if not cites:
                withheld.append({"sentence": sent, "from": e["id"], "why": "it cites no held span"})
            elif missing:
                withheld.append({"sentence": sent, "from": e["id"],
                                 "why": f"it cites a span that is not held in your store ({missing[0]})"})
            else:
                shown.append({"sentence": sent, "cites": cites, "from": e["id"]})
    from agentic_core.science import review
    for r, v in got["reviews"]:
        for st in review._statements(v, doc):
            cites = [c for c in st.get("span_ids") or [] if isinstance(spans.get(c), dict)]
            if cites:
                shown.append({"sentence": st.get("text"), "cites": cites, "from": r["id"],
                              "as_the_links_say": st.get("as_the_links_say")})
            else:
                withheld.append({"sentence": st.get("text"), "from": r["id"],
                                 "why": "its claims link to no span held in your store"})
    return {"sentences": shown, "withheld": withheld,
            "said": (f"{len(shown)} sentence(s) from your records, each citing a held span; {len(withheld)} withheld"
                     if shown or withheld else "no sentence: the inputs hold no synthesis or statement")}


def _foundations(doc, sids) -> List[Dict[str, Any]]:
    out = []
    for sid in sids:
        s = doc["sources"][sid]
        out.append({"source_id": sid, "title": _val(s, "title"), "venue": _val(s, "venue"), "year": _year(s),
                    "authors": _val(s, "authors"),
                    "ids": {k: v for k, v in (s.get("ids") or {}).items() if v and k != "provider_ids"},
                    "origin": s.get("origin"), "said_by": (s.get("provenance") or {}).get("served_by"),
                    "status": (s.get("status") or {}).get("state")})
    return sorted(out, key=lambda x: (x["year"] or "9999", str(x["title"] or "")))


def _landscape(found) -> Dict[str, Any]:
    by_year = Counter(f["year"] or "no year recorded" for f in found)
    by_venue = Counter(f["venue"] or "no venue recorded" for f in found)
    return {"by_year": dict(sorted(by_year.items())), "by_venue": dict(sorted(by_venue.items(), key=lambda x: (-x[1],
                                                                                                              x[0]))),
            "sources": len(found), "said": COUNTS_SAID}


def _evidence(doc, sids, got) -> Dict[str, Any]:
    want = set(sids)
    spans = doc.get("spans") or {}
    claims = []
    for cid, c in sorted((doc.get("claims") or {}).items()):
        if not isinstance(c, dict):
            continue
        links = [x for x in (doc.get("links") or {}).values() if isinstance(x, dict) and x.get("claim_id") == cid
                 and (spans.get(x.get("span_id")) or {}).get("source_id") in want]
        if not links:
            continue
        claims.append({"claim_id": cid, "text": c.get("text"), "kind": c.get("kind"),
                       "evidence_type": c.get("evidence_type"), "verification": copy.deepcopy(c.get("verification")),
                       "links": [{"span_id": x["span_id"], "relation": x.get("relation"),
                                  "source_id": spans[x["span_id"]]["source_id"]} for x in links]})
    levels = []
    for e in got["enquiries"]:
        for it in (e.get("answer") or {}).get("verified") or []:
            if it.get("source_id") in want:
                levels.append({"source_id": it["source_id"], "from": e["id"], "levels": it.get("words") or []})
    return {"claims": claims, "source_levels": levels,
            "said": "each claim with its verification levels as recorded (not assessed where none was made)"}


def _translation() -> List[Dict[str, Any]]:
    return [{"section": s, "said": TRANSLATION_SAID, "assessment": "none made: no provider for it is admitted"}
            for s in TRANSLATION_SECTIONS]


def _records(got, scope) -> Dict[str, Any]:
    return {"enquiries": [{"id": e["id"], "retrieval_id": e.get("retrieval_id"), "mode": e.get("mode"),
                           "created_at": e.get("created_at")} for e in got["enquiries"]],
            "reviews": [{"id": r["id"], "version": v["version"], "protocol_digest": v.get("protocol_digest"),
                         "retrievals": [x.get("id") for x in v.get("retrievals") or []]} for r, v in got["reviews"]],
            "collections": [{"id": c["id"], "name": c["name"], "versions": len(c.get("versions") or [])}
                            for c in got["collections"]],
            "run_ids": [r["id"] for r in got["runs"]], "scope": scope}


def _cutoff(doc, got) -> str:
    rets = doc.get("retrievals") or {}
    cut = [str((rets.get(e.get("retrieval_id")) or {}).get("evidence_cutoff") or "") for e in got["enquiries"]]
    cut += [str(x.get("evidence_cutoff") or "") for _r, v in got["reviews"] for x in v.get("retrievals") or []]
    cut = [c for c in cut if c]
    if cut:
        return max(cut)
    return "no retrieval: the records were entered or uploaded by the person"


def _suggest(drafter, found, ev) -> Dict[str, Any]:
    if drafter is None:
        return {"state": "not_asked", "said": NO_SUGGESTIONS, "suggestions": []}
    got = drafter([f["title"] for f in found if f["title"]][:40], [c["text"] for c in ev["claims"]][:40]) or {}
    sb = str(got.get("served_by") or "")
    if not sb or got.get("floor") is not False:
        return {"state": "floor", "said": NO_SUGGESTIONS, "suggestions": []}
    if got.get("is_external"):
        return {"state": "not_native", "said": NOT_NATIVE.format(sb=sb), "suggestions": []}
    text = str(got.get("text") or "").strip()
    s = hazard.screen([text], "model_draft")
    if s["outcome"] != "not_refused":
        return {"state": s["outcome"], "said": s["said"], "suggestions": []}
    lines = [ln.strip(" -*\t") for ln in text.splitlines() if ln.strip(" -*\t")][:12]
    return {"state": "composed", "served_by": sb, "said": SUGGESTIONS_SAID.format(sb=sb), "suggestions": lines}


def _texts(parts: Dict[str, Any]) -> List[str]:
    """Every string a dossier's parts carry (what the screen reads)."""
    out: List[str] = []

    def walk(x):
        if isinstance(x, str):
            out.append(x)
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(parts)
    return out


def assemble(owner_id, scope, doc, dtype: Dict[str, Any], inp, drafter=None) -> Dict[str, Any]:
    got = _gather(owner_id, scope, doc, inp)
    found = _foundations(doc, got["source_ids"])
    ev = _evidence(doc, got["source_ids"], got)
    parts = {"executive_summary": _summary(doc, got), "foundations": found, "landscape": _landscape(found),
             "evidence": ev, "mathematics_and_computation": {"run_ids": [r["id"] for r in got["runs"]],
                                                            "said": "the computations' run ids only"},
             "rd_opportunities": {"state": "pending"}, "translation": _translation(),
             "records": _records(got, scope)}
    screen = hazard.screen(_texts(parts), "dossier")
    if screen["outcome"] == "held":
        raise Refused(hazard.NOT_CONFIGURED)
    if screen["outcome"] == "refused":
        raise Refused(screen["said"])
    parts["rd_opportunities"] = _suggest(drafter, found, ev)
    return {"parts": parts, "source_ids": got["source_ids"], "evidence_cutoff": _cutoff(doc, got),
            "what_this_is": WHAT_THIS_IS.format(n=len(got["source_ids"])), "screen": screen["said"]}


def _digest(v: Dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps({k: v[k] for k in ("parts", "source_ids", "evidence_cutoff")}, sort_keys=True,
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


def make(owner_id, vsb_id, dtype_id: str, inputs: Dict[str, Any], *, title: str = "",
         drafter: Optional[Callable] = None) -> Dict[str, Any]:
    dtype = _type(dtype_id)
    inp = _inputs(inputs)
    scope = evidence.check_scope(owner_id, vsb_id)
    doc = evidence.read(owner_id)
    built = assemble(owner_id, scope, doc, dtype, inp, drafter)
    did = f"dos-{uuid.uuid4().hex[:16]}"
    at = evidence._now()
    v = {"version": 1, "made_at": at, **built}
    v["digest"] = _digest(v)

    def put(d):
        d.setdefault("dossiers", {})
        d["dossiers"][did] = {"id": did, "vsb_id": scope, "kind": KIND, "type": dtype["id"], "type_name": dtype["name"],
                              "title": (title or "").strip()[:200] or f"{dtype['name']} dossier",
                              "inputs": inp, "versions": [v], "created_at": at, "updated_at": at}
        return copy.deepcopy(d["dossiers"][did])
    return evidence.mutate(owner_id, put)


def remake(owner_id, vsb_id, dossier_id: str, *, drafter: Optional[Callable] = None) -> Dict[str, Any]:
    """A new version drawn from the same inputs' records as they are now; the versions before stay as they were."""
    rec = get(owner_id, vsb_id if vsb_id is not None else evidence.ANY, dossier_id)
    scope = rec.get("vsb_id")
    built = assemble(owner_id, scope, evidence.read(owner_id), _type(rec["type"]), rec["inputs"], drafter)

    def put(d):
        r = d["dossiers"][dossier_id]
        v = {"version": len(r["versions"]) + 1, "made_at": evidence._now(), **built}
        v["digest"] = _digest(v)
        r["versions"].append(v)
        r["updated_at"] = v["made_at"]
        return copy.deepcopy(r)
    return evidence.mutate(owner_id, put)


# ── G63 (FU-2765, P10.17 clause 4): a dossier watched by the Observatory; a run PROPOSES a new version ─────────────
_DUP = re.compile(r"dup-[0-9a-f]{16}")
PROPOSAL_SAID = ("a new version drawn from the same inputs as they are now differs from version {v}; it is made only "
                 "if you accept it (the versions before stay as they were)")
UNCHANGED_SAID = "drawn from the same inputs as they are now, the dossier is unchanged: no new version is proposed"
MOVED_SAID = ("the records changed again after this proposal was made: run the topic again for a proposal drawn from "
              "them as they are now")


def _drawn(built: Dict[str, Any]) -> str:
    """What a new version would hold, as a digest: its parts (the R&D suggestions aside, which a model composes and a
    run never asks for), its sources and its evidence cutoff."""
    parts = {k: v for k, v in built["parts"].items() if k != "rd_opportunities"}
    return hashlib.sha256(json.dumps({"parts": parts, "source_ids": built["source_ids"],
                                      "evidence_cutoff": built["evidence_cutoff"]}, sort_keys=True,
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


def propose(owner_id, vsb_id, dossier_id: str, *, topic_id: str) -> Dict[str, Any]:
    """An Observatory run's proposal for a watched dossier: the dossier assembled again from the same inputs as they
    are now (nothing searched or fetched; no model asked) and compared with its latest version. When it differs, an
    open proposal is kept on the dossier; nothing in any version changes."""
    rec = get(owner_id, vsb_id, dossier_id)
    built = assemble(owner_id, rec["vsb_id"], evidence.read(owner_id), _type(rec["type"]), rec["inputs"], None)
    latest = rec["versions"][-1]
    drawn = _drawn(built)
    if drawn == _drawn(latest):
        return {"dossier": dossier_id, "proposal_id": None, "state": "unchanged", "said": UNCHANGED_SAID}
    pid = f"dup-{uuid.uuid4().hex[:16]}"

    def put(d):
        r = d["dossiers"][dossier_id]
        prop = {"id": pid, "on_version": latest["version"], "drawn": drawn, "topic": topic_id, "at": evidence._now(),
                "state": "proposed", "said": PROPOSAL_SAID.format(v=latest["version"]),
                "sources_then": len(built["source_ids"]), "sources_before": len(latest["source_ids"])}
        r.setdefault("proposals", {})[pid] = prop
        return copy.deepcopy(prop)
    prop = evidence.mutate(owner_id, put)
    return {"dossier": dossier_id, "proposal_id": pid, "state": "proposed", "said": prop["said"]}


def _open_proposal(rec: Dict[str, Any], proposal_id: str) -> Dict[str, Any]:
    if not isinstance(proposal_id, str) or not _DUP.fullmatch(proposal_id):
        raise Refused("no proposal of that id")
    prop = (rec.get("proposals") or {}).get(proposal_id)
    if not isinstance(prop, dict) or prop.get("state") != "proposed":
        raise Refused("no open proposal of that id")
    if prop.get("on_version") != len(rec["versions"]):
        raise Refused("the dossier has a newer version than the proposal was made on")
    return prop


def accept_proposal(owner_id, vsb_id, dossier_id: str, proposal_id: str) -> Dict[str, Any]:
    """The person accepts the proposal: remake() appends the new version, drawn from the inputs as they are now, and
    only when they are still what the proposal drew (else it is refused, nothing made). Earlier versions are kept."""
    rec = get(owner_id, vsb_id, dossier_id)
    prop = _open_proposal(rec, proposal_id)
    built = assemble(owner_id, rec["vsb_id"], evidence.read(owner_id), _type(rec["type"]), rec["inputs"], None)
    if _drawn(built) != prop["drawn"]:
        raise Refused(MOVED_SAID)
    out = remake(owner_id, vsb_id, dossier_id)

    def put(d):
        p = d["dossiers"][dossier_id]["proposals"][proposal_id]
        p.update(state="accepted", accepted_at=evidence._now(), version=len(d["dossiers"][dossier_id]["versions"]))
        return copy.deepcopy(p)
    p = evidence.mutate(owner_id, put)
    return {"proposal": proposal_id, "state": "accepted", "version": p["version"],
            "said": f"accepted: version {p['version']} was made; versions 1 to {p['version'] - 1} stay as they were",
            "versions": len(out["versions"])}


def dismiss_proposal(owner_id, vsb_id, dossier_id: str, proposal_id: str) -> Dict[str, Any]:
    """The person dismisses the proposal: marked dismissed; no version is made or changed."""
    rec = get(owner_id, vsb_id, dossier_id)
    _open_proposal(rec, proposal_id)

    def put(d):
        p = d["dossiers"][dossier_id]["proposals"][proposal_id]
        p.update(state="dismissed", dismissed_at=evidence._now())
        return copy.deepcopy(p)
    evidence.mutate(owner_id, put)
    return {"proposal": proposal_id, "state": "dismissed", "version": len(rec["versions"]),
            "said": "dismissed; the dossier is unchanged"}


def get(owner_id, vsb_id, dossier_id: str) -> Dict[str, Any]:
    """One of the caller's dossiers (evidence.ANY: in any of their scopes); another's answered as unknown. A version
    whose parts no longer match its digest is refused (a dossier is never edited in place)."""
    scope = evidence.check_scope(owner_id, vsb_id)
    if not isinstance(dossier_id, str) or not _DOS.fullmatch(dossier_id):
        raise evidence.Unknown("dossier")
    rec = (evidence.read(owner_id).get("dossiers") or {}).get(dossier_id)
    if not isinstance(rec, dict) or (scope is not evidence.ANY and rec.get("vsb_id") != scope):
        raise evidence.Unknown("dossier")
    for v in rec.get("versions") or []:
        if _digest(v) != v.get("digest"):
            raise Refused(f"version {v.get('version')} was changed after it was made: it is not shown")
    out = copy.deepcopy(rec)
    out["source_ids"] = out["versions"][-1]["source_ids"] if out.get("versions") else []
    return out


def list_dossiers(owner_id, vsb_id) -> List[Dict[str, Any]]:
    scope = evidence.check_scope(owner_id, vsb_id)
    out = []
    for d in (evidence.read(owner_id).get("dossiers") or {}).values():
        if isinstance(d, dict) and (scope is evidence.ANY or d.get("vsb_id") == scope):
            out.append({"id": d["id"], "title": d.get("title"), "type": d.get("type"),
                        "versions": len(d.get("versions") or []), "updated_at": d.get("updated_at")})
    return sorted(out, key=lambda x: str(x["updated_at"]), reverse=True)
