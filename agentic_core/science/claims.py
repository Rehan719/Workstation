"""W2303 (merged round SC02, P10.4 clauses 1-5) - A CLAIM IS A RECORD WITH FOUR SEPARATE DIMENSIONS, each "not_assessed"
until assessed, and every link from a claim to evidence is typed, dated and says who or what made it. No confidence,
quality, truth or aggregate figure exists here, and none can be written: a key outside a record's declared set is
refused at the write, by name.

Kept in the owner's evidence file (agentic_core/science/evidence.py: its "claims" and "links" maps), under the same rules:
every function takes (owner_id, vsb_id); a claim, a span and a link are reached only in the caller's own file and in the
scope they were made in, so a span or claim of another person, or of another of the caller's entities, is answered as an
unknown id; the erasure of a person's file takes their claims and links with it.

A CLAIM: id, text, origin (person, carrying the account id of who made it and nothing else of them | model_draft, with
served_by | extracted, with the span it was taken from), kind (KINDS), and the four dimensions, kept apart:
  evidence_type        a word of EVIDENCE_TYPES: a description of what the evidence is, not a rank (no field orders
                       them), "not_assessed" until a person says;
  verification         levels A to G (VERIFICATION_LEVELS), each {value, at, basis} or "not_assessed": filled only by
                       the verification check (W2308), never given at a write;
  interpretation       "not_assessed", then a list of [{by: the account id, words, at}]: a person's own words, never
                       composed (evidence.model_fed_writers holds that no module reaching a model writes one);
  engineering_maturity only on a technology statement: a word of the capability census's canonical nature vocabulary
                       (scripts/capability_census.py NATURE) or "not_assessed"; absent on every other kind. The
                       claim's read says what the word means (ENGINEERING_MATURITY_SAID): not a readiness level.
An evidence type or a maturity given at the write is the person's: a model's draft or an extracted claim starts
not_assessed. Each later change appends a version ({at, changed_fields, by: the account that made it, before}). A null or negative finding is a kind like any other
and no reader filters a kind out (list_claims takes no filter).

A LINK: id, claim_id, span_id (required: a link without a span is refused), relation (RELATIONS), made_by {kind:
person (account) | check (name) | model (served_by)}, at; a link a model made carries automated: true, and says so.
"""
from __future__ import annotations

import copy
from typing import Any, Dict, Optional

from agentic_core.science import evidence as ev

KINDS = ("finding", "null_or_negative_finding", "method_statement", "hypothesis", "background", "technology_statement")
TECHNOLOGY = "technology_statement"
#  a description of what the evidence is, in alphabetical order: no field ranks or orders them
EVIDENCE_TYPES = {
    "computational": "a computation, simulation or model run",
    "expert_statement": "a statement of an expert's view",
    "none": "no evidence is named for it",
    "not_assessed": "not assessed yet",
    "observational": "an observational study",
    "preprint": "a preprint, not yet peer reviewed",
    "randomised_trial": "a randomised trial",
    "review": "a review of other studies",
}
VERIFICATION_LEVELS = {"A": "identity", "B": "bibliographic accuracy", "C": "availability", "D": "source fidelity",
                       "E": "claim support", "F": "applicability", "G": "current validity"}
#  the capability census's canonical nature words (W2000, scripts/capability_census.py NATURE; test_w2303_ holds them
#  equal), with "not_assessed" until a person assesses one
ENGINEERING_MATURITY = ("real", "modelled", "narrative", "simulated", "not_assessed")
#  SC02 review 2 - what each word says of a technology statement, served beside it: the census's words say what kind of
#  thing a capability is, so read as a maturity they would be taken for a readiness scale they are not
ENGINEERING_MATURITY_SAID = {
    "real": "what the statement describes is built and runs (the census's word for a capability that runs its engine)",
    "modelled": "what the statement describes exists as a model or a design, not built to run",
    "narrative": "what the statement describes exists only as a description in words",
    "simulated": "what the statement describes runs only in a simulation",
    "not_assessed": "not assessed yet",
}
MATURITY_NOT_A_LEVEL = ("These are the capability census's words for what kind of thing a capability is: not a "
                        "technology readiness level, and no order ranks them.")
RELATIONS = ("supports", "partly_supports", "contradicts", "qualifies", "context", "cites_only")
ORIGIN_KINDS = ("person", "model_draft", "extracted")
MADE_BY_KINDS = ("person", "check", "model")
NOT_ASSESSED = "not_assessed"
CLAIM_KEYS = frozenset(("text", "origin", "kind", "evidence_type", "engineering_maturity"))
LINK_KEYS = frozenset(("claim_id", "span_id", "relation", "made_by"))
ASSESSABLE = ("evidence_type", "engineering_maturity")
#  SC02 review 2 - "each dimension with who said it" was not true (an assessed word kept no one's account): each later
#  change now names the account that made it, and the sentence says where each dimension's sayer is read
NOTHING_CHECKED = ("A claim as it was recorded, with where it came from. Its evidence type and engineering maturity are a "
                   "person's words (the claim's origin, or the version that changed them, names the account), its "
                   "interpretations are people's own words with their account ids, and its verification is the "
                   "verification check's; each reads not_assessed until it is assessed. Nothing here says the claim is "
                   "right.")


