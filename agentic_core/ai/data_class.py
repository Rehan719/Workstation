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

Which other classes are barred is the Owner's to say (docs/REMAINING_WORK_MEASURED.md, P4.3). The Owner said on
2026-11-27 (ruling 4, written into this register by decision 7 of the Retry 9 assessment, W1508): religious content,
care and health material and children's education are barred beside it, and one per-domain rule (KEPT_IN_DOMAINS, at
the end of this module) names the domains whose material each is, for every caller."""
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

#  W1508 - THE OWNER'S RULING 4 OF 2026-11-27, WRITTEN INTO THIS REGISTER (decision 7 of the Retry 9 assessment, accepted
#  that afternoon: "I want to go with your recommendations"). Religious content and care and health material stay on
#  the platform even with the external switch on, and so does children's education: education leaves only on the
#  person's own confirmation, for the one request, that the learners are adults and no child's details were entered
#  (education_class, W1261). Each is a class beside the legal matter, so a call that declares one is not sent; the one
#  per-domain rule at the end of this module names the domains whose material each is, and the clause each says.
KEPT_IN_SAID: Dict[str, str] = {
    "religious_content": "religious content is not sent outside the platform",
    "care_health": "care and health material is not sent outside the platform",
    "children_education": "education material may carry children's data, which is not sent outside the platform",
}
CLASSES["religious_content"] = ("religious content: material of the religion domain, or text the religious-content "
                                "screen flags (agentic_core/religious_domain/subject_screen.py)")
CLASSES["care_health"] = ("care and health material: material of the care domain, or notes on a person's health, "
                          "disabilities or special educational needs")
CLASSES["children_education"] = ("children's education: education material not confirmed, for the one request it came "
                                 "with, as for adult learners with no child's details entered")
BARRED["religious_content"] = ("the Owner's ruling 4 of 2026-11-27: " + KEPT_IN_SAID["religious_content"]
                               + ", even with the external switch on")
BARRED["care_health"] = ("the Owner's ruling 4 of 2026-11-27: " + KEPT_IN_SAID["care_health"]
                         + ", even with the external switch on")
BARRED["children_education"] = ("the Owner's ruling 4 of 2026-11-27: " + KEPT_IN_SAID["children_education"]
                                + "; education leaves only on the person's own confirmation that the learners are adults "
                                  "and no child's details were entered (W1261)")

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


#  W1697's review 2 (FU-1996) - THE RULE'S TWO OTHER SCREENS READ A TEXT AS THE RELIGIOUS-CONTENT SCREEN DOES, TOO. That
#  screen reads a text folded (subject_screen._words: a mark over or under a letter dropped, a full-width or styled
#  letter read as itself and, since W1689, a character that is not seen, a soft hyphen or a zero-width space, dropped);
#  this one and the care-and-health screen read it only as written, so "night nurses" typed with an accent, in
#  full-width letters or pasted with a soft hyphen inside a word (text copied from a PDF or a web page often carries
#  one) was care material the rule did not see, and it left with the switch on from every caller of the rule, while
#  "tafsir" written the same way stayed. Each now reads a text as written first, as before, and only when that finds
#  nothing, any text holding a character outside ASCII as that screen folds it (its fold, reused, not copied). A text
#  of ASCII alone is read as written alone, so no reading made before changes and an identifier ("year_6_class_id") is
#  not split into words. Like every screen of the rule it can flag, never clear.
def _folded_named1697(rx: Any, texts: Any) -> str:
    """W1697's review 2 - the first term `rx` finds in any of `texts` that holds a character outside ASCII, read as
    the religious-content screen folds a text (subject_screen._words), or "" for none."""
    from agentic_core.religious_domain.subject_screen import _words
    for t in texts:
        for part in (t if isinstance(t, (list, tuple)) else [t]):
            _raw1697 = str(part if part is not None else "")
            if _raw1697.isascii():
                continue
            m = rx.search(_words(_raw1697))
            if m:
                return m.group(0).strip()
    return ""


def children_stage_named(*texts: Any) -> str:
    """W1261 - the first children's stage of education any of `texts` names, as written, or "" for none.
    W1697's review 2 - and, when none is named as written, as the religious-content screen folds a text."""
    for t in texts:
        for part in (t if isinstance(t, (list, tuple)) else [t]):
            m = CHILDREN_STAGE.search(str(part if part is not None else ""))
            if m:
                return m.group(0).strip()
    return _folded_named1697(CHILDREN_STAGE, texts)


