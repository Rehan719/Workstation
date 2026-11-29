"""
Law Domain API — Legal document analysis and generation.

  POST /api/v1/law/analyse       — analyse a contract or legal document (AI)
  POST /api/v1/law/generate      — generate a legal document from a template
  GET  /api/v1/law/templates     — list available legal document templates
"""
from __future__ import annotations

import json as _json
import pathlib as _pathlib
import time
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException

from agentic_core.auth.core import get_current_user, require_admin
from pydantic import BaseModel

import functools

from agentic_core.api._ai_provenance import ai_text as _ai_text, person_said, disclaimer_for
from agentic_core.api._ai_provenance import MATERIAL_SLOT      # W680 - a person's material travels as marked data

#  W637 (FU-597) — this router's domain, bound once. Every ai_text call below carries it, so the native floor
#  prints the real domain instead of "the request named no domain".
ai_text = functools.partial(_ai_text, domain="law")
DOCUMENT_LIMIT = 8000          # how much of a pasted document is handed over; the rest is SAID to be unread

router = APIRouter(prefix="/api/v1/law", tags=["law"])

#  W627 (FU-536) - the floor's disclaimer says what the floor did, which was no legal research at all
_FLOOR_LAW = ("Composed by the native floor, not by a model: NO legal research or analysis was performed, no law "
              "was looked up, and the 'Relevant Law' and 'Conclusion' headings hold terms from your question. "
              "It is not legal advice - consult a qualified solicitor.")

_TEMPLATES = [
    {"id": "nda", "name": "Non-Disclosure Agreement", "category": "Contracts", "jurisdiction": "England & Wales"},
    {"id": "employment_contract", "name": "Employment Contract", "category": "Employment", "jurisdiction": "England & Wales"},
    {"id": "service_agreement", "name": "Service Level Agreement", "category": "Contracts", "jurisdiction": "England & Wales"},
    {"id": "partnership_deed", "name": "Partnership Deed", "category": "Governance", "jurisdiction": "England & Wales"},
    {"id": "privacy_policy", "name": "Privacy Policy (GDPR)", "category": "Compliance", "jurisdiction": "UK GDPR"},
    {"id": "terms_of_service", "name": "Terms of Service", "category": "Compliance", "jurisdiction": "England & Wales"},
    {"id": "ip_assignment", "name": "IP Assignment Agreement", "category": "Intellectual Property", "jurisdiction": "England & Wales"},
    {"id": "et1_claim", "name": "Employment Tribunal ET1 Claim", "category": "Litigation", "jurisdiction": "England & Wales"},
    {"id": "cease_desist", "name": "Cease and Desist Letter", "category": "Litigation", "jurisdiction": "England & Wales"},
    {"id": "data_processing_agreement", "name": "Data Processing Agreement", "category": "Compliance", "jurisdiction": "UK GDPR"},
]

_TEMPLATE_PROMPTS: dict[str, str] = {
    "nda": (
        "Draft a legally sound Non-Disclosure Agreement (NDA) under English law. "
        "Include: parties, recitals, definition of confidential information, obligations, "
        "permitted disclosures, duration (a field the parties fill), remedies, governing law (England & Wales), "
        "and signature blocks. Mark all customisable fields with [SQUARE BRACKETS]."
    ),
    "employment_contract": (
        "Draft an employment contract under English law. "
        "Include: job title, remuneration, hours, holiday entitlement (leave the figure as a field and say "
        "the current statutory minimum must be checked at the official source), "
        "notice periods, IP ownership, restrictive covenants, disciplinary procedure reference, "
        "and governing law. Mark all customisable fields with [SQUARE BRACKETS]."
    ),
    "service_agreement": (
        "Draft a Service Level Agreement (SLA) under English law. "
        "Include: services scope, service levels (uptime, response times), "
        "payment terms, IP ownership, liability cap, termination provisions, "
        "and dispute resolution. Mark customisable fields with [SQUARE BRACKETS]."
    ),
    "privacy_policy": (
        "Draft a Privacy Policy for a UK-based digital service that addresses the UK GDPR's notice "
        "requirements; do not describe the draft as compliant. "
        "Include: data controller details, legal basis for processing, data categories collected, "
        "retention periods, data subject rights (access, erasure, portability), "
        "third-party sharing, cookies, and ICO contact details. "
        "Mark customisable fields with [SQUARE BRACKETS]."
    ),
    #  the tribunal claim's prompt stood here. It chose the grounds and asked for a persuasive particulars
    #  section from nothing; the template is assembled by the clerk and refused by this generator.
}


def drafted_templates() -> list:
    """W1194 - the listed templates this generator drafts: not the filing-shaped (the clerk's) and not the held."""
    from agentic_core.legal.specialist import FILING_SHAPED as _fs, held_for_a_qualified_read as _held
    return [t for t in _TEMPLATES if t["id"] not in _fs and not _held(t["id"])]


class ParticularSpec(BaseModel):
    """P3.30 (ledger v16 R5.12) - ONE PARTICULAR: what it is called and the words a bundle line must carry.
    The field was an untyped list, so a particular sent as plain text reached the specialist's `.get()` and
    the route answered 500. Typed, a wrong shape is refused by the contract with a 422 that names the field.
    Both fields keep the defaults the specialist already tolerated (no name, no words -> a BLANK)."""
    name: str = ""
    words: list[str] = []


