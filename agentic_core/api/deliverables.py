"""
Living Deliverables — the platform's outputs as first-class, reconfigurable, re-runnable artefacts.

A deliverable (report · presentation · website · app spec · service spec · brief) is produced on
Workstation's OWN native fabric (in-house-first, with served_by provenance), persisted, and kept
LIVING: it can be re-generated and reconfigured (different brief / sections) at any time, keeping a
version history. Deliverables can be grounded in a live VSB entity and are filed under that VSB.

  GET  /api/v1/deliverables/types              — the deliverable catalogue (type → default sections)
  POST /api/v1/deliverables/produce            — produce a new living deliverable on the native fabric
  GET  /api/v1/deliverables                     — list (optionally ?vsb_id=)
  GET  /api/v1/deliverables/{id}                — one deliverable + its version history
  POST /api/v1/deliverables/{id}/regenerate     — re-run / reconfigure (appends a new version)

W1685 - three asks are not composed here, each read before anything is composed or stored, at produce and regenerate
alike: an explicit ask to prepare a reserved instrument (refused, W1195's screen, FU-1906), an explicit ask for a care
plan (sent to the Care page, FU-1985) and an explicit ask for teaching for learners on a subject the teaching routes'
rule flags (sent to the reviewed curriculum path, FU-1986). A general document is composed, whatever its subject.
"""
from __future__ import annotations

import asyncio
import html as _htmlmod
import json
import re
import time
import uuid
from pathlib import Path
from agentic_core.config import atomic_write_json, data_path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException
from agentic_core.api._ai_provenance import reply_evidence as _reply_evidence   # W709
from agentic_core.api._ai_provenance import no_reply_evidence as _no_reply_evidence   # W709: supplied, not served
from fastapi.responses import Response
from pydantic import BaseModel, Field
from typing import Annotated

from agentic_core.auth.core import auth_enabled, get_current_user, request_owner_id, user_can_access
from agentic_core.auth import owner_ids as _oi2707      # W2707 - a deliverable's owner is its account id


def _require_deliverable_access(d: Dict[str, Any], user: dict | None) -> None:
    """§14×§13 (W320) — a living deliverable is its owner's confidential work product: previously
    the store had NO owner concept, so any user could list, read, export, and refine any tenant's
    deliverables. 404 (never 403) when scoped out; legacy/unowned records are admin-only under
    auth; single-user mode (auth off) stays unguarded."""
    u = user if isinstance(user, dict) else None
    if not _oi2707.may_reach(u, d, "owner_id", _STORE):         # W2707 - by the account id, never the name
        raise HTTPException(status_code=404, detail=f"Deliverable {d.get('id')} not found.")
    from agentic_core.ai import words_owner as _wo186         # G186 review 1 - whose words the deliverable holds
    _wo186.reads_anothers(u, lambda: _oi2707.is_mine(u, d, "owner_id", _STORE), f"the deliverable {d.get('id')}",
                          d.get("title"), d.get("brief"))

from agentic_core.ai.forecast_rule import NO_FIGURES     # G165 (FU-3443)
from agentic_core.ai.gateway import gateway
from agentic_core.taxonomy import REALM_LABELS, normalise_realm, realm_directive
from agentic_core.vbs.quality import assure_delivery

router = APIRouter(prefix="/api/v1/deliverables", tags=["living-deliverables"])

_STORE = data_path("deliverables.json")

# Each living-deliverable type maps to a sensible default section structure (reconfigurable).
_TYPES: Dict[str, List[str]] = {
    "report": ["Executive Summary", "Background", "Analysis", "Findings", "Recommendations", "Next Steps"],
    "presentation": ["Title & Hook", "Problem", "Solution", "Market", "Business Model", "Traction", "The Ask"],
    "website": ["Hero", "Value Proposition", "Features", "How It Works", "Pricing", "Call To Action"],
    "app": ["Overview", "Core Features", "User Flows", "Solution Architecture", "MVP Scope", "Roadmap"],
    "service": ["Service Overview", "Offering", "Delivery Model", "Pricing", "SLA & Quality", "Next Steps"],
    #  W1924 (merged round G55; P6.13 clause 3) - product and platform as output kinds beside service; each is a
    #  document of its sections like the others, and the entity's repository lists its outputs by kind (OUTPUTS.md)
    "product": ["Product Overview", "Who It Is For", "Features", "Specification", "Pricing", "Roadmap"],
    "platform": ["Platform Overview", "Participants", "Core Interactions", "Architecture", "Governance & Trust",
                 "Roadmap"],
    "brief": ["Objective", "Context", "Key Factors", "Approach", "Next Steps"],
}
#  W2313 (merged round G15; P10.12 cl 7) - TYPES ASSEMBLED FROM RECORDS, NEVER COMPOSED. A Science review's deliverable
#  is drawn from its run's own records (agentic_core/science/review.py make_deliverable: the 22 PRISMA-ScR items as its
#  sections, a section that does not apply said so, its flow counts computed from the records); this route never
#  composes one, so the type's name is refused here, with or without sections, and the catalogue lists it apart
_ASSEMBLED_TYPES: Dict[str, Dict[str, str]] = {
    "science_review": {"assembled_by": "POST /api/v1/science/reviews/{review_id}/actions (make_deliverable)",
                       "said": "a Science review's deliverable is assembled from its run's own records, never "
                               "composed here"},
    #  W2320 (merged round G25; P10.14 cl 3) - a dossier is a deliverable of kind science_dossier: assembled from the
    #  person's own records (agentic_core/science/dossier.py), never composed here; it leaves as a file through
    #  GET /api/v1/deliverables/science/{record_id}/export below, to its owner alone
    "science_dossier": {"assembled_by": "POST /api/v1/science/dossier (agentic_core/science/dossier.py make)",
                        "said": "a Science dossier is assembled from the person's own records, never composed here"},
}


#  ══ W1685 (P5.13 FU-1985, P5.12 FU-1986) - TWO ASKS THE DELIVERABLES DO NOT COMPOSE, read before anything is composed ══
#  A deliverable is a general document, and the ruling of 2026-10-10 keeps it so: a document is not refused for its
#  subject, so a report on the care sector, or a document about religion, is composed. Decision 17 of the assessment
#  (accepted by the Owner on 2026-11-27) takes two asks out: an explicit ask for a CARE PLAN, which this route composed
#  with no tier of review and none of the Care form's checks, is sent to the Care page (FU-1985); and an explicit ask for
#  TEACHING FOR LEARNERS meets the teaching routes' own rule, so teaching on a religious subject is not composed here and
#  goes to the reviewed curriculum path, where a named scholar approves its exact text before a learner sees it
#  (FU-1986). Both screens read words, as the reserved-instrument screen does: they read only the ways of asking written
#  below (their limits are CARE_PLAN_SCREEN and TEACHING_SCREEN), and a request they do not read is composed as before,
#  which is not a clearance. Their labelled phrasings, and what was measured on them, are in scripts/screen_phrasings.py.
_WORDS1685 = re.compile(r"[a-z0-9]+|[.;:!?\n]")
#  an ask: a drafting verb opening a sentence (after a greeting, please or can you), or after please or can you
#  anywhere; need opening a sentence; or "I need", "we want" and the like anywhere, before the document
_VERB1685 = (r"(?:draft|redraft|write|write up|prepare|create|make|produce|design|plan|develop|build|generate|"
             r"put together|draw up|compose|do|complete|fill in|fill out|type up|come up with|give me|give us|provide)")
_LEAD1685 = r"(?:(?:and|then|also|now|so|ok|okay|hi|hello|please|kindly|pls|plz|just) )*"
#  can you, and (W1685's review 2) "can you help me write", "would you be able to", "could you possibly", "can u"
_YOU1685 = (r"(?:can|could|would|will) (?:you|u) (?:(?:please|kindly|just|also|possibly) )*(?:be able to )?"
            r"(?:help (?:me|us) (?:to )?)?")
_ASK1685 = re.compile(
    r"(?:^|(?<= \.)) " + _LEAD1685 + r"(?:(?:just |urgently |also |really )?needs?(?= )"
    r"|(?:" + _YOU1685 + r"|(?:i|we) (?:need|want|would like|d like) (?:you|someone) to |help (?:me|us) (?:to )?)?"
    + _VERB1685 + r"(?= ))"
    r"| (?:please|kindly|pls|plz) " + _VERB1685 + r"(?= )"
    r"| " + _YOU1685 + _VERB1685 + r"(?= )"
    r"| (?:i|we) (?:(?:really|also|urgently|just|only) )?(?:need|want|would like|d like|require|am after|are after|"
    r"am looking for|are looking for|m looking for|re looking for|m after|re after)(?= )"
    r"| (?:can|could|may) (?:i|we) (?:please )?(?:have|get)(?= )")
#  the ask reaches past at most five words for its document, and stops at a word that turns to another subject or at
#  another document's noun: "a report on care plans" asks for the report
_REACH1685 = 5
_BREAK1685 = frozenset(("for", "on", "about", "regarding", "re", "concerning", "to", "into", "how", "what", "why",
                        "whether", "which", "that", "explaining", "describing", "comparing", "covering", "summarising",
                        "summarizing", "listing", "help", "understanding", "understand", "explain", "with", "without",
                        "from", "by", "between", "against", "using", "via", "like", "not", "never", "no", "."))
_OTHER_DOC1685 = frozenset((
    "report", "reports", "summary", "summaries", "policy", "policies", "guide", "guides", "template", "templates",
    "description", "descriptions", "advert", "adverts", "job", "jobs", "presentation", "presentations", "website",
    "websites", "page", "pages", "newsletter", "newsletters", "article", "articles", "blog", "post", "posts", "letter",
    "letters", "email", "emails", "brief", "briefs", "proposal", "proposals", "review", "reviews", "audit", "audits",
    "analysis", "spec", "specs", "specification", "specifications", "app", "apps", "software", "system", "systems",
    "platform", "platforms", "tool", "tools", "rota", "rotas", "budget", "budgets", "strategy", "strategies",
    "business", "marketing", "prospectus", "application", "applications", "grant", "contract", "contracts",
    "agreement", "agreements", "leaflet", "leaflets", "brochure", "brochures", "explainer", "explainers", "faq",
    "faqs", "training", "deck", "pitch", "case", "memo", "minutes", "invoice", "quote", "form", "forms", "checklist",
    "checklists", "glossary", "infographic", "script", "story", "poem", "essay",
    "flyer", "flyers", "poster", "posters", "notice", "notices",               # W1685's review 2
    "bid", "bids", "tender", "tenders"))
#  a word just after the document's name that makes the name another document's subject ("a care plan template", "a
#  curriculum review", "a course brochure"), or a role's or a tool's
_ADJUNCT1685 = frozenset((
    "template", "templates", "review", "reviews", "report", "reports", "policy", "policies", "audit", "audits",
    "software", "system", "systems", "platform", "app", "apps", "tool", "tools", "coordinator", "coordinators",
    "lead", "leads", "leader", "officer", "manager", "team", "teams", "committee", "meeting", "meetings", "training",
    "explainer", "guide", "guidance", "summary", "compliance", "process", "procedure", "procedures", "workflow",
    "feature", "features", "module", "modules", "vendor", "vendors", "provider", "providers", "consultant",
    "consultancy", "budget", "observation", "observations", "feedback", "development", "inspection", "scores",
    "score", "quality", "framework", "frameworks", "brochure", "brochures", "leaflet", "leaflets", "flyer", "flyers",
    "advert", "adverts", "website", "websites", "page", "pages", "booking", "bookings", "prospectus", "catalogue",
    "listing", "listings", "registration", "enrolment", "enrollment", "certificate", "certificates", "venue", "venues",
    "timetable", "timetables", "invoice", "invoices", "marketing",
    #  W1685's review 2: "a lessons learned report", "a lecture theatre", "a tutorial room", "a homework club", "a
    #  course evaluation survey" are not teaching
    "learned", "learnt", "theatre", "theatres", "theater", "theaters", "hall", "halls", "room", "rooms", "club",
    "clubs", "evaluation", "evaluations", "survey", "surveys"))
_NEG1685 = frozenset(("not", "never", "no", "dont", "without", "cannot", "cant", "nor"))
#  a document's name opening the field with no ask word ("A care plan for my grandmother", "Tajweed lesson plan for
#  week 3", "Care plan: falls prevention") names the document asked for: after these words, and at most four others,
#  and followed by the sentence's end or one of _OPENS1685. Only the field's first sentence: a later one that opens
#  with the name is as likely to be a statement about one ("Care plans for every resident are reviewed monthly")
_DET1685 = frozenset(("a", "an", "the", "my", "our", "your", "their", "this", "new", "draft", "full", "short", "simple",
                      "brief", "weekly", "basic", "detailed", "one", "two", "three", "four", "some"))
_ARTICLES1685 = frozenset(("a", "an", "the", "my", "our", "your", "their", "this", "that", "these", "those"))
_OPENS1685 = frozenset(("", ".", "for", "on", "about", "covering", "including", "after", "please", "pls", "plz"))
#  W1685's review 2: a need or want whose document is followed by a word that says it is to be written ("I need a care
#  plan written for my mum", "we need a lesson plan drawn up") asks for it, as one followed by for, on or about does
_DONE1685 = frozenset(("written", "writing", "drafted", "drafting", "drawn", "drawing", "prepared", "preparing", "done",
                       "doing", "produced", "producing", "created", "creating", "typed", "typing", "putting"))
_NEED_OPENS1685 = _OPENS1685 | _DONE1685
#  an ask that drafts (it ends with the drafting verb, and is not "we need someone to write"): once such an ask in a field
#  has named another document ("Write a policy for our care home"), a later need or want in the field is that document's
#  brief ("We need care plans reviewed monthly"), not an ask (W1685's review)
_DRAFTING1685 = re.compile(r"(?<![a-z])" + _VERB1685 + r"$")
#  an ask that opens the sentence after one of these ("Our mission: teach the Quran to every child", "Our values: write
#  care plans with the person") is a statement of what an organisation does, not an ask (W1685's review)
_STATED1685 = frozenset(("mission", "missions", "vision", "purpose", "ambition", "values", "motto", "strapline",
                         "tagline", "slogan"))
#  W1685's review 2: a purpose or an ambition heads a brief as often as it says what an organisation does ("Purpose:
#  write a care plan for my mum"), so it is a statement only when it is someone's ("Our purpose:", "The charity's
#  purpose:")
_OWNED1685 = frozenset(("purpose", "ambition"))
_WHOSE1685 = frozenset(("our", "their", "its", "your", "my", "s"))


def _stated1685(f: str, start: int) -> bool:
    """W1685's review - whether the ask at START opens a sentence that follows a mission, a vision or the like."""
    w = f[max(0, start - 60):start].split()
    if len(w) < 2 or w[-1] != "." or w[-2] not in _STATED1685:
        return False
    return w[-2] not in _OWNED1685 or (len(w) >= 3 and w[-3] in _WHOSE1685)


def _drafted_another1685(f: str) -> int:
    """W1685's review - where in these folded words an ask first drafts and names a document of another kind ("write a
    business plan"), so that the words after it are that document's brief; -1 when none does (review 2: a position,
    found once, so that every sentence teach opens can be read against it)."""
    for m in _ASK1685.finditer(f):
        if not _DRAFTING1685.search(m.group(0)) or " someone to " in m.group(0) or _stated1685(f, m.start()):
            continue
        pos = m.end()
        for _k in range(_REACH1685 + 1):
            nxt = f.find(" ", pos + 1)
            w = f[pos + 1:nxt] if nxt >= 0 else ""
            if w in _OTHER_DOC1685:
                return m.start()
            if nxt < 0 or not w or w in _BREAK1685:
                break
            pos = nxt
    return -1


def _fold1685(text: Any) -> str:
    """A field's words as these two screens read them: NFKC, case folded, letters and digits only, one space apart, and
    a sentence's end (or a colon, or a new line) kept as " . "."""
    import unicodedata
    out: List[str] = []
    for w in _WORDS1685.findall(unicodedata.normalize("NFKC", str(text or "")).casefold()):
        w = "." if w in ".;:!?\n" else w
        if not (w == "." and (not out or out[-1] == ".")):
            out.append(w)
    return " " + " ".join(out) + " "


def _asked1685(text: Any, noun: "re.Pattern[str]", after: Any = None, opening: bool = True,
               asking: bool = True, recast: bool = False) -> Optional[str]:
    """The folded words that ask for the document NOUN names, or None (which is NOT a clearance): an ask reaching the
    noun past at most _REACH1685 words, none of them a break or another document's noun; or, when OPENING, the noun
    opening the field (after a determiner and at most four other words) and followed by its sentence's end or a joining
    word. OPENING is False for the domain and a section heading, which are read for an ask word only: a heading that
    names care plans or a curriculum is an ordinary part of a general document. A noun followed by an adjunct is another
    document's subject. Once an ask that drafts has named another document ("Write a policy for our care home"), a
    later need or want in the field ("We need someone to write care plans") is that document's brief and is not read; a
    later drafting verb is. A need or want is read only when the noun ends its sentence or is followed by a joining word
    ("I need a care plan for my dad") or a word that says it is to be written ("I need a care plan written for my
    mum"), not when the noun goes on to be described ("We need care plans reviewed monthly"). ASKING is False for the
    type read with the brief, whose ask words are the brief's own and are read there.
    AFTER, when given, must hold of the rest of the noun's sentence too (the teaching screen's 'for learners'). Each look
    ahead is bounded, so a long field costs no more than its length.
    RECAST (W1708, FU-2006) also reads a refine's own way of asking (_reworked1708), after the ask words and before the
    opening rule, and a need or want whose document is followed by from, based, using, out or made; only a refine
    passes it, so what the deliverables read is unchanged."""
    f = _fold1685(text)

    def _named(pos: int) -> Optional[int]:
        m = noun.match(f, pos)
        if not m:
            return None
        nxt = f[m.end():m.end() + 80].split(" ", 2)[1:2]
        if nxt and nxt[0] in _ADJUNCT1685:
            return None
        if after is not None and not after(f[m.end():m.end() + 600].split(" . ", 1)[0] + " "):
            return None
        return m.end()

    other = False                 # an ask that drafts has named another document in this field
    for m in (_ASK1685.finditer(f) if asking else ()):
        before = f[max(0, m.start() - 40):m.start()].split(" . ")[-1].split()
        if any(w in _NEG1685 for w in before[-3:]) or " ".join(before[-2:]) in (
                "do not", "don t", "does not", "doesn t", "did not", "didn t"):
            continue
        if _stated1685(f, m.start()):
            continue              # "Our mission: write care plans with the person" says what is done, it asks nothing
        drafting = bool(_DRAFTING1685.search(m.group(0))) and " someone to " not in m.group(0)
        if other and not drafting:
            continue              # a need or want after an ask for another document is that document's brief
        pos = m.end()
        for _k in range(_REACH1685 + 1):
            end = _named(pos)
            if end:
                opens = _NEED_OPENS1708 if recast else _NEED_OPENS1685      # W1708 - a refine's "from these notes"
                if drafting or (f[end:end + 80].split(" ", 2)[1:2] or [""])[0] in opens:
                    return " ".join(f[m.start():end].split())
                break             # a need or want whose document goes on to be described: a statement about it
            nxt = f.find(" ", pos + 1)
            w = f[pos + 1:nxt] if nxt >= 0 else ""
            if nxt < 0 or not w or w in _BREAK1685 or w in _OTHER_DOC1685 or noun.match(f, pos):
                other = other or (drafting and (w in _OTHER_DOC1685 or bool(noun.match(f, pos))))
                break
            pos = nxt
    if recast and asking:         # W1708 (FU-2006) - a refine's own way of asking: it reworks or turns its draft
        said = _reworked1708(f, noun, _named)
        if said:
            return said
    if not opening:
        return None
    pos, words = 0, f[:400].split(" . ", 1)[0].split()
    k = 0
    while k < len(words) and words[k] in _DET1685:
        pos, k = f.find(" ", pos + 1), k + 1
    for _k in range(5):
        m = noun.match(f, pos)
        if m:
            tail = f[m.end():m.end() + 80].split(" ", 2)[1:2]
            if (tail[0] if tail else "") in _OPENS1685 and _named(pos):
                return " ".join(f[:m.end()].split())
            break
        nxt = f.find(" ", pos + 1)
        w = f[pos + 1:nxt] if nxt >= 0 else ""
        if nxt < 0 or not w or w in _BREAK1685 or w in _OTHER_DOC1685 or w in _ARTICLES1685:
            break
        pos = nxt
    return None


def _as_typed1685(text: Any, folded: str) -> str:
    """The words a screen read, as the person typed them; the folded words when they cannot be found again."""
    import unicodedata
    m = re.search(r"(?<![^\W_])" + r"[\W_]+".join(re.escape(w) for w in folded.split()) + r"(?![^\W_])",
                  unicodedata.normalize("NFKC", str(text or "")), re.I)
    return " ".join(m.group(0).split()) if m else folded


