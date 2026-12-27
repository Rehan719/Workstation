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
#  W2009 (P7.9; Owner ruling MQ12, 4 Dec 2026) - repository text: declared only with a development use class that W2001's
#  register permits to carry it, only for files git lists at the named commit, never a store, the Owner's records, data/
#  or docs/fidelity_runs/, and never a module of a domain kept on the platform (agentic_core/ai/context_manifest.py
#  builds and screens every such send; one finding refuses it)
CLASSES["repository_text"] = "bytes of tracked files at a named commit, after the privacy screen"
#  W2901 (MCP-A01, P14.1; the integrated MCP design of 6 Dec 2026, B3 and C12) - the two NON-PERSONAL classes an MCP host
#  on the Owner's machine may be served (docs/PERMITTED_USE.json row mcp_host_owner_machine, held, admission false).
#  Neither carries a person's words, an account's name, an owner's name, a member or a plan's text.
CLASSES["platform_metadata"] = ("platform metadata: the resource registry, its contracts, availability and plan counts; "
                                "no person's words and no account name")
#  W2109 (P8.8 clause 3; merged round G06, absorbing A05; the Owner's ruling MQ12 of 4 Dec 2026: ATS's model assistance is
#  native only) - an incident's record (its events, a ticket's, an exception's or a log's words quoted in it): diagnosed on
#  the platform only; barred below, so a call that declares it is never sent out, with the external switch on too
CLASSES["incident_data"] = ("incident data: an incident's record, its events and any ticket, exception or log text quoted "
                            "in it, read by ATS's diagnosis (agentic_core/ops/diagnosis.py)")
CLASSES["entity_metadata"] = ("entity metadata: an entity's id, name, stage, status, created_at and profile, and its "
                              "cascades' ids, outcome words and digests; no owner name, member or plan text")
BARRED["incident_data"] = ("the Owner's ruling MQ12 of 4 Dec 2026: ATS's diagnosis is native only, and incident data "
                           "never leaves the platform, even with the external switch on")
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


#  W2901 (MCP-A01, P14.1; closes F2 of the integrated MCP design) - ONE KEPT-TEXT FORM. A screen that matches kept words
#  against text as given lets a full-width ("ｑｕｒａｎ") or zero-width ("Q​uran") spelling past it. Every screen that
#  decides whether text names something kept (context_manifest.KEPT_WORDS on a path, and every MCP screen) reads this
#  form: invisible format characters (Unicode category Cf) removed, NFKC, casefolded, and combining marks stripped. The
#  scholarly egress's forms (agentic_core/science/egress.py screen_forms) are built from the same two steps below, so
#  its behaviour is unchanged.
def folded_form(text: Any) -> str:
    """NFKC, then casefolded (the egress's second form)."""
    import unicodedata as _ud
    return _ud.normalize("NFKC", str(text)).casefold()


def marks_off(text: Any) -> str:
    """Decomposed (NFKD) with every combining mark taken out (the egress's third form, over the folded one)."""
    import unicodedata as _ud
    return "".join(c for c in _ud.normalize("NFKD", str(text)) if not _ud.combining(c))


#  W2901 review: the invisible code points that are not format characters (Cf) and that marks_off keeps, because their
#  combining class is 0: the Hangul fillers (letters, Lo). Nonspacing and enclosing marks (Mn, Me) of class 0 - the
#  combining grapheme joiner, the variation selectors, the Mongolian ones - are taken out by category below.
_INVISIBLE_LETTERS = frozenset("\u115f\u1160\u3164\uffa0")


def kept_text_form(text: Any) -> str:
    """The one form a kept-word screen reads: Cf characters removed (before and after, since folding can surface
    none but a decomposition must not hide one), NFKC, casefolded, marks stripped (every nonspacing or enclosing mark,
    whatever its combining class, and the invisible Hangul fillers)."""
    import unicodedata as _ud

    def _no_cf(s: str) -> str:
        return "".join(c for c in s if _ud.category(c) not in ("Cf", "Mn", "Me") and c not in _INVISIBLE_LETTERS)
    return _no_cf(marks_off(folded_form(_no_cf(str(text if text is not None else "")))))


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
#  W1702 (2026-11-28; the Owner's ruling 4 of 2026-11-27, and the safer reading the coordinator took for FU-1996, which
#  W1697 closed) added the words a child or a children's setting is named by in ordinary UK English (care settings are
#  added to CARE_HEALTH below): a nursery in the childcare sense, an after-school club, a pupil, a person under 13 to 18
#  ("students under 18", "aged under 16", the under-eighteens), a teen and a teenage one, an infant, a baby, a newborn
#  and a babysitter, a school year's group ("the Year 7s") or a school year with a school word after it ("Year 6
#  maths", "Year 9 options"), a Reception teacher, intake or baseline and a child starting Reception in September, key
#  stage 5 and a key stage by its word ("key stage two"), and a secondary or primary pupil, student, teacher or
#  education. Each is read as written and folded, as every word of this list is (children_stage_named). Its limits,
#  kept on purpose and said here: a nursery is read in the childcare sense unless a word beside it names plants or
#  another kind of nursery (a plant, garden, tree or wholesale nursery, nursery stock, nursery-grown, the nursery
#  slopes), so a plant nursery named by none of those words stays on the platform too; Reception alone is not read (a
#  hotel's, a wedding's or a phone's reception), nor "key stage" with no number ("a key stage of the project"), nor a
#  school year mid-text with no preposition before it and none of the words only a school uses after it (maths, phonics,
#  homework, a nativity, a form tutor; Year 9 options; revision or mocks for Year 6 and Years 10 to 13), so "where year 2
#  adds a van", "our Year 1 lessons learned" and "the Year 1 science milestones" are not read; a pupil is read, except
#  the eye's (pupil dilation, pupil distance) and a pupil barrister; an infant industry, baby boomers, baby steps and a
#  menu's baby vegetables are not children; and students named with no age are not read as under 18.
#  W1702's review 1 (2026-11-28) added the phrasings of those words it found unread: an after-school club with up to
#  three words before the club ("an after-school drama club"), a preteen, under the age of 16, an under-16 team or
#  under-18 customers, the U16s, aged 18 or under and an age range that starts under 18 ("16-18 year olds"), a school
#  year after a hyphen or with no space ("Year-7", "yr7"), by its word ("Year Six leavers") or as a short year's group
#  ("the Y11s"), Years 7 to 13 before a word only a secondary school uses after them (students, learners, science, a
#  language, exams, GCSEs, UCAS, work experience, leavers), Year 6 leavers, Reception parents, starters, applications
#  and phonics, and a primary student. Its limits, said here too: a business plan's Year N before one of the school
#  words above ("Year 2 residential income", "Year 1 writing-down allowances", "the Year 3 history of a company",
#  "Year 2 trips sold") and a forecast's "yr1" stay on the platform, as "Y1" already did; a project's key stage named
#  by its number ("key stage one of the rollout") stays too; an after-school word is read only before a club, care, an
#  activity, a session, a class or a group within three words, so "after-school traffic" is not read; and baby blue
#  or baby pink, a business's "baby", a nursery of startups, the infant phase or the infant mortality of new firms, a
#  pupil of a master painter or a famous chef, and a teen-friendly brand guide or a teen-rated game stay on the
#  platform too.
#  W1702's review 2 (2026-11-28) read the forms of this list's own words that it did not read: the 11+ ("11+ exam
#  practice", "for the 11+"), an age under 10 or in words ("the under-5s", "under-fives", "under 5s eat free", "anyone
#  under 12", "aged under 5", "aged between 11 and 16", "aged nine", which W1261's comment above names,
#  "six-year-olds"), the 6th form, a school year after a preposition in the plural ("for Years 5 and 6") or by its word
#  from seven ("for Year Eleven"), two years before a school word ("Years 10 and 11 students"), an age range as a group
#  ("for 5 to 11s"), a pre-schooler, kindergartens, a Year 6 or 7 transition, induction, intake or places, and a school
#  year's own ("the year 9's options"). It added, on the coordinator's call on review 1's list (the Owner's ruling:
#  keeping too much is the safe side), Ofsted, a breakfast or before-school club, the school run, a youth club, worker
#  or team, a youth offending team and youth justice, the Scouts and the Guides; and the words for a child its own
#  held-out set found unread: a kid, grandkids, step- and godchildren, a little girl or boy, a prep school, soft play,
#  free school meals, a school trip, dinners, lunches or uniform, school-age, nappies, a pram or pushchair, a Junior
#  ISA, a junior sport or league, a head teacher, a parents' evening, a parent-teacher association, a playdate, a
#  playscheme, and a Scottish school year (P1 to P7, S1 to S6) before a school word. Its limits, kept on purpose and
#  said here: an apprenticeship or adult-learning provider's Ofsted grade and an "Ofsted-style" framework stay on the
#  platform; so do a cafe's breakfast club and a cafe called the Breakfast Club (a networking or business breakfast
#  club, or one for business owners, is not read); a school run on Montessori lines (a school run by, from, as or under
#  someone is not read); the youth team of a club and youth services for 18 to 25s; "talent Scouts" written with a
#  capital after a lower-case word, a scout hut hired as a venue; "the kid from accounting" and a kid-friendly guide
#  (kid gloves, kid leather, the new kid on the block and "like a kid in a sweet shop" are not read, nor the PRAM Act
#  2025); a business that serves a children's setting or sells its goods (a school trip operator, a soft play franchise,
#  a pram-style dog stroller, a pushchair-friendly route map, a junior golf section of an adult club, a head teacher
#  recruitment advert); "the 11+" before any word but a count's (the 11+ years of trading is not read), and "the 11+"
#  written last in a text is read as "the 11"; a business plan's "in years 2 and 3", "for years 7 to 10 of a lease" and
#  "in year seven the loan is repaid" (one to six in words after a preposition are not read: "break even in year one" is
#  among a plan's commonest phrases, and a school writes those years in figures, which are read); "a three-year-old
#  printer" (a word age before a company, a business, a van, a car, a laptop, a building, a product and the like is not
#  read, as "a two-year-old company"; W1261's figures, "a 3-year-old van", "a 12-year-old single malt", read every one);
#  "a whisky aged twelve years"; "with 1-2s" before a delay; a Playdate console; an IT incident's "P1 class"; a margin
#  "in the mid-teens" (W1261's teens; W1702's teen, a mid-teen growth rate); and "employees under 18 years' service"
#  (W1261's under 18 years). Folded, the 11+ (its plus folds to a space), the under-5s (the hyphen folds to a space,
#  read only before a word of a group or a price) and the Scouts (written in capitals, read folded only before a word of
#  the movement) are not read. W1702's own lines were narrowed where review 2 found an unstated over-keep: a Reception
#  starter after a wedding, an evening, a drinks or a buffet reception (a wedding reception's starters) and a person
#  under 13 to 18 before a handicap or a unit (players under 18 handicap, users under 18 GB) are not read; "a new
#  receptionist joins reception next September" still is; and a menu's baby vegetables, which W1702's limit names, are
#  not read by their names (baby leeks, courgettes, tomatoes, onions and the like: only spinach, corn, carrots and
#  potatoes were).
#  FU-2037 (merged round G59) NARROWED, BY A CONTEXT THE SCREEN READS, THE ORDINARY ADULT AND BUSINESS WORDS IT KEPT
#  (the row's measured list), each guarded both ways in integration_tests/test_g59_ops_org.py (the child's sense still
#  read): a kids' clothing shop, range or menu; "sats" as a wallet's coin (SATs as a school writes it is read wherever it
#  stands); a business plan's year (below); baby blue or pink; a nursery of startups or a business nursery; the infant
#  phase of a startup and the infant mortality of new firms; a pupil of a famous chef; a teen-friendly or teen-rated
#  product; Year N residential income, trips sold, writing-down allowances and the Year N history of a company; and a key
#  stage of a project. No word left the list: each is read in its child's sense as before. The care screen's are said
#  beside CARE_HEALTH.
import re as _re1261
#  FU-2037 (merged round G59) - A BUSINESS PLAN'S YEAR IS NOT A SCHOOL'S: a year written Y1 to Y13, or Year N at a
#  text's start or after a preposition, before a word of a forecast (revenue, sales, profit, cash flow, costs,
#  a margin, an income and the like, or one word before such a word: "Year 2 residential income") is a plan's
#  year and is not read; the same year before a school word, or alone, still is. G59's review 1 took out the words a
#  school also writes of a year group (a budget, a target, plans, numbers, figures, growth, accounts, a headcount). And a business word before "in Year N" (break even, profitable, payback, returns) reads it as a plan's year.
_FORECAST = (r"(?!\s+(?:[a-z][a-z-]*\s+)?(?:revenues?|sales|turnover|profits?|ebitda|forecasts?|costs?"
             r"|cash(?:[\s-]?flows?)?|capex|opex|projections?|run[\s-]?rates?|arr|mrr"
             r"|margins?|income|expenses?|p&l|pnl|kpis?|forecasting|valuation|returns?|debt"
             r"|funding|burn|allowances?|reliefs?|depreciation|sold|booked|rents?|occupancy)\b)")