class AssembleRequest(BaseModel):
    template_id: str
    particulars: list[ParticularSpec] = []   # each filled ONLY from a located bundle line
    #  W816 (FU-825) - typed: a non-string entry is refused at the door with a 422 naming the field, as a
    #  particular sent in the wrong shape already is
    authorities: list[str] = []   # names of statutes or cases - each resolved against the corpus or refused


@router.post("/matter/assemble")
async def matter_assemble(req: AssembleRequest, user: dict | None = Depends(get_current_user)):
    """P3.23 / FU-278 — the legal specialist ASSEMBLES: every particular comes from a located line of a document in
    the one named folder (with its document and line), or is a BLANK; every authority is resolved against the
    corpus or refused; a filing-shaped artefact is a draft until the Owner approves it. Not legal advice."""
    from agentic_core.legal import specialist
    #  W1195 (P5.18 clause 4) - the clerk stores an artefact under the id it is given. An id that names a deed is held,
    #  as the draft form holds it (W714; second review S5), and an id that names one of the reserved documents is
    #  refused, before anything is assembled or stored, saying what the screen read
    if specialist.held_for_a_qualified_read(req.template_id):
        raise HTTPException(status_code=409, detail=(
            f"'{req.template_id}' is held and is not assembled here: {specialist.HELD_REASON} "
            f"For help from a person, see {specialist.HELP_PLACES}. Nothing here is legal advice."))
    _kind = specialist.reserved_match(req.template_id, as_id=True)
    if _kind:
        raise HTTPException(status_code=409, detail=specialist.reserved_refusal(
            req.template_id, "the template id it was given", _kind, act="assembled", kept="stored", reading="as naming"))
    #  the specialist is handed the plain dicts it has always read; its code is unchanged
    return specialist.assemble(req.template_id, [p.model_dump() for p in req.particulars], req.authorities)


@router.post("/matter/artefacts/{artefact_id}/approve")
async def matter_approve(artefact_id: str, admin: dict = Depends(require_admin)):
    """The Owner's approval of a filing-shaped artefact - the human gate the ruling of 2026-10-03c requires."""
    from agentic_core.legal import specialist
    res = specialist.approve(artefact_id, by=str(admin.get("username") or "owner"))
    if not res["approved"]:
        raise HTTPException(status_code=404 if res["refused"] == "not_found" else 409, detail=res)
    return res


@router.get("/bundle")
async def matter_bundle():
    """P3.23 (W605) — the live matter's ONE named folder: its state, whether indexing may start (MEASURED from
    the folder, never stored), and how many documents it holds. Never a document's contents, and nothing about
    the matter leaves this machine."""
    from agentic_core.legal import bundle as _bundle
    return _bundle.status()


@router.get("/templates")
async def list_templates():
    """Return available legal document templates."""
    from agentic_core.legal.specialist import HELD_REASON as _held_reason, held_for_a_qualified_read as _held
    from agentic_core.legal import specialist as _sp1194
    return {"templates": _TEMPLATES, "total": len(_TEMPLATES),
            #  W714 - which of these the generator refuses, and why, said beside the list and not inside a row
            "held": {"templates": [t["id"] for t in _TEMPLATES if _held(t["id"])], "reason": _held_reason},
            #  W1194 (P5.18 clause 4) - the reserved documents, read from the register of sources when asked
            "reserved": {"kinds": list(_sp1194.RESERVED_INSTRUMENTS), "reason": _sp1194.reserved_reason(),
                         "source": _sp1194.reserved_source(), "help_route": _sp1194.HELP_ROUTE,
                         #  W1195 - what the screen of a request's words reads, and that it clears nothing
                         "screen_basis": _sp1194.RESERVED_SCREEN},
            #  Each template's own `jurisdiction` says what that template is FOR, which is legitimately
            #  per-template. THE MATTER's jurisdiction is a different fact with one home and a basis,
            #  published here so a reader can see which is which and where the second came from.
            "matter_jurisdiction": _MATTER_JURISDICTION,
            "matter_jurisdiction_basis": _MATTER_JURISDICTION_BASIS}


#  THE MATTER'S JURISDICTION HAS ONE HOME, WITH ITS BASIS. It was a typed literal here and in ten
#  templates below, with no source anywhere — the same class W565 removed from the suite constant. It is
#  now read from agentic_core/legal/matter.json, which records how it was established: inferred from this
#  repository's own corpus (ACAS and "Employment Tribunal" rule Northern Ireland out) and confirmed by the
#  Owner. The load never raises: a missing or malformed file leaves the previous literal as the default and
#  says so, because a request default is not the place to discover a configuration error.
_MATTER_FILE = _pathlib.Path(__file__).resolve().parents[1] / "legal" / "matter.json"