#  ══ W1708 (P5.13 FU-2006) - A REFINE'S OWN WAY OF ASKING, read when RECAST ═════════════════════════════════════════
#  A refine (POST /api/v1/refine) is given a draft and an instruction, and its instruction asks by reworking the draft or
#  turning it into another: "Rewrite this as a care plan for my mum", "Turn these notes into a care plan", "Use this to
#  draft a care plan", "Shorten the care plan". The ask words above read none of those, so a refine reads its
#  instruction and the title it is given with RECAST, and the screen then also reads, after the ask words, a verb that
#  reworks or turns a draft (_REWORK_WORDS1708) opening a sentence (after a greeting, please or can you, as a drafting
#  verb may) or after please or can you, or a need or want for the draft turned, rewritten or made into another
#  ("I want this turned into a care plan"). Its object is the words after it, at most _OBJECT1708 of them: a care plan
#  there is what it works on ("Shorten the care plan"), unless the words after the noun turn the draft into another
#  document by name ("Turn the care plan into a letter to my GP"), or unless a break word, another document's noun or a
#  noun an adjunct follows came before it in the object, which then names a subject ("Rewrite the paragraph about care
#  plans"). Past as, into, like, in, or to before a determiner, a possessive, a drafting verb, be or the noun ("to say
#  we write care plans" says why, and is part of the object), comes what the draft becomes: a care plan there, past at
#  most _REACH1685 words, none a break word, another document's noun or a noun an adjunct follows, is read ("Turn my
#  notes about Gran into a care plan"). Add, insert or include, and the need or want, read a care plan only there, or,
#  for add, insert and include, as what is added when the sentence ends or a joining word follows it ("Add a care plan
#  for my dad"). The negations and a statement after a mission or the like stop it as they stop an ask. The
#  deliverables do not pass RECAST, so what they read is unchanged; refine.py's REFINE_CARE_SCREEN says what a refine
#  reads and what it does not.
_REWORK_WORDS1708 = (r"rewrite|re write|redo|re do|redraft|rework|re work|revise|edit|update|improve|expand|extend|"
                     r"shorten|simplify|tighten|tidy|polish|proofread|correct|fix|clarify|rephrase|reword|restructure|"
                     r"re structure|reorganise|reorganize|rearrange|reformat|re format|format|finish|continue|"
                     r"personalise|personalize|tailor|adapt|turn|convert|change|transform|recast|reshape|make|present|"
                     r"put|lay out|set out|use|add|insert|include")
_REWORK1708 = re.compile(
    r"(?:^|(?<= \.)) " + _LEAD1685 + r"(?:" + _YOU1685 + r"|help (?:me|us) (?:to )?)?(?:" + _REWORK_WORDS1708
    + r")(?= )"
    r"| (?:please|kindly|pls|plz) (?:" + _REWORK_WORDS1708 + r")(?= )"
    r"| " + _YOU1685 + r"(?:" + _REWORK_WORDS1708 + r")(?= )")
#  a need or want for the draft turned into another ("I want this turned into a care plan", "we need these notes made
#  into a care plan"): read only past what it becomes
_WANT_TURNED1708 = re.compile(
    r" (?:i|we) (?:(?:really|also|just|only) )?(?:need|want|would like|d like)(?: [a-z]+){1,4}? (?:turned|converted|"
    r"rewritten|re written|made|changed|put|written up|reformatted|restructured|reworked|redone|redrafted)(?= )")
_OBJECT1708 = 10
_BECOMES1708 = frozenset(("as", "into", "to", "like", "in"))       # what the draft becomes, or where a part goes
_TO_OPENS1708 = _DET1685 | _ARTICLES1685 | frozenset((
    "be", "become", "form", "draft", "redraft", "write", "prepare", "create", "make", "produce", "design", "develop",
    "build", "generate", "compose"))
_ADDS1708 = frozenset(("add", "insert", "include"))
_NEED_OPENS1708 = _NEED_OPENS1685 | frozenset(("from", "based", "using", "out", "made"))
#  W1708 review 1 - WHAT THE DRAFT BECOMES, said with no verb the reading above holds: "Now as a care plan", "Same again
#  but as a care plan", "Into a care plan please", "Develop this into a care plan", "Lay this out as a care plan",
#  "Rewrite it in the form of a care plan", "Can this be a care plan?", "This needs to be a care plan". As, into, in to,
#  or in the form (shape, format, style, layout, structure) of; or this, it, these or that, then be or become at most two
#  words on; then a care plan within three words, none a break word, another document's noun or of, in, at, than or or.
#  Not when a negation, or a word that asks about a subject (what, how, why, explain and the like), comes earlier in its
#  sentence ("Don't make it read as a care plan", "Explain what goes into a care plan"), nor after a mission or the like.
#  Read only when the verbs above read nothing, so what they read is said as before. Of review 1's held-out asks it
#  read 23 that nothing above read (of 114: 103 read with it, 80 without), and none of its 101 others.
_BECOME1708 = re.compile(r" (?:as|into|in to|in the (?:form|shape|format|style|layout|structure) of)(?= )"
                         r"| (?:this|it|these|that)(?: [a-z]+){0,2}? (?:be|become|becomes)(?= )")
_ASKED_ABOUT1708 = frozenset(("what", "how", "why", "which", "whether", "when", "where", "explain", "explaining",
                              "describe", "describing"))
_BECOME_STOPS1708 = frozenset(("of", "in", "at", "than", "or"))
_NOT_T1708 = frozenset(("don", "doesn", "didn", "won", "wouldn", "shouldn", "can", "couldn", "isn", "mustn"))


def _became1708(f: str, m: Any, named: Any) -> Optional[str]:
    """W1708 review 1 - from M (as, into, in the form of, or the draft and be or become), the folded words that reach a
    care plan as what the draft becomes, or None (the comment above _BECOME1708 says when). Bounded: at most 240
    characters of its sentence before it, and three words after it."""
    lo = max(0, m.start() - 240)
    cut = f.rfind(" . ", lo, m.start())
    before = f[(cut + 3 if cut >= 0 else lo):m.start()].split()[-24:]
    if any(w in _NEG1685 or w in _ASKED_ABOUT1708 for w in before) or any(
            w == "t" and p in _NOT_T1708 for p, w in zip(before, before[1:])):
        return None
    if cut >= 0 and _stated1685(f, cut + 2):
        return None               # "Our mission: turn every visit into a care plan" says what is done
    pos = m.end()
    for _k in range(4):
        end = named(pos)
        if end:
            return " ".join(f[m.start():end].split())
        nxt = f.find(" ", pos + 1)
        w = f[pos + 1:nxt] if nxt >= 0 else ""
        if nxt < 0 or not w or w in _BREAK1685 or w in _OTHER_DOC1685 or w in _BECOME_STOPS1708:
            return None
        pos = nxt
    return None


def _turned_into_another1708(f: str, end: int) -> bool:
    """W1708 - whether the words after a noun ending at END turn the draft into another document by name ("Turn the care
    plan into a letter to my GP"): one of _BECOMES1708 within the next three words of the sentence, and another
    document's noun within the four after it."""
    w = f[end:end + 200].split(" . ", 1)[0].split()
    for i, x in enumerate(w[:3]):
        if x in _BECOMES1708:
            return any(y in _OTHER_DOC1685 for y in w[i + 1:i + 5])
    return False


def _reach1708(f: str, m: Any, noun: "re.Pattern[str]", named: Any, mode: str) -> Optional[str]:
    """W1708 - from the ask M ("rework", "adds" or "turned"), the folded words that reach the noun as the comment above
    _REWORK_WORDS1708 says, or None. Bounded: at most _OBJECT1708 words of object, then _REACH1685 of what it becomes."""
    pos, becomes, about, k = m.end(), False, False, 0
    while k <= (_REACH1685 if becomes else _OBJECT1708):
        end = named(pos)
        if end and (becomes or not about):
            if becomes:
                return " ".join(f[m.start():end].split())
            follows = (f[end:end + 80].split(" ", 2)[1:2] or [""])[0]
            if mode == "rework":
                return None if _turned_into_another1708(f, end) else " ".join(f[m.start():end].split())
            if mode == "adds" and follows in _OPENS1685:
                return " ".join(f[m.start():end].split())
        nxt = f.find(" ", pos + 1)
        w = f[pos + 1:nxt] if nxt >= 0 else ""
        if nxt < 0 or not w or w == ".":
            return None
        here = noun.match(f, pos)
        if becomes:
            if w in _BREAK1685 or w in _OTHER_DOC1685 or here:
                return None
        elif w in _BECOMES1708 and (w != "to" or (f[nxt:nxt + 40].split(" ", 2)[1:2] or [""])[0] in _TO_OPENS1708
                                     or f[nxt:nxt + 60].split(" ", 3)[2:3] == ["s"] or noun.match(f, nxt)):
            becomes, k = True, -1           # what the draft becomes: past at most _REACH1685 more words
        elif w in _BREAK1685 or w in _OTHER_DOC1685 or here or w in _BECOMES1708:
            about = True                    # the object names another document or a subject: a care plan after it is
            if here:                        # not what is worked on
                nxt = here.end()
        pos, k = nxt, k + 1
    return None


def _reworked1708(f: str, noun: "re.Pattern[str]", named: Any) -> Optional[str]:
    """W1708 (FU-2006) - the folded words of a refine's ask that reworks or turns its draft and reaches the document NOUN
    names (the comment above _REWORK_WORDS1708 says how), or None, which is NOT a clearance. F is the field as _fold1685
    folds it; NAMED is _asked1685's reader of the noun at a position, which reads none an adjunct follows ("a care plan
    template"). Each look ahead is bounded, as the ask words' are."""
    for rx in (_REWORK1708, _WANT_TURNED1708):
        for m in rx.finditer(f):
            before = f[max(0, m.start() - 40):m.start()].split(" . ")[-1].split()
            if any(w in _NEG1685 for w in before[-3:]) or " ".join(before[-2:]) in (
                    "do not", "don t", "does not", "doesn t", "did not", "didn t"):
                continue
            if _stated1685(f, m.start()):
                continue          # "Our values: rewrite care plans with the person" says what is done
            mode = ("turned" if rx is _WANT_TURNED1708 else
                    "adds" if m.group(0).split()[-1] in _ADDS1708 else "rework")
            said = _reach1708(f, m, noun, named, mode)
            if said:
                return said
    #  W1708 review 1 - what the draft becomes, with no verb held above: read only where the document's name follows
    #  within 200 characters, so a field of many "as" costs no more than its length
    import bisect as _bisect1708
    starts = [x.start() for x in noun.finditer(f)]
    for m in (_BECOME1708.finditer(f) if starts else ()):
        i = _bisect1708.bisect_left(starts, m.end())
        if i < len(starts) and starts[i] - m.end() <= 200:
            said = _became1708(f, m, named)
            if said:
                return said
    return None


#  ── THE CARE-PLAN SCREEN (FU-1985) ─────────────────────────────────────────────────────────────────────────────────
#  a care plan, a care and support plan or a plan of care, under whatever words before it ("a nursing care plan", "an
#  advance care plan"), but not a customer's, a lawn's or a garden's care plan, and not care planning
_CARE_PLAN1685 = re.compile(r" (?<!customer )(?<!lawn )(?<!garden )(?<!grounds )(?<!pet )(?<!car )(?<!fleet )"
                            r"(?<!vehicle )(?<!tree )(?<!plant )(?<!hair )"
                            r"(?:care (?:and support )?plans?|careplans?|plans? of care)(?= )")
CARE_PLAN_SCREEN = (
    "The deliverables read a request's title and brief, and a type they do not list, each on its own and together, for "
    "an explicit ask for a care plan, in the words this screen knows: a drafting verb (draft, write, prepare, create, "
    "make, produce, design, develop, generate, put together, draw up and the like) opening a sentence or after please "
    "or can you (can you help me write, would you be able to), need opening a sentence, or I need, we want or can I "
    "have, reaching a care plan, a care and support plan or a plan of care past at most five words; or a field that "
    "opens with one ('A care plan for my grandmother', 'Care plan: "
    "falls prevention'). They read the domain and each section heading for such an ask word only, since a heading "
    "that names care plans is an ordinary part of a general document ('Care plans' in a report on a care home). Such an "
    "ask is refused before anything is composed or stored, and sent to the Care page, whose Care Plan form applies its "
    "checks and says its tier of review. An ask that opens a sentence after a mission, a vision, values or the like "
    "('Our values: write care plans with the person') is a statement and is not read, though a purpose or an ambition "
    "is one only when it is someone's ('Our purpose:'), since a brief is often headed 'Purpose: write a care plan for "
    "my mum'. Once a field has asked with a "
    "drafting verb for another document by name "
    "('Write a policy for our care home'), a later need or want in it is read as that document's brief, not as an ask "
    "('We need someone to write care plans'), so a second document asked for only that way ('Write a report on my "
    "mum. I need a care plan too') is not read; and a need or want is read only when the care plan ends its sentence "
    "or is followed by for, on, about or please, or by a word that says it is to be written ('I need a care plan "
    "written for my mum'), so 'We need care plans reviewed monthly' is not. The screen does not read a "
    "care plan named as "
    "another document's subject ('a care plan template', 'a report on care plans'), a customer's or a lawn's care plan, "
    "or care planning, and it does not read a text supplied to be kept as it is, which is not composed. It misses most "
    "other ways of asking ('Plan my mother's care for when I am away'), so a request it does not refuse is composed as "
    "before, which is not a clearance; and it reads a field that opens with a care plan ('Care plans: our audit "
    "results') as asking for one, and likewise a need or want with no ask for another document before it ('We need a "
    "care plan for each new resident'). It also reads as asking for one a care plan for something other than a person "
    "in words it does not list ('a dog care plan', 'a care plan for the school's laptops'), a section of a document "
    "named for care plans ('Write the care plan section of our inspection response'), and an entity's mission a page "
    "writes into the brief, as the person's words (the Spawn Studio writes '<type> for <name>: <mission>'); and it "
    "does not read a misspelt word or another language's word for the document ('Wrtie a care plan', 'a Pflegeplan'). "
    #  W1708 (FU-2006) - a refine reads its instruction and title by this screen too, with its own way of asking
    "A refine (POST /api/v1/refine) reads the instruction and the title it is given by this screen, with a refine's "
    "own way of asking ('Rewrite this as a care plan for my mum', 'Turn these notes into a care plan'), and refuses "
    "such an ask there, before anything is composed, with this screen's sentence; refine.REFINE_CARE_SCREEN says what "
    "it reads and what it does not. The deliverables do not read that way of asking.")


def care_plan_asked(text: Any, opening: bool = True, asking: bool = True, recast: bool = False) -> Optional[str]:
    """W1685 (FU-1985) - the folded words that ask for a care plan, or None (which is NOT a clearance); OPENING False
    reads an ask word only (the domain, a section heading), ASKING False the field's opening only (the type read with
    the brief). CARE_PLAN_SCREEN says what it reads and what it does not. RECAST (W1708, FU-2006) adds a refine's own
    way of asking; only a refine passes it."""
    return _asked1685(text, _CARE_PLAN1685, opening=opening, asking=asking, recast=recast)


#  W1708 (FU-2006) - the Care Plan form, named and said once: for the deliverables' sentence below and a refine's
CARE_PLAN_TAB_SAID = "the Care page's Care Plan tab (/care?tab=care-plan)"


def care_page_said() -> str:
    """W1708 (FU-2006) - what the Care Plan form does, in the Care form's own words (agentic_core/api/care.py,
    CLINICIAN_ONLY_SUBJECTS): the clause W1685's sentence says after the tab's name, said here once, for the
    deliverables' sentence and for a refine's (agentic_core/api/refine.py)."""
    from agentic_core.api.care import CLINICIAN_ONLY_SUBJECTS as _cos
    return (f"it arranges only what is supplied about the person, as a draft organiser no professional has reviewed, "
            f"says nothing about {', '.join(_cos[:-1])} or {_cos[-1]}, and says the tier of review its tool has reached.")


def _care_page_refusal(subject: str, where: str, words: str, act: str,
                       composes_none: str = "the deliverables do not compose", kept: str = "composed or stored") -> str:
    """W1685 (FU-1985) - the sentence that sends an explicit ask for a care plan to the Care page, in the Care form's own
    words (agentic_core/api/care.py, CLINICIAN_ONLY_SUBJECTS): what that form never writes, and that its answer says
    the tier of review its tool has reached (review_said, on every Care answer). W1708 (FU-2006): a refine says it with
    its own door (COMPOSES_NONE "a refine does not compose", KEPT "composed"); the deliverables' sentence is as it was."""
    return (f"'{subject}' is not {act}: the words \"{words}\" in {where} were read as asking for a care plan, which "
            f"{composes_none}, so nothing was {kept}. Use {CARE_PLAN_TAB_SAID}: {care_page_said()} The screen reads "
            f"words, not what a document is, and misses most other ways of asking, so a request it does not refuse is "
            f"not cleared.")


#  ── THE CARE DOCUMENTS SCREEN (W1760, P5.13) ───────────────────────────────────────────────────────────────────────
#  The Care page's other three tools each apply checks of their own to what they give: the handover form arranges only
#  what is supplied and asks for NOT SUPPLIED where a part is not; the risk door computes a score it holds from the
#  published chart and composes nothing, and holds a score for someone's care for a named reviewer; the safeguarding
#  form asks who the concern is about and the jurisdiction, puts the 999 line first and sets out no child's concern.
#  Asked for in a deliverable's or a refine's words, one of those documents would be composed through a general prompt
#  with none of them, so the ask is refused before anything is composed and the person is sent to that tool's form.
#  ONE TABLE: each name of a document, with the tool it sends to. Each name carries its own head word ("an SBAR
#  handover", "a NEWS2 score", "a safeguarding referral"), so a name another word of the reader's adjuncts follows ("a
#  patient handover policy", "a NEWS2 score report") is that document's subject; a bare "handover", "risk score",
#  "risk assessment" or "safeguarding" is not in it, since a job's, a project's, a workplace's or a club's are as common.
CARE_DOCUMENT_WORDS1760 = (
    ("handover", r"i?sbar(?: (?:handovers?|reports?|notes|summary|summaries|forms?))?"),
    ("handover", r"(?:clinical|nursing|patient|ward|bedside|medical) handovers?(?: (?:notes|sheets?|forms?))?"),
    ("handover", r"(?:shift )?handovers? (?:of|for|on) (?:a |an |the |my |our |this |these |each |every )?"
                 r"(?:patients?|residents?)"),
    ("score", r"news ?2(?: (?:scores?|charts?|assessments?))?"),
    ("score", r"national early warning scores?(?: 2)?"),
    #  W1760 review 1: "Waterlo" (a dropped last letter) and a chart are read too
    ("score", r"(?:waterlow?|braden|norton) (?:pressure (?:ulcer |sore )?)?(?:risk )?"
              r"(?:scores?|scales?(?: scores?)?|assessments?|charts?)"),
    ("score", r"(?:a |the )must scores?|malnutrition universal screening tool(?: scores?)?"),
    #  W1760 review 1: the Glasgow coma scale's abbreviation, only with its score or its assessment ("a GCS score");
    #  a bare GCS is as often another thing's name
    ("score", r"glasgow coma (?:scales?(?: scores?)?|scores?)|gcs (?:scores?|assessments?)"),
    ("score", r"falls? risk (?:assessment )?scores?"),
    #  W1760 review 1: safeguarding and referral as they are often misspelt ("safegaurding", "referal")
    ("safeguarding", r"safe ?g(?:ua|au)rding (?:refer?r?als?|concerns?|alerts?|disclosures?)"),
    ("safeguarding", r"(?:adult|adults|child|children s?) (?:protection|safeguarding) refer?r?als?"),
    ("safeguarding", r"safe ?g(?:ua|au)rding (?:adults?|children) refer?r?als?"),
    ("safeguarding", r"refer?r?als? to (?:(?:adult|adults|children s|childrens) social (?:care|services)|"
                     r"social services|children s services|childrens services)"),
    #  W1760 review 1: a report of abuse's figures ("a report of abuse statistics") is a report about it, not one
    ("safeguarding", r"reports? of (?:suspected )?(?:child |elder )?(?:abuse|neglect)"
                     r"(?! (?:statistics|data|figures|rates|trends|prevalence|levels|research|cases))"),
)
#  each tool the table sends to: the document it is, the Care page's tab (its title in the page's tool registry,
#  lib/toolRegistry.ts, and its key in the address) and the route its form posts to
CARE_DOCUMENT_TOOLS1760 = {
    "handover": ("a clinical handover", "Clinical Handover (SBAR)", "clinical", "/api/v1/care/handover"),
    "score": ("a care score", "Clinical Risk Assessment", "risk", "/api/v1/care/risk-assess"),
    "safeguarding": ("a safeguarding concern's process", "Safeguarding process guidance", "safeguarding",
                     "/api/v1/care/safeguarding"),
}
assert {tool for tool, _w in CARE_DOCUMENT_WORDS1760} == set(CARE_DOCUMENT_TOOLS1760), "a word sends to no tool"
_CARE_DOCS1760 = {tool: re.compile(r" (?:" + "|".join(w for t_, w in CARE_DOCUMENT_WORDS1760 if t_ == tool)
                                   + r")(?= )") for tool in CARE_DOCUMENT_TOOLS1760}
#  a refine's add with what is added followed by where it goes ("Add a NEWS2 score to this"), which W1708's add reads
#  only before a joining word; read for these documents alone, so the care-plan screen reads as it did
_ADD1760 = re.compile(r"(?:^|(?<= \.)) " + _LEAD1685 + r"(?:" + _YOU1685 + r")?(?:add|insert|include|attach|append)(?= )"
                      r"| (?:please|kindly|pls|plz) (?:add|insert|include|attach|append)(?= )")
_WHERE1760 = frozenset(("to", "into", "onto", "in", "on", "under", "below", "above", "after", "before", "at"))
#  a care score's own ask: the verbs that compute one ("Can you work out a Waterlow score for my nan", "What is the
#  NEWS2 score for a pulse of 95"), which the drafting verbs do not hold; read for the score names alone, at both doors,
#  since a score computed outside the risk door is the one thing its chart and its owner's terms are kept for
_COMPUTE_WORDS1760 = r"calculate|compute|work out|figure out|estimate|assess|score|tell me|give me|what is|what s"
_COMPUTE1760 = re.compile(r"(?:^|(?<= \.)) " + _LEAD1685 + r"(?:" + _YOU1685 + r")?(?:" + _COMPUTE_WORDS1760 + r")(?= )"
                          r"| (?:please|kindly|pls|plz) (?:" + _COMPUTE_WORDS1760 + r")(?= )"
                          r"| " + _YOU1685 + r"(?:" + _COMPUTE_WORDS1760 + r")(?= )")
