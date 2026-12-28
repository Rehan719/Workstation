"""
Iterative Refinement API — lets a user advance/develop/refine ANY tool output in-house. Generic by
design: it takes a previous output + a refinement instruction and returns the full improved version,
served on Workstation's OWN native fabric with honest in-house provenance. The frontend <DomainTool>
result card posts here so every one of the 18 domain tools + the fabric-run resources gains iterative
refinement (each refinement builds on the last). Honest: refines/extends only the supplied content —
never fabricates facts not present or implied in the draft + instruction.

  POST /api/v1/refine — return an improved version of `previous` per `instruction`

W1708 (P5.13 FU-2006) - a care plan asked for in a refine, and the draft of one of the Care page's tools, are not
rewritten here: each is refused before anything is composed and sent to the Care page's form (REFINE_CARE_SCREEN); and
an answer says the checks it went through (`checks`), beside its tier, for the page that keeps it.

W1760 (P5.13) - nor is a clinical handover, a care score or a safeguarding concern's process asked for in a refine's
instruction or title: the deliverables' Care documents screen reads them, and each is refused before anything is
composed and sent to its tool's form on the Care page, the 999 line first for a score or a safeguarding ask.
"""
from __future__ import annotations

import time
import uuid

from fastapi import APIRouter
from pydantic import BaseModel

from agentic_core.api._ai_provenance import ai_text, person_said

router = APIRouter(prefix="/api/v1", tags=["refine"])


class RefineRequest(BaseModel):
    previous: str                 # the current draft/output to refine
    instruction: str              # how to advance/develop/refine it
    context: str = ""             # optional: what the output is (e.g. the tool's title)
    #  W671 (Owner ruling 2026-10-11) - the tool the draft came from, so a religious tool's draft is known as
    #  one. It is a hint the page gives; the gate below also reads the text, so omitting it opens nothing.
    source_endpoint: str = ""


_RELIGION_SOURCES = ("/api/v1/religion/", "/api/v1/qep/", "/api/qep/")


#  Words that mark religious content and are not in the teaching-subject list (which names subjects a curriculum
#  teaches). A word list can FLAG and never clear: an unmatched text was not reviewed, and the response says so.
#  W1689 (2026-11-28) - ramadan, salah, prophet, ayah and surah are in the teaching-subject list now too; they stay
#  here, so each reading holds them on its own.
_RELIGIOUS_WORDS = ("fatwa", "halal", "haram", "ramadan", "interfaith", "mufti", "imam", "mosque", "masjid",
                    "salah", "zakat", "hajj", "umrah", "ayah", "surah", "prophet", "scripture", "bible", "torah",
                    "gospel", "theology", "religious ruling", "madhab", "madhhab", "ijma", "qiyas",
                    "religious education", "religious studies")      # M10 review 2: RE named, spelled out


def _religious_reason(req: "RefineRequest", rewrite: str = ""):
    """Why this refine request is treated as religious content, or None. Two readings, either enough: the tool
    the draft came from, as the page states it; and this platform's own religious-subject screen over the draft
    and the instruction - which can flag and never clear, so None here means only that nothing matched."""
    src = str(req.source_endpoint or "")
    if src.startswith(_RELIGION_SOURCES):
        return f"the draft came from a Religion tool ({src})"
    from agentic_core.religious_domain.subject_screen import screen_subject
    hit = screen_subject(req.previous, req.instruction, req.context, rewrite)
    if hit.get("flagged"):
        return "the draft, the instruction or the rewrite names " + ", ".join(hit.get("matched") or [])
    import re as _re
    hay = " ".join(str(x or "") for x in (req.previous, req.instruction, req.context, rewrite)).lower()
    more = sorted({w for w in _RELIGIOUS_WORDS if _re.search(r"(?<![a-z])" + _re.escape(w) + r"(?![a-z])", hay)})
    #  M10 review 2 - Religious Education asked for in the instruction or the title, by the teaching routes' readings of
    #  it (RE or RS in capitals as a word, R.E., 'Year 7 RE', or one of its names spelled out: 'Rewrite this as an RE
    #  lesson'): a secular draft rewritten as an RE lesson is the subject the Owner's ruling of 2026-10-12 excludes, so
    #  its rewrite is held as a religious one is, and is not shown
    from agentic_core.religious_domain.subject_screen import _RE_SHORT1720, re_named_in
    if "religious education" not in more and (re_named_in(req.instruction, req.context)
                                              or _RE_SHORT1720.search(str(req.instruction or ""))):   # a title's
        #  'RE:' is regarding, so capital RE is read in the instruction only
        more = sorted(set(more) | {"religious education"})
    if more:
        return "the draft, the instruction or the rewrite names " + ", ".join(more)
    return None