def matter_jurisdiction() -> tuple:
    """(jurisdiction, basis). Never raises, and NEVER guesses — the fallback is named as a fallback."""
    try:
        _m = _json.loads(_MATTER_FILE.read_text(encoding="utf-8"))
        _j = str(_m.get("jurisdiction") or "").strip()
        if _j:
            return _j, str(_m.get("jurisdiction_basis") or "").strip() or "no basis recorded in matter.json"
        return ("England & Wales",
                "FALLBACK: matter.json records no jurisdiction. This is the historical literal, not a "
                "measurement, and it must not be read as one")
    except Exception as _e:                      # noqa: BLE001 — a config error is not a request error
        return ("England & Wales",
                f"FALLBACK: matter.json could not be read ({type(_e).__name__}). This is the historical "
                f"literal, not a measurement, and it must not be read as one")


_MATTER_JURISDICTION, _MATTER_JURISDICTION_BASIS = matter_jurisdiction()


class AnalyseRequest(BaseModel):
    document_text: str
    document_type: str = "contract"
    jurisdiction: str = _MATTER_JURISDICTION
    analysis_focus: str = "general"  # general | risk | compliance | negotiation
    realm: str = ""          # W505 (P2.5) — the taxonomy realm; empty means "unchanged"


@router.post("/analyse", openapi_extra={"x-review-tool": "law_analyst"})
async def analyse_document(req: AnalyseRequest):
    """
    Analyse a legal document using AI. Returns structured risk assessment,
    key clauses summary, and recommendations.
    """
    focus_instruction = {
        "general": "Provide a comprehensive analysis covering all key aspects.",
        "risk": "Focus on identifying legal risks, unfavourable clauses, and liability exposure.",
        "compliance": "Focus on regulatory compliance issues, especially GDPR, employment law, and consumer protection.",
        "negotiation": "Identify clauses that are negotiable, unfavourable positions, and suggested counterproposals.",
    }.get(req.analysis_focus, "Provide a comprehensive analysis covering all key aspects.")

    prompt = (
        f"Analyse the following {req.document_type} document as it reads under {req.jurisdiction} law. "
        f"Claim no professional role. Give no probability, forecast or confidence figure.\n\n"
        f"Document type: {req.document_type}\n"
        f"Jurisdiction: {req.jurisdiction}\n"
        f"Analysis focus: {req.analysis_focus}\n\n"
        + MATERIAL_SLOT + "\n\n"
        + f"{focus_instruction}\n\n"
        "Structure your analysis with these sections:\n"
        "## Executive Summary\n"
        "## Key Clauses (table: Clause | Assessment | Risk Level)\n"
        "## Legal Risks (numbered list with severity: HIGH/MEDIUM/LOW)\n"
        "## Missing Provisions\n"
        "## Recommendations\n"
        "## Red Flags (if any)\n\n"
        "Be specific, cite clause numbers where present. Use plain English where possible."
    )

    #  W680 - the document is handed to the helper as MATERIAL: marked as data, cut there and the cut RECORDED.
    #  It was cut at 8,000 characters inside the instruction and the analysis said nothing of it.
    analysis, provenance = await ai_text(prompt, "law_analyst", realm=req.realm,
        user_text=person_said(req.analysis_focus),
        material=req.document_text, material_label="DOCUMENT", material_limit=DOCUMENT_LIMIT)
    #  W1170 (P5.11 clause 6) - each Act the text names is resolved against a held source; one that is not is withheld
    from agentic_core.legal import authorities as _au1170
    analysis, _named1170 = _au1170.screen(analysis)
    _mat = (provenance or {}).get("material") or {}
    if _mat and not _mat.get("read_whole"):
        #  said in the TEXT, so it travels with a copy, a download and a saved version
        analysis = ((analysis + "\n\n") if analysis else "") + (
            f"_ONLY PART OF THE DOCUMENT WAS READ: the first {_mat.get('read_chars'):,} of {_mat.get('chars'):,} "
            f"characters. Nothing here speaks for the rest - a clause, a schedule or a signature block beyond "
            f"that point was not read. Analyse the document in parts._")

    return {
        "analysis_id": uuid.uuid4().hex[:10],
        "document_type": req.document_type,
        "jurisdiction": req.jurisdiction,
        "analysis_focus": req.analysis_focus,
        "analysis": analysis,
        "authorities": _named1170,                       # W1170
        "document_read": {k: _mat.get(k) for k in ("chars", "read_chars", "read_whole", "basis")} if _mat else None,
        "ai_provenance": provenance,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        #  W627 (FU-536) - "AI-generated" analysis is not what the floor produced
        "disclaimer": (_FLOOR_LAW if provenance.get("floor_note") else
            "This analysis is AI-generated for informational purposes only. "
            "It does not constitute legal advice. Consult a qualified solicitor for legal matters."
        ),
    }


class ResearchRequest(BaseModel):
    question: str
    jurisdiction: str = "England & Wales"
    area_of_law: str = "general"   # contract | employment | IP | data protection | dispute | company | ...
    context: str = ""
    realm: str = ""          # W505 (P2.5) — the taxonomy realm; empty means "unchanged"