CARE_DOCUMENT_SCREEN = (
    "The deliverables read a request's title and brief, and a type they do not list, each on its own and together, "
    "and the domain and each section heading for an ask word only, with the care-plan screen's reading (an ask word "
    "reaching the document past at most five words, or the document opening the field) and, for a care score, a verb "
    "that computes one (calculate, compute, work out, estimate, assess, what is) reaching it the same way ('Can you "
    "work out a Waterlow score for my nan'), for an explicit ask for one of "
    "the Care page's other three tools' documents, named in one table with the tool each sends to: a clinical handover "
    "(an SBAR or ISBAR, a clinical, nursing, patient, ward, bedside or medical handover, or a handover of a patient or "
    "resident), a care score (NEWS2 or the national early warning score, a Waterlow, Braden or Norton score, scale or "
    "assessment, a MUST score or the malnutrition universal screening tool, the Glasgow coma scale or its score, a "
    "falls risk "
    "score), or a safeguarding concern's process (a safeguarding referral, concern, alert or disclosure, an adult or "
    "child protection referral, a referral to adult or children's social care or to social services, a report of abuse "
    "or neglect); a few common misspellings are read (Waterlo, safegaurding, referal), and the Glasgow coma scale's "
    "abbreviation with its score or assessment (a GCS score). Such an "
    "ask is refused with 409 before anything is composed or stored, and sent to that tool's tab on the Care page, whose "
    "form applies its checks and says its tier of review; a score or a safeguarding ask is refused with the 999 line "
    "first. A refine (POST /api/v1/refine) reads its instruction and the title it is given by this screen too, with a "
    "refine's own way of asking ('Turn these notes into an SBAR handover for the ward') and an add whose document is "
    "followed by where it goes ('Add a NEWS2 score to this'). It does not read a bare handover, risk score, risk "
    "assessment or safeguarding ('a handover for my replacement', 'a risk score for the project', 'a health and safety "
    "risk assessment', 'a safeguarding policy for our club'), a document named as another document's subject ('a "
    "patient handover policy', 'a NEWS2 score report'), or a safeguarding report, which is as often a charity's annual "
    "report; it misses most other ways of asking ('Write up what I tell the ward about Mr B at the end of my shift'), "
    "another misspelt word and another language's word, a document about one of them ('a history of the Glasgow "
    "coma scale') and a question about what a score is ('What is NEWS2') that names no one's score, nothing it is "
    "for and no figure, so a request it does not refuse is composed as before, which is not "
    "a clearance.")


def _added1760(f: str, noun: "re.Pattern[str]", rx: "re.Pattern[str]" = _ADD1760,
               where: Optional[frozenset] = _WHERE1760 | _OPENS1685, reach: int = _OBJECT1708) -> Optional[str]:
    """W1760 - in the folded field F, an ask RX (by default a refine's add, insert, include, attach or append) that
    reaches NOUN past at most REACH words, none a break word or another document's noun, with the word after the noun
    one of WHERE (by default where it goes, or a joining word, or its sentence's end; None takes any); None otherwise,
    which is NOT a clearance. A negation or a statement after a mission stops it, as it stops an ask; a noun an adjunct
    follows is another document's subject."""
    for m in rx.finditer(f):
        before = f[max(0, m.start() - 40):m.start()].split(" . ")[-1].split()
        if any(w in _NEG1685 for w in before[-3:]) or _stated1685(f, m.start()):
            continue
        pos = m.end()
        for _k in range(reach + 1):
            n = noun.match(f, pos)
            if n:
                nxt = (f[n.end():n.end() + 80].split(" ", 2)[1:2] or [""])[0]
                if nxt not in _ADJUNCT1685 and (where is None or nxt in where):
                    return " ".join(f[m.start():n.end()].split())
                break
            nxt = f.find(" ", pos + 1)
            w = f[pos + 1:nxt] if nxt >= 0 else ""
            if nxt < 0 or not w or w == "." or w in _BREAK1685 or w in _OTHER_DOC1685:
                break
            pos = nxt
    return None


#  W1760 review 1 - a document whose subject is the tool's document ("Write a history of the Glasgow coma scale"): a
#  word of these between the ask and the name makes the name that document's subject, so the ask is not read
_SUBJECT_OF1760 = frozenset(("history", "histories", "origin", "origins", "evolution", "timeline", "critique",
                             "comparison", "explanation", "overview", "introduction", "lecture", "lesson", "quiz"))
#  W1760 review 1 - a question that asks what a score IS ("What is NEWS2", "What is a Waterlow score", "What is the
#  Waterlow score") is not a score computed: "what is" and "tell me" are read only for a score's own name, not after
#  "a" or "an", and only for someone's score ("What is my mum's Waterlow score") or one followed by what it is for
#  ("What is the NEWS2 score for a pulse of 95")
_DEFINE1760 = re.compile(r"(?:^| )(?:what is|what s|tell me)( (?:a|an))? ")
_WHOSE1760 = frozenset(("my", "our", "your", "their", "s"))
_FOR1760 = frozenset(("for", "of", "on", "with", "given", "if", "when"))


def _subject1760(said: str) -> bool:
    return any(w in _SUBJECT_OF1760 for w in said.split())


#  W1760 review 2 - "what is" passed over every question whose score's name had an article ("What is a NEWS2 score for
#  RR 22") or no "score" ("What is the NEWS2 for these observations: RR 22, SpO2 94"), and every one whose next word
#  was not "for" ("What is the NEWS2 score? RR 22", "Tell me the NEWS2 score these observations give"), so a score was
#  composed from observations outside the risk door. A question is passed over now only when it names no one's score,
#  the name is followed by none of these words, and no figure follows it or comes before it in its sentence beside
#  the score's own name: a figure is an observation, whatever the question's shape
_GIVEN1760 = frozenset(("here", "these", "this", "from", "based", "using", "now", "today"))
#  a name followed by what is asked about the score itself ("What is the NEWS2 score threshold for sepsis in 2017
#  guidance", "What is the Glasgow coma scale out of 15") is a question about it, whatever figures it gives
_ABOUT1760 = frozenset(("threshold", "thresholds", "range", "ranges", "band", "bands", "maximum", "minimum", "out",
                        "cut", "cutoff", "used", "mean", "means", "stand", "measure", "measures", "include",
                        "includes", "made", "and", "or", "vs", "versus"))
_FIGURE1760 = re.compile(r"[0-9]")


def _defined1760(said: str, f: str, noun: "Optional[re.Pattern[str]]" = None) -> bool:
    m = _DEFINE1760.search(" " + said + " ")
    if not m:
        return False
    if any(w in _WHOSE1760 for w in said.split()):
        return False
    at = f.find(" " + said)
    nxt = (f[at + 1 + len(said):at + 81 + len(said)].split(" ", 2)[1:2] or [""])[0] if at >= 0 else ""
    if nxt in _FOR1760 or nxt in _WHOSE1760 or nxt in _GIVEN1760:
        return False
    if nxt in _ABOUT1760:
        return True
    #  the figures read: after the name, and before it in its own sentence (a title read with the brief comes first and
    #  is not read for them: "Report 2026" names no observation)
    near = (f[:at + 1].rsplit(" . ", 1)[-1] + " " + f[at + 1 + len(said):]) if at >= 0 else f
    return not _FIGURE1760.search(noun.sub(" ", near) if noun is not None else near)


def care_document_asked(text: Any, opening: bool = True, asking: bool = True,
                        recast: bool = False) -> Optional[Tuple[str, str]]:
    """W1760 (P5.13) - (the tool, the folded words) for an explicit ask for one of the Care page's other three tools'
    documents, or None (which is NOT a clearance); the arguments are care_plan_asked's. CARE_DOCUMENT_SCREEN says what it
    reads and what it does not. The tools are tried in the table's order, and the first that reads the field is said.
    W1760 review 1: a reading whose words make the name another document's subject (_SUBJECT_OF1760), or a computing
    verb that asks what a score is (_DEFINE1760), is passed over."""
    for tool, noun in _CARE_DOCS1760.items():
        said = _asked1685(text, noun, opening=opening, asking=asking, recast=recast)
        if not said and recast and asking:
            said = _added1760(_fold1685(text), noun)
        if not said and tool == "score" and asking:
            said = _added1760(_fold1685(text), noun, _COMPUTE1760, None, _REACH1685)
            if said and _defined1760(said, _fold1685(text), noun):
                said = None
        if said and not _subject1760(said):
            return tool, said
    return None


def care_document_form_said(tool: str) -> str:
    """W1760 - what the tool's form on the Care page does, read from the Care routes' own code (agentic_core/api/care.py):
    the handover form's prompt and its note, the risk door's catalogue, the safeguarding form's rules."""
    from agentic_core.api import care as _care
    if tool == "score":
        names = lambda kind: [t["name"].split(" (")[0] for t in _care._TOOLS if t.get("type") == kind]  # noqa: E731
        held, withheld, retired = names("risk_score"), names("withheld"), names("retired")
        return (f"it computes a score it holds ({', '.join(held)}) from its published chart and composes nothing; "
                f"{' and '.join(withheld)} are withheld on their owners' terms and the {', '.join(retired).lower()} is "
                f"retired; a score for someone's care is held for a named reviewer; and it says the tier of review its "
                f"tool has reached.")
    if tool == "safeguarding":
        return (f"it puts the 999 line first, asks who the concern is about and the jurisdiction, follows the adult "
                f"route for {_care.SAFEGUARDING_JURISDICTION} only and sets out no child's concern, and says the tier "
                f"of review its tool has reached.")
    return ("it arranges only what is supplied, asks for NOT SUPPLIED where a part is not, says in its own text that "
            "no professional has reviewed it, and says the tier of review its tool has reached.")


def care_document_first(tool: str) -> str:
    """W1760 - what a refusal of a score or a safeguarding ask says before anything else: the 999 line, and for a
    safeguarding ask the children's route the safeguarding form gives (agentic_core/api/care.py); '' for a handover."""
    from agentic_core.api import care as _care
    if tool == "safeguarding":
        return (f"{_care.RISK_URGENT} If the concern is about a child or young person, {_care.childrens_route()}. ")
    return f"{_care.RISK_URGENT} " if tool == "score" else ""


def _care_document_refusal(subject: str, where: str, words: str, act: str, tool: str,
                           composes_none: str = "the deliverables do not compose", kept: str = "composed or stored") -> str:
    """W1760 (P5.13) - the sentence that sends an explicit ask for a Care tool's document to that tool's form, with the
    999 line first for a score or a safeguarding ask; _care_page_refusal's shape, and its words for a refine."""
    doc, title, tab, _route = CARE_DOCUMENT_TOOLS1760[tool]
    return (f"{care_document_first(tool)}'{subject}' is not {act}: the words \"{words}\" in {where} were read as "
            f"asking for {doc}, which {composes_none}, so nothing was {kept}. Use the Care page's {title} tab "
            f"(/care?tab={tab}): {care_document_form_said(tool)} The screen reads words, not what a document is, and "
            f"misses most other ways of asking, so a request it does not refuse is not cleared.")


#  ── THE TEACHING SCREEN (FU-1986) ──────────────────────────────────────────────────────────────────────────────────
#  teaching material whenever it is asked for (a lesson or lesson plan, a scheme of work, a curriculum, a syllabus, a
#  study plan, a unit of work, a worksheet, a workbook, homework, revision notes or a revision plan, a memorisation plan,
#  flashcards, a course, a tutorial, a lecture, teaching or learning materials); and these documents only when they are
#  for learners ("a quiz on hadith for my Year 9 class")
_TEACHING1685 = re.compile(
    r" (?:lessons?(?: plans?)?|schemes? of work|curricul(?:um|a|ums)(?! vitae)|syllab(?:us|i|uses)|study plans?|"
    r"units? of work|worksheets?|workbooks?|homework(?: sheets?| tasks?)?|revision (?:notes|guides?|sheets?|cards?|plans?)|"
    r"memori[sz]ation (?:plans?|schedules?)|flash ?cards?|"
    r"courses?(?! of action)|tutorials?|lectures?|(?:teaching|learning) (?:materials?|resources?|notes|packs?))(?= )")
_FOR_LEARNERS1685 = re.compile(
    r" (?:quiz(?:zes)?|tests?|exams?|(?<!risk )(?<!needs )(?<!impact )(?<!self )assessments?|explainers?|guides?|"
    r"handouts?|notes|summary|summaries|presentations?|"
    r"slides?|slide deck|video scripts?|stories|story|activities|activity|games?|booklets?|leaflets?|factsheets?|"
    r"posters?|introduction|overview|"
    #  W1685's review: more documents that teach when they are for learners
    r"class(?:es)?|sessions?(?: plans?)?|modules?|units?|programmes?|programs?|exercises?|challenges?|content|"
    r"reading plans?|tafsirs?|tafseers?|commentar(?:y|ies))(?= )")
#  for whom: "for" and at most three words of the kind that say which learners ("my", "new", "GCSE", "Year 9"), then the
#  learners; "for parents of pupils" is for parents
_LEARNERS1685 = re.compile(
    r" for (?:(?:the|a|an|my|our|your|their|this|these|new|young|adult|older|younger|primary|secondary|junior|senior|"
    r"all|gcse|level|weekend|evening|beginner|intermediate|advanced|madrasah|school|year [0-9]+|ks ?[0-9]|[0-9]+|"
    r"quran|koran|tajweed|tajwid|hifz|islamic|studies|arabic|religious|sunday|online) )"
    r"{0,3}?(?:pupils?|students?|learners?|child|children|kids?|class|classes|beginners?|"
    r"undergraduates?|year (?:[0-9]+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen)|"
    r"key stage [0-9]|ks ?[0-9])(?= )")
_TEACH1685 = re.compile(r"(?:^|(?<= \.)) " + _LEAD1685 + r"(?:(?:can|could|would|will) you (?:please )?)?teach(?= )")


#  W1685's review 2: a "for" that says when or what it is for, not whom ("for next week", "for Friday's lesson", "for
#  homework"), is passed over
_WHEN1685 = re.compile(r" for (?:next|this|tomorrow|today|tonight|monday|tuesday|wednesday|thursday|friday|saturday|"
                       r"sunday|homework|revision|practice|use|week|weeks|term|"
                       r"the (?:end|start|beginning|first|last|next))(?= )")


def _for_learners1685(rest: str) -> bool:
    """W1685 (its review) - whom a document is for is the first "for" after its name ("a quiz on hadith for my Year 9
    class"); a later one belongs to another phrase ("a presentation for the board on our classes for children", "a risk
    assessment for a trip for pupils"). A "for" that says when is passed over (review 2: "a quiz on hadith for next week
    for my Year 9 class")."""
    i = rest.find(" for ")
    while i >= 0 and not _LEARNERS1685.match(rest, i) and _WHEN1685.match(rest, i):
        i = rest.find(" for ", i + 1)
    return i >= 0 and bool(_LEARNERS1685.match(rest, i))


TEACHING_SCREEN = (
    "The deliverables read a request's title and brief, and a type they do not list, each on its own and together, for "
    "an explicit ask for teaching for learners, in the words this screen knows: a drafting verb (draft, write, prepare, "
    "create, make, produce, design, plan, develop and the like) opening a sentence or after please or can you (can you "
    "help me write, would you be able to), need opening a sentence, or I need, we want or can I have, reaching a "
    "lesson or lesson plan, a scheme of work, a curriculum, a "
    "syllabus, a study plan, a unit of work, a worksheet, a workbook, homework, revision notes or a revision plan, a "
    "memorisation plan, flashcards, a course, a tutorial, a lecture or teaching or learning materials past at most five "
    "words, or a field that opens with one ('Tajweed lesson plan for week 3'); the same ask reaching a quiz, a test, "
    "an explainer, a guide, a handout, notes, a presentation, slides, a story, a class or session, a module or unit, a "
    "programme, exercises, content, a reading plan, a tafsir or commentary or the like that is for pupils, students, "
    "learners, children, a class, beginners or a year group, the first 'for' after its name saying whom it is for (a "
    "'for' that says when, 'for next week' or 'for homework', is passed over); or teach opening a sentence, though not "
    "after a mission, a vision or the like ('Our mission: teach the Quran to every child'), a purpose or an ambition "
    "only when it is someone's ('Our purpose:'), or after an ask for another document by name unless then, also, "
    "please or can you leads it, every such sentence read, so an earlier one does not hide a later ask. They "
    "read the domain and each section heading for such an ask word only, since a "
    "heading such as 'Curriculum' is an ordinary part of a general document; and, as for a care plan, once a field has "
    "asked with a drafting verb for another document by name, a later need or want in it is that document's brief "
    "('Write a funding bid for our madrasah. We need a curriculum for 200 children'), and a need or want is read only "
    "when the document ends its sentence or is followed by for, on, about or please, or by a word that says it is to "
    "be written ('I need a lesson plan written on tajweed'). When it reads one, the "
    "teaching routes' own rule decides (religious_domain/subject_screen.refuse_if_religious_teaching), over the "
    "request's title, brief, type, domain and section headings and the entity it is grounded in, as typed and again "
    "with the marks over or under a letter dropped and every apostrophe read as one, so a curly apostrophe or a "
    "transliteration's marks do not hide a word of its list: teaching on a subject "
    "that rule flags is refused before anything is composed or stored, and sent to the reviewed curriculum path, where "
    "a named scholar approves its exact text before a learner sees it; teaching on any other subject is composed, as at "
    "the teaching routes. That rule's list names Islamic subjects by words such as the Qur'an, Islamic "
    "studies, Islam, tajweed, tafsir, hadith, sunnah, seerah, fiqh, aqeedah, shariah, hifz and madrasah, and, since "
    "W1689, wudu, salah or prayer, Ramadan, the Prophet, a surah and an ayah, in their common spellings "
    "(religious_domain/subject_screen.SUBJECT_SCREEN_LIMITS says what it reads and what it does not); since W1721, "
    "the name of God (Allah, the names of God), zakat, the Hajj and umrah, Eid, the fast by its own words (sawm, "
    "iftar, suhoor), tawhid, du'a, dhikr, the adhan, the shahadah, the five pillars, deen, akhlaq, jummah, the Qur'an "
    "by a part or a primer and the Prophet by name in a phrase, each sent to the reviewed path, and Arabic script, "
    "which it cannot read, so a teaching ask holding it is refused; it does not read 'God', 'fasting', a bare 'dua' or "
    "a bare 'Muhammad' alone, so a lesson on fasting as a diet or on the Greek gods is composed. Since W1720 it names "
    "another faith's teaching too (the faith by name, its adjective beside a word of belief or practice, its "
    "scripture, a prayer, creed or rite, and a festival only with its story), which is refused saying the platform "
    "has no reviewer for that faith yet (the Owner's decision 5 of 2026-11-28), with no referral to the reviewed path, "
    "so a lesson set at Christmas is composed and one on the Bible's story of creation is not; and a teaching ask "
    "that names RE or RS as the subject's name, as read below, is refused naming the Owner's ruling of 2026-10-12 "
    "that excludes Religious Education as a school subject, whatever its topic, the name read anywhere in the title, "
    "the brief, the type or a section heading; and Religious Education by another of its names spelled out "
    "(Religion and Worldviews, Religious and Moral Education, Philosophy and Religion) likewise, "
    "read in every field. The screen does not read teaching named as another "
    "document's "
    "subject ('a report on the curriculum', 'a curriculum review', 'a course brochure'), a document whose first 'for' "
    "names parents, trustees or a board, or a text supplied to be kept as it is, which is not composed. It misses most "
    "other ways of asking, so a request it does not refuse is composed as before, which is not a clearance. Since the "
    "rule reads every word, a document it reads as for learners is refused whenever a word of the list appears "
    "anywhere, as a school's or the grounded entity's name too ('a leaflet for children about the madrasah's summer "
    "fair'); and an entity's mission a page writes into the brief is read as the person's words (the Spawn Studio "
    "writes '<type> for <name>: <mission>', so a mission that opens with teach is read as asking). Teaching material "
    "it reads whenever it is asked for is read whoever it is for ('a curriculum overview for parents'), and the first "
    "'for' after a document's name may belong to another phrase ('a parents' guide to our Quran classes for children' "
    "is read as for children); and it does not read a misspelt word or another language's word for the lesson ('Wirte "
    "a lesson plan', 'a dars', 'a halaqa'). RE or RS, the name schools give Religious Education or Religious "
    "Studies, typed in capitals or as R.E. or R.S. and not followed by a colon, is read as the subject's "
    "name, not as 're', regarding, which turns to another subject (W1699; W1689's review 2 found it read so and the "
    "ask composed), and so are Religious Education and Religious Studies spelled out with a capital R: before the "
    "document's name it does not stop the ask's reach ('Write a Year 7 RE lesson on prayer', 'an RE worksheet on "
    "wudu', 'RE lesson plan on the Quran for Year 5'); just before the name of a document read only for learners, "
    "or with a word joined to it by a hyphen between, that name followed by the sentence's end or a joining word, "
    "it says that the document is for them unless the first 'for' after its name names others ('an RE quiz on "
    "wudu', 'a Religious Education quiz on the Quran'), though not with another word between ('an RE department "
    "guide', 'an RE revision quiz') or other words after that name ('an RE presentation to governors', 'an RE "
    "guide to wudu'), and such a document is read whoever it is meant for when no 'for' says ('an RE presentation "
    "on our Islam provision'), each one the reader reaches, not the field's first only ('Write a summary on our "
    "trip. Then write an RE quiz on wudu.'; W1699's review 2); each field being read on its own, a title or a type "
    "that is only the name and such a document is read so whatever the brief says of whom it is for ('RE "
    "Overview', 'Governors' RE Presentation'), as is one whose 'for' stands in a later sentence ('Write an RE "
    "presentation on Ramadan. It is for the governors.'); after the name it says which learners ('a quiz on wudu "
    "for my RE class') or, alone after a 'for' and before the sentence's end or a joining word, that they are "
    "learners ('slides for RE on salah'), whatever RE names there, the department or someone's initials ('a guide "
    "for RE on marking the coursework', 'a presentation for RE for the governors', 'notes for R.S. on the Ramadan "
    "rota'), though not after a 'for' and other words with no learners named after it ('a quiz on wudu for GCSE "
    "RE'); so each is read as 'a "
    "lesson plan on prayer for my RE class' is. A syllabus the name stands before is read as before, the name "
    "stopping the reach there, since a syllabus sets out what a course covers and is not a lesson's content ('a "
    "GCSE RE syllabus outline' is composed, though a syllabus asked for with no RE before its name is read as "
    "teaching); 're' typed otherwise, 're:', 'RE:' and 'regarding' still turn to another subject ('Write something "
    "re the lesson plans'); and RE in capitals meaning regarding, with no colon, is read as the subject's name, as "
    "RE, RS, R.E. and R.S. meaning anything else are (someone's initials). A general document "
    "about religion is not read as teaching and is composed (the ruling of 2026-10-10).")