#  ══ W1708 (P5.13 FU-2006) - A CARE PLAN ASKED FOR IN A REFINE, AND A CARE TOOL'S DRAFT, ARE SENT TO THE CARE PAGE ════
#  The Deliverables page's Refine posts here and saves what comes back as the deliverable's next version, and every
#  tool's result card posts here, the Care page's among them. A refine rewrites its draft through its own prompt, with
#  the refiner's tier of review (review_said("refiner"), as W1185 says every tier) and none of the Care form's checks:
#  that form arranges only what is supplied about the person, writes NOT SUPPLIED where nothing was, cuts what only a
#  clinician may write and says its own tool's tier. So a refine whose instruction or title asks for a care plan, or
#  whose draft the page says came from one of the Care page's tools, is REFUSED before anything is composed, with a
#  sentence that sends the person to the Care page - not composed here through the Care checks. That keeps ONE source
#  of the checks: the Care routes alone compose Care output, with their prompt's limits, their cut, their note and their
#  tier; the screen is the deliverables' (care_plan_asked, W1685), read with a refine's own way of asking (recast), and
#  the sentence is the deliverables' (_care_page_refusal, care_page_said), in the Care form's own words
#  (care.CLINICIAN_ONLY_SUBJECTS); nothing of either is copied here. Composing it here would need the profile, the
#  needs and the setting the Care form takes from the person, made up from a draft, and would say the care planner's
#  tier over a text its review records never covered, which the Deliverables page would then keep and re-run as a
#  general document (w1708_notes.md says the rest). Like every screen here it reads words: what it does not refuse is
#  refined as before, which is not a clearance.
REFINE_CARE_SCREEN = (
    "A refine (POST /api/v1/refine) reads, before anything is composed, the tool its page says the draft came from: a "
    "draft of one of the Care page's own tools (a route under /api/v1/care/) is not rewritten, since a refine would "
    "rewrite it with none of the checks that tool's form applies and with the refiner's tier of review. It reads the "
    "instruction and the title it is given, each on its own, for an explicit ask for a care plan, by the deliverables' "
    "care-plan screen (CARE_PLAN_SCREEN), and with a refine's own way of asking: a verb that reworks or turns a draft "
    "(rewrite, redo, revise, edit, update, improve, expand, shorten, simplify, tidy, correct, fix, restructure, "
    "reformat, turn, convert, change, transform, adapt, present, put, use and the like) opening a sentence or after "
    "please or can you, reaching a care plan as what it works on ('Shorten the care plan'), unless the words after it "
    "turn the draft into another document by name ('Turn the care plan into a letter to my GP'), or, past as, into, "
    "to, like or in, as what the draft becomes ('Rewrite this as a care plan for my mum', 'Turn these notes into a care "
    "plan', 'Use this to draft a care plan'); add, insert or include reach one only past those words ('Add a "
    "falls-prevention section to the care plan') or as what is added ('Add a care plan for my dad'); and a need or want "
    "for a care plan followed by from, based, using, out or made too ('I need a care plan from these notes'), or for the "
    "draft turned, rewritten or made into one ('I want this turned into a care plan'). With no verb it holds, it reads "
    "what the draft becomes: as, into or in the form of a care plan ('Now as a care plan', 'Develop this into a care "
    "plan'), and the draft and be or become a care plan ('Can this be a care plan?'), but not after a negation or a "
    "word that asks about a subject in the same sentence ('Explain what goes into a care plan'). A title "
    "that opens with a care plan ('Care Plan', 'Care plan for Mum') is read as the deliverables read a title, since it "
    "says the draft is one. Such a refine is refused with 409 before anything is composed, and sent to the Care page: "
    "an ask for a care plan, and a Care Plan draft, to its Care Plan tab, and another Care tool's draft to that tool's "
    "form. It does not read the draft itself: a care plan typed or pasted as the draft, with an instruction "
    "and a title that do not say so and no source, is refined as before ('Make it shorter'). An ask for another Care "
    "tool's document in the instruction or the title (a clinical handover, a care score, a safeguarding concern's "
    "process) is read by the deliverables' Care documents screen (CARE_DOCUMENT_SCREEN, W1760), refused there with "
    "409 before anything is composed and sent to that tool's form, the 999 line first for a score or a safeguarding "
    "ask. It misses most other ways of asking ('Plan my mother's care from "
    "these notes', 'Take this and make a care plan'), a support plan or a care package, which it does not name ('Turn "
    "this into a support plan for my mum'), and a misspelt word or another language's word for the document ('Turn "
    "this into a care plna', 'a Pflegeplan'), so a refine it does not refuse is refined as before, which is not a "
    "clearance; and it reads as asking a care plan named as a part of another document ('Simplify the care plan "
    "section of our inspection response'), as the deliverables do, a care plan's details put into another document "
    "('Put the care plan dates in my calendar'), and a health or dental care plan, an insurance product ('Rewrite our "
    "health care plan comparison for the newsletter').")
