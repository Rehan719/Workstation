"""W2327 (SC15, P10.24 clause 1; merged round G40) - GENESIS READS EVIDENCE, NOT A MODEL'S "LATEST".

Genesis's stage 3 (Innovate & Research) may be given ONE enquiry (enq-) or dossier (dos-) id of the founder's own.
read() answers what the stage shows beside its text: the verified list (each reference with the words of the levels it
was verified to), the cited sentences (each with the held spans it cites) and the evidence cutoff. Without an id the
stage keeps P10.1's label (genesis.research_basis: no retrieval, no evidence cutoff).

ISOLATION (the round's rule). The record is read in ONE scope only, through the Science store's own rule
(evidence.check_scope: the founder's own records with no entity, or one entity of theirs, read at each call through
api/vsb.entity_for_caller): never evidence.ANY, never another person's file, never another entity's records. An id
that names nothing, another person's record or a record of another scope is ONE answer (evidence.Unknown: the route's
404, byte-identical). A person's private library is never read: a dossier drawn from library sources or collections
(src-, col-) is refused by name, and an enquiry's library matches are not carried.

NO VSB FROM A SCIENCE RUN. Only an enquiry or a dossier is read; a run id (run-) or another Science record's is refused
by its shape before anything is read (any other string is the unknown id's one answer); nothing here creates, establishes or writes anything (a guard reads this module's imports). Every
text it hands back passes the hazardous-research screen first (G05), which FAILS CLOSED: while it is not configured
nothing is read for the stage. Nothing here composes or decides: the words are the records' own."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from agentic_core.science import evidence, hazard

_ENQ = re.compile(r"enq-[0-9a-f]{16}")
_DOS = re.compile(r"dos-[0-9a-f]{16}")
_OTHER = re.compile(r"(?:run|rev|src|spn|clm|lnk|ret|col|nte|top)-[0-9a-f]{16}")
NOT_A_RECORD = ("Genesis reads an enquiry (enq-) or a dossier (dos-) of your own, never a run or any other record: a "
                "Science run never makes an entity")
LIBRARY_NOT_READ = ("this dossier draws on your private library (its sources or collections), which Genesis never "
                    "reads: make one from enquiries and reviews to give to Genesis")
READ_SAID = ("read with your {kind} {id}: {n} verified reference(s) and {m} cited sentence(s), evidence cutoff "
             "{cutoff}; the stage's own text is composed beside them and is not itself verified")


class Refused(ValueError):
    pass


def _levels_said(levels: Any) -> List[str]:
    return [str(x.get("said")) for x in levels or [] if isinstance(x, dict) and x.get("said")]


def _from_enquiry(owner_id: Optional[str], scope, eid: str) -> Dict[str, Any]:
    from agentic_core.science import enquiry
    rec = enquiry.get(owner_id, scope, eid)
    ans = rec.get("answer") or {}
    verified = [{"source_id": v.get("source_id"), "title": v.get("title"), "ids": v.get("ids") or {},
                 "levels": _levels_said(v.get("levels"))}
                for v in ans.get("verified") or []]
    cited = [{"sentence": s.get("sentence"), "cites": list(s.get("cites") or [])}
             for s in (ans.get("synthesis") or {}).get("sentences") or []]
    rets = evidence.read(owner_id).get("retrievals") or {}
    cutoff = (rets.get(rec.get("retrieval_id")) or {}).get("evidence_cutoff") or \
        "not stated: the enquiry's retrieval names no cutoff"
    return {"kind": "enquiry", "id": eid, "question": rec.get("question"), "verified": verified,
            "cited_sentences": cited, "evidence_cutoff": str(cutoff)}


def _from_dossier(owner_id: Optional[str], scope, did: str) -> Dict[str, Any]:
    from agentic_core.science import dossier
    rec = dossier.get(owner_id, scope, did)
    inp = rec.get("inputs") or {}
    if any(inp.get(k) for k in ("source_ids", "collection_ids")):
        raise Refused(LIBRARY_NOT_READ)
    v = (rec.get("versions") or [{}])[-1]
    parts = v.get("parts") or {}
    words: Dict[str, List[str]] = {}
    for x in (parts.get("evidence") or {}).get("source_levels") or []:
        words.setdefault(str(x.get("source_id")), []).extend(str(w) for w in x.get("levels") or [])
    verified = [{"source_id": f.get("source_id"), "title": f.get("title"), "ids": f.get("ids") or {},
                 "levels": words.get(str(f.get("source_id")), [])} for f in parts.get("foundations") or []
                if isinstance(f, dict)]
    cited = [{"sentence": s.get("sentence"), "cites": list(s.get("cites") or [])}
             for s in (parts.get("executive_summary") or {}).get("sentences") or []]
    return {"kind": "dossier", "id": did, "title": rec.get("title"), "version": v.get("version"),
            "verified": verified, "cited_sentences": cited, "evidence_cutoff": str(v.get("evidence_cutoff") or "")}


def _texts(got: Dict[str, Any]) -> List[str]:
    out = [str(got.get("question") or got.get("title") or "")]
    out += [str(x.get("title") or "") for x in got["verified"]]
    out += [w for x in got["verified"] for w in x["levels"]]
    out += [str(s.get("sentence") or "") for s in got["cited_sentences"]]
    return [t for t in out if t.strip()]


def read(owner_id: Optional[str], vsb_id: Optional[str], evidence_id: Any) -> Dict[str, Any]:
    """The verified list, the cited sentences and the evidence cutoff of ONE enquiry or dossier of the caller's, in
    ONE scope (vsb_id None: their own records with no entity). Raises evidence.Unknown (404) for an id this caller
    cannot reach in that scope, Refused (422) for a run or another shape and for a dossier drawn from the library, and
    Refused with hazard.NOT_CONFIGURED while the screen is not configured."""
    if isinstance(evidence_id, str) and _OTHER.fullmatch(evidence_id):
        raise Refused(NOT_A_RECORD)                      # by its shape alone (a run, a review...): never read
    if not isinstance(evidence_id, str) or not (_ENQ.fullmatch(evidence_id) or _DOS.fullmatch(evidence_id)):
        raise evidence.Unknown("record")                 # any other id: the one answer an unknown id has
    if vsb_id is evidence.ANY:
        raise Refused("Genesis reads in one scope only")
    scope = evidence.check_scope(owner_id, vsb_id)       # another person's entity: Unknown, as an unknown id
    got = (_from_enquiry if evidence_id.startswith("enq-") else _from_dossier)(owner_id, scope, evidence_id)
    s = hazard.screen(_texts(got), "genesis_evidence")
    if s["outcome"] == "held":
        raise Refused(hazard.NOT_CONFIGURED)
    if s["outcome"] != "not_refused":
        raise Refused(s["said"])
    got["scope"] = scope
    got["said"] = READ_SAID.format(kind=got["kind"], id=evidence_id, n=len(got["verified"]),
                                   m=len(got["cited_sentences"]), cutoff=got["evidence_cutoff"])
    return got


def prompt_block(got: Dict[str, Any], most: int = 1200) -> str:
    """The cited sentences as the stage's EVIDENCE block (the records' own words, cut at MOST characters)."""
    lines = [f"EVIDENCE (the founder's {got['kind']} {got['id']}; evidence cutoff {got['evidence_cutoff']}; cite only "
             f"these):"]
    lines += [f"- {s['sentence']}" for s in got["cited_sentences"]]
    lines += [f"- reference: {v['title']}" for v in got["verified"] if v.get("title")]
    return "\n".join(lines)[:most]