def _origin(given, doc, vsb_id, owner_id) -> Dict[str, Any]:
    if not isinstance(given, dict) or given.get("kind") not in ORIGIN_KINDS:
        raise ev.Refused("bad_origin", f"a claim's origin.kind is one of {', '.join(ORIGIN_KINDS)}")
    kind = given["kind"]
    if kind == "person":
        ev.only_keys(given, ("kind",), "a person's claim's origin")
        return {"kind": "person", "account": owner_id}
    if kind == "model_draft":
        ev.only_keys(given, ("kind", "served_by"), "a model's draft's origin")
        if not (isinstance(given.get("served_by"), str) and given["served_by"].strip()):
            raise ev.Refused("bad_origin", "a model's draft names what served it (served_by)")
        return {"kind": "model_draft", "served_by": given["served_by"].strip()}
    ev.only_keys(given, ("kind", "span_id"), "an extracted claim's origin")
    span = ev.find(doc, "span", given.get("span_id"), vsb_id)
    return {"kind": "extracted", "span_id": span["id"]}


def _maturity(kind: str, given) -> Optional[str]:
    if kind != TECHNOLOGY:
        if given is not None:
            raise ev.Refused("maturity_refused", "engineering_maturity is said only of a technology statement")
        return None
    word = NOT_ASSESSED if given is None else given
    if word not in ENGINEERING_MATURITY:
        raise ev.Refused("bad_maturity", f"engineering_maturity is one of {', '.join(ENGINEERING_MATURITY)}")
    return word


def add_claim(owner_id: Optional[str], vsb_id: Optional[str], record: Dict[str, Any]) -> Dict[str, Any]:
    """A claim, its four dimensions not_assessed unless a person gave evidence_type or a maturity word."""
    ev.only_keys(record, CLAIM_KEYS, "a claim")
    text = record.get("text")
    if not isinstance(text, str) or not text.strip():
        raise ev.Refused("no_text", "a claim is a sentence")
    kind = record.get("kind")
    if kind not in KINDS:
        raise ev.Refused("bad_kind", f"a claim's kind is one of {', '.join(KINDS)}")
    etype = record.get("evidence_type", NOT_ASSESSED)
    if etype not in EVIDENCE_TYPES:
        raise ev.Refused("bad_evidence_type", f"evidence_type is one of {', '.join(EVIDENCE_TYPES)}")
    maturity = _maturity(kind, record.get("engineering_maturity"))
    #  SC02 review 2 - an evidence type or a maturity given at the write is the person's word: a model's draft or an
    #  extracted claim starts not_assessed, and a person assesses it (assess)
    given = [k for k in ASSESSABLE if record.get(k) not in (None, NOT_ASSESSED)]
    origin = record.get("origin")
    if given and not (isinstance(origin, dict) and origin.get("kind") == "person"):
        raise ev.Refused("not_a_persons_word", f"a claim's {', '.join(given)} is a person's word: a model's draft or an "
                                               "extracted claim starts not_assessed, and a person assesses it")
    vsb_id = ev.check_scope(owner_id, vsb_id)

    def change(doc):
        cid = ev.new_id("claim")
        claim = {"id": cid, "vsb_id": vsb_id, "text": text.strip(), "origin": _origin(record.get("origin"), doc,
                                                                                      vsb_id, doc.get("owner_id")),
                 "kind": kind, "evidence_type": etype,
                 "verification": {lvl: NOT_ASSESSED for lvl in VERIFICATION_LEVELS},
                 "interpretation": NOT_ASSESSED, "versions": [], "created_at": ev._now()}
        if maturity is not None:
            claim["engineering_maturity"] = maturity
        doc["claims"][cid] = claim
        return copy.deepcopy(claim)
    return ev.mutate(owner_id, change)


def _versioned(claim: Dict[str, Any], field: str, value, by: Optional[str]) -> None:
    """The change kept as a version, with the account that made it (SC02 review 2)."""
    claim.setdefault("versions", []).append({"at": ev._now(), "changed_fields": [field], "by": by,
                                             "before": {field: copy.deepcopy(claim.get(field))}})
    claim[field] = value


def assess(owner_id: Optional[str], vsb_id: Optional[str], claim_id: str, dimension: str, word: str) -> Dict[str, Any]:
    """A person's word for evidence_type, or for a technology statement's engineering_maturity (versioned)."""
    if dimension not in ASSESSABLE:
        raise ev.Refused("not_assessable", f"only {', '.join(ASSESSABLE)} are assessed here; verification is the "
                                           "verification check's, and an interpretation is added in a person's words")
    vsb_id = ev.check_scope(owner_id, vsb_id)

    def change(doc):
        claim = ev.find(doc, "claim", claim_id, vsb_id)
        if dimension == "evidence_type":
            if word not in EVIDENCE_TYPES:
                raise ev.Refused("bad_evidence_type", f"evidence_type is one of {', '.join(EVIDENCE_TYPES)}")
            value = word
        else:
            value = _maturity(claim.get("kind"), word)
        _versioned(claim, dimension, value, doc.get("owner_id"))
        return copy.deepcopy(claim)
    return ev.mutate(owner_id, change)