#  W1760 (P5.13) - the fourth check's sentence: the Care documents screen read the instruction and the title, and refused
#  nothing here
REFINE_CARE_DOCUMENT_READ = ("The instruction and the title it was given were read for an explicit ask for another "
                             "Care tool's document, a clinical handover, a care score or a safeguarding concern's "
                             "process (the deliverables' Care documents screen, with a refine's own way of asking), "
                             "and none was read. The screen reads words and not the draft, and misses most other ways "
                             "of asking, so this is not a clearance.")
REFINE_RESERVED_READ = ("The instruction and the title it was given were read for an explicit ask to prepare a reserved "
                        "instrument (W1195b's screen), and none was read. The screen reads words and not the draft, and "
                        "misses most other ways of asking, so this is not a clearance.")
REFINE_CARE_READ = ("The instruction and the title it was given were read for an explicit ask for a care plan (the "
                    "deliverables' care-plan screen, with a refine's own way of asking), and none was read, and the "
                    "page did not say the draft came from one of the Care page's tools. The screen reads words and not "
                    "the draft, and misses most other ways of asking, so this is not a clearance.")


def _care_tool_refusal1708(subject: str, source: str) -> str:
    """W1708 (FU-2006) - the sentence that sends the refine of a Care tool's draft back to the Care page: a refine would
    rewrite it through its own prompt, with none of the checks that tool's form applies and the refiner's tier. The Care
    Plan form, read as the route whose endpoint is care.generate_care_plan, is named in the Care form's own words (the
    deliverables' care_page_said); the others by the route the page names."""
    from agentic_core.api import care as _care
    from agentic_core.api import deliverables as _dv
    plan = next((r.path for r in _care.router.routes if getattr(r, "endpoint", None) is _care.generate_care_plan), "")
    head = (f"'{subject}' is not refined: the draft came from one of the Care page's own tools ({source}), and a refine "
            f"rewrites a draft through its own prompt, with none of the checks that tool's form applies to what it "
            f"composes and with the refiner's tier of review, not that tool's, so nothing was composed.")
    if plan and source.split("?")[0].rstrip("/").lower() == plan.lower():
        return (f"{head} To change it, use {_dv.CARE_PLAN_TAB_SAID} again, with what you want changed supplied there: "
                f"{_dv.care_page_said()}")
    return (f"{head} To change it, change what you supply on that tool's form on the Care page (/care) and run it "
            f"again: the form applies its checks to what it composes and says the tier of review its tool has reached.")