@router.post("/research", openapi_extra={"x-review-tool": "law_researcher"})
async def legal_research(req: ResearchRequest):
    """Structured legal research / issue analysis using the IRAC method (Issue → Relevant Law → Application →
    Conclusion) with practical considerations, risks, and next steps. AI-generated informational guidance —
    NOT legal advice."""
    #  W874 (FU-1082, P5.20 clause 5) - A QUESTION ABOUT THE PERSON'S OWN LIVE DISPUTE IS ROUTED TO PEOPLE, before
    #  anything composes: no model and no floor is asked. The screen may route; recognising nothing is not a clearance.
    from agentic_core.legal.own_case import COVERAGE as _cov874, own_case_route as _own874
    from agentic_core.api._ai_provenance import no_reply_evidence as _no_reply_evidence874
    from agentic_core.legal import urgent as _urg1165      # W1165 (P5.11 clause 4) - before anything else
    from agentic_core.legal import boundaries as _bnd1167  # W1167 (P5.11 clause 7) - regulated advice is a route
    from agentic_core.api._ai_provenance import review_said as _review_said1730   # W1730 (FU-1827) - the tier
    _routed874 = _own874(req.question, req.context)
    _bound1167 = _bnd1167.route(req.question, f"{req.context} {req.area_of_law}")
    if _routed874:
        return {
            #  W1165 - the urgent routes first; the screen may add one (its "urgent_added") and never remove one
            "urgent": _urg1165.shown(_routed874.get("urgent_added")),
            "research_id": uuid.uuid4().hex[:10],
            "question": req.question,
            "jurisdiction": req.jurisdiction,
            "area_of_law": req.area_of_law,
            "analysis": _routed874["message"],
            "method": "routed to people - not answered",
            "routed_to_people": _routed874["people"],
            "published_material": _routed874["published_material"],
            "own_case_screen": {"recognised": True, "coverage": _cov874},
            #  W1167 (P5.11 clause 7) - a regulated subject's row too, when the question names one
            **({"boundary": _bound1167["boundary"]} if _bound1167 else {}),
            #  W1730 (FU-1827, P5.15) - the tool's tier of review is said under this answer too, by the one function
            #  the composed answer takes it by (review_said, through ai_text), with the same tool id ("law_researcher":
            #  the route's x-review-tool and ai_text's agent agree), as care's child-concern answer does. Nothing
            #  composed it, so no call served it; nothing else it says or routes to changes.
            "ai_provenance": {"served_by": "none", "is_external": False, "routed_by": "own_case_screen",
                              "composed": False, **_no_reply_evidence874(),
                              "basis": "no model and no floor composed this: the question was routed before anything ran",
                              "review": _review_said1730("law_researcher")},
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "disclaimer": ("Not answered: a question about a person's own case is routed to people. Nothing here is "
                           "legal advice."),
        }
    #  W1167 (P5.11 clause 7) - A QUESTION ON A SUBJECT THAT IS REGULATED ADVICE is information and a route to an
    #  authorised person: its row and the places a person can go, before anything composes. No model and no floor is
    #  asked. The screen may route; recognising nothing is not a clearance.
    if _bound1167:
        return {
            "urgent": _urg1165.shown(),
            "research_id": uuid.uuid4().hex[:10],
            "question": req.question,
            "jurisdiction": req.jurisdiction,
            "area_of_law": req.area_of_law,
            "analysis": _bound1167["message"],
            "method": "routed to an authorised person - not answered",
            "boundary": _bound1167["boundary"],
            "routed_to_people": _bound1167["people"],
            "own_case_screen": {"recognised": False, "coverage": _cov874,
                                "basis": "not recognised as a question about the person's own case, which is not a clearance"},
            "boundary_screen": {"recognised": True, "coverage": _bnd1167.COVERAGE},
            "ai_provenance": {"served_by": "none", "is_external": False, "routed_by": "boundary_screen",
                              "composed": False, **_no_reply_evidence874(),
                              "basis": ("no model and no floor composed this: the question names a subject that is "
                                        "regulated advice, and was routed before anything ran"),
                              "review": _review_said1730("law_researcher")},      # W1730 (FU-1827) - the tier
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "disclaimer": ("Not answered: a question on a subject that is regulated advice is routed to an "
                           "authorised person. Nothing here is legal advice."),
        }
    prompt = (
        f"Set out the following {req.area_of_law} question under {req.jurisdiction} law using the IRAC "
        f"method. Claim no professional role.\n\n"
        f"Question: {req.question}\nJurisdiction: {req.jurisdiction}\nArea of law: {req.area_of_law}\n"
        + (f"Context: {req.context}\n" if req.context else "")
        + "\nStructure your analysis with these sections:\n"
        "## Issue (the precise legal question(s) at stake)\n"
        "## Relevant Law (the statutes, regulations, and established legal principles that apply — name them specifically)\n"
        "## Application (apply the law to the facts; reason through both sides)\n"
        "## Conclusion (what the sources named above support and what they do not settle; give no "
        "probability, forecast or confidence figure, and do not say what a court or tribunal would decide)\n"
        "## Practical Considerations (steps to take, evidence needed, any time limits / limitation periods)\n"
        "## Risks & Caveats\n"
        "## Recommended Next Steps\n\n"
        "Name a statute or case ONLY if you can give its exact title; if you are not certain it exists and "
        "is in force, say that it must be checked and do not name it. Use plain English. Where the law is "
        "uncertain or fact-dependent, say so. Where a time limit may apply, say that one may and that it "
        "must be checked today at the official source - never state a period from memory."
    )

    analysis, provenance = await ai_text(prompt, "law_researcher", realm=req.realm,
        user_text=person_said(req.question))
    #  W1170 (P5.11 clause 6) - each Act the text names is resolved against a held source; one that is not is withheld
    from agentic_core.legal import authorities as _au1170
    analysis, _named1170 = _au1170.screen(analysis)

    return {
        #  W1165 - the urgent routes first, though the screen recognised nothing: nothing recognised clears nothing
        "urgent": _urg1165.shown(),
        "research_id": uuid.uuid4().hex[:10],
        "question": req.question,
        "jurisdiction": req.jurisdiction,
        "area_of_law": req.area_of_law,
        "analysis": analysis,
        "method": "IRAC",
        "authorities": _named1170,                       # W1170 - what the text names, and what was withheld
        #  W874 (FU-1082) - the screen did not recognise a question about the person's own case; that clears nothing
        "own_case_screen": {"recognised": False, "coverage": _cov874,
                            "basis": "not recognised as a question about the person's own case, which is not a clearance"},
        #  W1167 (P5.11 clause 7) - the screen named no subject that is regulated advice; that clears nothing
        "boundary_screen": {"recognised": False, "coverage": _bnd1167.COVERAGE,
                            "basis": "not recognised as a subject that is regulated advice, which is not a clearance"},
        "ai_provenance": provenance,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "disclaimer": (_FLOOR_LAW if provenance.get("floor_note") else
            "This legal research is AI-generated for informational purposes only and does NOT constitute "
            "legal advice. Laws change and outcomes are fact-specific — consult a qualified solicitor."
        ),
    }