def education_class(confirmed: Any, *texts: Any, what: str = "this request", care_notes: Any = "") -> Dict[str, Any]:
    """W1261 - the class an education request declares, from the person's confirmation and what the request carries.

    data_class : "person_entered" only when `confirmed` is True (a ticked box arrives as JSON true, and nothing else
                 counts), the religious-content screen flags none of `texts` and none names a children's stage of
                 education (children_stage_named), and no `care_notes` are given (a lesson plan's notes on its
                 learners' special educational needs: care and health material, which the Owner's ruling keeps on
                 the platform whatever is ticked), and, since W1697 (FU-1996), the one rule finds nothing it keeps in
                 any of `texts` (why_kept: care or health material named in a topic, task, rubric or learner's work,
                 as in any other field); otherwise None, so no call leaves.
    may_leave  : whether data_class is one that may leave. adult_learners_confirmed: what the request said.
    said       : what the page shows, in plain words: why it stays on the platform and how the box is ticked, or that
                 it may go. basis: the same for the record, in the journey's words."""
    ticked = confirmed is True
    if not ticked:
        return {"data_class": None, "may_leave": False, "adult_learners_confirmed": False,
                #  W1508 - the clause is the one per-domain rule's (kept_in), word for word as it was
                "basis": (f"nothing is declared, so no call of {what} leaves the platform: {kept_in('education')}. "
                          "Ticking \""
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
    #  W1697 (FU-1996; the Owner's ruling 4 of 2026-11-27 bars care and health material from leaving, and the Owner's
    #  decision 7 of 2026-11-28 keeps the external switch off until that row is fixed) - THE REST OF THE ONE RULE, over
    #  every text the request sends. The screens above read religious content, a children's stage and a lesson plan's care
    #  notes; care or health material named in a ticked topic, task, rubric or learner's work ("childcare costs for a
    #  small business", "the eye and pupil dilation for adult nurses") was declared person_entered and could leave. The
    #  safer reading is taken (the coordinator's call): it stays on the platform whatever is ticked, and says why.
    _kept1697 = why_kept(None, *texts)
    if _kept1697:
        return {"data_class": None, "may_leave": False, "adult_learners_confirmed": True,
                "basis": (f"nothing is declared, so no call of {what} leaves the platform: it {_kept1697['names']}, "
                          f"and {_kept1697['why']}, whether or not \"{ADULT_LEARNERS_CONFIRMATION}\" is ticked"),
                "said": (f"Answered on this platform only: what was sent {_kept1697['names']}, and "
                         f"{_kept1697['why']}, even with the box ticked.")}
    return {"data_class": "person_entered", "may_leave": True, "adult_learners_confirmed": True,
            "basis": (f"declared person_entered: the person confirmed \"{ADULT_LEARNERS_CONFIRMATION}\" for {what}. "
                      "An external provider is sent it only with the Owner's external-AI switch on, a provider's key "
                      "set and no in-house model reachable, inside the hourly cap on external calls. The "
                      "religious-content screen did not flag it, and it names no children's stage of education and "
                      "no care or health material, which is not a finding that it holds nothing religious, about "
                      "children or about care: a screen can flag, never clear"),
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
    #  W1508 - a call made inside one kept on the platform (kept_here) stays there, whatever it declares
    kept = _KEPT_HERE.get()
    if kept is not None:
        return {"provider": provider, "declared": cls, "send": False, "barred_class": None,
                "why": f"not sent: it was made inside a call kept on the platform - {kept}"}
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


# ═══ W1508 - THE ONE PER-DOMAIN RULE: WHICH DOMAINS' MATERIAL STAYS ON THE PLATFORM ═══════════════════════════════════
#  The kept-in domains lived in three tables: the Genesis journey's (_KEPT_IN_DOMAINS), the AI CEO's
#  (_CEO_KEPT_IN_DOMAINS) and the resource fabric's entity cascade's (_KEPT_DOMAINS1242C). Each is now this one's view
#  (kept_in_domains), and every other caller with a domain of its own reads it through domain_class or
#  declares_by_domain. A domain here names the barred class its material is: a call of that domain declares nothing,
#  whatever its text says, so it is never sent out (preflight), and it says why in the clause KEPT_IN_SAID gives. The
#  two names a record may carry for each (religion and religious, care and health) are read alike. Education is the one
#  domain the person's own confirmation lets leave (LEAVES_ON_CONFIRMATION): a caller that carries the person's tick for
#  its one request reads education_class; any other caller keeps education on the platform. A domain not here (science,
#  law, employment, enterprise...) may leave declared person_entered, and only once the religious-content screen has read
#  what the call sends; the legal matter is kept by its own mark, whatever is declared (mark_legal_matter_read). A
#  census (test_w1508) walks every caller of the gateway, and a caller that declares a class without reading this rule
#  fails it.
import functools as _functools1508
import inspect as _inspect1508
from typing import Callable as _Callable1508

KEPT_IN_DOMAINS: Dict[str, str] = {
    "religion": "religious_content",
    "religious": "religious_content",
    "care": "care_health",
    "health": "care_health",
    "education": "children_education",
}
LEAVES_ON_CONFIRMATION: Dict[str, str] = {"education": "education_class"}


def _domain_of1508(domain: Any) -> str:
    return str(domain if domain is not None else "").strip().lower()


def _kept_name1508(d: str) -> Optional[str]:
    """W1508 (its second review) - the table's name a domain is: the whole domain, or else the first of its own words the
    table holds ("elderly care", "religious studies", "health tech", "adult education"). A domain is free text past
    the six (taxonomy.normalise_domain lets it through), and a composition hands its usage area on as its stages'
    domain, so a care service named in words of its own was not kept in by its domain."""
    if d in KEPT_IN_DOMAINS:
        return d
    return next((w for w in _re1261.findall(r"[a-z]+", d) if w in KEPT_IN_DOMAINS), None)


def kept_in(domain: Any, confirmable: bool = False) -> Optional[str]:
    """W1508 - why material of `domain` stays on the platform, as the clause a reply says ("religious content is not
    sent outside the platform"), or None when the rule keeps nothing in by that domain. `confirmable` is True only for a
    caller that carries the person's own confirmation for its one request (W1261): a domain that confirmation can let
    out is then left to education_class. W1508's second review: a domain is read by its whole name or by its words."""
    name = _kept_name1508(_domain_of1508(domain))
    if name is None or (confirmable and name in LEAVES_ON_CONFIRMATION):
        return None
    return KEPT_IN_SAID[KEPT_IN_DOMAINS[name]]


def kept_in_domains(confirmable: bool = False) -> Dict[str, str]:
    """W1508 - every domain the rule keeps in, with its clause: the table a caller with domains of its own reads."""
    return {d: kept_in(d, confirmable) for d in KEPT_IN_DOMAINS if kept_in(d, confirmable)}


_KEPT_HERE: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("w1508_kept_here", default=None)


@contextlib.contextmanager
def kept_here(why: Optional[str]) -> Iterator[None]:
    """W1508 - KEEP EVERY CALL MADE INSIDE ON THE PLATFORM. A caller that keeps its own material in marks the calls made
    inside it, so a call another caller makes there (a domain tool a cascade's stage runs, a resource a composition
    requisitions) is not sent out, whatever it declares (preflight). None or "" marks nothing. The mark ends with the
    block; the innermost reason is the one said."""
    if not why:
        yield
        return
    token = _KEPT_HERE.set(str(why))
    try:
        yield
    finally:
        _KEPT_HERE.reset(token)


#  W1508 (its review) - THE CARE AND HEALTH SCREEN, for a call whose own domain does not keep it in. A domain kept care
#  material in, and no screen of free text read it (FU-1947), so a law, employment, enterprise forge, laboratory or
#  Generator call that named a person's sickness, a diagnosis or a care home was declared person_entered and could
#  leave: the Owner's ruling 4 keeps health and care material on the platform whatever the domain. It names care and
#  its settings (a care plan, a care home, social care, a carer), health conditions and records, medicine and its
#  places (a diagnosis, medication, a hospital, a patient, a GP), disability and special educational needs, mental
#  health, pregnancy, injury and the like, whole words, any case. It flags generously, as CHILDREN_STAGE does: a
#  business text about a care home's rota stays on the platform too. "Health and safety", "customer care" and a
#  system's "health check" are not on it. Like the religious-content screen it can flag, never clear. Its second review
#  added childcare and special needs.
CARE_HEALTH = _re1261.compile(
    r"\b(?:care\s+(?:plans?|homes?|packages?|needs|workers?|assessments?|settings?|leavers?|recipients?)"
    r"|social\s+care|(?:personal|nursing|residential|domiciliary|respite|palliative|elderly|dementia|foster|kinship)\s+care"
    r"|end[\s-]+of[\s-]+life|carers?|care[\s-]?givers?|caring\s+for\s+(?:my|his|her|their|our|your)"
    r"|nurs(?:e|es|ing)|hospices?|palliative|health\s?care|child[\s-]?care|ill[\s-]+health|mental[\s-]+health"
    r"|occupational\s+health"
    r"|health\s+(?:conditions?|records?|needs|data|problems?|issues?|visitors?|services?)"
    r"|(?:my|his|her|their|our|your)\s+health|medical(?:ly)?|medications?|medicines?|prescri(?:bed|ptions?)"
    r"|diagnos(?:is|es|ed)|symptoms?|illness(?:es)?|sickness|sick\s+(?:leave|pay|notes?)|off\s+sick|signed\s+off"
    r"|disab(?:led|ility|ilities)|special\s+(?:educational\s+)?needs|autis(?:m|tic)|adhd|dyslexi(?:a|c)|dementia"
    r"|alzheimer(?:'s|’s|s)?|depression|anxiety\s+disorders?|panic\s+attacks?|eating\s+disorders?"
    r"|therap(?:y|ies|ist|ists)|counsell?ing|patients?|hospitals?|clinical|gp|general\s+practitioners?"
    r"|safeguarding|vulnerable\s+adults?|wheelchairs?|pregnan(?:t|cy|cies)|miscarriage|injur(?:y|ies|ed)|cancer"
    r"|diabet(?:es|ic)|epilep(?:sy|tic)|surgery|diseases?|self[\s-]+harm|suicid(?:e|al)|addiction|substance\s+misuse)\b",
    _re1261.IGNORECASE)


def care_health_named(*texts: Any) -> str:
    """W1508 (its review) - the first care or health term any of `texts` names, as written, or "" for none.
    W1697's review 2 - and, when none is named as written, as the religious-content screen folds a text
    (_folded_named1697, above children_stage_named)."""
    for t in texts:
        for part in (t if isinstance(t, (list, tuple)) else [t]):
            m = CARE_HEALTH.search(str(part if part is not None else ""))
            if m:
                return m.group(0).strip()
    return _folded_named1697(CARE_HEALTH, texts)


def domain_class(data_class: Optional[str], domain: Any, *texts: Any) -> Dict[str, Any]:
    """W1508 - THE RULE FOR ONE CALL WITH A DOMAIN OF ITS OWN: {"data_class", "kept_in", "kept_by_domain"}.

    data_class is the class given, or None (nothing is declared, so nothing leaves) when the call's domain is kept in
    (kept_in, with no confirmation carried: a caller that carries one reads education_class), or when the
    religious-content screen flags what it sends or could not be run on it (subject_screen.class_unless_religious),
    or (W1508's review) when what it sends names a child or a children's stage of education (children_stage_named,
    W1261) or care or health material (care_health_named): a law, employment or enterprise call does not keep a
    person's sickness, a care home or their child's school on the platform by its domain, and these screens do.
    kept_in says why, in a sentence for the answer, or is None; kept_by_domain is True when the domain kept it.
    W1508's second review: the domain is kept by its whole name or by its own words (kept_in), and the screens read the
    domain's words with the texts, since a call sends its domain too (the Generator's and the laboratory's prompts
    carry it, and a composition hands its usage area on as its stages' domain)."""
    d = _domain_of1508(domain)
    why = kept_in(d)
    if data_class is not None and why:
        return {"data_class": None, "kept_by_domain": True,
                "kept_in": (f"nothing was declared, so no call of this request was sent outside the platform: its "
                            f"domain is {d}, and {why}. It was served on the platform; nothing was refused")}
    said = texts + (d,)                    # W1508 (its second review) - the domain's own words are sent too
    from agentic_core.religious_domain.subject_screen import class_unless_religious
    out = {**class_unless_religious(data_class, *said), "kept_by_domain": False}
    if out["data_class"] is not None:
        #  W1508 (its review) - a child or care and health material named in what it sends keeps the call in too
        child, care = children_stage_named(*said), care_health_named(*said)
        if child or care:
            out = {"data_class": None, "kept_by_domain": False, "kept_in": (
                "nothing was declared, so no call of this request was sent outside the platform: what it sends "
                + (f"names a child or a children's stage of education ({child}), and children's data is not sent "
                   "outside the platform" if child else
                   f"names care or health material ({care}), and {KEPT_IN_SAID['care_health']}")
                + ". It was served on the platform; nothing was refused")}
    return out


def declares_by_domain(read: _Callable1508[[Dict[str, Any]], Any], confirmable: bool = False):
    """W1508 - THE RULE AS A DECORATOR, for a coroutine function whose calls have a domain of their own. `read` is given
    the function's arguments, bound by name with their defaults, and returns (domain, texts): the call's domain and the
    texts it sends. With no domain, nothing of its own is declared (its caller's declaration stands, as before).
    `confirmable` is True only for a function every call of whose confirmable domain is made inside a route that
    carries the person's own tick (ai_text: the education routes declare exactly their education_class, W1261); for
    it, a domain only that confirmation lets out is left to the route. Any other function (the forge, the laboratory,
    the Generator) carries no tick, so its education run is kept in like any kept domain (W1508's review: it stepped
    aside and took any outer class). Otherwise exactly domain_class's class is declared, over any outer declaration; a
    call it keeps in is kept here too (kept_here), so nothing made inside it leaves; and a kept answer (a dict, or a
    (text, provenance) pair) carries kept_in, the sentence that says why."""
    def _wrap(fn):
        sig = _inspect1508.signature(fn)

        @_functools1508.wraps(fn)
        async def _declared_by_domain1508(*args, **kwargs):
            bound = sig.bind_partial(*args, **kwargs)
            bound.apply_defaults()
            domain, texts = read(dict(bound.arguments))
            d = _domain_of1508(domain)
            if not d or (confirmable and d in LEAVES_ON_CONFIRMATION):
                return await fn(*args, **kwargs)
            cls = domain_class("person_entered", d, *(texts or ()))
            with declared_exactly(cls["data_class"]), kept_here(cls["kept_in"]):
                out = await fn(*args, **kwargs)
            if cls["kept_in"]:
                said = out[1] if isinstance(out, tuple) and len(out) == 2 else out
                if isinstance(said, dict):
                    said.setdefault("kept_in", cls["kept_in"])
            return out
        _declared_by_domain1508.w1508_reads = read
        return _declared_by_domain1508
    return _wrap


# ═══ W1682 - THE PERSON'S SAVED PROFILE IS READ BY THE ONE RULE BEFORE ANY CALL CARRYING IT MAY LEAVE (FU-1941) ═══════
#  The gateway puts the person's own saved profile (ai/user_context.py: about them, their situation, their goals and
#  constraints, and what success looks like to them) before every prompt, on the query path and on the stream path:
#  under sign-in for the person a call names, and in single-user mode for every call, since the one profile is read
#  under "default". No screen read it, so with the external switch on a profile that named religious content, a child
#  or a care or health matter left with every declared call (a Genesis journey, the AI CEO's chat). It is read here by
#  the one rule (domain_class, with no domain) as the person's own words are, and the gateway keeps every call made
#  with a profile the rule flags on the platform (kept_here), whatever the call declares; its answer says why. The
#  reason names the kind of material the rule found and never the words it found it by: a reason is shown, logged and
#  kept, and what a person saved about themselves goes no further than the prompt it was saved for.
def profile_kept_in(profile_text: Any) -> Optional[str]:
    """W1682 (FU-1941) - why no call carrying `profile_text` (the preamble the gateway puts before a prompt) may leave
    the platform, in a sentence for the answer, or None when the one rule lets it go or there is no profile. The rule
    decides (domain_class over the text, with no domain: the religious-content, children's-stage and care-and-health
    screens, in its own order); the sentence is made from the rule's own clauses with the words they quote left out."""
    _text1682 = str(profile_text if profile_text is not None else "")
    if not _text1682.strip():
        return None
    _rule1682 = domain_class("person_entered", None, _text1682)     # the one rule, as over the person's own words
    if _rule1682["data_class"] is not None:
        return None
    _why1682 = str(_rule1682.get("kept_in") or "")
    _found1682 = [said for clause, said in (
        ("names religious content (", "names religious content"),
        ("holds Arabic-script text", "holds Arabic-script text, which the religious-content screen cannot read"),
        ("names a child or a children's stage of education (", "names a child or a children's stage of education"),
        ("names care or health material (", "names care or health material"),
        ("could not be run", "could not be read by the religious-content screen")) if clause in _why1682]
    return ("no call of this request was sent outside the platform: your saved profile, which this platform puts "
            "before the prompt, " + (" and ".join(_found1682) or "holds material the one rule keeps on the platform")
            + ", and the one rule keeps such material on the platform whatever a call declares (the Owner's ruling 4 "
            "of 2026-11-27). It was served on the platform; nothing was refused. The profile's own words are not "
            "repeated here")


# ═══ W1697 - THE GENESIS JOURNEY AND THE TICKED EDUCATION FORMS READ THE WHOLE RULE (FU-1996) ═════════════════════════
#  Since W1682 the saved profile and the fabric's, the native-AI console's and the AI CEO's calls are read by the one
#  rule (domain_class) before any of them may leave. Two callers read only part of it: the Genesis journey and its
#  establishment, outside their kept domains, read the table's view and the religious-content screen alone, so a care
#  matter or a child named in a science or enterprise journey ("a fatigue study for night nurses", "a booklet for a Year
#  6 class") was declared person_entered; and the ticked Education forms (education_class, W1261) read the
#  religious-content and children's-stage screens and a lesson plan's care notes, so a care matter named in a ticked
#  topic, task or learner's work could leave. The Owner's ruling 4 of 2026-11-27 bars religious_content, care_health and
#  children_education from leaving (BARRED above), and the Owner's decision 7 of 2026-11-28 keeps the external switch
#  off until that row is fixed; the safer reading is taken (the coordinator's call): a care matter or a child named in
#  an adult or business request stays on the platform. Each caller asks the rule here and says why in its own sentence.
def why_kept(domain: Any, *texts: Any) -> Optional[Dict[str, str]]:
    """W1697 (FU-1996) - WHY THE ONE RULE KEEPS A CALL ON THE PLATFORM, in parts, for a caller that says it in its own
    sentence: None when the rule lets the call go, else {"by", "names", "why"}. The decision is domain_class's alone
    (domain_class("person_entered", domain, *texts), called here); the parts are then read from the rule's own
    functions, in its order and over what it reads (the texts, and the domain's own words): by "domain" (names "its
    domain is ...", why the clause kept_in gives), by "religious_content" (the religious-content screen's own clause, or
    that it could not be run), by "children_education" (children_stage_named) or by "care_health" (care_health_named).
    A reason the rule gives that none of these names (a screen added to it later) is "other": the call is still kept,
    and a sentence is still given. No word list is copied: each screen is the rule's own."""
    _rule1697 = domain_class("person_entered", domain, *texts)            # the one rule decides
    if _rule1697["data_class"] is not None:
        return None
    _d1697 = _domain_of1508(domain)
    if _rule1697.get("kept_by_domain"):
        return {"by": "domain", "names": f"its domain is {_d1697}", "why": str(kept_in(_d1697))}
    _said1697 = texts + (_d1697,)                       # what the rule's screens read: the texts and the domain's words
    from agentic_core.religious_domain.subject_screen import screen_religious_content
    try:
        _scr1697 = screen_religious_content(*_said1697)
    except Exception as exc:                            # noqa: BLE001 - a screen that could not run keeps the call in
        return {"by": "religious_content", "why": "what a screen cannot read is not sent outside the platform",
                "names": f"could not be read by the religious-content screen ({type(exc).__name__})"}
    if _scr1697.get("flagged"):
        return {"by": "religious_content", "names": str(_scr1697.get("names")),
                "why": KEPT_IN_SAID["religious_content"]}
    _child1697 = children_stage_named(*_said1697)
    if _child1697:
        return {"by": "children_education", "names": f"names a child or a children's stage of education ({_child1697})",
                "why": "children's data is not sent outside the platform"}
    _care1697 = care_health_named(*_said1697)
    if _care1697:
        return {"by": "care_health", "names": f"names care or health material ({_care1697})",
                "why": KEPT_IN_SAID["care_health"]}
    return {"by": "other", "names": "holds material the one rule keeps on the platform",
            "why": "the one rule keeps such material on the platform (the Owner's ruling 4 of 2026-11-27)"}