def _refuse_care1708(req: "RefineRequest") -> None:
    """W1708 (FU-2006) - raise 409 when the page says the draft came from one of the Care page's tools (a source under
    the Care router's own prefix), or when the instruction or the title it is given asks for a care plan (the
    deliverables' care_plan_asked, read with a refine's own way of asking); return None otherwise, which is NOT a
    clearance. Raised before anything is composed, as W1195b's screen is, so nothing is sent anywhere."""
    from fastapi import HTTPException
    from agentic_core.api import care as _care
    from agentic_core.api import deliverables as _dv
    subject = req.context or "this output"
    source = " ".join(str(req.source_endpoint or "").split())
    if source.lower().startswith(_care.router.prefix.lower() + "/"):
        raise HTTPException(status_code=409, detail=_care_tool_refusal1708(subject, source))
    for where, words in (("the instruction", req.instruction), ("the title it was given", req.context)):
        said = _dv.care_plan_asked(words, recast=True) if str(words or "").strip() else None
        if said:
            raise HTTPException(status_code=409, detail=_dv._care_page_refusal(
                subject, where, _dv._as_typed1685(words, said), "refined", composes_none="a refine does not compose",
                kept="composed"))
    #  W1760 (P5.13) - another Care tool's document asked for (a clinical handover, a care score or a safeguarding
    #  concern's process): the deliverables' screen, with a refine's own way of asking, after the care plan
    for where, words in (("the instruction", req.instruction), ("the title it was given", req.context)):
        got = _dv.care_document_asked(words, recast=True) if str(words or "").strip() else None
        if got:
            raise HTTPException(status_code=409, detail=_dv._care_document_refusal(
                subject, where, _dv._as_typed1685(words, got[1]), "refined", got[0],
                composes_none="a refine does not compose", kept="composed"))


#  W1708 review 1 - THE CHECKS A REFINE SAYS, named once: what _checks1708 writes, and what the deliverables hold a kept
#  record to (_refine_kept1708), so a page or a script cannot keep a check the refine did not give, under another name
#  or in other words; and the religious-content reading's own words, which religious_read_kept1708 reads back
REFINE_CHECKS1708 = (("W1195b", "an explicit ask to prepare a reserved instrument"),
                     ("W1708", "an explicit ask for a care plan, or a draft from one of the Care page's tools"),
                     ("W671", "religious content"),
                     #  W1760 - appended, so the three before it keep their places
                     ("W1760", "an explicit ask for another Care tool's document: a clinical handover, a care score or "
                               "a safeguarding concern's process"))
RELIGIOUS_NONE1708 = ("no religious term matched the draft, the instruction or the rewrite - a word list, which can flag "
                      "and never clear")
_W671_HEAD1708 = "The religious-content reading (W671): "
_W671_FLOOR1708 = ("; the floor served, so no model rewrote the draft: it is returned as it was, with the floor's "
                   "structured additions under it.")
_W671_WITHHELD1708 = ("; a model's rewrite is withheld until a named scholar approves that exact text, so the draft is "
                      "returned as it was.")
_W671_APPROVED1708 = "; a named scholar approved this exact rewrite: "
#  W1708 review 2 - the source the Deliverables page names for a religion-domain deliverable (Deliverables.tsx sends it,
#  and it is no mounted route): the one source, besides a route this process mounts, that a kept reading may name
RELIGION_DELIVERABLE_SOURCE1708 = "/api/v1/religion/deliverable"