#  The drafter's disclaimer, in two parts: what a model's draft is, and what any draft needs before use. W866 named
#  them here so the list of Law tools says, before the form, the sentence the answer carries when the floor served.
_DRAFT_CLAIM = "This document is AI-generated and provided as a starting point only."
_DRAFT_SAFETY = ("It must be reviewed by a qualified solicitor before use. "
                 #  P3.23 — the not-legal-advice statement is on EVERY response a person reads, not only the matter's
                 "Nothing here is legal advice.")


class GenerateRequest(BaseModel):
    template_id: str
    parties: dict = {}
    custom_instructions: str = ""
    jurisdiction: str = "England & Wales"
    realm: str = ""          # W505 (P2.5) — the taxonomy realm; empty means "unchanged"


@router.post("/generate", openapi_extra={"x-review-tool": "law_generator"})
async def generate_document(req: GenerateRequest):
    """
    Generate a legal document from a template using AI.
    Returns the full document text in Markdown format.
    """
    #  OWNER RULING 2026-10-12 - A FILING-SHAPED DOCUMENT HAS ONE DOOR. The clerk fills such a document only
    #  from located lines, refuses an authority it does not hold and keeps the result a draft until the Owner
    #  approves it. This generator had none of that and wrote one from a prompt. It refuses, and names the door.
    from agentic_core.legal.specialist import FILING_SHAPED as _filing_shaped
    if req.template_id in _filing_shaped:
        raise HTTPException(status_code=409, detail=(
            f"'{req.template_id}' is a filing-shaped document and is not generated here. It is assembled by "
            f"the clerk at POST /api/v1/law/matter/assemble: every particular comes from a located line of a "
            f"document or is left blank, every authority is resolved or refused, and the result is a draft "
            f"until it is approved. Nothing here is legal advice."))
    #  W714 (OWNER RULING 2026-10-13) - a deed is held until a qualified person has read the Schedule. Refused
    #  here, before anything is composed, so the page and the resource runner receive the same answer.
    from agentic_core.legal.specialist import HELD_REASON as _held_reason, held_for_a_qualified_read as _held
    from agentic_core.legal.specialist import HELP_PLACES as _help1194
    if _held(req.template_id):
        #  W1194 (review R6) - the hold says where help is, as the reserved refusal does; its reason is W714's
        raise HTTPException(status_code=409, detail=(
            f"'{req.template_id}' is held and is not generated here: {_held_reason} "
            f"For help from a person, see {_help1194}. Nothing here is legal advice."))
    #  W1194 (P5.18 clause 4) - THE DRAFT FORM DRAFTS ONLY THE TEMPLATES IT LISTS. Any other id was composed from
    #  the generic prompt below, so a land transfer or a contract for the sale of land,
    #  was drafted though preparing it is a reserved instrument activity. Refused here, before any prompt is
    #  built, with the templates it drafts and, apart, the reserved documents - never that the id is one of those.
    if req.template_id not in {t["id"] for t in _TEMPLATES}:
        from agentic_core.legal.specialist import reserved_reason as _reserved, unlisted_reason as _unlisted
        _drafted = [t["name"] for t in drafted_templates()]
        raise HTTPException(status_code=404, detail=f"{_unlisted(req.template_id, _drafted)} {_reserved()}")
    #  W1195 (P5.18 clause 4, its ACCEPT) - A LISTED TEMPLATE'S WORDS, READ FOR AN EXPLICIT ASK. The parties, the
    #  instructions and the jurisdiction all reach the composer; a request the screen reads as an explicit ask to
    #  prepare one of the reserved documents is refused here, before any prompt is built, saying what it read. Each
    #  party label and each value is read on its own, flattened (review R5). Only a listed id gets here, and none
    #  names one of the reserved documents, so the id is not read again.
    from agentic_core.legal import specialist as _sp1195

    def _flat1195(v):
        if isinstance(v, dict):
            for _k, _x in v.items():
                yield str(_k)
                yield from _flat1195(_x)
        elif isinstance(v, (list, tuple)):
            for _x in v:
                yield from _flat1195(_x)
        elif v is not None:
            yield str(v)
    _read1195 = [("the parties", _w) for _w in _flat1195(req.parties or {})]
    _read1195 += [("the instructions", req.custom_instructions), ("the jurisdiction field", req.jurisdiction)]
    for _where, _words in _read1195:
        _kind = _sp1195.reserved_match(_words)
        if _kind:
            raise HTTPException(status_code=409, detail=_sp1195.reserved_refusal(req.template_id, _where, _kind))
    #  a listed template with no prompt of its own drafts from the generic one (W1194: only a listed id gets here)
    base_prompt = _TEMPLATE_PROMPTS.get(
        req.template_id,
        f"Draft a comprehensive {req.template_id.replace('_', ' ')} agreement under {req.jurisdiction} law. "
        "Include all standard clauses, mark customisable fields with [SQUARE BRACKETS]."
    )

    parties_context = ""
    if req.parties:
        parties_context = f"\nParties: {req.parties}\n"

    prompt = (
        f"{base_prompt}\n"
        f"Jurisdiction: {req.jurisdiction}\n"
        + parties_context
        + (f"Additional instructions: {req.custom_instructions}\n" if req.custom_instructions else "")
        + "\nGenerate the complete legal document now in Markdown format with proper headings and clause numbering."
    )

    #  P3.30 (ledger v15 R5[8]) - THE PARTY NAMES ARE THE PERSON'S WORDS TOO. Only the instructions were named,
    #  so a request carrying parties and no instructions told the floor that nothing had been said. The VALUES
    #  the person typed are passed, one per line; person_said drops anything that is not a string, so a nested
    #  object is never stringified into words nobody wrote. The keys are form labels and are not passed.
    document, provenance = await ai_text(prompt, "law_generator", realm=req.realm,
        user_text=person_said(req.custom_instructions, list((req.parties or {}).values())))
    #  W1170 (P5.11 clause 6) - each Act the text names is resolved against a held source; one that is not is withheld
    from agentic_core.legal import authorities as _au1170
    document, _named1170 = _au1170.screen(document)

    template_name = next(
        (t["name"] for t in _TEMPLATES if t["id"] == req.template_id),
        req.template_id.replace("_", " ").title(),
    )

    return {
        "document_id": uuid.uuid4().hex[:10],
        "template_id": req.template_id,
        "template_name": template_name,
        "jurisdiction": req.jurisdiction,
        "document": document,
        "authorities": _named1170,                       # W1170
        #  W1195 - the screen read no explicit ask for one of the reserved documents; that clears nothing
        "reserved_screen": {"recognised": False, "coverage": _sp1195.RESERVED_SCREEN,
                            "basis": "the screen read no explicit ask to prepare one of the reserved documents, which "
                                     "is not a clearance"},
        "ai_provenance": provenance,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "disclaimer": disclaimer_for(provenance, _DRAFT_CLAIM, _DRAFT_SAFETY),
    }


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W724 (plan item P5.20, clauses 1, 3 and 6) - ONE PROVISION OF AN ACT, WORD FOR WORD, and where help is.
#  Nothing below composes, and no model is called. A person's question never reaches these routes: only the
#  address of the provision does.
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════
@router.get("/statute/{kind}/{year}/{number}/section/{section}")
async def statute_provision(kind: str, year: str, number: str, section: str):
    """One provision, fetched from its publisher now and returned word for word. Not advice."""
    from agentic_core.legal import statute as _st
    try:
        return await _st.provision(kind, year, number, section)
    except _st.NotAnAddress as exc:
        raise HTTPException(status_code=422, detail=f"That does not name a provision: {exc}. Nothing was fetched.") from None
    except _st.PublisherRefused as exc:
        status = getattr(exc, "status", None)
        raise HTTPException(status_code=502, detail=(
            f"No provision is shown: {exc}" + (f" (it answered {status})" if status else "")
            + ". Nothing was composed in its place.")) from None