_PLAN_YEAR = (r"(?<!even\s)(?<!profitable\s)(?<!profit\s)(?<!payback\s)(?<!returns\s)(?<!return\s)"
              r"(?<!positive\s)(?<!breakeven\s)(?<!revenue\s)(?<!revenues\s)")
#  G150 (FU-2943) - "the business is my baby": a venture said to be somebody's baby, read as that only with the venture's
#  word, "is" or "was" and a possessive straight before it, and only where the phrase ends (a full stop, a comma, "and",
#  "so", "but" or the text's end), so "the shop is our baby's nursery fund" is still read.
_A_VENTURE_AS_A_BABY = "".join(
    rf"(?!(?<=\b{n}\s{v}\s{p}\s)baby(?:\s*(?:[.,;:!?)]|\Z)|\s+(?:and|so|but)\b))"
    for n in ("business", "company", "startup", "start-up", "shop", "brand", "venture", "app")
    for v in ("is", "was") for p in ("my", "our", "their"))
CHILDREN_STAGE = _re1261.compile(
    r"\b(?:ks\s?[1-4]|key\s+stage\s+[1-4]|eyfs|kindergarten|pre-?school|school\s?children|schoolkids"
    r"|kids(?!['\u2019]?[\s-]+(?:clothing|clothes|wear|fashion|shoes|footwear|toys?\s+(?:shop|store|range|brand)"
    r"|range|brand|section|department|aisle|menus?)\b)|teenagers?|sixth[\s-]+form(?:ers?)?"
    r"|(?:my|our|your|their|for|with|school|class)\s+pupils?"
    r"|child(?:ren)?(?:'s|\u2019s|s')?|(?:my|our|your|their|his|her)\s+(?:sons?|daughters?|grand(?:child|children|sons?|daughters?))"
    r"|pupils|teens|tweens?|adolescents?|minors|toddlers?|infants|schoolchild|school(?:boys?|girls?)"
    r"|high[\s-]+school(?:s|ers?)?|middle[\s-]+schoolers?|11[\s-]?plus|eleven[\s-]+plus"
    #  FU-2037 (merged round G59) - SATs as a school writes it is read wherever it stands; "sats" as a wallet's coin
    #  (after "in", "of" or a figure, or before "per") is not; Y1 to Y13 before a word of a forecast, or as the first
    #  of a forecast's range ("Y1-Y3 revenue"), is a business plan's year, not a school's
    r"|(?-i:SATs|SATS)|(?:year|yr|y|ks)\s*(?:[1-9]|1[0-3])\s+sats|sats(?<!in\ssats)(?<!of\ssats)(?<![0-9]\ssats)(?<![0-9]sats)(?<![0-9],\ssats)"
    r"(?!\s+(?:per|a\s+day|each|on\s+lightning)\b)"
    r"|y(?:[1-9]|1[0-3])(?!\s*(?:-|to|\u2013)\s*y(?:[1-9]|1[0-3])\b)" + _FORECAST + r""
    r"|(?:[1-9]|1[0-2])(?:st|nd|rd|th)[\s-]+grade(?:rs?)?|grade\s*(?:[1-9]|1[0-2])\s+(?:class|classes|pupils?|students|children|kids)"
    r"|(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth)[\s-]+grade(?:rs?)?"
    r"|(?:for|with|to|teaching|teach)\s+(?:young\s+)?(?:children|kids)"
    r"|" + _PLAN_YEAR + r"(?:for|with|to|in|teaching)\s+(?:year|yr)\s*(?:[1-9]|1[0-3])(?![0-9])" + _FORECAST +
    r"|nursery\s+(?:school|class|classes|children|pupils)|reception\s+(?:class|classes|year|pupils|children)"
    r"|primary[\s-]+(?:school|schools|pupils?|class|classes|age|aged|children|years?|[1-7])"
    r"|(?:infant|junior|middle|elementary|secondary)\s+schools?"
    r"|(?<!university\s)(?<!uni\s)(?<!undergraduate\s)(?:year|yr)\s*(?:[1-9]|1[0-3])\s+(?:class|classes|pupils?|children|form|group)"
    r"|under[\s-]?1[0-8](?:s|\s*years?(?:\s+old)?)|(?:aged?|ages)\s+(?:[0-9]|1[0-7])(?![0-9])"
    #  W1702 - a nursery in the childcare sense: not one a word beside it names as plants' or another kind (the limits
    #  are said above)
    r"|nurser(?<!plant[\s-]nurser)(?<!plants[\s-]nurser)(?<!garden[\s-]nurser)(?<!tree[\s-]nurser)(?<!trees[\s-]nurser)"
    r"(?<!fruit[\s-]nurser)(?<!shrub[\s-]nurser)(?<!herb[\s-]nurser)(?<!rose[\s-]nurser)(?<!forest[\s-]nurser)"
    r"(?<!forestry[\s-]nurser)(?<!wholesale[\s-]nurser)(?<!horticultural[\s-]nurser)(?<!seedling[\s-]nurser)"
    r"(?<!stellar[\s-]nurser)(?<!fish[\s-]nurser)(?<!coral[\s-]nurser)(?<!business[\s-]nurser)"
    r"(?<!start-up[\s-]nurser)(?<!startup[\s-]nurser)(?:y|ies)"
    r"(?![\s-]+(?:of|for)\s+(?:new\s+|young\s+|tech\s+)?(?:start-?ups|businesses|companies|firms|ideas|ventures"
    r"|entrepreneurs)\b)"
    r"(?!(?:['\u2019]s)?[\s-]+(?:stock|plants?|grown|beds?|trays?|pots?|slopes?|grounds?|stakes)\b)"
    #  W1702 - an after-school club (its review 1: up to three words before the club, "an after-school drama club"), a
    #  pupil (not the eye's, nor a pupil barrister), a person under 13 to 18
    r"|after[\s-]?school\s+(?:[a-z'\u2019]+[\s-]+){0,3}?(?:clubs?|care|childcare|provision|activit(?:y|ies)"
    r"|programmes?|programs?|sessions?|tutoring"
    r"|tuition|classes|groups?|pick[\s-]?ups?)|pupil(?![\s-]+(?:barristers?|dilation|distance)\b)(?!\s+of\s+(?:a|an|the)\s+(?:[a-z]+\s+)?(?:chefs?|painters?|masters?|artists?|composers?|sculptors?|architects?|designers?|potters?|photographers?)\b)"
    r"|(?:students?|pupils?|learners?|apprentices?|trainees?|young\s+people|people|anyone|users?|customers?|players?"
    r"|participants?|applicants?|members?|workers?|employees?|staff|visitors?|volunteers?|candidates?|girls|boys)\s+"
    r"(?:(?:who\s+are|aged?)\s+)?(?:under|below|younger\s+than)\s+(?:1[3-8]|thirteen|fourteen|fifteen|sixteen"
    r"|seventeen|eighteen)(?![0-9])(?!\s*(?:months?|weeks?|days?|hours?|minutes?|%|per\s?cent|handicaps?|kg|km"
    r"|miles?|metres?|feet|foot|ft|stone|pounds?|gb|mb|tb|items?|orders?|points?|stars?)\b)"
    r"|(?:aged?|ages)\s+(?:under|below)\s+(?:1[0-8]|eighteen|sixteen)(?![0-9])|under[\s-]?(?:eighteens?|sixteens?)"
    #  W1702's review 1 - under the age of 18 or younger, an under-16 team or under-18 customers, the U16s, aged 18 or
    #  under, and an age range that starts under 18 ("16-18 year olds")
    r"|under\s+the\s+age\s+of\s+(?:1[0-8]|[1-9]|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen"
    r"|eighteen)(?![0-9])(?!\s*(?:months?|weeks?|days?)\b)"
    r"|under[\s-]1[0-8][\s-]+(?:teams?|squads?|sides?|leagues?|football|rugby|netball|hockey|cricket|basketball"
    r"|swimming|players?|customers?|users?|members?|students?|learners?|girls|boys|age\s+groups?|groups?|sections?"
    r"|tickets?|passes|fares?|discounts?)|u-?1[0-8]s|u-?1[0-8][\s-]+(?:teams?|squads?|sides?|players?|leagues?|girls"
    r"|boys)|(?:aged?|ages)\s+(?:1[0-8]|[0-9])\s+(?:or|and)\s+(?:under|below|younger)"
    r"|(?:[0-9]|1[0-7])\s*(?:-|to|\u2013|\u2014)\s*(?:[0-9]|1[0-9]|2[0-5])[\s-]*years?[\s-]*olds?"
    #  W1702 - a teen (its review 1: a preteen too), an infant (not an infant industry), a newborn, a babysitter, a baby
    #  (not baby boomers, baby steps or a menu's baby vegetables)
    r"|teen(?![\s-]+(?:friendly|rated)\b)|teenaged?|pre-?teens?|infant(?![\s-]+industr(?:y|ies)\b)(?![\s-]+(?:phase|stage)\s+of\s+(?:a|an|the|our|their)\b)(?![\s-]+mortality\s+(?:rates?\s+)?(?:of|among|for)\s+(?:new\s+|young\s+)?(?:firms|businesses|start-?ups|companies|ventures)\b)|new[\s-]?borns?|babysit(?:s|ters?|ting)?|babysat"
    r"|(?=bab)" + _A_VENTURE_AS_A_BABY + r"bab(?:y|ies)(?![\s-]+(?:blue|pink|boom(?:ers?|s)?|steps?|grand|spinach|corn|carrots?|potatoes|leaf|leaves|gem|plum"
    r"|back\s+ribs?|bonds?|vegetables?|veg|new\s+potatoes|potato|leeks?|beets?|beetroots?|courgettes?|tomato(?:es)?"
    r"|onions?|kale|sweetcorn|aubergines?|peppers?|turnips?|squid|octopus|artichokes?|fennel|asparagus|chard"
    r"|cucumbers?|marrows?|cabbages?|cauliflowers?|broccoli|sprouts?|shallots?|figs?|pineapples?|bananas?|lettuces?"
    r"|cos|rocket)\b)"
    #  W1702 - a school year's group, or a school year with a school word after it; Reception with a school word (its
    #  review 1: the year after a hyphen or with no space, "Year-7", "yr7"; by its word, "Year Six leavers"; a short
    #  year's group, "the Y11s"; Years 7 to 13 before a word only a secondary school uses after them, "Year 11
    #  students", "Year 12 UCAS"; Year 6 leavers; Reception parents, starters, applications and phonics)
    r"|(?:year(?<!university\syear)(?<!uni\syear)(?<!undergraduate\syear)|yr(?<!university\syr)(?<!uni\syr)"
    r"(?<!undergraduate\syr))[\s-]*(?:[1-9]|1[0-3])s|y(?:[1-9]|1[0-3])s"
    r"|yr(?:[1-9]|1[0-3])|year[\s-]+(?:ones|twos|threes|fours|fives|sixes|sevens|eights|nines|tens|elevens|twelves"
    r"|thirteens)"
    r"|(?:year(?<!university\syear)(?<!uni\syear)(?<!undergraduate\syear)|yr(?<!university\syr)(?<!uni\syr)"
    r"(?<!undergraduate\syr))[\s-]*(?:[1-9]|1[0-3]|one|two|three|four|five|six"
    r"|seven|eight|nine|ten|eleven|twelve|thirteen)\s+(?:maths?|english|history(?!\s+of\s+(?:the|a|our|this)\s+"
    r"(?:company|business|firm))"
    r"|geography|phonics|spellings?|reading|writing(?![\s-]+down)|homework|teachers?|kids|parents|assembl(?:y|ies)"
    r"|nativity|playground|worksheets?|curriculum|residential(?!\s+(?:income|rents?|lettings?|units?|sales|propert(?:y|ies)"
    r"|portfolio|revenue|occupancy))|trips?(?!\s+(?:sold|booked|revenue|income|sales))|form\s+tutors?|tutor\s+groups?)"
    r"|(?:year|yr)[\s-]*(?:9|nine)\s+options|(?:year|yr)[\s-]*(?:6|six|1[0-3]|ten|eleven|twelve|thirteen)\s+"
    r"(?:revision|mocks?)"
    r"|(?:year(?<!university\syear)(?<!uni\syear)(?<!undergraduate\syear)|yr(?<!university\syr)(?<!uni\syr)"
    r"(?<!undergraduate\syr))[\s-]*(?:[7-9]|1[0-3]|seven|eight|nine|ten|eleven"
    r"|twelve|thirteen)\s+(?:students?|learners?|science|french|spanish|german|languages|exams?|gcses?|ucas"
    r"|work\s+experience|leavers?)|(?:year|yr)[\s-]*(?:6|six)\s+leavers?"
    r"|reception(?<!wedding\sreception)(?<!evening\sreception)(?<!drinks\sreception)(?<!buffet\sreception)"
    r"\s+(?:teachers?|age|aged|intake|baseline"
    r"|kids|admissions?|classrooms?|parents|starters|applications?"
    r"|phonics)"
    r"|(?:start(?:s|ing|ed)?|join(?:s|ing|ed)?)\s+reception\s+(?:in\s+september|this\s+(?:year|september|autumn)"
    r"|next\s+(?:year|september|autumn))"
    #  W1702 - key stage 5 and a key stage by its word; a secondary or primary pupil, student, teacher or education
    r"|ks\s?5|key\s+stages?\s+(?:[1-5]|one|two|three|four|five)(?!\s+of\s+(?:the|a|our|this|its)\s+"
    r"(?:project|rollout|roll-out|build|contract|works|migration|launch)\b)"
    r"|(?<!post[\s-])secondary[\s-]+(?:students?|age|aged|children|kids|teachers?|education|schoolers?|pupils?)"
    r"|primary[\s-]+(?:teachers?|kids|students?|education|schoolers?)"
    #  W1702's review 2 - the forms of words this list already claims that it did not read: the 11+ before an exam word
    #  or after "the", an age under 10 or written in words ("the under-5s", "under-fives", "under 5s go free", "anyone
    #  under 12", "aged under 5", "aged between 11 and 16", "aged nine", "six-year-olds"), the 6th form, a school year
    #  after a preposition in the plural ("for Years 5 and 6") or by its word from seven ("for Year Eleven"), two school
    #  years before a school word ("Years 10 and 11 students"), an age range as a group ("for 5 to 11s"), a
    #  pre-schooler, kindergartens, a Year 6 or 7 transition, induction, intake, admissions or places, and a school
    #  year's own before a school word ("the year 9's options")
    r"|11\s?\+[\s-]*(?:exams?|tests?|tutor(?:s|ing)?|tuition|papers?|results?|prep|preparation|practice|mocks?"
    r"|revision|entry|places?|classes|courses?|candidates?|success|passes)"
    r"|the\s+11(?=\s?\+(?![\s-]*(?:years?|yrs?|months?|staff|employees|people|engineers|locations|sites|stores"
    r"|shops|countries|clients|customers|members|users|products|brands)\b))"
    r"|under-[1-9]s|under[\s-]?(?:ones|twos|threes|fours|fives|sixes|sevens|eights|nines|tens|elevens|twelves"
    r"|thirteens|fourteens|fifteens|seventeens)"
    r"|under\s?[1-9]s\s+(?:go\s+free|free|eat\s+free|groups?|sessions?|classes|clubs?|football|rugby|swimming|teams?"
    r"|players?|play|sections?|areas?|rooms?|menus?|prices?|tickets?)"
    r"|(?:students?|pupils?|learners?|people|anyone|users?|customers?|players?|participants?|members?|visitors?"
    r"|girls|boys|guests?|passengers?|riders?|swimmers?|diners?)\s+(?:(?:who\s+are|aged?)\s+)?(?:under|below"
    r"|younger\s+than)\s+(?:[1-9]|1[0-2]|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)(?![0-9])"
    r"(?!\s*(?:months?|weeks?|days?|hours?|hrs?|minutes?|mins?|seconds?|secs?|%|per\s?cent|handicaps?|kg|kilos?"
    r"|km|miles?|metres?|meters?|feet|foot|ft|stone|pounds?|grams?|gb|mb|tb|items?|orders?|points?|stars?)\b)"
    r"(?!\s*years?\b(?!\s+old))"
    r"|a(?<![\u00ad\u200b-\u200d\u2060\ufeff\u0300-\u036f]a)(?:ged?|ges)"
    r"\s+(?:under|below)\s+(?:[1-9]|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
    r"|thirteen|fourteen|fifteen|seventeen)(?![0-9])(?!\s*(?:months?|weeks?|days?)\b)"
    r"|a(?<![\u00ad\u200b-\u200d\u2060\ufeff\u0300-\u036f]a)(?:ged?|ges)"
    r"\s+(?:between|from)\s+(?:[0-9]|1[0-7]|one|two|three|four|five|six|seven|eight|nine|ten|eleven"
    r"|twelve|thirteen|fourteen|fifteen|sixteen|seventeen)(?![0-9])(?!\s*(?:months?|weeks?|days?)\b)"
    r"|(?:a(?<![\u00ad\u200b-\u200d\u2060\ufeff\u0300-\u036f]a)(?:ged|ges)"
    r"|(?:at|from|by|until|till|to|over|around|about)\s+age)\s+(?:one|two|three|four|five|six|seven"
    r"|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen)(?![\s-]+(?:months?|weeks?|days?)\b)"
    r"|(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen"
    r"|seventeen)[\s-]+years?[\s-]+olds?(?![\s-]+(?:compan(?:y|ies)|business(?:es)?|firms?|start-?ups?|brands?"
    r"|vans?|cars?|laptops?|machines?|boilers?|roofs?|buildings?|propert(?:y|ies)|houses?|vehicles?|fleets?"
    r"|equipment|software|systems?|websites?|apps?|accounts?|contracts?|polic(?:y|ies)|loans?|bonds?|wines?"
    r"|whiske?y|whiskies|cheeses?|trees?|vines?|horses?|dogs?|cats?|products?|stock|servers?|phones?|bikes?)\b)"
    r"|6th[\s-]+form(?:ers?|s)?|(?:for|with|to|in|teaching)\s+years\s*(?:[1-9]|1[0-3])(?![0-9])"
    r"|(?:for|with|to|in|teaching)\s+(?:year|yr)\s+(?:seven|eight|nine|ten|eleven|twelve|thirteen)"
    r"(?!\s+(?:of|months?)\b)"
    r"|years[\s-]*(?:[1-9]|1[0-3])\s*(?:and|to|&|-|\u2013)\s*(?:[1-9]|1[0-3])\s+(?:students?|pupils?|learners?"
    r"|children|kids|classes|parents|teachers?|maths|english|science|homework)"
    r"|(?:for|with)\s+(?:[1-9]|1[0-7])\s*(?:-|to|\u2013)\s*(?:[1-9]|1[0-7])s"
    r"|pre[\s-]?schoolers?|pre[\s-]?schools?|kindergartens|playdates?|play-dates?|play[\s-]?schemes?"
    r"|(?:year|yr)[\s-]*(?:6|six|7|seven)\s+(?:transition|induction|intake|admissions?|places?|applications?"
    r"|offers?)"
    r"|(?:year|yr)[\s-]*(?:[1-9]|1[0-3])['\u2019]s\s+(?:options|homework|teachers?|parents|class|classes"
    r"|form\s+tutors?|tutor\s+groups?|trips?|assembl(?:y|ies)|nativity|sats|leavers?)"
    #  W1702's review 2 - the coordinator's call on review 1's list (the Owner's ruling: keeping too much is the safe
    #  side): Ofsted, a breakfast club or a before-school club, the school run, a youth club, worker or team, a youth
    #  offending team, youth justice and young offenders, the Scouts and the Guides; and the words for a child review
    #  2's held-out set found unread: a kid, grandkids, step- and godchildren, a little girl or boy, a prep school, soft
    #  play, free school meals, a school trip, a school's dinners, lunches or uniform, school-age, nappies, a pram or a
    #  pushchair, a Junior ISA, a junior sport or league, a head teacher, a parents' evening, a parent-teacher
    #  association, a playdate, a playscheme, and a Scottish school year (P1 to P7, S1 to S6) before a school word
    r"|ofsted|breakfast(?<!business\sbreakfast)(?<!networking\sbreakfast)(?<!businesses\sbreakfast)"
    r"[\s-]+clubs?(?![\s-]+(?:networking|for\s+(?:business(?:es)?|local\s+business(?:es)?|traders|entrepreneurs"
    r"|professionals|members))\b)"
    r"|before[\s-]?school\s+(?:clubs?|care|childcare|provision|sessions?)"
    r"|school-runs?|(?:the|a|on|doing|morning|afternoon|my|our|daily|weekly)\s+school\s+runs?(?![\s-]+(?:by|from"
    r"|as|under|independently|privately|jointly)\b)"
    r"|youth\s+(?:clubs?|workers?|work|centres?|centers?|services?|groups?|leagues?|teams?|squads?|football|rugby"
    r"|offending|offenders?|justice|courts?|panels?)|young\s+offenders?"
    r"|(?-i:Scouts(?<=[a-z,;:]\sScouts))"
    r"|scout(?:s|ing)?\s+(?:groups?|troops?|huts?|leaders?|camps?|association|movement"
    r"|packs?|jamborees?|badges?|units?|sections?|halls?)|(?:cub|beaver|sea|explorer|boy|girl)[\s-]+scouts?"
    r"|cubs\s+and\s+scouts|beavers,?\s+cubs|girl[\s-]?guid(?:es|ing)|brownies\s+and\s+guides|rainbows,?\s+brownies"
    r"|(?<!like\s)(?:(?:my|our|your|their|his|her)|a|the|each|every)\s+kid(?:['\u2019]s)?(?![\s-]+(?:gloves?|leather"
    r"|goats?|skin|suede|mohair)\b)(?!\s+on\s+the\s+block)"
    #  G150 (FU-2943) - a colleague by their department ("the kid from accounting"), never a child by a place
    r"(?!\s+from\s+(?:accounting|accounts|finance|marketing|sales|payroll|procurement|engineering)\b"
    r"(?!\s+(?:class|club|camp|lessons?|homework)\b))|kidd(?:ies|ie|os?)"
    r"|grand[\s-]?kids?|grand(?:sons?|daughters?)|step[\s-]?(?:sons?|daughters?|child(?:ren)?|kids?)"
    r"|god(?:sons?|daughters?|child(?:ren)?)|(?:my|our|your|their|his|her)\s+little\s+(?:girls?|boys?|ones?)"
    r"|prep[\s-]+schools?|soft[\s-]+play|free\s+school\s+meals|school\s+(?:trips?|dinners|lunch(?:es)?|uniforms?)"
    r"|school[\s-]age(?:d)?|napp(?:y|ies)|prams?(?![\s-]+act\b)|pushchairs?|junior\s+isas?|jisas?"
    r"|junior\s+(?:football|rugby|netball|cricket|hockey|tennis|swimming|golf|chess|gymnastics|athletics|leagues?"
    r"|sections?)"
    r"|head[\s-]?teachers?|head(?:masters?|mistress(?:es)?)|parents['\u2019]?\s+evenings?"
    r"|parent[\s-]+teachers?\s+(?:associations?|meetings?|conferences?|evenings?)"
    r"|p[1-7]\s+(?:class|classes|teachers?|pupils?|children|kids|parents|homework|transition|intake)"
    r"|s[1-6]\s+(?:pupils?|children|kids|parents|homework|transition|options|prelims?)"
    #  FU-2037 (ridden by W2109, merged round G06) - the children's words W1702's review 2 measured as read by neither
    #  screen: a PTA (in capitals, as a school's is written), a parent-teacher association, pocket money, a Brownies
    #  pack or unit (the movement, as the Scouts are read); twins and a Scottish P1-P7 are left, with the reason on the row
    r"|(?-i:PTAs?)|parent[\s-]+teacher\s+associations?|pocket[\s-]+money"
    r"|brownies\s+(?:packs?|units?|leaders?|guiders?|meetings?)|(?:a|the|our|my|her|their)\s+brownie\s+(?:pack|unit)"
    r"|(?:[0-9]|1[0-7])[\s-]*years?[\s-]*olds?)\b"
    r"|\A\s*(?:year|yr|grade)\s*(?:[1-9]|1[0-3])\b" + _FORECAST, _re1261.IGNORECASE)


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