def _checks1708(answer: dict, religious, served_by) -> list:
    """W1708 (FU-2006) - WHAT THIS REFINE WENT THROUGH, said in its answer, so a page that keeps the rewrite keeps it with
    what it was (the Deliverables page saves it as a deliverable's next version with these and the tier): the
    reserved-instrument screen and the care screen, which read the instruction and the title before anything was
    composed and refused nothing here, and the religious-content reading (W671), in the answer's own words."""
    if not religious:
        rel = f"{_W671_HEAD1708}{RELIGIOUS_NONE1708}."
    elif served_by == "native":
        rel = f"{_W671_HEAD1708}{religious}{_W671_FLOOR1708}"
    elif answer.get("refine_withheld"):
        rel = f"{_W671_HEAD1708}{religious}{_W671_WITHHELD1708}"
    else:
        rel = (f"{_W671_HEAD1708}{religious}{_W671_APPROVED1708}"
               f"{(answer.get('scholar_review') or {}).get('basis') or 'the approval is recorded'}.")
    return [{"by": by, "check": check, "said": said}
            for (by, check), said in zip(REFINE_CHECKS1708, (REFINE_RESERVED_READ, REFINE_CARE_READ, rel,
                                                             REFINE_CARE_DOCUMENT_READ))]


def religious_read_kept1708(said, content) -> bool:
    """W1708 review 1 - whether SAID is a religious-content reading _checks1708 writes, so that a version saved from a
    refine (CONTENT, its text) may keep it: no term matched; or a reason in _religious_reason's own words (a Religion
    tool's route, or the terms of the two lists it reads) with the floor's ending or the withheld one; or a named
    scholar's approval that the review store holds of this exact text as a refine's rewrite, in the gate's own words.
    Anything else is a reading no refine gave, and is not kept: a page or a script could otherwise keep "a named scholar
    approved this exact rewrite" over a text no scholar saw. The store is read only for a reading that says approved."""
    if not isinstance(said, str) or not said.startswith(_W671_HEAD1708):
        return False
    if said == f"{_W671_HEAD1708}{RELIGIOUS_NONE1708}.":
        return True
    rest = said[len(_W671_HEAD1708):]
    for tail in (_W671_FLOOR1708, _W671_WITHHELD1708):
        if rest.endswith(tail):
            return _reason_said1708(rest[:-len(tail)])
    reason, sep, basis = rest.partition(_W671_APPROVED1708)
    return bool(sep) and _reason_said1708(reason) and basis in _approved1708(content)


def _reason_said1708(reason: str) -> bool:
    """W1708 review 1 - whether REASON is one _religious_reason gives: a Religion tool's route as the page named it, or
    terms the subject screen and this route's own list hold, as they are written there. W1708 review 2: the route is
    the caller's text, and any path of route-like characters was kept and shown on the version (a source such as
    "/api/v1/religion/approved-by-a-named-scholar" put the caller's words in the refine's record), so a kept reading
    names only the Deliverables page's own source (RELIGION_DELIVERABLE_SOURCE1708) or a Religion route this process
    mounts (route_inventory.mounted_paths, the one census); when the census cannot be read, only the page's own."""
    tool = "the draft came from a Religion tool ("
    if reason.startswith(tool) and reason.endswith(")"):
        src = reason[len(tool):-1]
        if src == RELIGION_DELIVERABLE_SOURCE1708:
            return True
        from agentic_core.route_inventory import mounted_paths
        paths, _census = mounted_paths()
        return bool(paths) and src.startswith(_RELIGION_SOURCES) and src in paths
    names = "the draft, the instruction or the rewrite names "
    if not reason.startswith(names):
        return False
    from agentic_core.religious_domain.subject_screen import RELIGIOUS_SUBJECT_TERMS
    known = set(RELIGIOUS_SUBJECT_TERMS) | set(_RELIGIOUS_WORDS)
    return all(t in known for t in reason[len(names):].split(", "))


