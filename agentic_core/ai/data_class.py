"""W899 (FU-610) - WHAT AN EXTERNAL CALL CARRIES, declared and checked before anything leaves.

Every reply already said THAT it left the platform (is_external), and the Owner's switch (AI_ALLOW_EXTERNAL) gates
the call. Nothing said WHAT CLASS of data it carried. So with the switch on, a call could say it was external and
could not say whether it carried a person's words or the live legal matter, and no class could be barred from
leaving. This is that half of the switch's pre-flight (P4.3). The switch itself stays the Owner's.

  * A caller that can ask for an external model declares the class of what it sends.
  * The check runs where the provider's client would be built, so a refusal transmits nothing. A refusal is a
    SKIP, like the hourly cap's: the next resource or the floor serves, and nothing is recorded against the
    provider, because it did not fail.
  * A call that declares nothing is not sent: an external call must say what it carries.
  * The first barred class is the Owner's ruling of 2026-10-03c: the legal-matter folder is never sent to any
    external service. A call that declares it is not sent. Nor is any call that read a document from the folder,
    whatever it declared: the folder's one reader marks the call (agentic_core/legal/bundle.py).
  * The reply says what was declared and what each check decided.

Which other classes are barred is the Owner's to say (docs/REMAINING_WORK_MEASURED.md, P4.3)."""
from __future__ import annotations

import contextlib
import contextvars
from typing import Any, Dict, Iterator, List, Optional

#  the classes a caller may declare, and what each one is
CLASSES: Dict[str, str] = {
    "person_entered": ("what a person typed for this request, or saved in a design they run, with the platform's "
                       "own instructions and records composed around it"),
    "legal_matter": "text read from the live legal matter's one named folder, or composed from it",
}

#  the classes that never leave the platform, each with the ruling that bars it
BARRED: Dict[str, str] = {
    "legal_matter": ("the Owner's ruling of 2026-10-03c: the legal-matter folder is never sent to any external "
                     "service"),
}

_DECLARED: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("w899_data_class", default=None)
_LEGAL_READ: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("w899_legal_matter_read", default=None)


@contextlib.contextmanager
def declared(data_class: Optional[str]) -> Iterator[None]:
    """Declare the class of what the enclosed calls send. None keeps an outer declaration."""
    if data_class is None:
        yield
        return
    token = _DECLARED.set(str(data_class))
    try:
        yield
    finally:
        _DECLARED.reset(token)


def current() -> Optional[str]:
    """The class declared for this call, or None."""
    return _DECLARED.get()


@contextlib.contextmanager
def declared_exactly(data_class: Optional[str]) -> Iterator[None]:
    """W1261 - declare exactly this class for the enclosed calls. Unlike declared(), None declares NOTHING here, over
    any outer declaration: a route whose own content may not leave is not carried out under a class an outer caller
    declared for other content (the orchestrator's tree, for one, runs a fabric resource inside the swarm's class)."""
    token = _DECLARED.set(str(data_class) if data_class is not None else None)
    try:
        yield
    finally:
        _DECLARED.reset(token)