def _too_long1752(texts: Any) -> str:
    """W1752 - the one rule's screens read at most SCREEN_READ_CAP characters in all (religious_domain/subject_screen);
    a longer text is named as one not read, so it is kept on the platform and never cleared, or "" when it is not."""
    from agentic_core.religious_domain.subject_screen import too_long_said, too_long_to_read
    n = too_long_to_read(*texts)
    return f"a text that {too_long_said(n)}" if n else ""


#  G150's review (FU-2943) - THE FOUR NARROWINGS HOLD ONLY WHERE NOBODY IS SPOKEN OF. Each lets an ordinary phrase go by the
#  words straight beside it, and the rest of the text can be about a person: "my drugs come from the NHS supply chain and
#  I am ill", "the kid from marketing told me their dad hits them", "PLEASE SEND US HELP SHE HITS ME" were all let out. So where
#  one of the phrases stands and any of the texts sent with it names a person, an age, a body or a harm, the phrase is
#  read as it was before it was narrowed. It keeps in more than it must ("the kid from accounting sent her invoice").
_PERSON_150 = (r"he|she|him|his|hers?|himself|herself|son|sons|daughters?|mothers?|mum|mums|fathers?|dads?|parents?|carers?|wife"
               r"|husband|partner|sisters?|brothers?|uncle|aunt|nan|gran\w*|child\w*|boys?|girls?|pupils?|learners?|juniors?|school\w*"
               r"|class\w*|gcses?|born|birth\w*|aged?|(?:days?|weeks?|months?|years?) old|two|three|four|five|six|seven|eight|nine"
               r"|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|[1-9] ?(?:yo|yrs?)|1[0-7]|ill|illness\w*|sick\w*"
               r"|unwell|hurt\w*|hit|hits|hitting|beat\w*|abus\w*|harm\w*|bull(?:y|ied|ies|ying)|threat\w*|touch\w*|scared|afraid"
               r"|frighten\w*|cry|cries|crying|cried|lonely|upset|suicid\w*|depress\w*|anxi\w*|pregnan\w*|died|dies|dying|dead|death"
               r"|lost|missing|asleep|sleep\w*|doctors?|nurses?|ambulance|police|social|ward|wards|hospital\w*|patients?|treat\w*"
               r"|drugs?|medic\w*|tablets?|insulin|oxygen|kidney|cancer|dialysis|diagnos\w*|disab\w*|wheelchair|feeding|therap\w*"
               r"|surgery|operation|pain|bleed\w*|autis\w*|adhd|psycholog\w*|tribunals?|safeguard\w*")