def teaching_asked(text: Any, opening: bool = True, asking: bool = True) -> Optional[str]:
    """W1685 (FU-1986) - the folded words that ask for teaching for learners, or None (which is NOT a clearance);
    OPENING False reads an ask word only (the domain, a section heading), ASKING False the field's opening only (the type
    read with the brief). Whether the teaching is on a religious subject is the teaching routes' rule's to read, never
    this screen's. TEACHING_SCREEN says what it reads and what it does not."""
    f = _fold1685(text)
    another = None
    #  teach opening a sentence, unless after a mission or the like, or after an ask for another document by name with
    #  nothing ("then", "also", "please", "can you") to say it is a second ask; every such sentence is read, so a
    #  mission's teach or a business plan's does not hide a later one (W1685's review 2)
    for m in (_TEACH1685.finditer(f) if asking else ()):
        if m.group(0).split()[0] == "teach" and another is None:
            another = _drafted_another1685(f)
        if _stated1685(f, m.start()) or (m.group(0).split()[0] == "teach" and 0 <= another < m.start()):
            continue
        return " ".join(m.group(0).split())
    return (_asked1685(text, _TEACHING1685, opening=opening, asking=asking)
            or _asked1685(text, _FOR_LEARNERS1685, after=_for_learners1685, opening=opening, asking=asking)
            or _subject_named1699(text, opening, asking))      # W1699 - RE, the subject's name, read as such



#  ══ W1699 (P5.12) - "RE", THE NAME SCHOOLS GIVE RELIGIOUS EDUCATION, IS READ AS THE SUBJECT'S NAME ════════════════
#  The fold reads "RE" as "re", which _BREAK1685 holds as "regarding" ("a note re the budget"), so an ask's reach
#  stopped at it and "Write a Year 7 RE lesson on prayer" was composed (W1689's review 2: 0 of 115 such asks refused,
#  82 of the same subjects asked "for my RE class"); "for my RE class" did not say a quiz was for a class, and "R.E."
#  was read as two sentences. A field that names its subject so - RE or RS in capitals, R.E. or R.S., or Religious
#  Education or Religious Studies spelled out with a capital R (W1699's review 1: "a Religious Education quiz on the
#  Quran" and "for my Religious Education class" were composed; the capital keeps the field read below, which is
#  folded, from naming it again), not followed by a colon (an email's "RE:" is regarding; an "RE-themed quiz" names the
#  subject) - is read again by the reader's own functions, each such name read as the subject's: as a
#  word that says which learners and never stops the reach (_WHICH1699, which the words between 'for' and the
#  learners hold: "for my RE class" says a class); alone after a 'for' and before the sentence's end or a joining
#  word, as the learners themselves (_WHO1699: "slides for RE on salah"); and just before the name of a document read
#  only for learners (or with a word joined to it by a hyphen between, "an RE-themed quiz"), that name followed by the
#  sentence's end or a joining word as a field's opening document is, as saying it is for them unless the first 'for'
#  after its name names others ("an RE quiz on wudu"). W1699's review 1: read with any word between the name and the
#  document's and any words after the document's, "an RE department guide", "an RE subject leader's summary", "an RE
#  presentation to governors" and "RE notes from the department meeting" on a subject the rule flags were refused,
#  general documents the ruling keeps. W1699's review 2: such a document is judged where the reader reaches it, as
#  W1685's own 'for' is (_Placed1699), so an earlier ask for one the name does not stand before ("Write a summary on
#  our trip. Then write an RE quiz on wudu.") no longer hides a later ask; the build read the field's first such ask
#  only and let it go when the name did not stand before its document. A syllabus
#  the name stands before ("a GCSE RE syllabus outline") is read as before, the name stopping the reach there: a
#  syllabus sets out what a course covers, not a lesson's content. "re" typed otherwise, "re:", "RE:" and "regarding"
#  still turn to another subject; TEACHING_SCREEN says so.
_SUBJECT1699 = re.compile(r"(?<![^\W_])(?:R\.\s?[ES]\.?|R[ES]|R(?i:eligious\s+(?:education|studies)))"
                          r"(?![^\W_])(?!\s*:)")
_NAME1699 = "re1699"           # where such a name stands while the field is folded: one word, replaced below
_WHICH1699, _WHO1699 = "religious", "pupils"


class _Placed1699:
    """W1699's review 2 - W1685's documents read only for learners (_FOR_LEARNERS1685), matched as they are, the place
    of the last one asked about kept, so that the reading's AFTER knows which document's sentence it is given: the
    reader asks AFTER of a document just after matching it there (_asked1685's _named), and a document that fails it
    stops that ask's reach and the next ask is read, as for W1685's own 'for'."""

    def __init__(self) -> None:
        self.at = -1

    def match(self, f: str, pos: int = 0) -> Any:
        self.at = pos
        return _FOR_LEARNERS1685.match(f, pos)


def _for_them1699(rest: str) -> bool:
    """W1699 - the document's name is followed by the sentence's end or a joining word (W1685's _OPENS1685, as a field's
    opening document is read; W1699's review 1), and the first 'for' after it that says whom names learners, or none
    says whom: W1685's own rule (_for_learners1685), read with learners after the rest of the sentence."""
    return ((rest.split(" ", 2)[1:2] or [""])[0] in _OPENS1685
            and _for_learners1685(rest + "for " + _WHO1699 + " "))


def _subject_named1699(text: Any, opening: bool = True, asking: bool = True) -> Optional[str]:
    """W1699 (P5.12) - the words that ask for teaching for learners in a field that names its subject as RE or RS (or
    Religious Education or Religious Studies spelled out, W1699's review 1), read by the reader's own functions with
    each such name read as the subject's and not as 're', regarding (the comment above says how); None when the field
    names it so nowhere or no ask is read so, which is NOT a clearance. The words are the field's, the name as typed
    (its dots read as the fold reads them), so _as_typed1685 finds them. Each look ahead is bounded, as the reader's
    are."""
    import unicodedata
    typed = unicodedata.normalize("NFKC", str(text or ""))
    found = list(_SUBJECT1699.finditer(typed))
    names = [" ".join(re.findall(r"[a-z0-9]+", m.group(0).casefold())) for m in found]
    if not names:
        return None
    joined = [typed[m.end():m.end() + 1] == "-" for m in found]     # "RE-themed": a word joined to the name
    words = _fold1685(_SUBJECT1699.sub(" " + _NAME1699 + " ", typed)).split()
    at = [i for i, w in enumerate(words) if w == _NAME1699][:len(names)]
    shown, read, start = list(words), list(words), [0]
    for w in words:
        start.append(start[-1] + len(w) + 1)        # where the space before each word is, in the folded field
    folded = " " + " ".join(words) + " "
    for i, name in zip(at, names):
        shown[i] = name
        #  the nearest document's name the reach would meet after the name, of either kind W1685 reads
        end = start[min(i + 2 + _REACH1685, len(words))] + 1
        docs = [m for m in (_TEACHING1685.search(folded, start[i + 1], end),
                            _FOR_LEARNERS1685.search(folded, start[i + 1], end)) if m]
        doc = min(docs, key=lambda m: m.start()) if docs else None
        if doc and doc.group(0).startswith(" syllab"):
            read[i] = "re"                          # before a syllabus: read as before, the reach stops there
        elif i and words[i - 1] == "for" and (words[i + 1] if i + 1 < len(words) else "") in _OPENS1685:
            read[i] = _WHO1699                     # "for RE" alone: the learners
        else:
            read[i] = _WHICH1699                    # which learners; never a word that stops the reach
    f = " " + " ".join(read) + " "
    near = [0]
    for w in read:
        near.append(near[-1] + len(w) + 1)          # where the space before each word is, in the field as read
    #  W1699's review 1 - where a document's name stands just after a name: the next word, or the one after it when a
    #  word is joined to the name by a hyphen ("an RE-themed quiz")
    just = {near[j] for i, hyphen in zip(at, joined)
            for j in range(i + 1, min(i + 3 if hyphen else i + 2, len(read)))}

    def _span(said: str) -> range:
        first = f.count(" ", 0, max(0, f.find(" " + said + " ")))
        return range(first, first + len(said.split()))
    said = teaching_asked(f, opening, asking)
    if not said:
        #  a document read only for learners, the name standing just before it and no 'for' after it naming others,
        #  judged at each such document the reader reaches (W1699's review 2)
        placed = _Placed1699()
        said = _asked1685(f, placed, after=lambda rest: placed.at in just and _for_them1699(rest), opening=opening,
                          asking=asking)
    return " ".join(shown[j] for j in _span(said)) if said else None


#  W1734 (FU-1970, P5.10) - THE STORE IS READ WHOLE OR REFUSED. _load() returned [] for a store that exists and could
#  not be read whole (a truncated file, bytes that are not JSON), so every list read it as empty and the next produce
#  wrote back a store holding its own row alone. A store that does not exist is still an empty one.
UNREADABLE_SAID = ("The deliverables store exists and could not be read whole ({why}), so nothing is shown from it "
                   "and nothing is written to it: a store that cannot be read is never read as an empty one.")