def _approved1708(content) -> set:
    """W1708 review 1 - the gate's own words for each named scholar's approval the review store holds of this exact text
    as a refine's rewrite (religion._scholar_gated's key for a refine, and the store's record under it), each ended as
    _checks1708 ends it; read from the store, never from what a page passed on."""
    from agentic_core.api import scholar_review as _sr
    from agentic_core.api.religion import _REVIEW_SURFACE
    body = str(content or "").strip()
    out = set()
    for key, rec in (_sr._load(_sr._review_path()) or {}).items():
        if (str(key).startswith(f"{_REVIEW_SURFACE}:refine:") and isinstance(rec, dict)
                and rec.get("state") == _sr.APPROVED and rec.get("body_hash") == _sr.body_hash(body)):
            _shown, state, why = _sr.published_body(key, body)
            if state == _sr.APPROVED:
                out.add(f"{why}.")
    return out


from agentic_core.ai import data_class as _dc1754   # W1754 (M27) - NEEDS_NO_CLASS


STUDY_NOTES184 = "/api/v1/religion/quran-tafsir"


@router.post("/refine")
@_dc1754.needs_no_class          # W1754 (M27, its review 1) - listed, with why: kept, as test_w1708 holds
async def refine(req: RefineRequest):
    """Iteratively advance a previous output. Returns the FULL improved version (not just a diff) so
    the user can refine again on top of it."""
    #  W1195b (P5.18 clause 4, its ACCEPT) - THE INSTRUCTION, READ FOR AN EXPLICIT ASK TO PREPARE A RESERVED DOCUMENT
    #  BEFORE A DRAFT IS REWRITTEN. Every tool's result card posts here, the Law page's draft among them, so an
    #  instruction the screen reads as asking to prepare a reserved document is refused before the draft is
    #  rewritten; one it does not read is refined, which is not a clearance. The title it is given reaches the
    #  prompt and is read too. The draft is not read: it is the platform's text or the person's own
    from agentic_core.legal import specialist as _sp1195b
    _sp1195b.refuse_reserved(req.context or "this output", (("the instruction", req.instruction),
                                                          ("the title it was given", req.context)), "refine",
                             act="refined")
    #  W1708 (P5.13 FU-2006) - A CARE PLAN, OR A CARE TOOL'S DRAFT, IS NOT REWRITTEN HERE: refused before anything is
    #  composed and sent to the Care page's form, which applies the Care checks and says its tier (_refuse_care1708)
    _refuse_care1708(req)
    #  G184 (W3543) - NOR IS COMMENTARY ON A VERSE, before a model is called (the Owner's ruling of 27 December 2026): an
    #  instruction that asks for it, of the draft's verse or another; a draft of the study notes page; or a draft that
    #  carries that page's headings. The person's own draft is returned as it was, with what they can do
    from agentic_core.religious_domain import verse_commentary as _vc184
    if (str(req.source_endpoint or "").split("?")[0].rstrip("/") == STUDY_NOTES184 or _vc184.asks(req.instruction, req.previous)
            or _vc184.is_commentary(req.previous)):
        from agentic_core.api._ai_provenance import no_reply_evidence
        prov = {"served_by": "none", "is_external": False, "composed": False, "routed_by": "verse_commentary",
                **no_reply_evidence(), "basis": _vc184.RULE}
        return {"refine_id": uuid.uuid4().hex[:10], "refined": req.previous, **_vc184.answer(), "refine_withheld": True,
                "review_note": f"{_vc184.SAID} Your draft is as it was.", "ai_provenance": prov,
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    what = f" ({req.context})" if req.context else ""
    prompt = (
        f"You are refining an existing draft{what}. Apply the user's instruction and return the FULL "
        "improved version (not a diff, not commentary) — keep everything that should stay, change what "
        "the instruction asks, and preserve the original format/structure. Do NOT invent facts that are "
        "not present in or clearly implied by the draft; if the instruction asks for information the draft "
        "cannot support, note that briefly at the end rather than fabricating it.\n\n"
        f"Refinement instruction:\n{req.instruction}\n\n"
        f"Current draft:\n{req.previous}"
    )
    refined, provenance = await ai_text(prompt, "refiner",
        user_text=person_said(req.instruction))
    # §3A (W336) — DRAFT-PRESERVING floor: the deterministic floor cannot genuinely rewrite a
    # draft, and the audit proved its output DISCARDED the user's work entirely. When the floor
    # serves, the user's draft is returned intact with the floor's structured additions appended
    # under an honest label — refinement never loses work, and the capability is never overstated.
    if provenance.get("served_by") == "native" and req.previous.strip():
        refined = (f"{req.previous.rstrip()}\n\n---\n\n"
                   f"### Refinement additions (in-house structured floor — the draft above is "
                   f"preserved verbatim; a full rewrite needs the owned model)\n\n{refined}")
    #  W671 (OWNER RULING 2026-10-11) - A MODEL'S REWRITE OF RELIGIOUS CONTENT IS MODEL-COMPOSED RELIGIOUS
    #  CONTENT. Every Religion tool result offered "Refine this output", and what came back was shown with no
    #  scholar gate - the one path round the rule the research tools now follow. The gate is HERE, at the
    #  route, so any caller meets it: a draft that came from a Religion tool, or whose text or instruction
    #  names a religious subject, is rewritten only under the same rule. Unapproved, the person's draft is
    #  returned as it was and the rewrite is queued for a named scholar; nothing composed is shown.
    _review668 = {}
    _religious = _religious_reason(req, refined if provenance.get("served_by") != "native" else "")
    if _religious and provenance.get("served_by") != "native":
        from agentic_core.api.religion import _scholar_gated, _review_fields
        #  W817 (FU-841) - THE APPROVAL IS OF THIS REWRITE OF THIS DRAFT. The key held only the rewrite's hash,
        #  so an identical rewrite of another draft was released by the same approval, and the queue item's
        #  reference held only the instruction. The draft's hash is in the key (its tool segment stays "refine",
        #  so the item counts towards the refine queue as before) and the reference names the draft.
        from agentic_core.api import scholar_review as _sr817
        _draft817 = " ".join((req.previous or "").split())
        _shown, _held, _sr_state, _note = _scholar_gated(
            "refine:" + _sr817.body_hash(_draft817)[:16], refined,
            f"{req.instruction} (rewriting a draft that begins: {_draft817[:140]})", (), provenance)
        if _sr_state.get("state") == "approved":
            refined = _shown            # the text the gate approved, exactly - not the route's own copy of it
        else:
            refined = req.previous
            #  the quality figures in the provenance were measured on the rewrite that is not being shown
            provenance = {k: v for k, v in (provenance or {}).items() if k != "quality_assurance"}
            provenance["quality_assurance_basis"] = ("not reported: it was measured on a rewrite that is "
                                                     "withheld, and says nothing about the draft returned")
        _review668 = {**_review_fields(_note, _sr_state), "refine_withheld": _sr_state.get("state") != "approved",
                      "religious_basis": _religious}
    answer = {
        "refine_id": uuid.uuid4().hex[:10],
        "refined": refined,
        #  what the religious-content reading rests on, when it found nothing: a word list, which cannot clear
        **({} if _religious else {"religious_screen": RELIGIOUS_NONE1708}),      # W1708 review 1: said once
        **_review668,
        "ai_provenance": provenance,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    #  W1708 (FU-2006) - what it went through, beside its tier (ai_provenance.review), for the page that keeps it
    answer["checks"] = _checks1708(answer, _religious, (provenance or {}).get("served_by"))
    return answer