def add_interpretation(owner_id: Optional[str], vsb_id: Optional[str], claim_id: str, words: str) -> Dict[str, Any]:
    """A person's own words on a claim, kept with their account id: never composed."""
    if not isinstance(words, str) or not words.strip():
        raise ev.Refused("no_words", "an interpretation is a person's own words")
    vsb_id = ev.check_scope(owner_id, vsb_id)

    def change(doc):
        claim = ev.find(doc, "claim", claim_id, vsb_id)
        now = claim.get("interpretation")
        kept = list(now) if isinstance(now, list) else []
        _versioned(claim, "interpretation", kept + [{"by": doc.get("owner_id"), "words": words.strip(),
                                                      "at": ev._now()}], doc.get("owner_id"))
        return copy.deepcopy(claim)
    return ev.mutate(owner_id, change)


def _made_by(given, owner_id) -> Dict[str, Any]:
    if not isinstance(given, dict) or given.get("kind") not in MADE_BY_KINDS:
        raise ev.Refused("bad_made_by", f"a link's made_by.kind is one of {', '.join(MADE_BY_KINDS)}")
    kind = given["kind"]
    if kind == "person":
        ev.only_keys(given, ("kind",), "a person's link's made_by")
        return {"kind": "person", "account": owner_id}
    field = "name" if kind == "check" else "served_by"
    ev.only_keys(given, ("kind", field), f"a {kind}'s link's made_by")
    if not (isinstance(given.get(field), str) and given[field].strip()):
        raise ev.Refused("bad_made_by", f"a link made by a {kind} names it ({field})")
    return {"kind": kind, field: given[field].strip()}


def add_link(owner_id: Optional[str], vsb_id: Optional[str], record: Dict[str, Any]) -> Dict[str, Any]:
    """A typed, dated link from one of the caller's claims to one of their spans, in the same scope."""
    ev.only_keys(record, LINK_KEYS, "a link")
    if not record.get("span_id"):
        raise ev.Refused("no_span", "a link from a claim to evidence names the span it rests on (span_id)")
    if record.get("relation") not in RELATIONS:
        raise ev.Refused("bad_relation", f"a link's relation is one of {', '.join(RELATIONS)}")
    vsb_id = ev.check_scope(owner_id, vsb_id)

    def change(doc):
        claim = ev.find(doc, "claim", record.get("claim_id"), vsb_id)
        span = ev.find(doc, "span", record["span_id"], vsb_id)
        made_by = _made_by(record.get("made_by"), doc.get("owner_id"))
        lid = ev.new_id("link")
        link = {"id": lid, "claim_id": claim["id"], "span_id": span["id"], "vsb_id": vsb_id,
                "relation": record["relation"], "made_by": made_by, "at": ev._now()}
        if made_by["kind"] == "model":
            link["automated"] = True
            link["automated_said"] = (f"made by a model ({made_by['served_by']}), automated: no person made or "
                                      "checked this link")
        doc["links"][lid] = link
        return copy.deepcopy(link)
    return ev.mutate(owner_id, change)


def _with_links(claim: Dict[str, Any], doc: Dict[str, Any]) -> Dict[str, Any]:
    links = sorted((dict(x) for x in doc["links"].values() if isinstance(x, dict) and x.get("claim_id") == claim["id"]),
                   key=lambda x: (str(x.get("at")), str(x.get("id"))))
    for x in links:
        span = doc["spans"].get(x.get("span_id"))
        x["span"] = copy.deepcopy(span) if isinstance(span, dict) else None
    out = {"claim": claim, "links": links, "what_this_is": NOTHING_CHECKED}
    if claim.get("engineering_maturity") in ENGINEERING_MATURITY_SAID:
        out["engineering_maturity_means"] = (ENGINEERING_MATURITY_SAID[claim["engineering_maturity"]] + ". " +
                                             MATURITY_NOT_A_LEVEL)
    return out


def get_claim(owner_id: Optional[str], vsb_id, claim_id: str, admin: bool = False) -> Dict[str, Any]:
    """The claim with its links, each with its span as kept (its text only where the source's rights allowed it)."""
    vsb_id = ev.check_scope(owner_id, vsb_id)
    if vsb_id is ev.ANY:
        claim, doc = ev.get_with_file(owner_id, "claim", claim_id, admin)
        return _with_links(claim, doc)
    doc = ev.read(owner_id)
    return _with_links(copy.deepcopy(ev.find(doc, "claim", claim_id, vsb_id)), doc)


def list_claims(owner_id: Optional[str], vsb_id) -> list:
    """Every claim of the caller's in the scope (ANY: all of theirs), oldest first: no kind is filtered out."""
    vsb_id = ev.check_scope(owner_id, vsb_id)
    doc = ev.read(owner_id)
    return sorted((copy.deepcopy(c) for c in doc["claims"].values()
                   if isinstance(c, dict) and (vsb_id is ev.ANY or c.get("vsb_id") == vsb_id)),
                  key=lambda c: (str(c.get("created_at")), str(c.get("id"))))