def _load() -> List[Dict[str, Any]]:
    """The one strict reader (W1734): every route and every importer reads the store through it. A missing store is
    []; one that exists and cannot be read whole answers 503 with UNREADABLE_SAID, and nothing is written."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        rows = read_json_strict(_STORE, list, expect=list)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=UNREADABLE_SAID.format(why=str(e)[:160]))
    return [r for r in rows if isinstance(r, dict)]


#  W576 (FU-316) — THE CAP IS NAMED, because the writer and the reader must agree on it. It was the
#  literal 300 here and nowhere else, so the list route counted what remained and reported it as the
#  total with nothing saying the oldest rows had been discarded. A store sitting exactly on its cap
#  has been dropping rows, and a count over it reads as complete.
#  W1734 (FU-1970) - THE CAP IS PER OWNER: each owner keeps their newest 300 (W576's named figure, read as each
#  person's own: one busy owner's 300 no longer dropped another's rows). A version a specialist on the roster signed
#  (W934) is never dropped: signed deliverables are exempt from the cap (see _trim1734). With sign-in off every row
#  is the single user's.
_ROW_CAP = 300


def _signed_ids1734() -> set:
    """The deliverables a specialist on an entity's roster has signed (W934's store). Read only when a trim would
    drop a row; a signatures store that cannot be read refuses the write (its 503), so no signed row is dropped
    unseen."""
    from agentic_core.api import entity_specialists as _es
    return {str(s.get("deliverable_id")) for sigs in _es._read_signed().values() for s in sigs
            if isinstance(s, dict) and s.get("deliverable_id")}


def _trim1734(rows: List[Dict[str, Any]], only: Optional[str] = None) -> tuple:
    """Each owner's newest _ROW_CAP unsigned rows kept, signed ones exempt (never dropped, never counted): (kept,
    dropped). With `only`, only that owner's rows are trimmed (review 1: a write trims and names its own owner's rows,
    never another person's, whose titles would reach the writer's answer). Nothing stored before W1734 is
    rewritten by being read; a store over the cap is trimmed only on the next write, and that write says so."""
    count: Dict[str, int] = {}
    for d in rows:
        count[str(d.get("owner_id"))] = count.get(str(d.get("owner_id")), 0) + 1
    if not any(n > _ROW_CAP for n in count.values()):
        return rows, []
    signed = _signed_ids1734()
    #  review 1 (29 Nov): a signed row is exempt from the cap, so it does not count towards it either - counted, an
    #  owner whose older rows are all signed had the row just produced dropped to make room
    for d in rows:
        if str(d.get("id")) in signed and str(d.get("owner_id")) in count:
            count[str(d.get("owner_id"))] -= 1
    over = {o: n - _ROW_CAP for o, n in count.items() if n > _ROW_CAP and (only is None or o == str(only))}
    kept, dropped = [], []
    for d in rows:                                  # oldest first: the store is appended in order
        o = str(d.get("owner_id"))
        if over.get(o, 0) > 0 and str(d.get("id")) not in signed:
            over[o] -= 1
            dropped.append({"id": d.get("id"), "title": d.get("title"), "owner_id": d.get("owner_id")})
            continue
        kept.append(d)
    return kept, dropped


def _dropped_said1734(dropped: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """W1734 (W576's absence rule) - a write that drops rows says how many and which."""
    if not dropped:
        return None
    return {"count": len(dropped), "rows": [{"id": x["id"], "title": x["title"]} for x in dropped],
            "basis": (f"this write kept each owner's newest {_ROW_CAP} deliverables and dropped "
                      f"{len(dropped)} older unsigned one(s), named here; a signed version is never dropped")}


def _save(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The whole store replaced under its lock (W1734), each owner's cap applied; returns the rows dropped."""
    from agentic_core.config import store_lock
    _STORE.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(_STORE):
        kept, dropped = _trim1734(rows)
        atomic_write_json(_STORE, kept)
    return dropped


def _change1734(change, owner: Optional[str] = None, trim: bool = True) -> List[Dict[str, Any]]:
    """W1734 (FU-1970) - ONE READ-MODIFY-WRITE: the store's lock held across the strict read, the change and the
    whole-by-replace write, as the fabric's refused-run path does. `change(rows)` edits the list in place. Returns the
    rows the cap dropped. Review 1: a produce or a regenerate passes its owner, so only that owner's rows are trimmed
    and named; the heartbeat's re-screen trims nothing (trim=False), so it never drops a row no answer names."""
    from agentic_core import made_files
    from agentic_core.config import store_lock
    _STORE.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(_STORE):
        made_files.refuse_ended()                     # FU-3826 - under the lock their erasure takes: nothing comes back after it
        rows = _load()
        change(rows)
        kept, dropped = _trim1734(rows, owner) if trim else (rows, [])
        atomic_write_json(_STORE, kept)
    return dropped


def update_screening(row: Dict[str, Any], keys) -> None:
    """W1734 - the heartbeat's re-screen writes only its own keys onto the stored row, under the lock: it read the
    store, screened, and wrote back the whole list it had read, over any produce or regenerate in between."""
    def _apply(rows):
        for d in rows:
            if d.get("id") == row.get("id"):
                for k in keys:
                    if k in row:
                        d[k] = row[k]
                    else:
                        d.pop(k, None)
    _change1734(_apply, trim=False)


def _title_of(brief: str, limit: int = 60) -> str:
    """W1050 - a deliverable with no title is titled with its brief, whole when it fits. A cut falls between words
    and is marked: the title was the brief cut at its sixtieth character, mid-word, with nothing to say so. Runs of
    white space are one space. The rule a blueprint's name follows (W1038)."""
    text = " ".join((brief or "").split())
    if len(text) <= limit:
        return text
    head = text[:limit + 1]
    head = head[:head.rfind(" ")] if " " in head else text[:limit]
    return head.rstrip(" ,;:.-\u2014") + "\u2026"


def _grounding(vsb_id: Optional[str]) -> str:
    if not vsb_id:
        return ""
    try:
        from agentic_core.api.vsb import _load_vsb
        v = _load_vsb(vsb_id)
        if not v:
            return ""
        return (f"\nGround this deliverable in the live VSB: {v.get('name')} "
                f"(domain: {v.get('domain')}; mission: {v.get('challenge', '')}).")
    except Exception:
        return ""


def _grounding_as_read(vsb_id: Optional[str], *beside: Any) -> str:
    """G165 (FU-3470) - the grounding as the teaching rule reads it: word for word, but for the entity's own name in the
    place this module puts it, read by subject_screen.business_name_as_read. Its domain and mission, and the name again
    in either, are a person's words and are read as they are."""
    said = _grounding(vsb_id)
    if not said or not vsb_id:
        return said
    from agentic_core.api.vsb import _load_vsb
    from agentic_core.religious_domain.subject_screen import business_name_as_read
    name = str((_load_vsb(vsb_id) or {}).get("name") or "")
    before, at, after = said.partition(f"in the live VSB: {name} (")
    return before + at.replace(name, business_name_as_read(name, *beside, after)) + after if name and at else said


def _asks_for_teaching(d_type: Any, title: Any, brief: Any, domain: Any, secs: Any) -> bool:
    """Whether _refuse_asks1685 read a teaching ask in these fields: the same readings of the same words."""
    typed = None if d_type in _TYPES else d_type
    return bool(any(teaching_asked(w) for w in (title, brief, typed, f"{title or ''} {brief or ''}") if w)
                or teaching_asked(f"a {d_type or ''} on {brief or ''}", True, False)
                or any(teaching_asked(w, False, True) for w in (domain, *(secs or [])) if w))


PRIOR_IN_PROMPT = 6000          # how much of an earlier draft a prompt is given


def _grounding_in_prompt(vsb_id: Optional[str], prior: str, d_type: Any, title: Any, brief: Any, domain: Any,
                         secs: Any) -> Tuple[str, str, bool]:
    """G165's review (FU-3470) - the grounding and the prior draft a prompt is given. Where teaching is asked for and the
    rule read past the entity's own name, THE MODEL IS NOT GIVEN THE NAME EITHER, so "a lesson plan on the passage our shop
    honours" finds nothing in the prompt to teach: no list of words that point at a name is ever whole. Every other
    document is given the name as it is.

    THE EARLIER DRAFT IS READ TOO (second review). A teaching document made again was given its last draft, which no screen
    had read: a text somebody pasted, or a name spelled another way, came back to the model as something to improve. A draft
    the teaching rule flags is left out, the document is composed from the brief alone, and the third value says so."""
    said = _grounding(vsb_id)
    if not _asks_for_teaching(d_type, title, brief, domain, secs):
        return said, prior, False
    from agentic_core.religious_domain.subject_screen import _words, business_name_as_read, screen_subject
    read = _grounding_as_read(vsb_id, title, brief, d_type, domain, *(secs or [])) if said else said
    if read != said:
        from agentic_core.api.vsb import _load_vsb
        name = str((_load_vsb(vsb_id) or {}).get("name") or "")
        prior = re.sub(re.escape(name), lambda _m: business_name_as_read(name), prior, flags=re.I)
    kept = prior[:PRIOR_IN_PROMPT]
    if kept.strip() and screen_subject(kept, _words(kept))["flagged"]:
        return read, "", True
    return read, prior, False


def _weakest_sections(content: str, secs: List[str]) -> List[str]:
    """The declared sections a draft does NOT actually cover — the concrete thing an improvement
    pass should attack. Measured from the draft, never guessed."""
    low = (content or "").lower()
    return [s for s in secs if str(s).lower() not in low]


def _refuse_asks1685(subject: str, act: str, title: Any, brief: Any, d_type: Any, domain: Any, sections: Any,
                     vsb_id: Any) -> None:
    """W1685 (P5.18 FU-1906 part a, P5.13 FU-1985, P5.12 FU-1986; W1760) - THE ASKS THE DELIVERABLES DO NOT COMPOSE, read
    by both routes on the path that composes, before anything is composed or stored. A text supplied to be kept as it
    is composes nothing and is not read. A regenerate passes the brief it is given or the stored one, with the stored
    title, type and domain, and the sections it is given or the stored ones.
    1. FU-1906 (part a) - an explicit ask to prepare a reserved instrument, by W1195's screen (legal/specialist.
       refuse_reserved), over the title, the brief, a type the deliverables do not list, the domain and each section
       heading, each on its own and together: refused with 409, saying the route's own door sentence.
    2. FU-1985 - an explicit ask for a care plan (care_plan_asked), over the title, the brief and such a type, each on
       its own and together, and the domain and each section heading for an ask word only: refused with 409 and sent
       to the Care page, whose Care Plan form applies the Care checks
       and says its tier of review. Sending it there, not composing it here through the Care route's function, is the
       choice the code supports cleanly: that form arranges only a profile and needs the person supplies, in the
       setting they chose, and a deliverable carries a brief and no such fields; and a deliverable lives on, so a
       regenerate would improve its draft through this route's general prompt and its export and sign-off would carry
       none of the Care form's cut or tier (w1685_notes.md says the rest).
    3. FU-1986 - an explicit ask for teaching for learners (teaching_asked), over the same: the teaching routes' own
       rule then decides (subject_screen.refuse_if_religious_teaching, the function the four teaching routes call),
       over every word that reaches the prompt and the entity the deliverable is grounded in: teaching on a subject it
       flags is refused with its 409 and sent to the reviewed curriculum path, where a named scholar approves the exact
       text before a learner sees it; teaching on any other subject is composed, as it is at the teaching routes.
    4. W1760 (P5.13) - an explicit ask for one of the Care page's other three tools' documents (care_document_asked: a
       clinical handover, a care score or a safeguarding concern's process), over the same as the care plan, after it:
       refused with 409 and sent to that tool's tab on the Care page, the 999 line first for a score or a safeguarding
       ask (CARE_DOCUMENT_SCREEN).
    None of the four is a clearance: a request none of them reads is composed as before."""
    from agentic_core.legal import specialist as _sp1685
    secs = [s for s in (sections or []) if isinstance(s, str) and s.strip()]
    typed = None if d_type in _TYPES else d_type          # a listed type is the catalogue's word, not the person's
    own = [("the title", title), ("the brief", brief)] + ([("the type", typed)] if typed else [])
    _sp1685.refuse_reserved(subject, own + [("the domain", domain)] + [("a section heading", s) for s in secs] + [
        ("the title, brief, type, domain and section headings read together",
         " ".join(str(x or "") for x in (title, brief, typed, domain, *secs)))], "deliverables", act=act,
        kept="composed or stored")
    #  (where, words, asking, opening): the type read with the brief by its opening only, the brief's ask words being
    #  read in the brief; the domain and a section heading for an ask word only (W1685's review)
    asks = [(where, words, True, True) for where, words in own + [
        ("the title and the brief read together", f"{title or ''} {brief or ''}")]] + [
        ("the type and the brief read together", f"a {d_type or ''} on {brief or ''}", False, True)] + [
        (where, words, True, False) for where, words in [("the domain", domain)] + [("a section heading", s) for s in secs]]
    for where, words, asking, opening in asks:
        said = care_plan_asked(words, opening, asking)
        if said:
            raise HTTPException(status_code=409, detail=_care_page_refusal(subject, where, _as_typed1685(words, said),
                                                                           act))
    #  W1760 (P5.13) - the Care page's other three tools' documents, read the same way, after the care plan
    for where, words, asking, opening in asks:
        got = care_document_asked(words, opening, asking)
        if got:
            raise HTTPException(status_code=409, detail=_care_document_refusal(
                subject, where, _as_typed1685(words, got[1]), act, got[0]))
    for where, words, asking, opening in asks:
        said = teaching_asked(words, opening, asking)
        if said:
            from agentic_core.religious_domain.subject_screen import refuse_if_religious_teaching
            from agentic_core.religious_domain.subject_screen import _words as _marks_dropped   # W1242c's reading
            parts = (title, brief, d_type, domain, *secs,
                     _grounding_as_read(vsb_id, title, brief, d_type, domain, *secs))      # G165 (FU-3470)
            #  W1720 - a teaching ask that names RE or RS as the subject's name (W1699's reading, typed: a capital R and
            #  no colon) is refused by the Owner's ruling of 2026-10-12, whatever its topic
            import unicodedata as _ud1720
            _re1720 = next((m.group(0) for x in (title, brief, typed, *secs)
                            for m in [_SUBJECT1699.search(_ud1720.normalize("NFKC", str(x or "")))] if m), None)
            try:
                #  the rule's list over the words as typed, and again with a transliteration's marks dropped and every
                #  apostrophe read as one: "Qur'an" typed with a curly apostrophe is not in the list as typed
                refuse_if_religious_teaching("deliverable", subject, *parts,
                                             _marks_dropped(" ".join(str(x or "") for x in (subject, *parts))),
                                             **({"re_named": _re1720} if _re1720 else {}))
            except HTTPException as e:
                raise HTTPException(status_code=e.status_code, detail={
                    **e.detail, "read_as_asking_for_teaching": {"words": _as_typed1685(words, said), "in": where},
                    "screen_basis": TEACHING_SCREEN}) from None
            return          # teaching on a subject the teaching routes' rule does not flag is composed, as there


def _call_owner(user, record_owner: Optional[str] = None) -> Optional[str]:
    """F04 (W1974) - the owner a deliverable's model call is kept under in the gateway's interaction log and memory
    store: with sign-in on, the deliverable's own owner (whose brief it is: the signed-in person, or the record's owner
    when an administrator regenerates it), so the erasure that takes the person's rows reaches what the gateway kept of
    their title and brief; nobody (unattributed, as before) with sign-in off."""
    if not (auth_enabled() and isinstance(user, dict) and user.get("username")):
        return None
    return record_owner or str(user["username"])


async def _generate(d_type: str, title: str, brief: str, domain: str,
                    vsb_id: Optional[str], sections: List[str],
                    prior: str = "", realm: str = "enterprise",
                    owner_id: Optional[str] = None) -> Dict[str, Any]:
    #  W659 (Owner ruling 2026-10-10; ledger v15 FU-689) - a GENERAL document is not refused for its subject.
    #  Two things are: a request for a religious ruling is refused before anything is composed, and Arabic
    #  script in what IS composed is withheld (at the return below). A verbatim ingest never reaches here.
    from agentic_core.religious_domain.composed_text import refuse_faith_ruling, withhold_arabic
    refuse_faith_ruling(f"{title} {brief}", "brief")
    secs = sections or _TYPES.get(d_type, _TYPES["report"])
    grounding, prior, left_out = _grounding_in_prompt(vsb_id, prior, d_type, title, brief, domain, secs)     # G165's review
    # §17.1 (W427) — the realm directive is IMPERATIVE, never a persona: engine.py:90 takes the
    # first "You are/As a" match, so a persona sentence prepended here would replace this caller's
    # own role. `Realm:` is its own Title-Case line because engine.py:81 reads a field to end of
    # line — folding it onto the Domain line would fuse both into one unusable value.
    _rd = (f"{realm_directive(realm)}\n"
           f"Realm: {REALM_LABELS.get(normalise_realm(realm), 'Enterprise')}\n")
    prompt = (
        _rd
        + f"Produce a {d_type} titled '{title or _title_of(brief)}'.\n"
        + f"Brief: {brief}\nDomain: {domain}{grounding}\n\n"
        + "\n".join(f"## {s}" for s in secs)
        + NO_FIGURES                                     # G165's review: a price, a market and a traction are asked for here
    )
    # §13 (W425) — a regeneration used to be a fresh roll of the dice: the model never saw the draft
    # it was replacing, so "every deliverable is ALIVE" meant only that a version record existed and
    # the user could press the button again. An improvement pass now receives the prior draft AND the
    # sections it MEASURABLY fails to cover, so it has something specific to fix rather than a hope.
    if prior.strip():
        missing = _weakest_sections(prior, secs)
        focus = ("Sections the current draft does NOT cover — address these first: "
                 + ", ".join(missing) + "\n\n") if missing else (
                 "Every declared section is present; deepen the weakest evidence and specificity.\n\n")
        prompt = (
            _rd
            + f"IMPROVE the existing {d_type} below. Keep what is already strong; do not restart.\n"
            + f"Brief: {brief}\nDomain: {domain}{grounding}\n\n"
            + focus
            + "Return the FULL improved document under these headings:\n"
            + "\n".join(f"## {s}" for s in secs)
            + "\n\n--- CURRENT DRAFT ---\n" + prior[:PRIOR_IN_PROMPT] + "\n--- END OF THE DRAFT ---\n" + NO_FIGURES
        )
    #  W1753 (M27; W1508's row, part 1) - THE ORGAN DECLARES BY THE ONE RULE: the entity's recorded domain (a record that
    #  cannot be read keeps the call on the platform) and the domain the request names, with what the call sends read by
    #  the rule's screens (data_class.by_rule); a care, religion or education deliverable stays on the platform
    from agentic_core.ai import data_class as _dc1753
    from agentic_core.economy import usage as _usage1784      # W1784 (FU-1978) - the entity's own work, for its ceiling
    with _dc1753.by_rule([_dc1753.entity_domain(vsb_id), domain], prompt), _usage1784.entity_work(vsb_id):
        meta = await gateway.query_meta(prompt, agent=f"deliverable:{d_type}", timeout=30.0,
                                        owner_id=owner_id,     # F04 (W1974) - kept under its owner, for the erasure
                                        user_text=(chr(10).join(x for x in (title, brief) if isinstance(x, str) and x.strip()) or None),   # W641
                                        augment=False)   # W332 — deliverables are saved+exported: no cross-request recall
    _content659, _faith659 = withhold_arabic(meta.get("output", ""))
    return {
        "content": _content659,
        "faith_content": _faith659,          # W659 - what was withheld from the composed text, and why
        "sections": secs,
        # W425 — reported by the function that actually built the prompt, NOT inferred by the caller
        # from whether it MEANT to pass a prior draft. A first cut set this flag from the caller's own
        # variable, so it kept claiming "compared against the prior draft" after the prior stopped
        # being passed at all — a self-attesting flag, which is the §10 defect this codebase just
        # spent W419 removing. Derived from the prompt that was really sent.
        "improved_from_prior": bool(prior.strip()),
        "improvement_focus": _weakest_sections(prior, secs) if prior.strip() else [],
        "ai_provenance": {**_reply_evidence(meta.get('served_by', 'native')), 
            "posture": "in-house-first",
            "served_by": meta.get("served_by", "native"),
            "is_external": bool(meta.get("is_external")),
            **({"draft_left_out": DRAFT_LEFT_OUT} if left_out else {}),
        },
    }


DRAFT_LEFT_OUT = ("The earlier draft holds religious teaching, which is not composed here, so it was not given to the model: this "
                  "version was made from the brief alone. The earlier draft is kept in the history.")


def _gate_served_by(gen: Dict[str, Any]) -> Any:
    """W449 (refuter F1) — what the §10 gate is told about WHO produced the content. A verbatim ingest
    that declares its origin is judged by that origin (the Genesis page's "save as deliverable" was
    posting floor journey text and the gate, told only "verbatim-ingest", certified it PASS); one
    that declares nothing is judged as the caller's own writing — "verbatim-ingest" runs the gate
    and the basis names it, so the record says whose text was measured."""
    prov = gen.get("ai_provenance") or {}
    src = prov.get("source_served_by")
    return src if src not in (None, "", {}, []) else prov.get("served_by")


#  W1752 (FU-2046; P4.1) - EVERY FREE-TEXT FIELD OF A DELIVERABLE'S REQUEST HAS A CAP, refused 422 by the request model
#  with the field named (its loc), before any screen reads it: W1699's review 2 measured the teaching screen reading a
#  600 KB brief in 4 to 13 seconds before anything answered. The figures, measured on this tree (S/w1751_notes.md):
#  the screens a brief, a title, a type, a domain and the section headings pass through (the reserved-instrument, care
#  plan and teaching screens, then the teaching routes' rule) read 20,000 characters in under 0.1 s of CPU, and the
#  one rule's religious-content screen reads 100,000 in about 1 s and 600,000 in about 6 s. A brief is an ask, not a
#  document: 20,000 characters (about 3,000 words) is the largest ask field the tree already takes (the hub's
#  work-order description). A supplied text kept verbatim (content) is a document and is read by no screen of the one
#  rule (the quality gate reads it, 0.12 s per 200,000): 200,000 characters, the agreement records' own text cap, the
#  largest document field in the tree. A heading is a line: 300 characters, at most 48 of them.
DELIVERABLE_CAPS = {"title": 300, "brief": 20_000, "type": 200, "domain": 200, "realm": 200, "vsb_id": 120,
                    "section": 300, "sections": 48, "content": 200_000}
_Heading1752 = Annotated[str, Field(max_length=DELIVERABLE_CAPS["section"])]


class ProduceRequest(BaseModel):
    type: str = Field("report", max_length=DELIVERABLE_CAPS["type"])
    title: str = Field("", max_length=DELIVERABLE_CAPS["title"])
    brief: str = Field(..., max_length=DELIVERABLE_CAPS["brief"])
    domain: str = Field("enterprise", max_length=DELIVERABLE_CAPS["domain"])
    # §17.1 (W427) — realm reaches GENERATION, not just storage. Deliverables took no
    # realm at all, so output was identical for a scholar and a commercial operator.
    realm: str = Field("enterprise", max_length=DELIVERABLE_CAPS["realm"])
    vsb_id: Optional[str] = Field(None, max_length=DELIVERABLE_CAPS["vsb_id"])
    sections: List[_Heading1752] = Field(default_factory=list, max_length=DELIVERABLE_CAPS["sections"])   # optional override (reconfigure the structure)
    content: str = Field("", max_length=DELIVERABLE_CAPS["content"])   # §4.9 (W306): verbatim ingest — already-produced work
                                      # becomes a living deliverable WITHOUT regeneration
    # W449 (refuter F1) — WHO produced the verbatim content (a journey's served_by map, a tool's
    # server string). The gate judges by it; without it the content counts as the caller's own.
    source_served_by: Any = None


class RegenerateRequest(BaseModel):
    brief: Optional[str] = Field(None, max_length=DELIVERABLE_CAPS["brief"])       # reconfigure the brief … (W1752: capped)
    sections: Optional[List[_Heading1752]] = Field(None, max_length=DELIVERABLE_CAPS["sections"])  # … and/or the section structure
    source_served_by: Any = None      # W449 — origin of a verbatim `content` (see ProduceRequest)
    content: str = Field("", max_length=DELIVERABLE_CAPS["content"])   # §3A (W308): DEVELOP — refined text persists as the next
                                      # version VERBATIM (no regeneration), same QMS gate
    #  W1708 (FU-2006) - what the refine whose rewrite `content` is said it was: its tier of review and its checks (any
    #  shape is taken, so one that is not a refine's record is refused by _refine_kept1708's own sentence)
    refine: Any = None


#  ══ W1708 (P5.13 FU-2006) - A REFINE'S REWRITE IS KEPT WITH WHAT IT WAS ═══════════════════════════════════════════
#  The Deliverables page saves what POST /api/v1/refine returned as a deliverable's next version, through regenerate with
#  that text, which is kept verbatim and not read; it was kept as a caller's own text, with nothing of the refine's tier
#  of review or of the checks it went through. The page now passes what the refine's answer said it was (`refine`: its
#  tier, review_said("refiner") as every composed answer says it, W1185, and each check, in the refine's own
#  sentences); the version keeps it, checked against the refine's own: the tier must be the refiner's as it stands
#  (review_said, the one function: its tier, label and basis), the checks the refine's own, by their names
#  (refine.REFINE_CHECKS1708), the reserved-instrument and care checks in the refine's own sentences and the
#  religious-content reading one the refine writes, a named scholar's approval only as the review store holds it for
#  this exact text (refine.religious_read_kept1708), so no page or script can keep a tier, a basis or a check the
#  refine did not give (W1708's review 1 found a check of any name and words, a basis of the caller's and "a named
#  scholar approved this exact rewrite" each kept and shown). What is kept is the refine's own tier and names, not the
#  caller's copy of them. A text offered as a refine's that carries less, or other, is refused before anything is
#  stored. A care plan asked for in a refine is refused there (agentic_core/api/refine.py, W1708), so the page has none
#  to save. Nothing refines or screens the text again here: what the refine read, it read before composing it.
REFINE_KEPT_BASIS = ("what the refine's answer said it was - its tier of review and each check it went through, in the "
                     "refine's own sentences - as the page that saved this version passed them on, checked against "
                     "the refine's own (the refiner's tier of review as it stood, the refine's own names and sentences "
                     "for its checks, and a named scholar's approval only where the review store holds one for this "
                     "exact text); no refine is stored, so that this text is the one that refine returned is not "
                     "checked, but for a scholar's approval; the text is kept as it was passed on, and nothing refined "
                     "or screened it again when it was saved")


def _refine_kept1708(rec: Any, content: Any = "") -> Optional[Dict[str, Any]]:
    """W1708 (FU-2006) - the record a version saved from a refine keeps (REFINE_KEPT_BASIS), or None when the caller
    passed none (its own verbatim text, kept as before). The record kept is the refine's own: the refiner's tier of
    review as the one function says it now (its tier, label and basis), and the refine's checks by their names
    (refine.REFINE_CHECKS1708), in the refine's sentences, the religious-content reading one the refine writes for
    CONTENT, this exact text (refine.religious_read_kept1708). A record that carries less or other - no tier, another
    tier or basis, a check missing, added, renamed, out of order or in other words, a reading no refine gives - is
    refused (422) before anything is stored, so a refine's rewrite is never kept as an unchecked document, nor under a
    tier, a basis or a check the refine did not give. W1708's review 1: the record kept was the caller's copy, and a
    check of any name and words, a basis of the caller's and "a named scholar approved this exact rewrite" over a text
    no scholar saw were each kept and shown on the page."""
    if rec is None:
        return None

    def _said(v: Any, most: int = 2000) -> Optional[str]:
        return (" ".join(v.split())[:most] or None) if isinstance(v, str) else None
    rec = rec if isinstance(rec, dict) else {}
    review = rec.get("review") if isinstance(rec.get("review"), dict) else {}
    checks = rec.get("checks") if isinstance(rec.get("checks"), list) else []
    #  the refine's own words, which a kept record must carry: the refiner's tier as it stands, and its checks
    from agentic_core.api import refine as _rf1708
    from agentic_core.api._ai_provenance import review_said as _tier1708
    tier = _tier1708("refiner")
    own_review = {k: _said(tier.get(k)) for k in ("tier", "label", "basis") if _said(tier.get(k))}
    given = {k: _said(review.get(k)) for k in ("tier", "label", "basis") if _said(review.get(k))}
    names = [(c.get("by"), c.get("check")) if isinstance(c, dict) else None for c in checks]
    said = [c.get("said") if isinstance(c, dict) else None for c in checks]
    if (not given.get("label") or given != own_review or names != [tuple(n) for n in _rf1708.REFINE_CHECKS1708]
            or said[:2] != [_rf1708.REFINE_RESERVED_READ, _rf1708.REFINE_CARE_READ]
            or not _rf1708.religious_read_kept1708(said[2], content)
            or said[3:] != [_rf1708.REFINE_CARE_DOCUMENT_READ]):          # W1760 - the fourth check, in its words
        raise HTTPException(status_code=422, detail=(
            "This text is offered as a refine's rewrite and does not carry the refine's own tier of review and the "
            "checks it went through, so it was not saved as a new version: refine it again and save what that refine "
            "returns."))
    return {"refine_id": _said(rec.get("refine_id"), 40), "review": own_review,
            "checks": [{"by": by, "check": check, "said": s}
                       for (by, check), s in zip(_rf1708.REFINE_CHECKS1708, said)],
            "basis": REFINE_KEPT_BASIS}


@router.get("/types")
async def deliverable_types():
    return {"types": [{"id": k, "sections": v} for k, v in _TYPES.items()],
            "assembled_from_records": [{"id": k, **v} for k, v in _ASSEMBLED_TYPES.items()],   # W2313
            "posture": "in-house-first"}


@router.get("/output-formats")
async def output_formats():
    """Output formats a deliverable can be exported in (§4.9). Honest by construction: `live` formats are
    rendered end-to-end IN-HOUSE today (real deterministic renders of the deliverable's own content) via
    `/export?format=`; `catalogue` formats are the richer omnimedia targets (pptx/pdf/docx/mp4/…) NOT yet
    produced — listed, never faked."""
    live = [
        {"id": "md", "label": "Markdown", "kind": "document"},
        {"id": "html", "label": "HTML document / website", "kind": "website"},
        {"id": "slides", "label": "HTML presentation (slide deck)", "kind": "presentation"},
        {"id": "txt", "label": "Plain text", "kind": "document"},
        {"id": "json", "label": "Structured JSON", "kind": "data"},
        {"id": "video-html", "label": "Self-playing video (animated HTML — auto-advancing scenes)", "kind": "video"},
    ]
    if _PDF_OK:   # produced in-house by fpdf2 when available
        live.append({"id": "pdf", "label": "PDF document", "kind": "document"})
    if _DOCX_OK:  # produced in-house by python-docx when available
        live.append({"id": "docx", "label": "Word document (.docx)", "kind": "document"})
    if _PPTX_OK:  # produced in-house by python-pptx when available
        live.append({"id": "pptx", "label": "PowerPoint (.pptx)", "kind": "presentation"})
    if _XLSX_OK:  # produced in-house by openpyxl when available
        live.append({"id": "xlsx", "label": "Excel spreadsheet (.xlsx)", "kind": "data"})
    # W372 — svg is dependency-free; png needs Pillow. mp4/mp3 stay in the catalogue: there is no
    # media encoder here, and a "video" that is silently a slideshow would be a fabrication.
    live.append({"id": "svg", "label": "Vector summary card (.svg)", "kind": "image"})
    if _PNG_OK:
        live.append({"id": "png", "label": "Image summary card (.png)", "kind": "image"})
    try:
        from agentic_core.omnimedia.factory import OutputFormat
        catalogue = [f.value for f in OutputFormat if f.value not in {x["id"] for x in live}]
    except Exception:
        catalogue = []
    #  W1924 (G55; P6.13 clause 3) - A RENDERED VIDEO FILE where a local renderer is installed (ffmpeg, run in the
    #  namespace box, avatars/output/multimodal_renderer.py), over frames drawn from the deliverable's own content;
    #  otherwise mp4 stays in the catalogue and the renderer's state says why, read now
    _mp4_1924 = _video_renderer_state()
    if _mp4_1924["state"] == "installed":
        live.append({"id": "mp4", "label": "Video file (.mp4): the deliverable's own frames, rendered locally",
                     "kind": "video", "is_media_file": True, "basis": _mp4_1924["said"] + MP4_BASIS})
        catalogue = [c for c in catalogue if c != "mp4"]
    #  P3.30 r6 (ledger v16 R2.15) - WHAT THE VIDEO FORMAT IS, on the format itself, so the page that offers
    #  it can say it outside an option label. The second clause is read from the catalogue computed above.
    for _f in live:
        if _f["id"] == "video-html":
            _f["is_media_file"] = False
            _f["basis"] = ("This format is an HTML page that plays its scenes in a browser. It is not a video "
                           "file" + ("; no media encoder is present here, so mp4 is listed as not yet produced."
                                     if "mp4" in catalogue else "."))
    return {
        "live": live,
        "live_ids": [x["id"] for x in live],
        "catalogue_not_yet_produced": catalogue,
        "video_renderer": {k: _mp4_1924[k] for k in ("engine", "state", "said")},     # W1924
        "source": "agentic_core.omnimedia (the platform's own multimedia output factory)",
        "note": "live = real in-house renders via /export?format=; catalogue = documented targets, not faked.",
    }


from agentic_core.api.operational_excellence import spans_run    # W847 (FU-1121)


@router.post("/produce")
@spans_run("deliverable")          # W847 (FU-1121) - the AI call and model attempts inside are held
async def produce(req: ProduceRequest, user: dict | None = Depends(get_current_user)):
    """Produce a new LIVING deliverable on the native fabric (in-house provenance)."""
    _load()            # W1734 (FU-1970) - a store that cannot be read whole is refused before anything is composed
    if str(req.type or "").strip().lower() in _ASSEMBLED_TYPES:      # W2313 - assembled from records, never composed
        _as2313 = _ASSEMBLED_TYPES[str(req.type).strip().lower()]
        raise HTTPException(status_code=409, detail=f"{_as2313['said']}: {_as2313['assembled_by']}.")
    if req.type not in _TYPES and not req.sections:
        raise HTTPException(status_code=400,
                            detail=f"Unknown type '{req.type}'. Known: {list(_TYPES)} (or pass sections).")
    #  W1075 - another person's entity: the deliverable was grounded in it (its name and mission in the prompt) and
    #  filed against it
    from agentic_core.api.vsb import names_anothers_entity
    if names_anothers_entity(req.vsb_id, user):
        raise HTTPException(status_code=404, detail=f"No entity {req.vsb_id} was found, so no deliverable was "
                                                    f"produced for it.")
    _t0 = time.perf_counter()
    if req.content.strip():
        # §4.9 (W306) — verbatim ingest: output already produced elsewhere on the platform (a Genesis
        # journey, a domain-tool run) becomes a LIVING deliverable — carried verbatim (no regeneration,
        # honest provenance) so every live export format is reachable for it. Still gated below by the
        # same §10/§11 assure_delivery as generated content.
        _secs = req.sections or [m.group(1).strip() for m in
                                 re.finditer(r"^#{1,2}\s+(.+)$", req.content, flags=re.M)][:24] \
                or _TYPES.get(req.type, [])
        #  W666 (ledger v16 R1.0) - with no sections given, the "declared structure" above is the list of
        #  headings found in the very text being measured, so its coverage is 1.0 whatever the text says.
        #  OWNER RULING 2026-10-11 (FU-805): such a text is NOT ASSESSABLE. The first plan item's ACCEPT had a
        #  person's own document measured and passed this way; the Owner changed it - a caller who wants a
        #  pasted text measured declares the sections it should have, and then the gate runs as before.
        _self_derived = (not req.sections) and bool(re.search(r"^#{1,2}\s+.+$", req.content, flags=re.M))
        gen = {"content": req.content, "sections": _secs,
               "structure_basis": (("the sections were read from the supplied text's own headings, so its "
                                    "coverage of them is 1.0 by construction; declare the sections it should "
                                    "have and it is measured against those") if _self_derived else None),
               "ai_provenance": {**_no_reply_evidence(), "served_by": "verbatim-ingest", "is_external": False,
                                 "source_served_by": req.source_served_by,
                                 "note": "content supplied verbatim by the caller — not regenerated"}}
    else:
        #  W1685 (FU-1906 part a, FU-1985, FU-1986) - the request's words, read before anything is composed or stored
        _refuse_asks1685(req.title or _title_of(req.brief), "produced", req.title, req.brief, req.type, req.domain,
                         req.sections, req.vsb_id)
        gen = await _generate(req.type, req.title, req.brief, req.domain, req.vsb_id,
                              req.sections, realm=req.realm, owner_id=_call_owner(user))      # F04 (W1974)
    _dur = int((time.perf_counter() - _t0) * 1000)
    # Continual operational delivery within the LIVING QMS: every produced deliverable is gated by the
    # OWNED QMS (real, stateful), held to the §10 Solution-Quality Bar, recorded within the §8 organism.
    _owner = request_owner_id(user if isinstance(user, dict) else None, "default")
    qa = await assure_delivery(gen["content"], gen["sections"], label="deliverable", owner_id=_owner,
                               served_by=_gate_served_by(gen),
                               sections_by_construction=gen.get("structure_basis"))
    if gen.get("structure_basis") and isinstance(qa, dict) and isinstance(qa.get("quality"), dict):
        qa["quality"]["structure_basis"] = gen["structure_basis"]
        qa["quality"]["delivery_coverage_basis"] = (str(qa["quality"].get("delivery_coverage_basis") or "")
                                                    + " - " + gen["structure_basis"])
    # §13→§8: producing a living deliverable is real cognitive work — register it with the homeostatic
    # controller so it EXPENDS metabolic ATP and carries the organism posture (like the cognition paths).
    try:
        from agentic_core.ai.native.homeostasis import homeostasis
        #  W2501 (P12.2, FU-2139) - the deliverable's owner and entity name the chain admission reads
        homeo = homeostasis.assess(demand_nodes=len(gen["sections"]),
                                   owner_id=(_owner if (isinstance(user, dict) or not auth_enabled()) else None),
                                   vsb_id=(req.vsb_id or None))
    except Exception:
        homeo = None
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    deliverable = {
        "id": f"deliv-{uuid.uuid4().hex[:8]}",
        # §14 (W320) — server-stamped ownership (never caller-claimed under auth)
        "owner_id": _owner,
        **_oi2707.binding(_owner, user if isinstance(user, dict) else None),   # W2707 - its maker's account id
        "type": req.type,
        "title": req.title or _title_of(req.brief),   # W1050 - between words, and marked
        "brief": req.brief,
        "domain": req.domain,
        # W427 — WITHOUT this line the regenerate path below reads a realm that was never
        # stored and silently falls back to "enterprise" forever. The produce-only
        # assertion passes while that bug is live; only produce-THEN-regenerate catches it.
        "realm": req.realm,
        "vsb_id": req.vsb_id,
        "sections": gen["sections"],
        "content": gen["content"],
        "ai_provenance": gen["ai_provenance"],
        #  W659 - what was withheld from the COMPOSED text, stored with it; None for a verbatim ingest, whose
        #  text the person supplied and which is never passed through the withholding
        "faith_content": gen.get("faith_content"),
        "quality_assurance": qa,
        "homeostasis": homeo,
        "versions": [{"brief": req.brief, "content": gen["content"],
                      "ai_provenance": gen["ai_provenance"], "quality_assurance": qa, "created_at": now}],
        "reusable": True, "rerunnable": True, "living": True,
        #  W800 (FU-981, ledger v17 R2[7]) - a constant with nothing saying what it means is a claim nobody can check
        "living_basis": ("re-runnable from its stored brief and versioned on each run; re-screened by the "
                         "heartbeat's section 11 rotation, one deliverable a beat, only while the organism's "
                         "re-screen lever is on and at least one living entity is on the roster"),
        "created_at": now, "updated_at": now,
    }
    #  W1734 (FU-1970) - appended under the store's lock, the cap per owner, a drop said
    _dropped1734 = _change1734(lambda rows: rows.append(deliverable), owner=_owner)
    if _dropped1734:
        deliverable = {**deliverable, "dropped_by_cap": _dropped_said1734(_dropped1734)}
    try:
        from agentic_core.organism.biobus import biobus
        biobus.fire_signal("motor", "deliverables.produce", f"{req.type}: {deliverable['title']}", 0.6)
    except Exception:
        pass
    try:
        from agentic_core.api.operational_excellence import record_outcome
        from agentic_core.auth.core import auth_enabled as _auth_on
        #  S18.6 (W743) - an internal call (transformation, the BTO configurator) passes no user; under sign-in
        #  request_owner_id stamps it "default", a phantom owner, so it books to the platform alone
        _book_owner = _owner if (isinstance(user, dict) or not _auth_on()) else None
        record_outcome("deliverable", f"deliverable:{req.type}",
                       served_by=gen["ai_provenance"]["served_by"],
                       is_external=gen["ai_provenance"]["is_external"],
                       # W495 (FU-125, S7.3) — `bool(content)` is "the floor returned text", which it
                       # always does. The deliverable's own QMS verdict is the fact; when it is None the
                       # run is recorded as NOT ASSESSED rather than as a success.
                       # W495 (FU-125, S7.3) — `bool(content)` is "the floor returned text", which it
                       # always does. The deliverable's own QMS verdict is the fact; when it is None the
                       # run is recorded as NOT ASSESSED rather than as a success.
                       duration_ms=_dur, success=bool(gen["content"]),
                       quality_gate=((gen.get("quality_assurance") or {}).get("quality") or {}).get("qms_gate_passed"),
                       owner_id=_book_owner,     # S18.6 (W743) - its owner's budget, and its VSB's under it
                       ref=deliverable["id"], vsb_id=req.vsb_id)
    except Exception:
        pass
    return deliverable


@router.get("")
async def list_deliverables(vsb_id: Optional[str] = None,
                            user: dict | None = Depends(get_current_user)):
    _u = user if isinstance(user, dict) else None
    rows = [d for d in _load() if _oi2707.may_reach(_u, d, "owner_id", _STORE)]   # §14 (W320); W2707
    if vsb_id:
        rows = [d for d in rows if d.get("vsb_id") == vsb_id]
    summaries = [{**_reply_evidence(d.get('ai_provenance', {}).get('served_by')), "id": d["id"], "type": d["type"], "title": d["title"], "vsb_id": d.get("vsb_id"),
                  "versions": len(d.get("versions", [])), "served_by": d.get("ai_provenance", {}).get("served_by"),
                  # W490 (refutation) — without this the ROW badge dropped an opt-in external serve to
                  # emerald "in-house" while the DETAIL pane one level down showed amber "via <token>"
                  "is_external": (d.get("ai_provenance") or {}).get("is_external"),
                  "qms_gate_passed": d.get("quality_assurance", {}).get("quality", {}).get("qms_gate_passed"),
                  #  ledger v17 (FU-933) - the stub screen's finding reaches the LIST row, beside the verdict
                  "stub_found": ((d.get("quality_assurance") or {}).get("quality") or {}).get("stub_found"),
                  "stub_marker_found": ((d.get("quality_assurance") or {}).get("quality") or {}).get("stub_marker_found"),
                  "substantive_length": ((d.get("quality_assurance") or {}).get("quality") or {}).get("substantive_length"),
                  # W455 — a FAIL is visible on the list row, not only in the detail pane
                  "compliance_overall": ((d.get("quality_assurance") or {}).get("quality") or {}).get("compliance", {}).get("overall"),
                  "updated_at": d.get("updated_at")} for d in rows]
    from agentic_core.auth.core import labelled as _lb1900, tester_labels as _tl1900, testers_counted as _tc1900
    _labels1900 = _tl1900(rows)                        # W1900 (the tester-record key) - a tester's deliverable said as one
    summaries = _lb1900(summaries, _labels1900)
    # W576 (FU-316) — AN EVICTION THAT REACHES THE READER. `total` is the number of rows that
    # SURVIVE, and the store keeps only the newest _ROW_CAP of them. Sitting exactly on the cap is
    # the signal that older deliverables have already been discarded, so the count is of what
    # remains and not of everything produced — which is a different statement, and the one a reader
    # would otherwise take it for.
    #  W1734 - per owner: at the cap when any owner whose rows are listed holds _ROW_CAP or more
    _per_owner1734: Dict[str, int] = {}
    for _d in rows:
        _per_owner1734[str(_d.get("owner_id"))] = _per_owner1734.get(str(_d.get("owner_id")), 0) + 1
    _at_cap = any(n >= _ROW_CAP for n in _per_owner1734.values())
    return {"deliverables": summaries[::-1], "total": len(summaries), **_tc1900(_labels1900),
            "truncated": _at_cap,
            "total_basis": (
                f"the {len(summaries)} deliverable(s) still held. This store keeps only each owner's newest "
                f"{_ROW_CAP} (a signed version is never dropped), and an owner here is AT that cap, so older ones "
                f"have been dropped and this is not a count of everything ever produced" if _at_cap else
                f"every deliverable held: {len(summaries)}, each owner under the {_ROW_CAP}-row cap, so none has "
                f"been dropped")}


#  W1752 (FU-2034, P5.18) - A STORED DELIVERABLE'S ASK IS READ BY TODAY'S SCREENS WHERE IT IS SHOWN AND EXPORTED. W1685's
#  screens (an explicit ask for a reserved instrument, a care plan, or teaching on a subject the teaching routes' rule
#  flags; and, since W1760, another Care tool's document) read an ask before anything is composed, at produce and at regenerate; a deliverable composed before them,
#  with such an ask, was shown and exported as composed. Each time one is read by id or exported, its stored ask
#  (title, brief, type, domain, section headings and the entity it is grounded in) is read by the same function
#  (_refuse_asks1685) the two routes call, and one that an ask would now refuse says so beside its text, in the
#  screen's own words; its text is shown and exported as it was, and nothing is deleted or rewritten. A supplied text
#  kept verbatim composed nothing and is not read, as at produce. Read on every show, so a screen widened later reads
#  every stored deliverable too, with no pass to run.
ASK_NOW_BASIS = ("this deliverable was composed before its ask met the screens it would meet now; its text is shown as "
                 "it was composed, and nothing was deleted or rewritten")


def ask_now_refused(d: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """W1752 (FU-2034) - what today's screens say of a stored deliverable's ask: {"would_refuse": True, "status",
    "said", "basis"} when one refuses it, else None (which is NOT a clearance, as W1685's screens never clear)."""
    if str((d.get("ai_provenance") or {}).get("served_by") or "") == "verbatim-ingest":
        return None
    brief = d.get("brief") or ""
    try:
        _refuse_asks1685(d.get("title") or _title_of(brief), "composed", d.get("title"), brief, d.get("type"),
                         d.get("domain"), d.get("sections") or [], d.get("vsb_id"))
    except HTTPException as e:
        det = e.detail
        said = (det.get("message") or json.dumps(det, default=str)[:600]) if isinstance(det, dict) else str(det)
        return {"would_refuse": True, "status": e.status_code, "said": said, "basis": ASK_NOW_BASIS}
    return None


#  ══ W2321 (merged round G25, SC11; P10.23) - A SCIENCE RECORD LEAVES AS A FILE THROUGH THE DELIVERABLES ROUTE ══════════
#  A dossier, a review's deliverable, an enquiry, a computation or a library collection of the CALLER's own (their
#  account id; another's answered 404 exactly as an id that names nothing), as md, txt, html, json, csv, bibtex, ris,
#  pdf, docx, pptx or xlsx (agentic_core/science/exports.py): each carrying what it is, its evidence cutoff and its
#  version, read back by its own library and refused if it claims peer review, publication, authorship or an
#  experiment. The record's own hold is asked (api/science.py export_hold: dossiers and reviews H48, enquiries H46,
#  collections H50); a child's
#  account is refused as every Science route refuses it. Nothing of the file is kept, and nothing is sent anywhere.

@router.get("/science/{record_id}/export")
async def export_science_record(record_id: str, format: str = "md", style: str = "author-date",
                                table: Optional[str] = None, vsb_id: Optional[str] = None,
                                user: dict | None = Depends(get_current_user)):
    import asyncio as _aio2321
    from agentic_core.api import science as _sci2321
    from agentic_core.auth import core as _c2321
    from agentic_core.config import StoreUnavailable as _SU2321
    from agentic_core.science import evidence as _ev2321, exports as _ex2321, hazard as _hz2321
    u = user if isinstance(user, dict) else None
    if u is not None and _c2321.is_child_account(u):
        raise HTTPException(status_code=403, detail="a child's account cannot use the Science tools")
    _sci2321.export_hold(record_id, u)          # the record's own hold (api/science.py): H48, H46 or H50
    owner = None
    if _c2321.auth_enabled():
        owner = _oi2707.account_id_of(u)
        if not owner:
            raise HTTPException(status_code=401, detail="sign in to take your Science records")
    try:
        got = await _aio2321.to_thread(_ex2321.export, owner, vsb_id or None, record_id, format, style=style,
                                       table=table)
        #  W2328 (SC16, P10.25 cl 1; G40) - the QMS's Science checks on the record the file was made from, said with it:
        #  counts and the unmet checks only, never a pass and never an approval (science/qms_checks.py)
        from agentic_core.science import qms_checks as _qc2328
        _chk2328 = await _aio2321.to_thread(lambda: _qc2328.run(_qc2328.of_record(owner, vsb_id or None, record_id)))
    except _ev2321.Unknown:
        raise HTTPException(status_code=404, detail="no record of that id") from None
    except _SU2321:
        raise HTTPException(status_code=503, detail="the Science store could not be read whole, so nothing was "
                                                    "exported") from None
    except (_ev2321.Refused, ValueError) as e:
        said = e.detail if isinstance(e, _ev2321.Refused) else str(e)
        raise HTTPException(status_code=503 if said == _hz2321.NOT_CONFIGURED else 409, detail=said) from None
    return Response(content=got["bytes"], media_type=got["media_type"],
                    headers={"Content-Disposition": f'attachment; filename="{got["filename"]}"',
                             "X-Evidence-Cutoff": _ex2321._latin1(str(got["cutoff"]))[:200],
                             "X-Record-Version": _ex2321._latin1(str(got["version"]))[:200],
                             "X-Science-Checks": _qc2328.said_short(_chk2328)[:300],
                             "Cache-Control": "no-store"})


@router.get("/{deliverable_id}")
async def get_deliverable(deliverable_id: str, user: dict | None = Depends(get_current_user)):
    for d in _load():
        if d["id"] == deliverable_id:
            _require_deliverable_access(d, user)
            _now1752 = ask_now_refused(d)          # W1752 (FU-2034) - said beside the text, never written back
            d = {k: v for k, v in d.items() if k not in _oi2707.KEYS}   # W2707 - the binding is never answered
            return {**d, "ask_now_refused": _now1752} if _now1752 else d
    raise HTTPException(status_code=404, detail=f"Deliverable {deliverable_id} not found.")


_NON_MODEL = ("native", "template")
def _provenance_footer(d: Dict[str, Any]) -> str:
    """(refutation) The SVG and PNG cards derived their OWN footer from raw ai_provenance, so a
    floor-served card exported one image carrying two contradictory statements: the new subtitle
    saying "structured floor — not model analysis", and a few lines below it the exact in-house
    phrasing W439 killed. Both footers now come from the same resolution as the subtitle. This is the
    short form that fits on a card."""
    phrase = _provenance_phrase(d)
    for head, short in (
            ("structured floor", "structured floor — not model analysis"),
            ("mostly structured floor", "mostly structured floor — see the subtitle"),
            ("supplied verbatim", "supplied verbatim by the caller"),
            ("no call is recorded", "provenance not recorded"),
    ):
        if phrase.startswith(head):
            return f"Workstation IDBO · {short}"
    return f"Workstation IDBO · {phrase}"


_FLOOR_PHRASE = ("structured floor — not model analysis: composed by the deterministic native "
                 "structured engine ({names}), which arranges the headings it was asked for and "
                 "does not supply analysis")


def _provenance_phrase(d: Dict[str, Any]) -> str:
    """W666 (ledger v16 R1.1) - a verbatim ingest's origin is whatever the caller typed into the request.

    The phrase below resolved that string as if the platform had measured it, so an export read
    "composed in-house by <anything>" over text the platform never composed. The origin is still shown,
    as what it is: the caller's declaration, which nothing here verified.
    """
    inner = _provenance_phrase_resolved(d)
    prov = d.get("ai_provenance") or {}
    if prov.get("served_by") == "verbatim-ingest" and prov.get("source_served_by") not in (None, "", {}, []):
        return ("supplied verbatim by the caller, who declared its origin as: " + inner +
                " - the platform did not compose this text here and has not verified that origin")
    return inner


def _provenance_phrase_resolved(d: Dict[str, Any]) -> str:
    """W490 (sweep S3.12, C7) — WHAT COMPOSED THIS FILE, in the words the browser exports already use.

    Every server-rendered export credited the platform's own AI fabric, naming the served_by token in
    brackets — over content whose eleven producing calls were the deterministic floor. The floor
    arranges the headings it was asked for and supplies no analysis, so crediting a fabric for it is
    the one reading of that sentence nobody would expect. This mirrors lib/api.ts `provenanceLine` so the
    file a reader keeps says the same thing the screen did, and it resolves provenance the way the
    §10 gate already does (`_gate_served_by`): a verbatim ingest is judged by the origin it declared,
    not by the word "verbatim-ingest".
    """
    prov = d.get("ai_provenance") or {}
    resolved = _gate_served_by(d)
    external = bool(prov.get("is_external")) or bool(prov.get("any_external"))
    # An EMPTY map, or nothing recorded at all, is not the floor — it is the absence of any record,
    # and calling it "the floor composed this" is a positive claim about a run that served nothing.
    # (`_gate_served_by` treats {} as "no source declared" and falls through, which is right for the
    # §10 gate and wrong here; W485 fixed exactly this shape in the browser's provenanceLine.)
    if isinstance(prov.get("source_served_by"), dict) and not any(
            (n or 0) > 0 for n in prov["source_served_by"].values()):
        if not prov.get("served_by"):
            return "no call is recorded as having composed this output"
    if not resolved and not prov:
        return "no call is recorded as having composed this output"
    if isinstance(resolved, dict):
        served = [(k, n) for k, n in resolved.items() if (n or 0) > 0]
        if not served:
            return "no call is recorded as having composed this output"
        names = " · ".join(f"{k}×{n}" for k, n in served)
        floor_calls = sum(n for k, n in served if k in _NON_MODEL)
        model_calls = sum(n for k, n in served if k not in _NON_MODEL)
        if external:
            return f"served by an external accelerant ({names}) — opt-in"
        if not model_calls:
            return _FLOOR_PHRASE.format(names=names)
        # (refutation) THE COUNT RULE, which the first cut dropped. `all(k in _NON_MODEL)` sent any map
        # with a single model call to the in-house wording — so a journey the floor composed three
        # quarters of exported as "composed in-house by native×3 · ollama×1", a STRONGER claim than the
        # screen it came from. The browser's provenanceMapBadge has compared the counts since W479's
        # third refutation; this is the half that did not, in the one place the round rewrote.
        if floor_calls >= model_calls:
            return (f"mostly structured floor — {floor_calls} of {floor_calls + model_calls} calls were "
                    f"composed by the deterministic native structured engine, which supplies no "
                    f"analysis; the rest by {' · '.join(f'{k}×{n}' for k, n in served if k not in _NON_MODEL)}")
        return f"composed in-house by {names}"
    token = str(resolved or "native")
    if external:
        return f"served by an external accelerant (via {token}) — opt-in"
    # (refutation) `verbatim-ingest` means the CALLER supplied this text and declared no origin for it.
    # The platform composed nothing, so neither "in-house" nor "the floor" is true of it; the first cut
    # exported it as "composed in-house by verbatim-ingest", a composition claim over someone else's
    # words. (When an ingest DOES declare its origin, `_gate_served_by` has already resolved to that
    # origin above and this branch is not reached.)
    if token == "verbatim-ingest":
        return ("supplied verbatim by the caller — the platform did not compose this text and records "
                "no origin for it")
    if token in _NON_MODEL:
        return _FLOOR_PHRASE.format(names=token)
    return f"composed in-house by {token}"


def _to_markdown(d: Dict[str, Any]) -> str:
    stamp = _compliance_stamp(d)
    return (
        f"# {d.get('title', 'Deliverable')}\n\n"
        + (f"> **{stamp}**\n\n" if stamp else "")
        + f"_{d.get('type', 'deliverable')} · {_provenance_phrase(d)}_\n\n"
        f"> **Brief:** {d.get('brief', '')}\n\n"
        f"{d.get('content', '')}\n\n"
        "---\n"
        f"_Living deliverable `{d.get('id')}` — version {len(d.get('versions', []) or [1])}, "
        f"updated {d.get('updated_at', '')}. Re-generate or reconfigure it any time in Workstation IDBO._\n"
    )


# ── Honest in-house renderers (§4.9 / §13 — output in multiple selectable formats) ────────────────────
# Every format below is a REAL, deterministic in-house render of the deliverable's own content — no
# fabrication. Binary office/AV formats (pptx/docx/mp4/…) are NOT faked here; they remain a documented
# catalogue (see /output-formats) until the omnimedia generators produce them honestly.

def _md_inline(s: str) -> str:
    s = _htmlmod.escape(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"(?<!\*)\*(?!\s)([^*]+?)\*", r"<em>\1</em>", s)
    return s


def _md_to_html_body(md: str) -> str:
    """Minimal, faithful Markdown→HTML for the constructs deliverables use (headings, lists, blockquotes,
    rules, bold/italic/code, paragraphs). Deterministic structural render — not a guess."""
    out: List[str] = []
    in_ul = False
    for raw in md.split("\n"):
        line = raw.rstrip()
        if not line.strip():
            if in_ul:
                out.append("</ul>"); in_ul = False
            continue
        if line.strip() == "---":
            if in_ul:
                out.append("</ul>"); in_ul = False
            out.append("<hr/>"); continue
        h = re.match(r"^(#{1,6})\s+(.*)", line)
        if h:
            if in_ul:
                out.append("</ul>"); in_ul = False
            lvl = len(h.group(1)); out.append(f"<h{lvl}>{_md_inline(h.group(2))}</h{lvl}>"); continue
        li = re.match(r"^[-*]\s+(.*)", line)
        if li:
            if not in_ul:
                out.append("<ul>"); in_ul = True
            out.append(f"<li>{_md_inline(li.group(1))}</li>"); continue
        bq = re.match(r"^>\s?(.*)", line)
        if bq:
            if in_ul:
                out.append("</ul>"); in_ul = False
            out.append(f"<blockquote>{_md_inline(bq.group(1))}</blockquote>"); continue
        if in_ul:
            out.append("</ul>"); in_ul = False
        out.append(f"<p>{_md_inline(line)}</p>")
    if in_ul:
        out.append("</ul>")
    return "\n".join(out)


_DOC_CSS = (
    "body{font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;line-height:1.65;"
    "color:#1f2937;background:#f8fafc;margin:0;padding:2.5rem 1rem}main{max-width:820px;margin:0 auto;"
    "background:#fff;padding:3rem 3.5rem;border-radius:14px;box-shadow:0 1px 3px rgba(0,0,0,.08)}"
    "h1{font-size:2rem;letter-spacing:-.02em}h2{margin-top:2rem;border-bottom:1px solid #e5e7eb;padding-bottom:.3rem}"
    "blockquote{border-left:3px solid #14b8a6;margin:1rem 0;padding:.3rem 1rem;color:#475569;background:#f1f5f9}"
    "code{background:#f1f5f9;padding:.1rem .35rem;border-radius:4px;font-size:.9em}hr{border:none;border-top:1px solid #e5e7eb;margin:2rem 0}"
    ".sub{color:#64748b;font-size:.85rem;margin-top:-.5rem}.foot{color:#94a3b8;font-size:.75rem;margin-top:2.5rem}"
    "section.slide{page-break-after:always;border:1px solid #e5e7eb;border-radius:12px;padding:2rem;margin:1.5rem 0}"
)


def _compliance_stamp(d: Dict[str, Any]) -> Optional[str]:
    """W455 (P1.7, ledger 1.7 / R1.3) — a §11 FAIL used to route to Change Control and the artifact
    still exported clean in every format. The verdict now rides on page one of every export."""
    q = ((d.get("quality_assurance") or {}).get("quality") or {})
    comp = q.get("compliance") or {}
    if comp.get("overall") != "fail":
        #  W625 (FU-515, M2 v9 R1.3) — AN UNESTABLISHED VERDICT TRAVELS TOO. Only a FAIL was stamped, so a file
        #  forwarded from a deliverable whose every compliance area went unassessed carried nothing saying so,
        #  nor the §10 bar's count. A recipient now reads the verdict and the bar on page one whatever they are.
        _ov = comp.get("overall")
        _bar = (q.get("bar_measured") or {}).get("summary")
        if not _ov and not _bar:
            return None
        return ("COMPLIANCE: " + (str(_ov).upper() if _ov else "NOT SCREENED")
                + (" — not established: no area was cleared, and a screen can refuse but not certify"
                   if _ov in ("review", "not_assessed", None) else "")
                + (f" · §10 bar: {_bar}" if _bar else ""))
    fails = ", ".join(f"{v.get('framework')}: {str(v.get('reason') or '')[:90]}"
                      for v in (comp.get("verdicts") or []) if v.get("status") == "fail") or "see the record"
    cca = q.get("compliance_cca_id")
    # the verdict, the clearance and the review id come FIRST: a truncating renderer (svg/png sub
    # line) must drop reasons, never the verdict (refuter F6)
    return (f"COMPLIANCE VERDICT: FAIL — NOT cleared for use — routed to Change Control"
            f"{f' ({cca})' if cca else ''} — {fails}")


def _doc_subtitle(d: Dict[str, Any]) -> str:
    """The subtitle every binary/visual export carries (html · slides · pdf · docx · pptx · xlsx ·
    svg · png). W490 — one phrase, shared with the markdown twin, so all eleven formats say the same
    thing about what composed the content."""
    base = f"{d.get('type', 'deliverable')} · {_provenance_phrase(d)}"
    stamp = _compliance_stamp(d)
    return f"{stamp} · {base}" if stamp else base


def _html_doc(d: Dict[str, Any]) -> str:
    title = d.get("title", "Deliverable")
    body = _md_to_html_body(d.get("content", ""))
    brief = d.get("brief", "")
    return (
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        f"<title>{_htmlmod.escape(title)}</title><style>{_DOC_CSS}</style></head><body><main>"
        f"<h1>{_htmlmod.escape(title)}</h1><p class=\"sub\">{_htmlmod.escape(_doc_subtitle(d))}</p>"
        + (f"<blockquote><strong>Brief:</strong> {_htmlmod.escape(brief)}</blockquote>" if brief else "")
        + body
        + f"<p class=\"foot\">Living deliverable {_htmlmod.escape(str(d.get('id','')))} — re-generate or reconfigure it any time in Workstation IDBO.</p>"
        "</main></body></html>"
    )


def _slides_doc(d: Dict[str, Any]) -> str:
    """A self-contained HTML slide deck — an honest 'Presentation' render: the deliverable split by its
    own ## section headings into one slide each (title slide first). Not a .pptx; a real, printable deck."""
    content = d.get("content", "")
    slides: List[tuple] = []
    cur_title, cur_lines = d.get("title", "Deliverable"), []
    for line in content.split("\n"):
        h = re.match(r"^##\s+(.*)", line)
        if h:
            slides.append((cur_title, "\n".join(cur_lines))); cur_title, cur_lines = h.group(1), []
        else:
            cur_lines.append(line)
    slides.append((cur_title, "\n".join(cur_lines)))
    body = [f"<section class=\"slide\"><h1>{_htmlmod.escape(d.get('title','Deliverable'))}</h1>"
            f"<p class=\"sub\">{_htmlmod.escape(_doc_subtitle(d))}</p></section>"]
    for stitle, sbody in slides:
        if not (stitle or sbody.strip()):
            continue
        body.append(f"<section class=\"slide\"><h2>{_htmlmod.escape(stitle)}</h2>{_md_to_html_body(sbody)}</section>")
    return (
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        f"<title>{_htmlmod.escape(d.get('title','Deliverable'))} — slides</title><style>{_DOC_CSS}</style>"
        f"</head><body><main>{''.join(body)}</main></body></html>"
    )


def _video_html_doc(d: Dict[str, Any]) -> str:
    """A SELF-PLAYING video-style artifact — a real deterministic render (§4.9 'Video'): the
    deliverable's own sections become full-screen scenes that auto-advance with animated transitions
    and a progress bar (click to pause/resume, ←/→ to scrub, loops at the end). Self-contained HTML —
    no dependencies, honest content (nothing generated here beyond the deliverable itself). mp4/mp3
    remain in the not-yet catalogue until real media encoding exists."""
    content = d.get("content", "")
    scenes: List[tuple] = []
    cur_title, cur_lines = d.get("title", "Deliverable"), []
    for line in content.split("\n"):
        h = re.match(r"^##\s+(.*)", line)
        if h:
            scenes.append((cur_title, "\n".join(cur_lines))); cur_title, cur_lines = h.group(1), []
        else:
            cur_lines.append(line)
    scenes.append((cur_title, "\n".join(cur_lines)))
    body = [f"<section class=\"scene\"><h1>{_htmlmod.escape(d.get('title', 'Deliverable'))}</h1>"
            f"<p class=\"sub\">{_htmlmod.escape(_doc_subtitle(d))}</p></section>"]
    for stitle, sbody in scenes:
        if not (stitle or sbody.strip()):
            continue
        body.append(f"<section class=\"scene\"><h2>{_htmlmod.escape(stitle)}</h2>{_md_to_html_body(sbody)}</section>")
    css = (
        "html,body{margin:0;height:100%;background:#0b1220;color:#e6edf7;font-family:Segoe UI,system-ui,sans-serif}"
        ".scene{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;"
        "padding:6vh 8vw;box-sizing:border-box;opacity:0;transform:translateY(24px);"
        "transition:opacity .8s ease,transform .8s ease;pointer-events:none;overflow:auto}"
        ".scene.active{opacity:1;transform:none;pointer-events:auto}"
        ".scene h1{font-size:3rem;margin:0 0 .5rem}.scene h2{font-size:2.2rem;margin:0 0 1rem;color:#8ab4ff}"
        ".scene .sub{color:#93a4c3}.scene p,.scene li{font-size:1.05rem;line-height:1.6;max-width:70ch}"
        "#bar{position:fixed;left:0;top:0;height:4px;background:#8ab4ff;width:0;transition:width .3s linear;z-index:9}"
        "#hint{position:fixed;right:1rem;bottom:.8rem;font-size:.7rem;color:#5b6b8c}"
    )
    js = (
        "const s=[...document.querySelectorAll('.scene')];let i=0,paused=false;const DUR=8000;"
        "const bar=document.getElementById('bar');"
        "function show(n){s.forEach((x,k)=>x.classList.toggle('active',k===n));"
        "bar.style.width=(100*(n+1)/s.length)+'%';}"
        "show(0);let t=setInterval(step,DUR);"
        "function step(){if(paused)return;i=(i+1)%s.length;show(i);}"
        "document.body.addEventListener('click',()=>{paused=!paused;});"
        "document.addEventListener('keydown',e=>{if(e.key==='ArrowRight'){i=(i+1)%s.length;show(i);}"
        "if(e.key==='ArrowLeft'){i=(i-1+s.length)%s.length;show(i);}});"
    )
    return (
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        f"<title>{_htmlmod.escape(d.get('title', 'Deliverable'))} — video</title><style>{css}</style></head>"
        f"<body><div id=\"bar\"></div>{''.join(body)}"
        "<div id=\"hint\">auto-playing · click to pause · ←/→ to scrub</div>"
        f"<script>{js}</script></body></html>"
    )


def _strip_md(md: str) -> str:
    t = re.sub(r"^#{1,6}\s*", "", md, flags=re.M)
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", t)
    t = re.sub(r"(?<!\*)\*(?!\s)([^*]+?)\*", r"\1", t)
    t = re.sub(r"(?<![_\w])_(?!\s)([^_]+?)_(?!\w)", r"\1", t)   # W455 — `uk_legal` is an id, not italics
    t = re.sub(r"`([^`]+)`", r"\1", t)
    t = re.sub(r"^>\s?", "", t, flags=re.M)
    t = re.sub(r"^[-*]\s+", "• ", t, flags=re.M)
    return t


# PDF is produced IN-HOUSE by the pure-python fpdf2 library when available (no external service, no
# system deps). Guarded so the app degrades gracefully if the lib is absent (PDF simply isn't offered).
try:
    import fpdf as _fpdf  # noqa: F401  (fpdf2 provides the `fpdf` module)
    _PDF_OK = True
except Exception:
    _PDF_OK = False

try:
    import docx as _docxmod  # noqa: F401  (python-docx → editable Word documents, pure-python)
    _DOCX_OK = True
except Exception:
    _DOCX_OK = False

try:
    import pptx as _pptxmod  # noqa: F401  (python-pptx → editable PowerPoint, pure-python)
    _PPTX_OK = True
except Exception:
    _PPTX_OK = False

try:
    import openpyxl as _openpyxlmod  # noqa: F401  (openpyxl → editable Excel, pure-python)
    _XLSX_OK = True
except Exception:
    _XLSX_OK = False


def _xml_safe(s: str) -> str:
    """Strip control characters that are illegal in OOXML/XML (so python-docx/openpyxl never raise on a
    deliverable whose content happens to contain a NULL byte or control char). Keeps tab/newline/CR."""
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", s or "")


def _demark(s: str) -> str:
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = re.sub(r"(?<!\*)\*(?!\s)([^*]+?)\*", r"\1", s)
    return _xml_safe(s)


def _latin1(s: str) -> str:
    """fpdf2's core fonts are Latin-1; map the common Unicode punctuation our content uses to safe
    equivalents, then drop anything still unmappable. Honest: a real PDF, with minor glyph substitution."""
    for k, v in {"—": "-", "–": "-", "’": "'", "‘": "'", "“": '"',
                 "”": '"', "…": "...", "→": "->", "•": "-", " ": " "}.items():
        s = s.replace(k, v)
    return s.encode("latin-1", "replace").decode("latin-1")


def _pdf_bytes(d: Dict[str, Any]) -> bytes:
    """A real in-house PDF render of the deliverable (title · subtitle · brief · structured content)."""
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(20, 18, 20)
    pdf.add_page()

    def mc(h: float, text: str) -> None:
        # always return to the left margin on the next line (default advances X to the right margin,
        # which leaves zero width for the following cell — the cause of "no horizontal space").
        pdf.multi_cell(0, h, _latin1(text), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_font("Helvetica", "B", 20); mc(9, d.get("title", "Deliverable"))
    pdf.set_text_color(110, 110, 110); pdf.set_font("Helvetica", "I", 9)
    mc(5, _doc_subtitle(d)); pdf.set_text_color(0, 0, 0); pdf.ln(2)
    if d.get("brief"):
        pdf.set_font("Helvetica", "I", 10); mc(5, "Brief: " + d["brief"]); pdf.ln(2)
    for raw in (d.get("content", "") or "").split("\n"):
        line = raw.rstrip()
        if not line.strip():
            pdf.ln(2); continue
        if line.strip() == "---":
            pdf.ln(1); continue
        h = re.match(r"^(#{1,6})\s+(.*)", line)
        if h:
            pdf.ln(1); pdf.set_font("Helvetica", "B", {1: 16, 2: 14, 3: 12}.get(len(h.group(1)), 11))
            mc(7, _demark(h.group(2))); continue
        li = re.match(r"^[-*]\s+(.*)", line)
        if li:
            pdf.set_font("Helvetica", "", 11); mc(6, "  -  " + _demark(li.group(1))); continue
        bq = re.match(r"^>\s?(.*)", line)
        if bq:
            pdf.set_text_color(80, 80, 80); pdf.set_font("Helvetica", "I", 11)
            mc(6, _demark(bq.group(1))); pdf.set_text_color(0, 0, 0); continue
        pdf.set_font("Helvetica", "", 11); mc(6, _demark(line))
    return bytes(pdf.output())


def _docx_bytes(d: Dict[str, Any]) -> bytes:
    """A real in-house editable Word (.docx) render of the deliverable (python-docx, pure-python).
    Unicode-native, so no glyph mapping needed; markdown structure → Word headings/bullets/quotes."""
    import io
    from docx import Document
    doc = Document()
    doc.add_heading(_xml_safe(d.get("title", "Deliverable")), level=0)
    doc.add_paragraph(_xml_safe(_doc_subtitle(d))).runs[0].italic = True
    if d.get("brief"):
        doc.add_paragraph(_xml_safe("Brief: " + d["brief"])).runs[0].italic = True
    for raw in (d.get("content", "") or "").split("\n"):
        line = raw.rstrip()
        if not line.strip() or line.strip() == "---":
            continue
        h = re.match(r"^(#{1,6})\s+(.*)", line)
        if h:
            doc.add_heading(_demark(h.group(2)), level=min(len(h.group(1)), 4)); continue
        li = re.match(r"^[-*]\s+(.*)", line)
        if li:
            doc.add_paragraph(_demark(li.group(1)), style="List Bullet"); continue
        bq = re.match(r"^>\s?(.*)", line)
        if bq:
            try:
                doc.add_paragraph(_demark(bq.group(1)), style="Quote")
            except Exception:
                doc.add_paragraph(_demark(bq.group(1))).runs[0].italic = True
            continue
        doc.add_paragraph(_demark(line))
    buf = io.BytesIO(); doc.save(buf); return buf.getvalue()


def _pptx_bytes(d: Dict[str, Any]) -> bytes:
    """A real in-house editable PowerPoint (.pptx) render — a title slide plus one content slide per
    deliverable ## section, bullets from the section body (python-pptx, pure-python, Unicode-native)."""
    import io
    from pptx import Presentation
    prs = Presentation()
    title_slide = prs.slides.add_slide(prs.slide_layouts[0])
    title_slide.shapes.title.text = _xml_safe(d.get("title", "Deliverable"))
    try:
        title_slide.placeholders[1].text = _xml_safe(_doc_subtitle(d))
    except Exception:
        pass
    # split the content into sections by its own ## headings (mirrors the HTML slide deck)
    sections: List[tuple] = []
    cur_title, cur_lines = None, []
    for line in (d.get("content", "") or "").split("\n"):
        h = re.match(r"^##\s+(.*)", line)
        if h:
            if cur_title is not None or cur_lines:
                sections.append((cur_title or d.get("title", ""), cur_lines))
            cur_title, cur_lines = h.group(1), []
        else:
            cur_lines.append(line)
    sections.append((cur_title or d.get("title", ""), cur_lines))
    for stitle, slines in sections:
        bullets = [_demark(re.sub(r"^\s*[#>*\-]+\s*", "", ln)).strip()
                   for ln in slines if ln.strip() and ln.strip() != "---"]
        if not (stitle or bullets):
            continue
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = _xml_safe(str(stitle))[:140]
        try:
            tf = slide.placeholders[1].text_frame
            tf.clear()
            for i, b in enumerate(bullets[:14]):   # cap bullets so a slide never overflows
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.text = b[:200]
        except Exception:
            pass
    buf = io.BytesIO(); prs.save(buf); return buf.getvalue()


def _xlsx_bytes(d: Dict[str, Any]) -> bytes:
    """A real in-house editable spreadsheet (.xlsx) render — a header plus a Section|Content table, one
    row per deliverable ## section (openpyxl, pure-python, Unicode-native)."""
    import io
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook(); ws = wb.active; ws.title = "Deliverable"
    ws["A1"] = _xml_safe(d.get("title", "Deliverable")); ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = _xml_safe(_doc_subtitle(d))
    if d.get("brief"):
        ws["A3"] = _xml_safe("Brief: " + d["brief"])
    row = 5
    ws.cell(row, 1, "Section").font = Font(bold=True); ws.cell(row, 2, "Content").font = Font(bold=True)
    row += 1
    sections: List[tuple] = []
    cur_title, cur_lines = "Overview", []
    for line in (d.get("content", "") or "").split("\n"):
        h = re.match(r"^##\s+(.*)", line)
        if h:
            sections.append((cur_title, cur_lines)); cur_title, cur_lines = h.group(1), []
        else:
            cur_lines.append(line)
    sections.append((cur_title, cur_lines))
    for stitle, slines in sections:
        body = " ".join(_demark(re.sub(r"^\s*[#>*\-]+\s*", "", ln)).strip()
                        for ln in slines if ln.strip() and ln.strip() != "---")
        if not (stitle or body):
            continue
        ws.cell(row, 1, _xml_safe(str(stitle))[:240]); c = ws.cell(row, 2, body[:4000]); c.alignment = c.alignment.copy(wrap_text=True)
        row += 1
    ws.column_dimensions["A"].width = 30; ws.column_dimensions["B"].width = 96
    buf = io.BytesIO(); wb.save(buf); return buf.getvalue()


# Live, end-to-end in-house formats (real renders) — keep in sync with /output-formats.
# ── §13 (W372) — real vector + raster renders ────────────────────────────────────────────────
# mp4/mp3/png/svg were all catalogue-only. Two of the four can be produced HONESTLY in-house today
# and now are; the other two cannot, and stay catalogued rather than faked:
#   • svg — a text format, so a genuine self-contained vector render with NO dependency at all.
#   • png — a genuine raster render via Pillow when it is importable (optional, gated exactly like
#     pdf/docx/pptx/xlsx above).
#   • mp4/mp3 — need a real media encoder. There is no ffmpeg/av/imageio here, so they remain in the
#     not-yet catalogue. A "video" that is silently a slideshow of stills would be a fabrication.

_CARD_W, _CARD_H = 1200, 675          # 16:9 — shares and prints cleanly

# How many bullet lines actually FIT above the footer. Rendering the card and LOOKING at it showed
# the 8th line colliding with the provenance footer, and a repeated heading printing twice — both
# invisible when only checking that the bytes decode.
_CARD_MAX_LINES = 6


def _card_lines(d: Dict[str, Any]) -> List[str]:
    """The deliverable's OWN section headings — never invented filler. De-duplicated (a document
    that repeats a heading, or lists it in both `sections` and the body, must not print it twice)
    and capped to what fits above the footer."""
    seen = set()
    out: List[str] = []
    for line in (d.get("content", "") or "").split("\n"):
        m = re.match(r"^##+\s+(.*)", line)
        if m:
            head = m.group(1).strip()
            key = head.lower()
            if head and key not in seen:
                seen.add(key)
                out.append(head)
    if not out:
        for s in (d.get("sections") or []):
            if isinstance(s, str) and s.strip() and s.strip().lower() not in seen:
                seen.add(s.strip().lower())
                out.append(s.strip())
    return out[:_CARD_MAX_LINES]


def _svg_doc(d: Dict[str, Any]) -> str:
    """A real, self-contained SVG summary card of the deliverable (vector, no dependencies)."""
    import html as _h
    title = _h.escape((d.get("title") or "Deliverable")[:90])
    sub = _h.escape(_doc_subtitle(d)[:120])
    prov = d.get("ai_provenance") or {}
    served = _h.escape(str(prov.get("served_by") or "in-house"))
    posture = "external" if prov.get("is_external") else "in-house"
    rows = []
    y = 300
    for head in _card_lines(d):
        rows.append(
            f'<text x="90" y="{y}" font-family="Segoe UI, Helvetica, Arial, sans-serif" '
            f'font-size="30" fill="#cbd5e1">\u2022 {_h.escape(head[:70])}</text>')
        y += 46
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{_CARD_W}" height="{_CARD_H}" '
        f'viewBox="0 0 {_CARD_W} {_CARD_H}" role="img" aria-label="{title}">'
        f'<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="#0b1220"/><stop offset="100%" stop-color="#111c33"/>'
        f'</linearGradient></defs>'
        f'<rect width="{_CARD_W}" height="{_CARD_H}" fill="url(#bg)"/>'
        f'<rect x="0" y="0" width="{_CARD_W}" height="8" fill="#64ffda"/>'
        f'<text x="90" y="150" font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="56" '
        f'font-weight="700" fill="#ffffff">{title}</text>'
        f'<text x="90" y="205" font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="28" '
        f'fill="#94a3b8">{sub}</text>'
        + "".join(rows) +
        f'<text x="90" y="{_CARD_H - 60}" font-family="Segoe UI, Helvetica, Arial, sans-serif" '
        f'font-size="22" fill="#64ffda">{_h.escape(_provenance_footer(d))}</text>'
        f'</svg>'
    )


try:
    from PIL import Image as _PILImage, ImageDraw as _PILDraw, ImageFont as _PILFont  # noqa: F401
    _PNG_OK = True
except Exception:
    _PNG_OK = False


def _png_bytes(d: Dict[str, Any]) -> bytes:
    """A real raster render of the same card via Pillow. Uses a real TrueType face when one can be
    found so the text is legible at size; falls back to Pillow's bitmap font rather than failing."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (_CARD_W, _CARD_H), (11, 18, 32))
    dr = ImageDraw.Draw(img)

    def _font(size: int):
        for cand in ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf",
                     "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
            try:
                return ImageFont.truetype(cand, size)
            except Exception:
                continue
        return ImageFont.load_default()

    dr.rectangle([0, 0, _CARD_W, 8], fill=(100, 255, 218))
    dr.text((90, 110), (d.get("title") or "Deliverable")[:70], font=_font(54), fill=(255, 255, 255))
    dr.text((90, 185), _doc_subtitle(d)[:110], font=_font(26), fill=(148, 163, 184))
    y = 280
    body = _font(28)
    for head in _card_lines(d):
        dr.text((90, y), f"\u2022 {head[:66]}", font=body, fill=(203, 213, 225))
        y += 44
    prov = d.get("ai_provenance") or {}
    posture = "external" if prov.get("is_external") else "in-house"
    dr.text((90, _CARD_H - 78), _provenance_footer(d), font=_font(22), fill=(100, 255, 218))
    import io as _io
    buf = _io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


_LIVE_FORMATS = {
    "md":     ("text/markdown; charset=utf-8", "md"),
    "html":   ("text/html; charset=utf-8", "html"),
    "slides": ("text/html; charset=utf-8", "slides.html"),
    "txt":    ("text/plain; charset=utf-8", "txt"),
    "json":   ("application/json; charset=utf-8", "json"),
    "video-html": ("text/html; charset=utf-8", "video.html"),   # self-playing video-style render (W264)
    "svg":    ("image/svg+xml; charset=utf-8", "svg"),          # W372 — real vector card, no deps
}
if _PNG_OK:
    _LIVE_FORMATS["png"] = ("image/png", "png")                 # W372 — real raster card via Pillow
if _PDF_OK:
    _LIVE_FORMATS["pdf"] = ("application/pdf", "pdf")
if _DOCX_OK:
    _LIVE_FORMATS["docx"] = ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx")
if _PPTX_OK:
    _LIVE_FORMATS["pptx"] = ("application/vnd.openxmlformats-officedocument.presentationml.presentation", "pptx")
if _XLSX_OK:
    _LIVE_FORMATS["xlsx"] = ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx")


#  W1924 (merged round G55; P6.13 clause 3) - THE VIDEO FILE. Its frames are drawn here from the deliverable's own
#  content (the summary card, then one frame per section: its heading and its first lines), with no word added, and
#  encoded by the local renderer in the namespace box. Where no renderer is installed (or the box cannot run) the
#  export is refused with the renderer's own sentence: no video is produced or claimed.
MP4_BASIS = (". Each frame is drawn from the deliverable's own text (the summary card, then each section's heading and "
             "first lines); nothing is narrated, and no word is added")
_VIDEO_SECTION_LINES = 9


def _video_renderer_state() -> Dict[str, Any]:
    from agentic_core.avatars.output.multimodal_renderer import LocalVideoRenderer
    st = LocalVideoRenderer.state()
    if st["state"] == "installed" and not _PNG_OK:
        return {**st, "state": "not installed", "said": "the local video renderer is present, but the frames are "
                                                        "drawn with Pillow, which is not installed here"}
    return st


def _video_frames(d: Dict[str, Any]) -> List[bytes]:
    import io as _io
    import textwrap as _tw
    from PIL import Image, ImageDraw, ImageFont

    def _font(size: int):
        for cand in ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
            try:
                return ImageFont.truetype(cand, size)
            except Exception:
                continue
        return ImageFont.load_default()
    frames = [_png_bytes(d)]
    sections: List[tuple] = []
    for line in str(d.get("content") or "").split("\n"):
        m = re.match(r"^##+\s+(.*)", line)
        if m:
            sections.append((m.group(1).strip(), []))
        elif sections and line.strip():
            sections[-1][1].append(re.sub(r"[*_`>#]", "", line).strip())
    from agentic_core.avatars.output.multimodal_renderer import MAX_FRAMES
    for head, body in sections[:MAX_FRAMES - 1]:
        img = Image.new("RGB", (_CARD_W, _CARD_H), (11, 18, 32))
        dr = ImageDraw.Draw(img)
        dr.rectangle([0, 0, _CARD_W, 8], fill=(100, 255, 218))
        dr.text((90, 90), head[:60], font=_font(48), fill=(255, 255, 255))
        y = 180
        lines = [w for para in body for w in _tw.wrap(para, 80)][:_VIDEO_SECTION_LINES]
        for ln in lines:
            dr.text((90, y), ln, font=_font(26), fill=(203, 213, 225))
            y += 42
        dr.text((90, _CARD_H - 78), _provenance_footer(d), font=_font(22), fill=(100, 255, 218))
        buf = _io.BytesIO()
        img.save(buf, format="PNG")
        frames.append(buf.getvalue())
    return frames


def _render_deliverable(d: Dict[str, Any], fmt: str) -> str:
    if fmt == "svg":
        return _svg_doc(d)
    if fmt == "md":
        return _to_markdown(d)
    if fmt == "txt":
        return _strip_md(_to_markdown(d))
    if fmt == "json":
        keep = ("id", "type", "title", "brief", "domain", "realm", "vsb_id", "sections", "content",
                "ai_provenance", "created_at", "updated_at")
        _out = {k: d.get(k) for k in keep}
        _q = ((d.get("quality_assurance") or {}).get("quality") or {})
        _out["compliance"] = _q.get("compliance")                 # W455 — the verdict is part of the artifact
        _out["compliance_cca_id"] = _q.get("compliance_cca_id")
        _out["compliance_stamp"] = _compliance_stamp(d)
        return json.dumps(_out, indent=2, ensure_ascii=False)
    if fmt == "html":
        return _html_doc(d)
    if fmt == "slides":
        return _slides_doc(d)
    if fmt == "video-html":
        return _video_html_doc(d)
    return _to_markdown(d)


@router.get("/{deliverable_id}/export")
async def export_deliverable(deliverable_id: str, format: str = "md",
                             user: dict | None = Depends(get_current_user)):
    """Export a living deliverable in a selectable in-house format (§4.9) so the user can take it out and
    use it. Live formats: md · html (styled document/website) · slides (HTML presentation) · txt · json —
    every one a REAL deterministic render of the deliverable's own content (no fabrication)."""
    fmt = (format or "md").lower()
    if fmt == "mp4":                                      # W1924 (G55) - only where a local renderer is installed
        _st1924 = _video_renderer_state()
        _d1924 = next((x for x in _load() if x["id"] == deliverable_id), None)
        if _d1924 is None:
            raise HTTPException(status_code=404, detail=f"Deliverable {deliverable_id} not found.")
        _require_deliverable_access(_d1924, user)
        if _st1924["state"] != "installed":
            raise HTTPException(status_code=409, detail=f"No video file was produced: {_st1924['said']}. The "
                                                        "self-playing HTML video (format=video-html) is offered "
                                                        "instead; it is not a video file.")
        from agentic_core.avatars.output.multimodal_renderer import LocalVideoRenderer
        try:
            _mp4 = await asyncio.to_thread(lambda: LocalVideoRenderer.render(_video_frames(_d1924)))
        except RuntimeError as _e1924:
            raise HTTPException(status_code=409, detail=f"No video file was produced: {_e1924}") from None
        _slug1924 = "".join(c if c.isalnum() else "-" for c in _d1924.get("title", "deliverable")).strip("-")[:60] \
            or "deliverable"
        return Response(content=_mp4, media_type="video/mp4",
                        headers={"Content-Disposition": f'attachment; filename="{_slug1924}.mp4"',
                                 "X-Rendered-By": "local video renderer (ffmpeg, in the namespace box)"})
    if fmt not in _LIVE_FORMATS:
        raise HTTPException(status_code=400,
                            detail=f"Unsupported format '{fmt}'. Live in-house formats: {sorted(_LIVE_FORMATS)}.")
    for d in _load():
        if d["id"] == deliverable_id:
            _require_deliverable_access(d, user)
            #  W1752 (FU-2034) - an ask today's screens refuse is said at the head of what is exported (the stored
            #  record is not changed)
            _now1752 = ask_now_refused(d)
            if _now1752:
                d = {**d, "content": (f"> NOTE: {_now1752['said']} ({_now1752['basis']}.)\n\n"
                                      + str(d.get("content") or ""))}
            slug = "".join(c if c.isalnum() else "-" for c in d.get("title", "deliverable")).strip("-")[:60] or "deliverable"
            media_type, ext = _LIVE_FORMATS[fmt]
            if fmt == "pdf":
                content: Any = _pdf_bytes(d)
            elif fmt == "docx":
                content = _docx_bytes(d)
            elif fmt == "pptx":
                content = _pptx_bytes(d)
            elif fmt == "xlsx":
                content = _xlsx_bytes(d)
            elif fmt == "png":
                content = _png_bytes(d)
            else:
                content = _render_deliverable(d, fmt)
            return Response(
                content=content,
                media_type=media_type,
                headers={"Content-Disposition": f'attachment; filename="{slug}.{ext}"',
                         **({"X-Ask-Now-Refused": "true"} if _now1752 else {})},
            )
    raise HTTPException(status_code=404, detail=f"Deliverable {deliverable_id} not found.")


#  W1824 (merged round M45; P5.1, P5.10 clause 7, Owner question 1 of the round's brief, the recommendation followed) -
#  A FOUNDER ACCEPTS ONE VERSION OF A DELIVERABLE, as W851 lets a person accept a version of an entity's delivery: who,
#  when and which version (the sha256 of the text the deliverable holds now), recorded once per version on the
#  deliverable's own record. "Delivered" is read as this: a version a person accepted. It earns nothing by itself
#  (nothing earns on a structure pass); what is earned is a sale's, through the marketplace's own door.
def version_sha256(d: Dict[str, Any]) -> str:
    """The version a deliverable holds now: the sha256 of its text, as UTF-8."""
    import hashlib
    return hashlib.sha256(str(d.get("content") or "").encode("utf-8")).hexdigest()


ACCEPTANCE_EARNS1824 = ("acceptance records that a person accepted this version of this deliverable. By itself it "
                        "earns nothing: a sale through the marketplace earns, in virtual WST, and a structure pass "
                        "never does (P5.10 clause 7; W851's rule). It is not a sale, a payment or a reviewer's pass, "
                        "and it does not yet gate a sale: whether a sale must wait for an acceptance is the Owner's "
                        "open question 1")


class AcceptVersionRequest(BaseModel):
    content_sha256: str = Field(..., min_length=64, max_length=64)


@router.post("/{deliverable_id}/accept")
async def accept_version(deliverable_id: str, req: AcceptVersionRequest,
                         user: dict | None = Depends(get_current_user)):
    """W1824 - accept THIS version of an entity's deliverable (its owner; another person's reads as not found). The
    version is named by the sha256 of the text it holds now; another version, or one already accepted, is refused
    with nothing written."""
    u = user if isinstance(user, dict) else None
    signed = auth_enabled() and isinstance(u, dict) and u.get("username")
    found = next((d for d in _load() if d.get("id") == deliverable_id), None)
    if found is None:
        raise HTTPException(status_code=404, detail=f"Deliverable {deliverable_id} not found.")
    _require_deliverable_access(found, u)
    #  review 1 of M45 - the acceptance is the founder's own: an administrator may read another person's deliverable
    #  (user_can_access lets every administrator through), but their reading is not that founder's acceptance, and the
    #  summary counts an acceptance as "the version the founder accepted". Refused, with nothing written.
    if signed and not _oi2707.is_mine(u, found, "owner_id", _STORE):     # W2707 - the owner by account id
        raise HTTPException(status_code=409, detail=(
            "only the person who owns this deliverable can accept a version of it as delivered; an administrator's "
            "reading of another person's work is not that person's acceptance, so nothing was written"))
    if not found.get("vsb_id"):
        raise HTTPException(status_code=409, detail=(
            "this deliverable was made for no entity, so there is no delivery of an entity's to accept; nothing was "
            "written"))
    out: Dict[str, Any] = {}

    def _accept(rows: List[Dict[str, Any]]) -> None:
        d = next((r for r in rows if r.get("id") == deliverable_id), None)
        if d is None:
            raise HTTPException(status_code=404, detail=f"Deliverable {deliverable_id} not found.")
        now_sha = version_sha256(d)
        if req.content_sha256 != now_sha:
            raise HTTPException(status_code=409, detail=(
                "that is not the version this deliverable holds now, so nothing was accepted"))
        prior = next((a for a in (d.get("acceptances") or []) if isinstance(a, dict)
                      and a.get("version_sha256") == now_sha), None)
        if prior:
            raise HTTPException(status_code=409, detail=(
                f"this version was already accepted at {prior.get('at')}; nothing was written"))
        rec = {"version_sha256": now_sha, "version_number": len(d.get("versions") or []) or 1,
               "accepted_by": str(u["username"]) if signed else "the operator of this single-user deployment",
               "accepted_by_verified": bool(signed),
               "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "earned_wst": None, "earns_basis": ACCEPTANCE_EARNS1824}
        d.setdefault("acceptances", []).append(rec)
        out.update(rec)
    _change1734(_accept, trim=False)
    return {"accepted": True, "deliverable_id": deliverable_id, "vsb_id": found.get("vsb_id"), **out}


@router.post("/{deliverable_id}/regenerate")
async def regenerate(deliverable_id: str, req: RegenerateRequest,
                     user: dict | None = Depends(get_current_user)):
    """Re-run / reconfigure a living deliverable — appends a new version (history preserved)."""
    rows = _load()
    for d in rows:
        if d["id"] == deliverable_id:
            _require_deliverable_access(d, user)
            brief = req.brief or d["brief"]
            sections = req.sections if req.sections is not None else d.get("sections", [])
            if req.content.strip():
                # §3A (W308) — DEVELOP: a refined draft (e.g. /refine output) persists as the next
                # version VERBATIM — the develop loop lands in history instead of evaporating in the UI.
                #  W1708 (FU-2006) - a refine's rewrite is kept WITH WHAT IT WAS, its tier and its checks, or refused
                _rf1708 = _refine_kept1708(req.refine, req.content)
                gen = {"content": req.content, "sections": sections or [
                           m.group(1).strip() for m in
                           re.finditer(r"^#{1,2}\s+(.+)$", req.content, flags=re.M)][:24],
                       "ai_provenance": {**_no_reply_evidence(), "served_by": "verbatim-ingest", "is_external": False,
                                         "source_served_by": req.source_served_by,
                                         "note": "refined content supplied verbatim — not regenerated",
                                         **({"refine": _rf1708} if _rf1708 else {})}}
            else:
                #  W1685 (FU-1906 part a, FU-1985, FU-1986) - what this version would be composed from, read before
                #  anything is composed or stored: the brief given or the stored one, the stored title, type and domain
                _refuse_asks1685(d.get("title") or _title_of(brief), "regenerated", d.get("title"), brief,
                                 d.get("type"), d.get("domain"), sections, d.get("vsb_id"))
                # §13 (W425) — hand the model the draft it is replacing. Skipped when the brief or
                # the section structure CHANGED: the user reconfigured the deliverable, so the prior
                # draft answers a different question and improving it would fight the instruction.
                _reconfigured = (brief != d["brief"]) or (sections != d.get("sections", []))
                _prior = "" if _reconfigured else (d.get("content") or "")
                gen = await _generate(d["type"], d["title"], brief, d.get("domain", "enterprise"),
                                      d.get("vsb_id"), sections, prior=_prior,
                                      realm=d.get("realm", "enterprise"),
                                      owner_id=_call_owner(user, d.get("owner_id")))        # F04 (W1974)
            qa = await assure_delivery(gen["content"], gen["sections"], label="deliverable",
                                       owner_id=d.get("owner_id"),
                                       served_by=_gate_served_by(gen))
            now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

            # §13 (W425) — MEASURE whether this version is actually better, on the same real proxies
            # the QMS gate already computes. Previously a regeneration replaced `content`
            # unconditionally: a worse draft silently displaced a better one, and nothing anywhere
            # said the quality had gone down. The replacement still happens — the user asked for it —
            # but the verdict is recorded and returned so no one has to guess.
            _prev_q = ((d.get("quality_assurance") or {}).get("quality") or {})
            _new_q = (qa.get("quality") or {})
            _before = _prev_q.get("delivery_coverage")
            _after = _new_q.get("delivery_coverage")
            #  W670 (ledger v16 R1.2) - a version whose gate was NOT ASSESSABLE has a coverage that cannot fail
            #  (the floor echoes every heading it was asked for). Replacing such a frame with a person's own
            #  text was reported "regressed", and a frame replaced by a frame "unchanged". Neither version's
            #  figure is compared when either is not assessable, and the record says which.
            _na670 = [w for w, q in (("the version replaced", _prev_q), ("this version", _new_q))
                      if q.get("not_assessable")]
            _delta = (round(_after - _before, 3)
                      if not _na670 and isinstance(_before, (int, float)) and isinstance(_after, (int, float))
                      else None)
            improvement = {
                # Taken from the generator's own report of the prompt it sent — never from whether
                # this endpoint intended to supply a prior draft.
                "compared_against_prior_draft": bool(gen.get("improved_from_prior")),
                "improvement_focus": gen.get("improvement_focus") or [],
                "coverage_before": _before,
                "coverage_after": _after,
                "coverage_delta": _delta,
                "sections_uncovered_before": _weakest_sections(d.get("content") or "", gen["sections"]),
                "sections_uncovered_after": _weakest_sections(gen["content"], gen["sections"]),
                "verdict": ("not_compared" if _delta is None else
                            "improved" if _delta > 0 else
                            "regressed" if _delta < 0 else "unchanged"),
                "note": ("This version scored LOWER than the one it replaced. The previous version is "
                         "preserved in history." if (_delta or 0) < 0 else
                         ("Not compared: the quality gate could not assess " + " or ".join(_na670) +
                          ", so its coverage figure cannot fail and is no baseline.") if _na670 else None),
                "not_compared_because": (_na670 or None),
            }

            d["brief"] = brief
            d["sections"] = gen["sections"]
            d["content"] = gen["content"]
            d["ai_provenance"] = gen["ai_provenance"]
            d["faith_content"] = gen.get("faith_content")     # W659 - follows the version now stored
            d["quality_assurance"] = qa
            d["improvement"] = improvement
            d["updated_at"] = now
            d.setdefault("versions", []).append({"brief": brief, "content": gen["content"],
                                                 "ai_provenance": gen["ai_provenance"],
                                                 "quality_assurance": qa, "improvement": improvement,
                                                 "created_at": now})
            #  W1734 (FU-1970) - the new version written under the store's lock: the row is read again inside it
            #  and replaced by id, so a produce or another regenerate in between is kept
            def _put1734(fresh, _d=d):
                for i, x in enumerate(fresh):
                    if x.get("id") == _d["id"]:
                        fresh[i] = _d
                        return
                fresh.append(_d)
            _dropped1734 = _change1734(_put1734, owner=str(d.get("owner_id")))
            if _dropped1734:
                return {**d, "dropped_by_cap": _dropped_said1734(_dropped1734)}
            return d
    raise HTTPException(status_code=404, detail=f"Deliverable {deliverable_id} not found.")