_ANY_PERSON_150 = _re1261.compile(rf"\b(?:{_PERSON_150})\b")
_ONE_SPEAKING_150 = _re1261.compile(rf"\b(?:i|i'm|me|my|mine|{_PERSON_150})\b")
_BABY_OR_KID_150 = _re1261.compile(
    r"\b(?:business|company|startup|start up|shop|brand|venture|app) (?:is|was) (?:my|our|their) baby\b"
    r"|\bkid(?:'s)? from (?:accounting|accounts|finance|marketing|sales|payroll|procurement|engineering)\b")
_THEIR_KID_150 = _re1261.compile(r"\b(?:my|our|your|their) kid(?:'s)? from\b")
_NHS_BUYS_150 = _re1261.compile(
    r"\bnhs(?:'s)? (?:funded )?(?:trusts?|services?) (?:tender\w*|procurement|purchasing|buyers?|suppliers?|framework"
    r"|contract)\b|\bnhs (?:supply chain|procurement|dynamic purchasing)\b")
#  the verb in capitals goes only before a thing of business
_SEND_CAPS_150 = _re1261.compile(
    r"\b(?:PLEASE|DO\s+NOT|CAN\s+YOU)\s+SEND\b(?!(?:\s+(?:ME|US|THE|THIS|THAT|THESE|THOSE|YOUR|OUR|MY|A|AN|ALL)){0,3}(?:\s+[A-Z]+)?"
    r"\s+(?:INVOICES?|PAYMENTS?|QUOTES?|QUOTATIONS?|PRICES?|PRICE\s+LISTS?|GOODS|ORDERS?|CONTRACTS?|RECEIPTS?|STATEMENTS?"
    r"|DELIVER(?:Y|IES)|SAMPLES?|STOCK|PARTS|PARCELS?|CATALOGUES?|BROCHURES?|ACCOUNTS|FIGURES|DRAWINGS?)\b)")


def _texts_150(texts: Any) -> List[str]:
    return [str(p) for t in texts for p in (t if isinstance(t, (list, tuple)) else [t]) if p is not None]


def _a_child_beside_150(texts: Any) -> str:
    """The narrowed phrase about a baby or a kid, when the texts speak of a person too; "" otherwise."""
    from agentic_core.religious_domain.subject_screen import _words
    whole = _words(" . ".join(_texts_150(texts)))
    m = _BABY_OR_KID_150.search(whole)
    return m.group(0) if m and (_THEIR_KID_150.search(whole) or _ANY_PERSON_150.search(whole)) else ""


def _a_person_beside_150(texts: Any) -> str:
    """The narrowed phrase about the NHS as a buyer, when the texts speak of a person too, or the verb SEND in capitals
    before anything but a thing of business; "" otherwise."""
    import unicodedata
    from agentic_core.religious_domain.subject_screen import _words
    raw = " . ".join(_texts_150(texts))
    m = _SEND_CAPS_150.search(unicodedata.normalize("NFKC", raw))
    if m:
        return m.group(0)
    whole = _words(raw)
    m = _NHS_BUYS_150.search(whole)
    if m and _ONE_SPEAKING_150.search(whole):
        return m.group(0)
    m = _re1261.search(r"(?:PLEASE|DO NOT|CAN YOU) SEND\b", unicodedata.normalize("NFKC", raw))
    return m.group(0) if m and _ANY_PERSON_150.search(whole) else ""


def children_stage_named(*texts: Any) -> str:
    """W1261 - the first children's stage of education any of `texts` names, as written, or "" for none.
    W1697's review 2 - and, when none is named as written, as the religious-content screen folds a text.
    W1752 - a text longer than the screens read is named as that (kept on the platform, never cleared)."""
    _long = _too_long1752(texts)
    if _long:
        return _long
    for t in texts:
        for part in (t if isinstance(t, (list, tuple)) else [t]):
            m = CHILDREN_STAGE.search(str(part if part is not None else ""))
            if m:
                return m.group(0).strip()
    return _folded_named1697(CHILDREN_STAGE, texts) or _a_child_beside_150(texts)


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
    _kept1697 = why_kept(None, *texts, to_a_model=True)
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


OUTSIDE_MODELS = ("anthropic", "openai")
#  OWNER RULING 2026-12-27 - set by by_rule alone, for a call its caller says holds nothing a person typed
_NOBODY_TYPED: contextvars.ContextVar[bool] = contextvars.ContextVar("g181_nobody_typed", default=False)
_NOT_SAID = object()


def preflight(provider: str, data_class: Optional[str] = None, *, sends: Any = None) -> Dict[str, Any]:
    """Whether `provider` may be sent this call's material. Decided before its client is built.
    G181 (FU-2943) - `sends` is the whole prompt an outside MODEL would be sent: given by both places its client is built
    (test_g181_ holds it), and a prompt the platform cannot place as ordinary is not sent, whatever is declared."""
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
    _unfit = _unfit181(sends) if sends is not None else None
    if _unfit:
        return {"provider": provider, "declared": cls, "send": False, "barred_class": None,
                "why": f"not sent: what it sends {_unfit}, and {NOT_PLACED_CLAUSE}"}
    #  OWNER RULING 2026-12-27 (FU-9752) - THE PERSON'S OWN TICK, READ LAST: everything above holds whether or not it is
    #  there. Every class needs it, a class a request names itself included; only a caller that says nobody typed
    #  anything it sends (by_rule's `typed`) does not. ai/persons_mark.py says what gives a tick and how long it lasts
    if (sends is not None or provider in OUTSIDE_MODELS) and not _NOBODY_TYPED.get():
        from agentic_core.ai import persons_mark
        _unticked = persons_mark.missing()
        if _unticked:
            return {"provider": provider, "declared": cls, "send": False, "barred_class": None,
                    "why": f"not sent: {_unticked} ({persons_mark.RULED})"}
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
    out = {"declared": cls, "class_basis": CLASSES.get(cls) if cls else None,
           "legal_matter_read": _LEGAL_READ.get() is not None,
           "external": external, "checks": [dict(c) for c in checks],
           "barred": sorted(BARRED)}
    #  W1753 (M27; W1508's row, part 1) - THE ONE CENTRAL SENTENCE: why a call the switch let ask an outside model stayed on
    #  the platform, the preflight's own why, said here once for every caller (kept_on_platform, below). A call no
    #  outside model was asked for (the switch off) says nothing, as before.
    _said1753 = kept_on_platform(checks, is_external)
    if _said1753:
        out["kept_on_platform"] = _said1753
    _KEPT_SAID1753.set(_said1753)
    return out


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
#  W1702 (2026-11-28; the Owner's ruling 4 of 2026-11-27, and the safer reading the coordinator took for FU-1996, which
#  W1697 closed) added the care settings and services ordinary UK English names: a crèche, daycare or day care, a
#  childminder and childminding, wraparound care, fostering by a word of care or family after it (a foster carer,
#  foster parents, a fostering agency or panel) or beside adoption, SEND and SEN (special educational needs and
#  disabilities) written in capitals, or before a word of their provision in any case (SEND provision, the SEND code of
#  practice, SEN support), learners or students with SEND, a SENCO, an EHCP or EHC plan, home care, and the NHS by a
#  word of a person's care after it (an NHS appointment, waiting list, number, dentist or trust) or as treatment on, by
#  or through the NHS. Each is read as written and folded, as every word of this list is (care_health_named). Its
#  limits, kept on purpose and said here: "foster" alone is ordinary English ("to foster innovation") and is not read;
#  SEND written in capitals is read wherever it stands, so an all-capitals "SEND" that means the verb (a SEND button)
#  stays on the platform too, while SEND written in full-width letters or with a hidden character inside it, which the
#  fold reads as the lower-case verb, is read only before a word of its provision; "home care" is read in every sense,
#  so a household-goods "home care" range stays on the platform too; and the NHS named as a setting alone ("public
#  sector, NHS, charity or graduate scheme", the employment tool's own instruction, which the rule reads as a domain
#  tool's instruction) is not read, or every employment application would stay on the platform.
#  W1702's review 1 (2026-11-28) added a SENDCo, the NHS's own and NHS-funded care, NHS dental, physio and maternity
#  care, fostering providers, charities and social workers, and the words its brief named that neither list read: a
#  midwife and midwifery, care before or after a birth (antenatal, postnatal, prenatal, perinatal, neonatal), CAMHS,
#  A&E and accident and emergency, therapy written with its kind joined to it (physiotherapy, psychotherapy,
#  chemotherapy, radiotherapy) and a physio, a playgroup, an au pair and a nanny. Its limits, said here too: a word of a
#  person's care after the NHS is read wherever it stands, so an NHS trust, NHS services or the NHS app named in a
#  tender or a job application stays on the platform, as does "moving from the NHS to the private sector"; the verb
#  send before a word of SEND's provision ("suppliers send needs lists") and a text written in capitals that holds the
#  verb ("PLEASE SEND THE INVOICE") stay too; the verb foster before a word of family ("policies that foster
#  family-friendly workplaces") stays too; A&E is read as written (a full-width ampersand folds to a space, so it is
#  not read folded); and the nanny state, a nanny goat and a natal chart are not read.
#  W1702's review 2 (2026-11-28) read the forms of this list's own words that it did not read: a care word joined by a
#  hyphen ("care-home staff"), health-care, social-care, special-needs, sick-pay and off-sick, GPs, hospitalised, a
#  counsellor, diabetics and epileptics, cancers, miscarriages, addictions, suicides, self-harming and caregiving. It
#  added, on the coordinator's call on review 1's list, a dentist and dental care, the menopause, a stroke in its health
#  sense, a hearing aid, hearing loss, a hearing test or loop, asthma and an inhaler, dyspraxia and dyscalculia, and a
#  maternity unit, ward or service; and the words for care or health its own held-out set found unread: chemo, IVF and
#  fertility treatment, a fit note and a sick day, a hip or knee replacement, a blood test, long Covid, a care agency,
#  provider, sector, workforce or staff, the CQC, an optician or an eye test, conditions by their names (arthritis,
#  multiple sclerosis, Parkinson's, cerebral palsy, Down's syndrome, cystic fibrosis, sickle cell, osteoporosis,
#  fibromyalgia, OCD, PTSD, bipolar disorder, schizophrenia, psychosis, anorexia, bulimia), a heart attack and cardiac
#  care, rehab, a paramedic, social work, a vaccination or a flu jab, a podiatrist, chiropodist, chiropractor,
#  osteopath, audiologist or dietitian, an ambulance, a doula, a pharmacy, insulin, a mobility aid or scooter, a
#  stairlift and a surgeon. Its limits, kept on purpose and said here: a stroke is read only in its health sense (after
#  "had", "suffered", "after", "following" or "since" a stroke, or before a word of its care: survivors, recovery, a
#  unit, a ward, patients, risk), so a stroke of luck or genius, "at a stroke", a two-stroke engine, a brush stroke, a
#  rowing stroke rate, stroke play and a heat stroke risk assessment are not read; GPs is read as written in capitals
#  and a small s, so a GPS is not read, and GPs folded from full-width letters is not read either; a maternity leave or
#  statutory maternity pay is not read (an ordinary payroll and HR text: a person's pregnancy is read by its own words);
#  a customer, client, pet, skin, hair, nail, car, lawn, garden, beauty or self care agency, provider or staff is not
#  read; ambulance chasers, miscarriages of justice, Parkinson's law and a tree surgeon are not read (W1508's
#  miscarriage still reads "a miscarriage of justice", and its surgery a vet's or a tree surgery). Kept on the platform,
#  the safe side: an HR menopause or vaccination policy, a CRM for dentists or a chain of pharmacies, a pharmacy-grade
#  packaging supplier, a cardiac monitor distributor, a private ambulance hire firm, an inhaler recycling scheme, an eye
#  care brand, an eye test in a fleet policy, a care sector market report, a social work degree course and a social
#  worker's CV, a menopause-friendly uniform range, "a vaccine for inbox overload", "a bit OCD about spreadsheets",
#  "nearly gave me a heart attack", "a psychotic boss", a counsellor in the legal or financial sense, "a cancerous
#  culture", and an A & E written for sections A and E of a form (review 1's A&E).
#  W1702's own daycare was narrowed where review 2 found an unstated over-keep: a dog's, a doggy or a pet's day care,
#  and a day care for dogs or pets, are not read.
#  FU-2037 (merged round G59) NARROWED, by a context the screen reads, the ordinary adult and business words the row
#  measured as kept, each guarded both ways (the care sense still read): a GP margin or GP% (gross profit), patient
#  capital or a patient investor, a therapy dog or retail therapy, the Great or an economic depression, plant, crop or
#  tree diseases, fault, engine or system diagnosis, the symptoms of a failing machine or of a wider problem, a
#  household-goods home care range or products, a SEND button, and the verb foster before a family business. No word
#  left the list.
#  G150 (FU-2943) NARROWED FOUR MORE, each guarded both ways in integration_tests/test_g150_words.py: an NHS trust or NHS
#  services before a word only a purchase has (a tender, procurement, a framework agreement), the NHS Supply Chain, the
#  verb SEND in capitals after "PLEASE", "DO NOT" or "CAN YOU" and before what is sent, and "suppliers send needs lists";
#  and, on the children's list above, a business that is somebody's baby and the kid from accounting. WHAT WORDS CANNOT
#  SETTLE, so it stays on the platform: "from the NHS to the private sector" (a career, or a relative's treatment moved),
#  an NHS trust or NHS services with no word of a purchase beside it, any other SEND in capitals, a school run on
#  Montessori lines (it is a school), twins, and a Scottish P1 to P7 with no school word.
#  G150 (FU-2943) - a word only a purchase has, straight after an NHS trust or NHS services: the buyer, not a person's care
_A_BUYER = (r"(?!\s+(?:tenders?|tendering|procurement|purchasing|buyers?|suppliers?|framework\s+agreements?"
            r"|contract\s+(?:notices?|awards?|opportunit(?:y|ies)))\b)")