#  W953 (P5.20 clause 6) - the eight places of legal help moved, unchanged, to the one page's source
#  (agentic_core/api/where_help.py); they are re-exported here because the own-case screen reads them from law.
from agentic_core.api.where_help import HELP_FROM_A_PERSON  # noqa: E402


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W866 (FU-1013) - WHAT THIS MACHINE DOES IN LAW, said before a form is filled. The page opened on three forms
#  and said only inside each answer that, with no model serving, no legal research had been done. This lists the
#  Law tools in the order the page shows them: first the three that call no model, each with what it does and
#  what it does not do; then the three forms, each with the sentence its answer carries when the native floor
#  composed it, built from the same constants the answer is built from. Whether a model is serving now is the
#  native status's reading, which the page already reads once per load; this list claims nothing about it.
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════
NO_MODEL_TOOLS = (
    {"id": "statute", "name": "Read a provision of an Act",
     "does": ("Fetches one provision from its publisher when you ask, and shows it word for word with the date of "
              "its version and the changes not yet applied to it."),
     "does_not": "It does not say whether the provision applies to your situation, or explain it."},
    {"id": "help", "name": "Where help from a person is",
     "does": ("Lists regulated and free legal help by name and address, says what this platform is not, and says "
              "how to complain."),
     "does_not": "It does not choose one for you, and nothing is copied from their sites."},
    {"id": "time_limit", "name": "How long a time limit runs",                      # W875 (FU-1012)
     "does": ("Works out the primary limit for a tribunal claim from the date it runs from, using the words of the "
              "provision that sets it, read from its publisher when you ask, and names who to ask."),
     "does_not": ("It does not account for early conciliation or any extension, and it works nothing out if the "
                  "provision no longer has the words the rule was built from.")},
    {"id": "matter", "name": "Assemble the matter's papers",
     "does": ("Fills each particular only from a located line of a document in the matter's one folder, or leaves "
              "it blank, and resolves each authority against the corpus or refuses it."),
     "does_not": ("It does not compose a particular, an argument or a conclusion, and a filing-shaped draft waits "
                  "for the Owner's approval.")},
)


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W875 (FU-1012) - HOW LONG A TIME LIMIT RUNS. A deadline is arithmetic on a dated rule and a route is a row in a
#  directory; neither needs generation. The provision that sets the limit is fetched from its publisher on a
#  person's action, and nothing is computed unless the rule's own words are in it as published now.
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════
class TimeLimitRequest(BaseModel):
    rule: str
    event_date: str
    #  W1161 - the nation the claim is in: England, Wales, Scotland or Northern Ireland; none given, none assumed
    nation: Optional[str] = None