#  W1261 - THE OWNER'S RULING 4 OF 2026-11-27, ON EDUCATION. The Owner wrote, in chat, "I want to go with your
#  recommendations", and the fourth was: religion and care stay on the floor even with the external switch on;
#  education may use the external model only when the person confirms the learners are adults and no child's data is
#  entered; children's education stays on the floor. So an education request declares person_entered only when the
#  person ticks the confirmation below for that request, the religious-content screen flags nothing it carries, and
#  nothing it carries names a children's stage of education (CHILDREN_STAGE below: a request that says its learners
#  are in a primary class, at Key Stage 2 or aged nine is children's education whatever box is ticked); otherwise it
#  declares nothing, and a call that declares nothing is never sent (preflight above). The confirmation is the
#  person's own word: unticked unless they tick it, never stored, and good for the one request it was given with.
#  The page types the same sentence once (components/AdultLearnersConfirm.tsx); a guard holds the two equal.
ADULT_LEARNERS_CONFIRMATION = "The learners are adults (18 or over), and I have entered no child's details"
ADULT_LEARNERS_FIELD = "adult_learners_confirmed"
#  W1261 - the children's stages of education a request can name: the school key stages 1 to 4, the early years
#  foundation stage, a school or class for children by its name, a school year's class or pupils ("a Year 6 class"),
#  a school year after for, with, to, in or teaching ("fractions for Year 6"), pupils named as someone's or a class's
#  ("my pupils"), children or kids taught or worked with ("maths for kids"), teenagers and the sixth form, an age
#  under 18, and a text that starts with a school year or grade ("Year 6", "Grade 4"; "University Year 1" does not).
#  Review 2 added the words a child's own details come in: a child or children anywhere ("my child's homework",
#  "children's reading"), someone's son, daughter or grandchild, pupils, teens, adolescents, minors, toddlers and
#  infants, schoolchildren, high school, the 11-plus and SATs, a short school year ("Y6") and a school grade ("5th
#  grade", "a grade 5 class"). It flags generously: an adult course about children stays on the platform too.
#  GCSE and A-level are not on it: adults sit them too, as a grade after a preposition is not ("resit to grade 4").
#  Whole words, any case.
#  Like the religious-content screen it can flag, never clear: what it misses is the person's confirmation alone.
import re as _re1261
CHILDREN_STAGE = _re1261.compile(
    r"\b(?:ks\s?[1-4]|key\s+stage\s+[1-4]|eyfs|kindergarten|pre-?school|school\s?children|schoolkids"
    r"|kids|teenagers?|sixth[\s-]+form(?:ers?)?|(?:my|our|your|their|for|with|school|class)\s+pupils?"
    r"|child(?:ren)?(?:'s|\u2019s|s')?|(?:my|our|your|their|his|her)\s+(?:sons?|daughters?|grand(?:child|children|sons?|daughters?))"
    r"|pupils|teens|tweens?|adolescents?|minors|toddlers?|infants|schoolchild|school(?:boys?|girls?)"
    r"|high[\s-]+school(?:s|ers?)?|middle[\s-]+schoolers?|11[\s-]?plus|eleven[\s-]+plus|sats|y(?:[1-9]|1[0-3])"
    r"|(?:[1-9]|1[0-2])(?:st|nd|rd|th)[\s-]+grade(?:rs?)?|grade\s*(?:[1-9]|1[0-2])\s+(?:class|classes|pupils?|students|children|kids)"
    r"|(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth)[\s-]+grade(?:rs?)?"
    r"|(?:for|with|to|teaching|teach)\s+(?:young\s+)?(?:children|kids)"
    r"|(?:for|with|to|in|teaching)\s+(?:year|yr)\s*(?:[1-9]|1[0-3])(?![0-9])"
    r"|nursery\s+(?:school|class|classes|children|pupils)|reception\s+(?:class|classes|year|pupils|children)"
    r"|primary[\s-]+(?:school|schools|pupils?|class|classes|age|aged|children|years?|[1-7])"
    r"|(?:infant|junior|middle|elementary|secondary)\s+schools?"
    r"|(?<!university\s)(?<!uni\s)(?<!undergraduate\s)(?:year|yr)\s*(?:[1-9]|1[0-3])\s+(?:class|classes|pupils?|children|form|group)"
    r"|under[\s-]?1[0-8](?:s|\s*years?(?:\s+old)?)|(?:aged?|ages)\s+(?:[0-9]|1[0-7])(?![0-9])"
    r"|(?:[0-9]|1[0-7])[\s-]*years?[\s-]*olds?)\b"
    r"|\A\s*(?:year|yr|grade)\s*(?:[1-9]|1[0-3])\b", _re1261.IGNORECASE)


def children_stage_named(*texts: Any) -> str:
    """W1261 - the first children's stage of education any of `texts` names, as written, or "" for none."""
    for t in texts:
        for part in (t if isinstance(t, (list, tuple)) else [t]):
            m = CHILDREN_STAGE.search(str(part if part is not None else ""))
            if m:
                return m.group(0).strip()
    return ""