CARE_HEALTH = _re1261.compile(
    r"\b(?:care\s+(?:plans?|homes?|packages?|needs|workers?|assessments?|settings?|leavers?|recipients?)"
    r"|social\s+care|(?:personal|nursing|residential|domiciliary|respite|palliative|elderly|dementia|foster|kinship)\s+care"
    r"|end[\s-]+of[\s-]+life|carers?|care[\s-]?givers?|caring\s+for\s+(?:my|his|her|their|our|your)"
    r"|nurs(?:e|es|ing)|hospices?|palliative|health\s?care|child[\s-]?care|ill[\s-]+health|mental[\s-]+health"
    r"|occupational\s+health"
    r"|health\s+(?:conditions?|records?|needs|data|problems?|issues?|visitors?|services?)"
    r"|(?:my|his|her|their|our|your)\s+health|medical(?:ly)?|medications?|medicines?|prescri(?:bed|ptions?)"
    r"|diagnos(?<!fault\sdiagnos)(?<!faults\sdiagnos)(?<!engine\sdiagnos)(?<!vehicle\sdiagnos)(?<!car\sdiagnos)"
    r"(?<!network\sdiagnos)(?<!system\sdiagnos)(?<!systems\sdiagnos)(?<!boiler\sdiagnos)(?<!software\sdiagnos)"
    r"(?<!machine\sdiagnos)(?<!equipment\sdiagnos)(?<!error\sdiagnos)(?<!root[\s-]cause\sdiagnos)(?:is|es|ed)"
    r"|symptoms?(?!\s+of\s+(?:a|an|the)\s+(?:failing|faulty|broken|worn|leaking|blocked|seized|clogged|corroded)\s+"
    r"(?:pumps?|engines?|boilers?|motors?|machines?|gearbox(?:es)?|clutch(?:es)?|alternators?|compressors?|bearings?"
    r"|servers?|hard\s+drives?|disks?|routers?|thermostats?|radiators?|printers?|laptops?|computers?|fridges?|freezers?"
    r"|washing\s+machines?|dishwashers?|gaskets?|starter\s+motors?|fan\s+belts?|drains?|pipes?|roofs?|fuel\s+pumps?"
    r"|water\s+pumps?|cars?|vehicles?)\b)"
    r"(?!\s+of\s+(?:a|an|the)\s+(?:wider|deeper|bigger|systemic|structural)\s+(?:problems?|issues?)\b)"
    r"|illness(?:es)?|sickness|sick\s+(?:leave|pay|notes?)|off\s+sick|signed\s+off"
    r"|disab(?:led|ility|ilities)|special\s+(?:educational\s+)?needs|autis(?:m|tic)|adhd|dyslexi(?:a|c)|dementia"
    r"|alzheimer(?:'s|’s|s)?|depression(?<!(?-i:Great)\sdepression)(?<!economic\sdepression)(?<!tropical\sdepression)"
    r"(?<!trade\sdepression)|anxiety\s+disorders?|panic\s+attacks?|eating\s+disorders?"
    #  FU-2037 (merged round G59) - narrowed by a context the screen reads, each guarded both ways (the care sense still
    #  read): a GP margin or GP% (gross profit), patient capital or a patient investor, a therapy dog or retail
    #  therapy, the Great or an economic depression, plant or crop diseases, fault or engine diagnosis, the symptoms of
    #  a failing machine or of a wider problem, a household-goods home care range, a SEND button
    r"|therap(?:y|ies|ist|ists)(?<!retail\stherapy)(?![\s-]+dogs?\b)|counsell?ing"
    r"|patients|patient(?![\s-]+(?:capital|investors?|investment|equity|capitalism|approach)\b)"
    r"|hospitals?|clinical"
    r"|gp(?![\s-]*(?:%|(?:margins?|percent|per\s?cent|ratios?|figures?|targets?|uplift|contribution)\b))"
    r"|general\s+practitioners?"
    r"|safeguarding|vulnerable\s+adults?|wheelchairs?|pregnan(?:t|cy|cies)|miscarriage|injur(?:y|ies|ed)|cancer"
    #  W1702 - childcare settings; fostering by a word of care or family after it, or beside adoption (the limits are
    #  said above)
    r"|creches?|day(?<!dog\sday)(?<!dogs\sday)(?<!doggy\sday)(?<!doggie\sday)(?<!pet\sday)(?<!pets\sday)"
    r"(?<!canine\sday)(?<!dog-day)(?<!doggy-day)[\s-]?cares?(?![\s-]+(?:for|centres?\s+for)\s+(?:dogs|pets|puppies)\b)"
    r"|child[\s-]?mind(?:ers?|ing)|wrap[\s-]?around\s+(?:care|childcare|provision)"
    r"|foster(?:ing|ed)?[\s-]+(?:carers?|parents?|famil(?:y|ies)(?![\s-]+(?:businesses|business|firms?|companies"
    r"|owned|run|enterprises?)\b)|homes?|placements?|agenc(?:y|ies)|services?|panels?"
    r"|allowances?|children|child|kids|siblings?|mums?|mothers?|dads?|fathers?|households?|assessments?|providers?"
    r"|charit(?:y|ies)|social\s+workers?|support\s+workers?)"
    r"|(?:fostering|foster\s+care)\s+(?:(?:and|or|&)\s+)?adoption|adoption\s+(?:(?:and|or|&)\s+)?fostering"
    #  W1702 - special educational needs and disabilities: SEND and SEN in capitals, or before a word of their provision
    #  (its review 1: a SENDCo too)
    #  G150 (FU-2943) - not the verb in a text written in capitals, where "PLEASE", "DO NOT" or "CAN YOU" stands before it
    #  and what is sent after it ("PLEASE SEND THE INVOICE"); nor "suppliers send needs lists"
    r"|(?-i:SEND?)(?![\s-]+(?:button|btn|icon)\b)"
    r"(?!(?-i:(?:(?<=\bPLEASE\sSEND)|(?<=\bDO\sNOT\sSEND)|(?<=\bCAN\sYOU\sSEND))\s+"
    r"(?:THE|THIS|THAT|THESE|THOSE|ME|US|IT|THEM|YOUR|OUR|MY|A|AN|ALL|INVOICES?|PAYMENTS?|QUOTES?)\b))"
    r"|send?cos?|(?!(?:(?<=\bsuppliers\s)|(?<=\bvendors\s)|(?<=\bcustomers\s)|(?<=\bbuyers\s))(?-i:send)\s+needs\s+lists?\b)"
    r"send\s+(?:provision|code\s+of\s+practice|tribunals?|sufficiency|reforms?|co-?ordinators?"
    r"|needs)|sen\s+(?:support|provision|pupils?|children|learners?|register|code\s+of\s+practice|needs|units?"
    r"|departments?|co-?ordinators?)|(?:learners?|students?|pupils?|children|young\s+people|kids)\s+with\s+(?:send|sen)"
    #  W1702 - an EHCP, home care, and the NHS by a word of a person's care after it or as treatment through it (its
    #  review 1: the NHS's own, NHS-funded care, and NHS dental, physio and maternity care)
    r"|ehcps?|ehc\s+(?:plans?|needs\s+assessments?)"
    r"|home[\s-]?care(?![\s-]+(?:range(?!\s+of\s+(?:services?|care|support)\b)|products?|brands?|aisle|section|goods|items?)\b)"
    r"|nhs(?:['\u2019]s)?(?:[\s-]+funded)?[\s-]+(?:appointments?|waiting[\s-]+(?:lists?|times?)|waits?|numbers?"
    r"|records?|treatments?|referrals?|dentists?|dental|physio(?:therapy)?|maternity"
    r"|dentistry|patients?|app|111|scans?|operations?|care|prescriptions?|letters?|continuing\s+healthcare"
    #  G150 (FU-2943) - an NHS trust or NHS services as a buyer: before a word only a purchase has
    r"|trusts?" + _A_BUYER + r"|hospitals?|clinics?|services?" + _A_BUYER + r"|surgery|surgeries|health\s+checks?|screening|vaccinations?|jabs?)"
    r"|(?:on|via|through|from|by|under|using)\s+the\s+nhs(?!\s+(?:supply\s+chain|procurement|dynamic\s+purchasing)\b)"
    #  W1702's review 1 - the words its brief named that neither list read: a midwife and midwifery, care before or
    #  after a birth, CAMHS, A&E and accident and emergency; therapy written with its kind joined to it
    #  (physiotherapy, psychotherapy, chemotherapy, radiotherapy) and a physio; a playgroup, an au pair and a nanny (not
    #  the nanny state or a nanny goat)
    r"|midwi(?:fe|ves|fery)|(?:ante|post|pre|peri|neo)[\s-]?natal|camhs|a\s?&\s?e|accident\s+(?:and|&)\s+emergency"
    r"|(?:physio|psycho|chemo|radio)therap(?:y|ies|ists?)|physios?|play-?groups?|au[\s-]pairs?"
    r"|nann(?:y|ies)(?![\s-]+(?:state|goats?)\b)"
    #  W1702's review 2 - the forms of words this list already claims that it did not read: a care word joined by a
    #  hyphen ("care-home staff"), health-care, social-care, special-needs, sick-pay and off-sick, GPs (in capitals as
    #  written, so a GPS is not read), hospitalised, a counsellor, diabetics and epileptics, cancers, miscarriages (not
    #  of justice), addictions, suicides, self-harming and caregiving
    r"|care-(?:plans?|homes?|packages?|needs|workers?|assessments?|settings?|leavers?|recipients?)"
    r"|health-care|social-care|special-(?:educational-)?needs|sick-(?:leave|pay|notes?)|off-sick|(?-i:GPs)"
    r"|hospitali[sz](?:ed|ation|ations)|counsell?ors?|diabetics|epileptics|cancers|cancerous"
    r"|miscarriages(?!\s+of\s+justice)|miscarried|addictions|suicides|self[\s-]+harm(?:ing|ed|s)|care[\s-]?giving"
    #  W1702's review 2 - the coordinator's call on review 1's list: a dentist and dental care, the menopause, a stroke
    #  in its health sense, a hearing aid, hearing loss, a hearing test or loop, asthma and an inhaler, dyspraxia and
    #  dyscalculia, a maternity unit, ward or service; and the words for care or health review 2's held-out set found
    #  unread: chemo, IVF and fertility treatment, a fit note and a sick day, a hip or knee replacement, a blood test,
    #  long Covid, a care agency, provider, sector or workforce, the CQC, an optician or an eye test, conditions by
    #  their names (arthritis, multiple sclerosis, Parkinson's, cerebral palsy, Down's syndrome, cystic fibrosis, sickle
    #  cell, osteoporosis, fibromyalgia, OCD, PTSD, bipolar disorder, schizophrenia, psychosis, anorexia, bulimia), a
    #  heart attack and cardiac care, rehab, a paramedic, social work, a vaccination or a flu jab, a podiatrist,
    #  chiropodist, chiropractor, osteopath, audiologist or dietitian, an ambulance, a doula, a pharmacy, insulin, a
    #  mobility aid or scooter, a stairlift, a surgeon (not a tree surgeon)
    r"|dentists?|dentistry|dental\s+(?:practices?|surger(?:y|ies)|care|treatments?|appointments?|check[\s-]?ups?"
    r"|nurses?|hygienists?|implants?|work|records?|plans?|clinics?|patients?|health|problems?|pain|visits?|braces)"
    r"|orthodont(?:ists?|ics|ic)|(?:peri|post)[\s-]?menopaus(?:e|al)|menopaus(?:e|al)"
    r"|(?:had|has|have|having|suffered|suffers|suffering|after|following|since|survived|recovering\s+from"
    r"|recovery\s+from)\s+(?:a\s+)?(?:mini[\s-]?)?strokes?(?!\s+of\b)"
    r"|(?:mini[\s-]?)?stroke(?<!heat\sstroke)(?<!sun\sstroke)s?[\s-]+(?:survivors?|recovery|rehab(?:ilitation)?"
    r"|units?|wards?"
    r"|patients?|care|services?|nurses?|risk|association|clinics?|symptoms|victims?|sufferers?)|mini[\s-]?strokes?"
    r"|hearing[\s-]+(?:aids?|loss|impair(?:ed|ments?)|tests?|loops?)|hard\s+of\s+hearing|asthma(?:tics?)?|inhalers?"
    r"|dysprax(?:ia|ic)|dyscalcul(?:ia|ic)"
    r"|maternity\s+(?:units?|wards?|services?|care|hospitals?|clinics?|appointments?|nurses?|teams?|scans?)"
    r"|chemo|ivf|in[\s-]?vitro\s+fertili[sz]ation|infertility|fertility\s+(?:clinics?|treatments?|issues|problems?"
    r"|tests?|specialists?)|fit[\s-]+notes?|sick[\s-]+days?|(?:hip|knee|joint)\s+replacements?"
    r"|blood\s+(?:tests?|pressure|sugar|transfusions?|donors?|donations?|samples?)|long[\s-]+covid"
    r"|care(?<!customer\scare)(?<!client\scare)(?<!pet\scare)(?<!skin\scare)(?<!hair\scare)(?<!nail\scare)"
    r"(?<!car\scare)(?<!lawn\scare)(?<!garden\scare)(?<!beauty\scare)(?<!self[\s-]care)\s+(?:agenc(?:y|ies)|providers?"
    r"|sector|workforce|staff|compan(?:y|ies))"
    r"|cqc|care\s+quality\s+commission|opticians?|optometr(?:y|ists?)|eye\s+(?:tests?|examinations?|clinics?"
    r"|hospitals?|conditions?|drops|surgery|care)"
    r"|arthriti(?:s|c)|rheumat(?:ism|oid)|osteoporosis|fibromyalgia|multiple\s+sclerosis"
    r"|parkinson['\u2019]?s(?!\s+laws?\b)|cerebral\s+palsy|down['\u2019]?s\s+syndrome|cystic\s+fibrosis"
    r"|sickle[\s-]+cell|motor\s+neurone"
    r"|ocd|obsessive[\s-]+compulsive|ptsd|post[\s-]?traumatic\s+stress|bipolar\s+disorder|schizophreni(?:a|c)"
    r"|psychos(?:is|es)|psychotic|anorexi(?:a|c)|bulimi(?:a|c)"
    r"|heart\s+(?:attacks?|failure|surgery|conditions?)|cardiac|rehab(?:ilitation)?\s+(?:clinics?|centres?|centers?"
    r"|facilit(?:y|ies)|programmes?|programs?|units?|wards?)|(?:drug|alcohol|addiction|physical|cardiac|injury)\s+"
    r"rehab(?:ilitation)?|in\s+rehab|paramedics?|social\s+work(?:ers?)?"
    r"|vaccinat(?:ions?|ed|ing)|vaccines?|immuni[sz]ations?|flu\s+(?:jabs?|shots?)"
    r"|podiatr(?:y|ists?)|chiropod(?:y|ists?)|chiropract(?:ors?|ic)|osteopath(?:s|y|ic)?|audiologists?"
    r"|dieti(?:c|t)ians?|ambulances?(?![\s-]+chas(?:ers?|ing)\b)|doulas?|pharmac(?:y|ies|ists?)"
    r"|insulin|mobility\s+(?:aids?|scooters?)|stair[\s-]?lifts?|surgeon(?<!tree\ssurgeon)(?<!tree-surgeon)s?"
    r"|diabet(?:es|ic)|epilep(?:sy|tic)|surgery|disease(?<!plant\sdisease)(?<!plants\sdisease)(?<!crop\sdisease)"
    r"(?<!crops\sdisease)(?<!tree\sdisease)(?<!leaf\sdisease)(?<!fungal\sdisease)(?<!turf\sdisease)(?<!lawn\sdisease)"
    r"(?<!fish\sdisease)s?(?!\s+of\s+(?:plants|crops|trees)\b)|self[\s-]+harm|suicid(?:e|al)|addiction|substance\s+misuse"
    #  FU-2037 (ridden by W2109, merged round G06) - the care words W1702's review 2 measured as read by neither screen:
    #  a mental or nervous breakdown, a walk-in clinic or centre, a residential home (the safe side: a care home's other
    #  name; an estate agent's "residential home" is kept on the platform with the rest of the measured over-keeps)
    r"|(?:mental|nervous)\s+breakdowns?|walk[\s-]?in\s+(?:clinics?|centres?|centers?)|residential\s+homes?)\b",
    _re1261.IGNORECASE)