@router.get("/time-limit")
def time_limit_rules():
    """The time-limit rules this platform can work out, each with the provision, the words of each of its periods,
    and the change between them (W1157)."""
    from agentic_core.legal import time_limits as _tl
    return {"rules": [{"id": k, "name": r["name"], "act": r["provision"]["act"], "section": r["provision"]["section"],
                       "part": r["provision"].get("part", "section"), "nations": list(r["nations"]),   # W1160
                       "change": dict(r["change"]),
                       "sources": _tl.sources(k),                                # W1162 - read when, by whom
                       "event": r["event"], "relevant_date": r["relevant_date"], "periods": _tl.periods(k)}
                      for k, r in _tl.RULES.items()],
            "nations": list(_tl.NATIONS), "not_listed": dict(_tl.NOT_LISTED),          # W1161
            "change": dict(_tl.CHANGE), "arithmetic": _tl.ARITHMETIC, "composed": False}


@router.post("/time-limit")
async def time_limit(req: TimeLimitRequest):
    """The primary limit a rule sets from a date, checked against the provision as its publisher gives it for that
    date (W1157: the publisher's version of the date's period), with the limit on the other side of a change, with
    what it does not account for and who to ask. Nothing is composed, and nothing here is legal advice. W1161: a claim
    with no rule here, or a rule not for the nation asked about, is answered that a time limit may still apply, with
    where to ask today for that nation - never refused, and never answered "no deadline"."""
    from agentic_core.legal import statute as _st, time_limits as _tl
    #  W1161 - a nation asked about is one of the four, or nothing is read and nothing is worked out
    nation = None
    if req.nation is not None:
        nation = _tl.nation_named(req.nation)
        if nation is None:
            raise HTTPException(status_code=422, detail=(
                f"That does not name a nation a rule here can be for. The nations are: {', '.join(_tl.NATIONS)}. "
                f"Nothing was computed."))
    rule = _tl.RULES.get(req.rule)
    #  W1161 - no rule here for the claim, or none for it in that nation: a time limit may still apply, and where to ask
    #  today is said. No provision is read for it.
    if rule is None or (nation is not None and nation not in rule["nations"]):
        return _tl.no_rule(nation, req.rule)
    period = _tl.period_for(req.rule, req.event_date)
    if period is None:                  # W1157 - not a date, so there is no period to read the provision for
        return _tl.limit(req.rule, req.event_date, {}, nation)
    p = rule["provision"]
    try:
        #  W1157 - the provision as it stood for the date's period: the publisher's dated version for an earlier one
        provision = await _st.provision(p["kind"], p["year"], p["number"], p["section"],
                                        **({"version": period["version"]} if period.get("version") else {}),
                                        #  W1160 - an Order's article is asked for as an article
                                        **({"part": p["part"]} if p.get("part", "section") != "section" else {}))
    except _st.PublisherRefused as exc:
        raise HTTPException(status_code=502, detail=(
            f"No limit is computed: the provision that sets it could not be read from its publisher ({exc}), so the "
            f"rule cannot be checked against its words. Ask {rule['route']['name']}.")) from None
    return _tl.limit(req.rule, req.event_date, provision, nation)