def education_class(confirmed: Any, *texts: Any, what: str = "this request", care_notes: Any = "") -> Dict[str, Any]:
    """W1261 - the class an education request declares, from the person's confirmation and what the request carries.

    data_class : "person_entered" only when `confirmed` is True (a ticked box arrives as JSON true, and nothing else
                 counts), the religious-content screen flags none of `texts` and none names a children's stage of
                 education (children_stage_named), and no `care_notes` are given (a lesson plan's notes on its
                 learners' special educational needs: care and health material, which the Owner's ruling keeps on
                 the platform whatever is ticked); otherwise None, so no call leaves.
    may_leave  : whether data_class is one that may leave. adult_learners_confirmed: what the request said.
    said       : what the page shows, in plain words: why it stays on the platform and how the box is ticked, or that
                 it may go. basis: the same for the record, in the journey's words."""
    ticked = confirmed is True
    if not ticked:
        return {"data_class": None, "may_leave": False, "adult_learners_confirmed": False,
                "basis": (f"nothing is declared, so no call of {what} leaves the platform: education material may "
                          "carry children's data, which is not sent outside the platform. Ticking \""
                          f"{ADULT_LEARNERS_CONFIRMATION}\" before sending, only when it is true, lets an external "
                          f"model be used for {what}; children's education stays on the platform"),
                "said": (f"Answered on this platform only. Education material may carry children's data, so {what} "
                         "is not sent to an external AI model unless you tick \"" + ADULT_LEARNERS_CONFIRMATION
                         + "\" before you send it, and only when that is true.")}
    from agentic_core.religious_domain.subject_screen import screen_religious_content
    scr = screen_religious_content(*[("\n".join(str(x) for x in t) if isinstance(t, (list, tuple)) else t)
                                     for t in texts])
    if scr.get("flagged"):
        return {"data_class": None, "may_leave": False, "adult_learners_confirmed": True,
                "basis": (f"nothing is declared, so no call of {what} leaves the platform: it {scr.get('names')}, "
                          "and religious content is not sent outside the platform, whether or not \""
                          f"{ADULT_LEARNERS_CONFIRMATION}\" is ticked"),
                "said": (f"Answered on this platform only: what was sent {scr.get('names')}, and religious content "
                         "is never sent to an external AI model, even with the box ticked.")}
    stage = children_stage_named(*texts)
    if stage:
        return {"data_class": None, "may_leave": False, "adult_learners_confirmed": True,
                "basis": (f"nothing is declared, so no call of {what} leaves the platform: it names a children's stage "
                          f"of education ({stage}), and children's education stays on the platform, whether or not \""
                          f"{ADULT_LEARNERS_CONFIRMATION}\" is ticked"),
                "said": (f"Answered on this platform only: what was sent names a children's stage of education "
                         f"({stage}), and children's education is never sent to an external AI model, even with the "
                         "box ticked.")}
    if str(care_notes if care_notes is not None else "").strip():
        #  W1261 review - notes on the learners' special educational needs describe people's health and disabilities:
        #  care and health material, kept on the platform whatever is ticked (the Owner's ruling 4 of 2026-11-27)
        return {"data_class": None, "may_leave": False, "adult_learners_confirmed": True,
                "basis": (f"nothing is declared, so no call of {what} leaves the platform: it carries notes on the "
                          "learners' special educational needs, which are care and health material, and care and "
                          "health material is not sent outside the platform, whether or not \""
                          f"{ADULT_LEARNERS_CONFIRMATION}\" is ticked"),
                "said": ("Answered on this platform only: what was sent includes notes on the learners' special "
                         "educational needs, which are care and health material, and care and health material is "
                         "never sent to an external AI model, even with the box ticked.")}
    return {"data_class": "person_entered", "may_leave": True, "adult_learners_confirmed": True,
            "basis": (f"declared person_entered: the person confirmed \"{ADULT_LEARNERS_CONFIRMATION}\" for {what}. "
                      "An external provider is sent it only with the Owner's external-AI switch on, a provider's key "
                      "set and no in-house model reachable, inside the hourly cap on external calls. The "
                      "religious-content screen did not flag it and it names no children's stage of education, "
                      "which is not a finding that it holds nothing religious or about children: a screen can flag, "
                      "never clear"),
            "said": (f"You confirmed that the learners are adults and that you entered no child's details, so {what} "
                     "may be sent to an external AI model, if this server has one turned on and no model of its own "
                     f"is running. The confirmation was for {what} only and is not kept.")}


def mark_legal_matter_read(document: str) -> None:
    """Called by the legal folder's one reader for every document it opens. Nothing this call sends after it leaves
    the platform. Each request runs in its own context, so the mark ends with the request that read the document."""
    _LEGAL_READ.set(str(document or "a document"))


def preflight(provider: str, data_class: Optional[str] = None) -> Dict[str, Any]:
    """Whether `provider` may be sent this call's material. Decided before its client is built."""
    cls = data_class if data_class is not None else _DECLARED.get()
    legal = _LEGAL_READ.get()
    if legal is not None:
        return {"provider": provider, "declared": cls, "send": False, "barred_class": "legal_matter",
                "why": (f"not sent: this call read {legal!r} from the legal matter's folder, and "
                        f"{BARRED['legal_matter']}")}
    if cls is None:
        return {"provider": provider, "declared": None, "send": False, "barred_class": None,
                "why": "not sent: the call declared no data class, and an external call must say what it carries"}
    if cls not in CLASSES:
        return {"provider": provider, "declared": cls, "send": False, "barred_class": None,
                "why": (f"not sent: {cls!r} is not a data class this platform names "
                        f"({', '.join(sorted(CLASSES))})")}
    if cls in BARRED:
        return {"provider": provider, "declared": cls, "send": False, "barred_class": cls,
                "why": f"not sent: {cls} is barred from leaving the platform - {BARRED[cls]}"}
    return {"provider": provider, "declared": cls, "send": True, "barred_class": None,
            "why": f"sent: the call declared {cls}, which is not barred"}


def provenance(data_class: Optional[str], checks: List[Dict[str, Any]], is_external: bool) -> Dict[str, Any]:
    """What a reply says about the class of what it carried: what was declared, and what each check decided."""
    cls = data_class if data_class is not None else _DECLARED.get()
    if is_external:
        external = "sent"
    elif any(not c.get("send") for c in checks):
        external = "refused before transmission"
    else:
        external = "not attempted"
    return {"declared": cls, "class_basis": CLASSES.get(cls) if cls else None,
            "legal_matter_read": _LEGAL_READ.get() is not None,
            "external": external, "checks": [dict(c) for c in checks],
            "barred": sorted(BARRED)}