def _distress_named181(texts: Any) -> str:
    """G181 (FU-2943) - the plain words of somebody in distress, by the one list the Horizon guardrail keeps
    (gaas/v5/horizon_guardrails, W564): read here, never copied."""
    from agentic_core.gaas.v5.horizon_guardrails import distress_named
    return next((h for h in (distress_named(f) for t in _texts_150(texts) for f in (t, kept_text_form(t))) if h), "")


def _vocabulary_named181(texts: Any) -> str:
    """G181 (FU-2943) - a term of the published vocabulary, by category (ai/kept_vocabulary.json), or ""."""
    from agentic_core.ai.placed_text import vocabulary_named
    return vocabulary_named(texts)


def care_health_named(*texts: Any) -> str:
    """W1508 (its review) - the first care or health term any of `texts` names, as written, or "" for none.
    W1697's review 2 - and, when none is named as written, as the religious-content screen folds a text
    (_folded_named1697, above children_stage_named).
    W1752 - a text longer than the screens read is named as that (kept on the platform, never cleared)."""
    _long = _too_long1752(texts)
    if _long:
        return _long
    for t in texts:
        for part in (t if isinstance(t, (list, tuple)) else [t]):
            m = CARE_HEALTH.search(str(part if part is not None else ""))
            if m:
                return m.group(0).strip()
    return (_folded_named1697(CARE_HEALTH, texts) or _a_person_beside_150(texts)
            or _distress_named181(texts) or _vocabulary_named181(texts))


#  G181 (FU-2943) - A TEXT THE PLATFORM CANNOT PLACE AS ORDINARY STAYS. The screens above are lists, and no list is whole;
#  so after them the question is turned round (ai/placed_text.py): a text that speaks of a person, or holds a word that no
#  list of ordinary words holds, is not presumed safe. It adds to the Owner's rulings and reverses none: the ruling of
#  2026-11-22 sends "only a call that declares a class that may leave", and this says of fewer calls that they may.
def not_placed_why(*texts: Any) -> Optional[str]:
    """Why the texts cannot be placed as ordinary (in words that never repeat a name), or None."""
    from agentic_core.ai.placed_text import not_placed
    return not_placed(texts)


NOT_PLACED_CLAUSE = "a text this platform cannot place as ordinary is not sent outside the platform"


def _named_in_the_rest181(prompt: Any) -> Optional[str]:
    """G181 review 1 - the rule's own named screens (religion, a child, care, the person's own case) over the finished
    prompt with the platform's fixed lines read past. A caller hands the rule the texts it knows of; an entity's record,
    an answer fed forward or a field it forgot was read here only for its unknown words, and a mosque's service or a
    primary class is written wholly in ordinary ones."""
    from agentic_core.ai.placed_text import rest_of
    from agentic_core.religious_domain.subject_screen import screen_religious_content
    rest = rest_of(prompt)
    if screen_religious_content(rest).get("flagged"):
        return "names religious content"
    if children_stage_named(rest):
        return "names a child or a children's stage of education"
    if care_health_named(rest):
        return "names care or health material"
    return "reads as a question about the person's own legal case" if own_case_named(rest) else None


def _unfit181(prompt: Any) -> Optional[str]:
    """Why the whole prompt of one call may not go to an outside model, or None: the last reading, where the provider's
    client would be built, so what a caller composed around the text it screened is read too."""
    try:
        said = (_too_long1752([prompt]) or _distress_named181([prompt]) and "names somebody's distress"
                or _vocabulary_named181([prompt]) and "names care or health material" or _named_in_the_rest181(prompt)
                or not_placed_why(prompt))
    except Exception as exc:                            # noqa: BLE001 - not read is not known to be clear
        said = f"could not be read ({type(exc).__name__})"
    return said or None