@router.get("/tools")
def law_tools():
    """W866 (FU-1013) - the Law tools in the order the page shows them, those that call no model first, and what each
    form's answer says when no model composed it. Nothing is composed here."""
    return {
        "needs_no_model": [dict(t) for t in NO_MODEL_TOOLS],
        "needs_a_model": [
            {"id": "compliance", "route": "/api/v1/law/analyse", "when_no_model_serves": _FLOOR_LAW},
            {"id": "draft", "route": "/api/v1/law/generate",
             "when_no_model_serves": disclaimer_for({"floor_note": "the native floor"}, _DRAFT_CLAIM, _DRAFT_SAFETY)},
            {"id": "research", "route": "/api/v1/law/research", "when_no_model_serves": _FLOOR_LAW},
        ],
        "basis": ("Read from this router's code. The first three call no model at all: a publisher's text word for "
                  "word, a list of names and addresses, lines located in the matter's folder. Each form's sentence is "
                  "the disclaimer its answer carries when the native floor composed it. Whether a model is serving "
                  "now is the native status's reading, not this list's."),
        "composed": False,
    }


@router.get("/urgent")
def urgent_routes():
    """W1165 (P5.11 clause 4) - the short fixed list of urgent situations, each with its route in the words of the
    GOV.UK page that gives it, the day that page was read, and NOT RECENTLY CHECKED ninety days on."""
    from agentic_core.legal import urgent as _urg1165
    return {"routes": _urg1165.shown(), "basis": _urg1165.BASIS, "composed": False}


@router.get("/boundaries")
def regulated_boundaries():
    """W1167 (P5.11 clause 7) - each subject that is regulated advice as a row: who regulates it as the pages read say,
    the pages' own words, the places they name for each nation, the pages read with the day each was read, and its
    regulator's own page, read or not and why. Nothing is composed."""
    from agentic_core.legal import boundaries as _bnd1167
    return {"boundaries": _bnd1167.rows(), "basis": _bnd1167.BASIS, "coverage": _bnd1167.COVERAGE, "composed": False}


@router.get("/checklists")
def what_to_gather():
    """W1168 (P5.11 clause 8) - what to gather for a subject, as lists: each item in the words of the page that gives
    it, with the part of the page it is in, the nations the page is for, and the day the page was read. Nothing is
    composed."""
    from agentic_core.legal import checklists as _cl1168
    return {"checklists": _cl1168.rows(), "basis": _cl1168.BASIS, "composed": False}


@router.get("/help")
def help_from_a_person():
    """Where regulated and free legal help is, what this platform is not, and how to complain. Links only."""
    from agentic_core.legal import expectations as _exp874     # W874 (FU-1082, P5.20 clause 7)
    from agentic_core.api import where_help as _wh953          # W953 (P5.20 clause 6) - the one page's one source
    return {
        **_wh953.page(),
        #  W874 (FU-1082, P5.20 clause 7) - the five things people expect of an AI legal tool, and how this platform
        #  measures against each: a self-assessment, each row naming the code that makes it true
        "expectations": _exp874.assessment(),
        "composed": False,
    }


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1807 (plan item P5.20, clause 1) - OFFICIAL GUIDANCE AND ONE JUDGMENT, WORD FOR WORD, ON REQUEST. Nothing below
#  composes, and no model is called. A person's question never reaches these routes: only the page's path, or the
#  judgment's citation and the paragraphs asked for, does. Nothing is stored but a row saying what was read and when.
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════
@router.get("/guidance/{base_path:path}")
async def guidance_page(base_path: str):
    """One page of GOV.UK guidance that is a row of the register of sources, fetched now, word for word. Not advice."""
    from agentic_core.legal import guidance as _gd
    try:
        return await _gd.page(base_path)
    except _gd.NotARow as exc:
        raise HTTPException(status_code=422, detail=f"That page is not fetched: {exc}. Nothing was fetched.") from None
    except _gd.PublisherRefused as exc:
        status = getattr(exc, "status", None)
        raise HTTPException(status_code=502, detail=(
            f"No guidance is shown: {exc}" + (f" (it answered {status})" if status else "")
            + ". Nothing was composed in its place.")) from None


@router.get("/judgment/{citation:path}")
async def judgment_quote(citation: str, paragraph: str = "", to: str = ""):
    """The paragraphs asked for of one judgment, named by its neutral citation, fetched now and quoted word for word.
    There is no search, list or feed of judgments. Not advice, and not a summary of what the court decided."""
    from agentic_core.legal import judgment as _jd
    try:
        return await _jd.quote(citation, paragraph, to or None)
    except _jd.NotACitation as exc:
        raise HTTPException(status_code=422, detail=f"That is not quoted: {exc}. Nothing was fetched.") from None
    except _jd.NotThere as exc:
        raise HTTPException(status_code=404, detail=f"Nothing is quoted: {exc}. Nothing was composed in its place.") from None
    except _jd.PublisherRefused as exc:
        status = getattr(exc, "status", None)
        raise HTTPException(status_code=502, detail=(
            f"No judgment is quoted: {exc}" + (f" (it answered {status})" if status else "")
            + ". Nothing was composed in its place.")) from None