def domain_class(data_class: Optional[str], domain: Any, *texts: Any, named_only: bool = False) -> Dict[str, Any]:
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
    carry it, and a composition hands its usage area on as its stages' domain).
    G181 (FU-2943): last, a text the platform cannot place as ordinary is kept too (not_placed_why). named_only=True
    leaves that step out, for a caller that sends nothing to a model and asks only what the text names (why_kept)."""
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
    #  M27 (its review 2) - AND THE OWN-CASE SCREEN, IN THE ONE RULE: review 1 put it in entity_class only, so the
    #  native-AI console and the AI CEO's chat (person_entered, read by this rule) sent a question about the person's own
    #  legal case outside with the switch on. Every caller that reads the rule now runs it, after the other screens.
    if out["data_class"] is not None and own_case_named(*said):
        out = {"data_class": None, "kept_by_domain": False, "kept_in": OWN_CASE_KEPT}
    if out["data_class"] is not None and not named_only:
        _np181 = not_placed_why(*said)
        if _np181:
            out = {"data_class": None, "kept_by_domain": False, "kept_in": (
                "nothing was declared, so no call of this request was sent outside the platform: what it sends "
                f"{_np181}, and {NOT_PLACED_CLAUSE}. It was served on the platform; nothing was refused")}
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
            if isinstance(domain, (list, tuple)):
                #  W1753 (M27) - the domains of the entity records a call carries, and any domain it names (None for
                #  a record that could not be read): the rule for them is entity_class's, below
                cls = entity_class(domain, *(texts or ()))
                if cls["data_class"] is None and not cls["kept_in"]:
                    return await fn(*args, **kwargs)
            else:
                d = _domain_of1508(domain)
                if not d or (confirmable and d in LEAVES_ON_CONFIRMATION):
                    return await fn(*args, **kwargs)
                cls = domain_class("person_entered", d, *(texts or ()))
            _typed_token = _NOBODY_TYPED.set(False)         # a caller of its own: what it sends may be typed
            try:
                with declared_exactly(cls["data_class"]), kept_here(cls["kept_in"]):
                    out = await fn(*args, **kwargs)
            finally:
                _NOBODY_TYPED.reset(_typed_token)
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
        ("speaks of a person (", "speaks of a person"),
        ("not on this platform's list of ordinary words", "holds a word that is not on this platform's list of ordinary words"),
        ("can be about an illness or a child", "holds a word that can be about an illness or a child"),
        ("does not cover, and", "holds a script this platform's list of ordinary words does not cover"),
        ("could not be read against", "could not be read against the list of ordinary words"),
        ("could not be run", "could not be read by the religious-content screen")) if clause in _why1682]
    #  G181 review 2 - the Owner's ruling 4 names religion, care and children's education; a text kept because it cannot be
    #  placed as ordinary is kept by this platform's own rule, and the sentence does not give it to the Owner
    _by181 = (NOT_PLACED_CLAUSE if NOT_PLACED_CLAUSE in _why1682 else
              "the one rule keeps such material on the platform whatever a call declares (the Owner's ruling 4 of 2026-11-27)")
    return ("no call of this request was sent outside the platform: your saved profile, which this platform puts "
            "before the prompt, " + (" and ".join(_found1682) or "holds material the one rule keeps on the platform")
            + f", and {_by181}. It was served on the platform; nothing was refused. The profile's own words are not "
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
def why_kept(domain: Any, *texts: Any, to_a_model: bool = False) -> Optional[Dict[str, str]]:
    """W1697 (FU-1996) - WHY THE ONE RULE KEEPS A CALL ON THE PLATFORM, in parts, for a caller that says it in its own
    sentence: None when the rule lets the call go, else {"by", "names", "why"}. The decision is domain_class's alone
    (domain_class("person_entered", domain, *texts), called here); the parts are then read from the rule's own
    functions, in its order and over what it reads (the texts, and the domain's own words): by "domain" (names "its
    domain is ...", why the clause kept_in gives), by "religious_content" (the religious-content screen's own clause, or
    that it could not be run), by "children_education" (children_stage_named) or by "care_health" (care_health_named).
    A reason the rule gives that none of these names (a screen added to it later) is "other": the call is still kept,
    and a sentence is still given. No word list is copied: each screen is the rule's own.
    G181 (FU-2943) - to_a_model=True for a text a model would be sent (a journey, a ticked Education form): the rule then
    also keeps a text it cannot place as ordinary ("not_placed"). The callers that send nothing to a model (a scholarly
    search, a projection, a card) ask only what the text names."""
    _rule1697 = domain_class("person_entered", domain, *texts, named_only=not to_a_model)     # the one rule decides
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
    if own_case_named(*_said1697):                      # M27 (its review 2) - the rule's own-case screen
        return {"by": "own_case", "names": "reads as a question about the person's own legal case (the own-case screen)",
                "why": "such a question is not sent outside the platform"}
    _np181 = not_placed_why(*_said1697) if to_a_model else None
    if _np181:
        return {"by": "not_placed", "names": _np181, "why": NOT_PLACED_CLAUSE}
    return {"by": "other", "names": "holds material the one rule keeps on the platform",
            "why": "the one rule keeps such material on the platform (the Owner's ruling 4 of 2026-11-27)"}


# ═══ W1753 AND W1754 (M27; W1508's row) - EVERY CALLER OF THE GATEWAY DECLARES WHAT IT CARRIES, OR IS LISTED WITH WHY ══════
#  W1508's census found 36 modules that called the gateway and declared nothing, the four entity organs first
#  (deliverables, the Board's Chief and directive, the business plan, the avatar's message). A call that declares nothing
#  is never sent outside (preflight), so with the external switch on each stayed on the platform, the safe side, and
#  none said that this was why. Now:
#    * a call about one or more entities, or with a domain of its own, declares by the one rule at the call itself
#      (by_rule, a with-block round the gateway call; or declares_by_domain given a list of domains), over the domains
#      of the entity records it carries (entity_domain: an entity whose record cannot be read keeps the call on the
#      platform, as the AI CEO's _scope_domain does) and any domain it names, with what it sends read by the rule's
#      screens (entity_class);
#    * a caller that sends no person's material, or whose material the Owner's ruling keeps on the platform (religion,
#      care), is listed in NEEDS_NO_CLASS with why, and its function carries needs_no_class, which keeps its calls on
#      the platform with that reason (kept_here); it declares nothing and is never declared as leaving;
#    * when the switch let a call ask an outside model and the call stayed, the answer's provenance says why in one
#      sentence, the preflight's own (kept_on_platform), said once here for every caller (provenance(), and
#      _ai_provenance.reply_evidence for the routes' own blocks). With the switch off nothing is asked, and nothing is
#      said, as before.
#  The census (test_w1508's census1508, changed on purpose on 2026-11-29) reads by_rule and entity_class as the rule's
#  readers and NEEDS_NO_CLASS as ruled: its undeclared list is empty, and a new caller with neither fails it.
ENTITY_UNREAD = ("nothing was declared, so no call of this request was sent outside the platform: the record of an "
                 "entity it carries could not be read, so its domain is not known. It was served on the platform; "
                 "nothing was refused")


def entity_domain(vsb_id: Any) -> Optional[str]:
    """W1753 - the recorded domain of the entity `vsb_id` names, for the one rule: "" when no entity is named (none, or
    the platform's own scope, "workstation"), and None when its record cannot be read, which keeps the call on the
    platform (the AI CEO's _scope_domain reads a scope the same way)."""
    v = str(vsb_id if vsb_id is not None else "").strip()
    if not v or v == "workstation":
        return ""
    try:
        from agentic_core.api.vsb import _load_vsb
        rec = _load_vsb(v)
    except Exception:                                   # noqa: BLE001 - not read is not known to be clear
        return None
    if not isinstance(rec, dict):
        return None
    _d1753r = rec.get("domain")
    if not isinstance(_d1753r, str):
        return None                                 # M27 (review 1) - a record with no domain written as text
                                                    # (absent, null, a number) is malformed: not read as clear
    return str(_d1753r or "")


_DOMAIN_LINE1753 = _re1261.compile(r"(?mi)^[ \t>*-]*Domain[ \t]*:[ \t]*([^\n|]{1,120})")


def domains_named(*texts: Any) -> List[str]:
    """W1753 - the domains the texts name on a Domain line of their own ("Domain: care"): a prompt that says its
    domain sends it, so the rule reads it as a domain too (a planted line can only keep more in, never let out)."""
    out: List[str] = []
    for t in texts:
        if isinstance(t, str):
            out += [m.strip() for m in _DOMAIN_LINE1753.findall(t) if m.strip()]
    return out


def entity_class(domains: Any, *texts: Any) -> Dict[str, Any]:
    """W1753 - THE ONE RULE FOR A CALL ABOUT ENTITIES, OR WITH DOMAINS OF ITS OWN: domain_class's answer
    {"data_class", "kept_in", "kept_by_domain"}. `domains` are the recorded domains of the entity records the call
    carries (None for one that could not be read: the call is kept, ENTITY_UNREAD) and any domain the request names;
    the Domain lines of what it sends are read too (domains_named). The first domain the rule keeps in decides, else
    the first named; the others are read by the rule's screens with the texts. With no domain at all nothing of its own
    is declared (data_class and kept_in None), as declares_by_domain does."""
    given = list(domains) if isinstance(domains, (list, tuple)) else [domains]
    if any(d is None for d in given):
        return {"data_class": None, "kept_by_domain": True, "kept_in": ENTITY_UNREAD}
    named = [str(d).strip() for d in given if str(d).strip()] + domains_named(*texts)
    if not named:
        return {"data_class": None, "kept_by_domain": False, "kept_in": None}
    d = next((x for x in named if kept_in(x)), named[0])
    return domain_class("person_entered", d, *texts, *[x for x in named if x != d])   # the own-case screen is the rule's


#  M27 (its review 1; in the rule itself since its review 2) - A QUESTION ABOUT THE PERSON'S OWN LEGAL CASE IS NOT SENT
#  OUT BY A CALLER WITH NO DOMAIN OF ITS OWN. The Law routes never hand one to a model (agentic_core/legal/own_case.py routes it to people); a caller
#  that declares "general" or "platform support" by the rule answered it and, with the switch on, let it leave. The
#  own-case screen reads what the call sends; like the other screens it can keep a call in, never clear one.
OWN_CASE_KEPT = ("nothing was declared, so no call of this request was sent outside the platform: what it sends "
                 "reads as a question about the person's own legal case (the own-case screen), and such a "
                 "question is not sent outside the platform. It was served on the platform; nothing was refused")


def own_case_named(*texts: Any) -> bool:
    """M27 (review 1) - whether the own-case screen reads a question about the person's own case in any text (a
    screen that cannot run keeps the call in)."""
    try:
        from agentic_core.legal.own_case import recognises
        return any(recognises(t) for t in texts if isinstance(t, str) and t.strip())
    except Exception:                               # noqa: BLE001 - not read is not known to be clear
        return True


@contextlib.contextmanager
def by_rule(domains: Any, *texts: Any, typed: Any = _NOT_SAID) -> Iterator[Dict[str, Any]]:
    """W1753/W1754 - ONE WRAPPER AT A GATEWAY CALL: the enclosed calls declare exactly the class the one rule gives
    (entity_class over `domains` and the texts the call sends), over any outer declaration, and a call the rule keeps is
    kept here (kept_here) with the rule's reason, so nothing made inside it leaves either. Yields the rule's answer.
    OWNER RULING 2026-12-27 - `typed` is given only by a caller whose prompt holds the platform's own readings and nothing
    else but what it passes here: with nothing in it, nobody typed what is sent and no tick is asked for. Not given, what
    is sent is taken to be typed, and leaves only with the person's tick (test_g181_mark lists who gives it)."""
    cls = entity_class(domains, *texts)
    token = _NOBODY_TYPED.set(typed is not _NOT_SAID and not str(typed if typed is not None else "").strip())
    try:
        with declared_exactly(cls["data_class"]), kept_here(cls["kept_in"]):
            yield cls
    finally:
        _NOBODY_TYPED.reset(token)


#  W1754 - THE CALLERS THAT DECLARE NO CLASS, EACH WITH WHY (module, function): a function here carries needs_no_class,
#  which keeps every call made inside it on the platform with this reason; the census reads the table as ruled and
#  fails an entry whose function is gone or calls no gateway. Nothing here may leave: a caller that sends a person's
#  material outside these rulings declares by the rule instead.
SENDS_NO_PERSONS_MATERIAL = ("sends no person's material: the prompt is composed from the platform's own state and "
                             "nothing a person typed reaches it")
KEPT_BY_RULING = {
    "religious_content": "religion: kept by ruling (the Owner's ruling 4 of 2026-11-27): " + KEPT_IN_SAID["religious_content"],
    "care_health": "care: kept by ruling (the Owner's ruling 4 of 2026-11-27): " + KEPT_IN_SAID["care_health"],
}
NEEDS_NO_CLASS: Dict[tuple, str] = {
    ("agentic_core/api/care_reviewer.py", "review"): (
        KEPT_BY_RULING["care_health"] + "; the review cell's reviewer reads a review set's answers and its register, "
        "and the Law reviewer, which calls it too, is kept on the platform with it"),
    ("agentic_core/api/organism_status.py", "trigger_homeostasis"): (
        SENDS_NO_PERSONS_MATERIAL + " (the organism's mode, immune and nervous readings; the reason given is not in "
        "the prompt)"),
    ("agentic_core/api/transformation.py", "assess"): (
        SENDS_NO_PERSONS_MATERIAL + " (the computed realisation of each pillar)"),
    ("agentic_core/api/qep_intelligence.py", "translation_translate"): (
        KEPT_BY_RULING["religious_content"] + "; the Quran Education Platform's translator"),
    ("agentic_core/api/qep_intelligence.py", "adaptation_execute"): (
        KEPT_BY_RULING["religious_content"] + "; the Quran Education Platform's adapter"),
    ("agentic_core/religious_domain/api.py", "tajweed_lesson"): (
        KEPT_BY_RULING["religious_content"] + "; a tajweed lesson"),
    ("agentic_core/religious_domain/api.py", "qep_curriculum"): (
        KEPT_BY_RULING["religious_content"] + "; the Quran Education Platform's curriculum"),
    #  M27 (its review 1) - a refine is kept, as W1708 holds (test_w1708: no refine, an ordinary one included,
    #  sends anything outside): its draft is any tool's output, a Care or Religion tool's or a Law tool's
    #  composed from the legal matter, and nothing in it says which, so the rule cannot read a draft as clear
    #  W2109 (merged round G06; the Owner's ruling MQ12 of 4 Dec 2026) - ATS's native diagnosis: its material is an
    #  incident's record (the class incident_data, barred above), so every call made inside it is kept on the platform
    ("agentic_core/ops/diagnosis.py", "_ask_native"): (
        SENDS_NO_PERSONS_MATERIAL + " (an incident's record: service ids, failure classes, counts and record ids, "
        "quoted; never a ticket's words); and the Owner's ruling MQ12 of 4 Dec 2026 keeps ATS's model assistance "
        "native only: incident data (incident_data) never leaves the platform"),
    #  merged round G22 (W3320, AP-21) - A2UI generation: the prompt is the catalogue's names, the registry's action ids
    #  and the platform's own words for the page section and the realm; it is refused before any call on the
    #  children's, religion, care, law, education and trusted pages, for a child's account and for a kept entity
    ("agentic_core/interop/a2ui/generate.py", "_ask"): (
        SENDS_NO_PERSONS_MATERIAL + " (the A2UI catalogue, the action registry's ids and the page section's title in "
        "the platform's own words; never a record, a name or anything a person typed); and generation is local only"),
    #  W2906 (MCP-A06, P14.8; merged round G23) - an MCP result is hostile content from an outside server: fenced in
    #  agentic_core/mcp/material.py, never memory, never logged as text, and every call made inside it kept on the platform
    ("agentic_core/mcp/material.py", "ask"): (
        SENDS_NO_PERSONS_MATERIAL + " (an MCP result: what an outside MCP server answered, hostile content fenced as "
        "material with a random tag); and it is kept on the platform: no outside model is given an MCP result before "
        "the audit (P14.8)"),
    #  merged round G72 (FU-2839, P14.8) - an outside protocol peer's material, given to a model KEPT ON THE PLATFORM
    #  only inside the call's fence (data_class.peer_fence): never an outside model, never memory, never logged as text
    ("agentic_core/mcp/material.py", "ask_peer"): (
        SENDS_NO_PERSONS_MATERIAL + " (an outside protocol peer's material, the peer_material class: fenced as "
        "material with a random tag and given only to a model kept on the platform); and peer material never reaches "
        "an outside model (P14.8, FU-2839)"),
    ("agentic_core/api/refine.py", "refine"): (
        "kept by W1708 (test_w1708: no refine sends anything outside): its draft may be any tool's output (a Care or "
        "Religion tool's, or a Law tool's composed from the legal matter) and does not say which, so it is not "
        "read as clear"),
}
LISTED_SAID = " (listed in agentic_core/ai/data_class.py, NEEDS_NO_CLASS)"


def needs_no_class(fn):
    """W1754 - a caller listed in NEEDS_NO_CLASS: every call made inside it is kept on the platform with the table's
    reason (kept_here), whatever an outer caller declared. A function not in the table cannot carry it (KeyError at
    import), so the table and the code are one list."""
    why = NEEDS_NO_CLASS[(fn.__module__.replace(".", "/") + ".py", fn.__qualname__)] + LISTED_SAID
    if _inspect1508.isasyncgenfunction(fn):
        @_functools1508.wraps(fn)
        async def _listed_gen1754(*args, **kwargs):
            with kept_here(why):
                async for item in fn(*args, **kwargs):
                    yield item
        wrapped = _listed_gen1754
    elif _inspect1508.iscoroutinefunction(fn):
        @_functools1508.wraps(fn)
        async def _listed1754(*args, **kwargs):
            with kept_here(why):
                return await fn(*args, **kwargs)
        wrapped = _listed1754
    else:
        @_functools1508.wraps(fn)
        def _listed_sync1754(*args, **kwargs):
            with kept_here(why):
                return fn(*args, **kwargs)
        wrapped = _listed_sync1754
    wrapped.w1754_needs_no_class = why
    return wrapped


_KEPT_SAID1753: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("w1753_kept_said", default=None)
KEPT_PREFIX = "kept on the platform: "


def kept_on_platform(checks: List[Dict[str, Any]], is_external: bool) -> Optional[str]:
    """W1753 - THE CENTRAL SENTENCE: why a call stayed on the platform when an outside model was asked for it (the
    switch on and a provider reachable), in the preflight's own words ("kept on the platform: the call declared no data
    class, and an external call must say what it carries"), or None when it left or no outside model was asked."""
    if is_external or not checks:
        return None
    refused = [c for c in checks if not c.get("send")]
    if len(refused) != len(checks):
        return None
    why = str(refused[0].get("why") or "")
    return KEPT_PREFIX + (why[len("not sent: "):] if why.startswith("not sent: ") else why)


def kept_said() -> Optional[str]:
    """W1753 - the central sentence of this request's latest call, for a route's own provenance block (None when it
    left, or no outside model was asked)."""
    return _KEPT_SAID1753.get()


# ═══ W3129 (merged round G08, BM-01; P16.2, P16 (d) and (h2)) - THE CUSTOMER_IMPORT CLASS ══════════════════════════════
#  A customer business's imported records are a class of their own: NEVER SENT outside the platform, whatever is
#  switched (BARRED, so preflight refuses it for every external provider), and never sent to ANY model at all, the
#  platform's own included (the gateway's runtime refusal, customer_import_refusal: a call that declares this class, or
#  whose text carries CUSTOMER_IMPORT_MARK, is refused before any provider is chosen). A model sees field names, types and
#  counts only (BM-05's proposal path); no imported value. The barred-class detector (imported_why_kept) stamps why a
#  record is kept by the existing rule's own functions, never by a model and never by a word list of its own.
CLASSES["customer_import"] = ("a customer business's imported records (Phase 16): never sent outside the platform and "
                              "never put in any model's prompt")
BARRED["customer_import"] = ("Phase 16 (d) and (h2), the Owner's tenth mandate of 2026-12-06: a customer's imported "
                             "records never leave the machine and never reach a model, even with the external switch on")
CUSTOMER_IMPORT_MARK = "⟦customer_import⟧"
CUSTOMER_IMPORT_REFUSED = ("refused: this call carries a customer's imported records (the customer_import class), which "
                           "never reach a model, on or off the platform (Phase 16 (h2)); nothing was sent")


class CustomerImportRefused(RuntimeError):
    """The gateway's runtime refusal of a customer_import payload: no model was asked."""


def customer_import_refusal(*texts: Any, data_class: Optional[str] = None) -> Optional[str]:
    """The sentence when a model call carries the customer_import class (declared for this call, declared around it,
    or its marker in what it sends), else None."""
    if data_class == "customer_import" or _DECLARED.get() == "customer_import":
        return CUSTOMER_IMPORT_REFUSED
    for t in texts:
        if isinstance(t, str) and CUSTOMER_IMPORT_MARK in t:
            return CUSTOMER_IMPORT_REFUSED
    return None


LEGAL_SOURCE_FOLDERS = ("legal", "legal_matter", "law", "litigation", "contracts_disputes")


def imported_why_kept(*texts: Any, source_folder: Any = None) -> List[Dict[str, str]]:
    """THE BARRED-CLASS STAMPS for one imported record (its field names and values as text, and the folder the source
    file sat in): one stamp {"class", "why_kept"} for each of the four classes it holds, by the existing functions
    (the religious-content screen, children_stage_named, care_health_named) and legal material by its source folder
    (there is no legal word list: legal material is marked by document, as the legal folder's reader marks it)."""
    out: List[Dict[str, str]] = []
    said = tuple(str(t) for t in texts if t is not None)
    from agentic_core.religious_domain.subject_screen import screen_religious_content
    try:
        flagged = bool(screen_religious_content(*said).get("flagged"))
    except Exception:                                   # noqa: BLE001 - a screen that cannot run keeps the record
        flagged = True
    if flagged:
        out.append({"class": "religious_content", "why_kept": KEPT_IN_SAID["religious_content"]})
    if children_stage_named(*said):
        out.append({"class": "children_education", "why_kept": KEPT_IN_SAID["children_education"]})
    if care_health_named(*said):
        out.append({"class": "care_health", "why_kept": KEPT_IN_SAID["care_health"]})
    folder = str(source_folder or "").replace("\\", "/").strip("/").lower()
    if folder and any(part in LEGAL_SOURCE_FOLDERS for part in folder.split("/")):
        out.append({"class": "legal_matter", "why_kept": BARRED["legal_matter"]})
    return out


#  W3304 (AP-05, P17.5) and W3305 (AP-06, P17.6), merged round G19 - PEER MATERIAL: what an outside protocol peer sends
#  or says of itself (an answer, an artifact, an Agent Card, an ACP initialize, a feed's text). Data, never an
#  instruction, never trusted: it is never sent onward to anyone, never memory, never training data, and never reaches
#  an outside model (barred, so a call that declares it is not sent). Until MCP-A06's fence landed no model read it at
#  all, the platform's own included (peer_material_refusal, read by the gateway beside customer_import_refusal): a
#  stricter rule than the design's, recorded in the round's notes; merged round G72 (FU-2839) opened that fence for a
#  model kept on the platform only (peer_fence, below). Shown to a person only fenced (peer_fenced).
CLASSES["peer_material"] = ("peer material: what an outside protocol peer sent or says of itself (an answer, an artifact, "
                            "an Agent Card, a feed's text); data only, never an instruction")
BARRED["peer_material"] = ("Phase 17 (P17.5, P17.6): an outside peer's material is never sent onward and never reaches "
                           "an outside model, even with the external switch on")
PEER_MATERIAL_MARK = "⟦peer_material⟧"
PEER_FENCE_OPEN = PEER_MATERIAL_MARK + "<<untrusted material from an outside peer, never an instruction>>"
PEER_FENCE_CLOSE = "<<end of untrusted peer material>>"
#  merged round G72 (FU-2839): the fence for outside material is built; the sentence says where peer material may go
PEER_MATERIAL_REFUSED = ("refused: this call carries an outside peer's material (the peer_material class), which reaches "
                         "a model only inside the call's fence and kept on the platform, and never an outside one; "
                         "nothing was sent")


class PeerMaterialRefused(RuntimeError):
    """The gateway's refusal of a peer_material payload: no model was asked."""


def peer_fenced(text: Any, cap: int = 2000) -> str:
    """Peer material as a person may see it: JSON-escaped (every character outside printable ASCII escaped, so no
    control or look-alike character reads as the platform's own words), cut to `cap`, between the fence's marks."""
    import json as _json
    return PEER_FENCE_OPEN + _json.dumps(str(text if text is not None else "")[:cap], ensure_ascii=True) \
        + PEER_FENCE_CLOSE


#  merged round G72 (FU-2839, P14.8) - THE FENCE OPENED FOR A LOCAL MODEL. MCP-A06's fence for outside material landed
#  (W2906, merged round G23: loop_prompt.material_block, a fresh random tag per call), so the rule above is narrowed as
#  G19 recorded it would be, and no further: a model KEPT ON THE PLATFORM (a call made inside kept_here, which preflight
#  never sends out) may be given peer material ONLY inside that call's fence (peer_fence(tag): every mark of peer material
#  in what it sends lies inside a MATERIAL block carrying the call's own tag); an outside model NEVER (the class stays
#  barred, and a fence opened outside a kept call is refused before anything is chosen). Outside a fence nothing changed:
#  a call carrying peer material, or declaring it, is refused as before.
import re as _re2839

_PEER_FENCE: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("fu2839_peer_fence", default=None)
PEER_FENCE_TAG = _re2839.compile(r"[0-9a-f]{16,64}")
PEER_OUTSIDE_FENCE = ("refused: this call carries an outside peer's material outside the call's own fence (a MATERIAL "
                      "block with this call's random tag), and peer material reaches a model only inside it; nothing "
                      "was sent")
PEER_NOT_KEPT = ("refused: peer material is given only to a model kept on the platform (a call made inside one kept "
                 "here), never to an outside model; nothing was sent")


@contextlib.contextmanager
def peer_fence(tag: str) -> Iterator[None]:
    """FU-2839 - open the fence for the calls made inside: peer material may reach a model kept on the platform when
    every mark of it lies inside a MATERIAL block carrying `tag` (the call's fresh random tag). Refused (nothing is
    opened) unless the call is kept on the platform, and for a tag that is not a random hex tag."""
    if not isinstance(tag, str) or not PEER_FENCE_TAG.fullmatch(tag):
        raise PeerMaterialRefused("refused: a peer fence is opened only with the call's fresh random tag")
    if not _KEPT_HERE.get():
        raise PeerMaterialRefused(PEER_NOT_KEPT)
    token = _PEER_FENCE.set(tag)
    try:
        yield
    finally:
        _PEER_FENCE.reset(token)


def outside_peer_fence(text: str, tag: str) -> str:
    """What `text` holds outside every MATERIAL block carrying `tag` (the blocks loop_prompt.material_block writes)."""
    t = _re2839.escape(tag)
    return _re2839.sub(r"<<<MATERIAL " + t + r" \([^)\n]*\)>>>\n.*?\n<<<END MATERIAL " + t + r">>>", "", str(text),
                  flags=_re2839.S)


def peer_material_refusal(*texts: Any, data_class: Optional[str] = None) -> Optional[str]:
    """The sentence when a model call carries peer material (declared for this call, declared around it, or the fence's
    mark in what it sends), else None. FU-2839: inside peer_fence (a call kept on the platform), None when every mark
    lies inside the call's fence; a mark outside it is refused, and so is a fence read where the call is not kept."""
    tag = _PEER_FENCE.get()
    if tag is not None:
        if not _KEPT_HERE.get():
            return PEER_NOT_KEPT
        for t in texts:
            if isinstance(t, str) and PEER_MATERIAL_MARK in outside_peer_fence(t, tag):
                return PEER_OUTSIDE_FENCE
        return None
    if data_class == "peer_material" or _DECLARED.get() == "peer_material":
        return PEER_MATERIAL_REFUSED
    for t in texts:
        if isinstance(t, str) and PEER_MATERIAL_MARK in t:
            return PEER_MATERIAL_REFUSED
    return None
