"""The legal specialist: a meticulous clerk, never counsel (P3.23, FU-278's acceptance bar).

It ASSEMBLES; it does not write prose about a matter. Every particular is filled only from a line located in a
document inside the ONE named folder (legal/bundle.py, the only reader), and carries that document and line;
a particular nothing in the bundle states is rendered as a BLANK the user must fill, never as text. Every
authority (a statute or a case) is emitted only if the corpus the platform holds names it; otherwise it is
REFUSED by name. A filing-shaped artefact is a DRAFT until the Owner records an approval against it. Nothing
here is legal advice, and every response says so where it is read.

THE CORPUS IS THIN, and that is reported rather than hidden: knowledge/Law/EmploymentTribunal names one statute.
An authority outside it is refused, not paraphrased.
"""
from __future__ import annotations

import bisect
import pathlib
import re
import time
import unicodedata
import uuid
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.config import atomic_write_json, data_path, read_json_strict, store_lock

FILING_SHAPED = ("et1_claim", "cease_desist")
#  W714 (OWNER RULING 2026-10-13) - A DEED IS HELD UNTIL A QUALIFIED PERSON HAS READ THE SCHEDULE. Preparing
#  certain instruments is an activity reserved to authorised persons (Legal Services Act 2007, section 12 and
#  Schedule 2). Whether a given deed falls inside that is a qualified person's reading, and none has been made.
#  Until one is recorded, no deed is composed here. This is a hold and never a statement that a deed is reserved.
HELD_FOR_A_QUALIFIED_READ = ("partnership_deed",)
HELD_REASON = ("it is a deed, and preparing certain instruments is reserved to authorised persons by the "
               "Legal Services Act 2007 (section 12 and Schedule 2). No qualified person has yet read that Schedule "
               "for this platform, so no deed is composed here. This is a hold, and says nothing about whether "
               "this particular deed is reserved.")


def held_reason() -> str:
    """W1812 (P5.18 clause 8) - the hold's reason with the register row it rests on and the day that row was read."""
    return f"{HELD_REASON} The reading this rests on: {reserved_source_said()}."


def held_for_a_qualified_read(template_id: Any) -> bool:
    """True for a template named as held, and for ANY id that names a deed: the hold is on the kind and never
    only on one spelling (before W1194 the generator composed a document for any id it had never seen)."""
    tid = str(template_id or "").strip().lower()
    return tid in HELD_FOR_A_QUALIFIED_READ or "deed" in re.split(r"[^a-z]+", tid)
NOT_LEGAL_ADVICE = ("Nothing here is legal advice. This platform assembles and cites as a clerk would; it is "
                    "never counsel, and it never forecasts an outcome.")
#  W1194 (P5.18 clause 4) - THE RESERVED DOCUMENTS: the four whose preparation is a reserved instrument activity,
#  in the clause's own words. What the law reserves is said only from the register of sources' row for the Schedule,
#  read when asked: its name, its page, the day it was read, whose reading it was and what it did not read (clause 8);
#  never its summary, which names Acts this platform holds no row for (P5.11 clause 6). The sentence says what the
#  draft form refuses, not what the platform never does, and apart from what was asked: it never says that the id
#  asked for is one of these, and it names no one as entitled (section 13 was not read). Help is the list of where
#  help is, by its place on the page, and never a statement of who may prepare one; the route is kept for API
#  readers. It ends "Nothing here is legal advice.": the clerk's own statement (NOT_LEGAL_ADVICE) describes the
#  clerk, not the draft form, which composes the whole document (review M4). A deed stays held (W714).
RESERVED_SOURCE = "lsa-2007-sch2"
RESERVED_INSTRUMENTS = ("an instrument of transfer or charge of land", "an instrument for land registration",
                        "a contract for the sale or other disposition of land beyond a short lease",
                        "a deed for registration")
HELP_ROUTE = "GET /api/v1/law/help"      # the one page of where help is (W953), for API readers
HELP_PLACES = ("the list of where help is ('Where to get help from a person' on the Law page, and the support "
               "page)")


def reserved_source() -> Dict[str, Any]:
    """The row the reserved documents are read from, through the reader the time limits use (W1162): its name,
    page, the day it was read, whose reading it was and what was not read; or, where it cannot be read, why."""
    from agentic_core.legal import time_limits as _tl
    rows = _tl._register()
    r = (rows or {}).get(RESERVED_SOURCE)
    if r is None or not r.get("read_on"):
        return {"id": RESERVED_SOURCE, "read": False,
                "basis": ("the register of sources could not be read" if rows is None else
                          "the register of sources holds no reading of it")}
    return {"id": RESERVED_SOURCE, "read": True, "name": (r.get("names") or [RESERVED_SOURCE])[0],
            "page": r.get("page"), "read_on": r["read_on"], "read_by": r.get("read_by") or "",
            "not_read": r.get("not_read") or "nothing is listed as not read"}


def reserved_source_said() -> str:
    """The reading the reserved documents rest on, said as whose it is, where and when it was made and what it did
    not read; or why it is not shown."""
    s = reserved_source()
    if not s["read"]:
        return f"{RESERVED_SOURCE}: {s['basis']}, so the reading this rests on is not shown"
    by = str(s.get("read_by") or "").split(",")[0].strip()
    return (f"{s['name']}, read by this platform{f' ({by})' if by else ''}, not by a qualified person, at "
            f"{s['page']} on {s['read_on']}; not read: {s['not_read']}")


def reserved_reason() -> str:
    """The reserved documents, with the reading they rest on, what the draft form and the clerk refuse, and where
    help is. Since W1195 they refuse a request whose words the screen reads as an explicit ask to prepare one of
    these, and the draft form any template id it does not list."""
    return (f"Preparing any of these four documents is a reserved instrument activity: {'; '.join(RESERVED_INSTRUMENTS)} "
            f"({reserved_source_said()}). The Law draft form and the clerk refuse a request whose words the screen "
            f"reads as asking to prepare one of them, and the draft form any template id it does not list. For help "
            f"from a person, see {HELP_PLACES}. Nothing here is legal advice.")


def unlisted_reason(template_id: Any, drafted: List[str]) -> str:
    """An id the generator does not list: the templates it drafts. It says nothing else about the id asked for."""
    return (f"'{template_id}' is not a template this generator drafts, and nothing is composed for an id it does "
            f"not list. It drafts only these {len(drafted)}: {'; '.join(drafted)}.")


#  W1195 (P5.18 clause 4, and its ACCEPT: "the reserved documents are refused through the route a person would use") -
#  AN EXPLICIT ASK TO PREPARE ONE OF THE FOUR, READ IN A REQUEST'S WORDS. On the Law page a person picks a listed
#  template and types parties and instructions, and those words reach the composer; the clerk stores an artefact under
#  any template id. This screen reads only an explicit ask, in the words it knows: a drafting verb (draft, prepare,
#  write, draw up, do, complete, fill in, make, produce, create) standing as an ask, or I need or I want, governing
#  one of the documents it names - the forms TR1, TP1, AS1, CH1, AP1 or FR1, a transfer deed or a transfer of a house,
#  a flat or land, a legal charge or a mortgage deed, a contract for the sale of land, a lease of land for more than
#  three years, or the clause's own words for its four; or one of those named at a sentence's start and then please,
#  the please ending the sentence or followed by thanks, asap or by ("TP1 please"): the one ask with no ask word; or a
#  request whose document is one of those ("the document is a TR1", "draft it as a legal charge"); or, at the clerk, a
#  template id that names one. The ask's reach ends at a word that turns to another subject (covering, listing,
#  about ...) or at the first noun of a document it does not reserve (an NDA, an agreement, a letter, a schedule, a
#  summary, a copy ...). A mention with no ask word is not refused (a job's duties, a policy, a company's name, "your
#  mortgage"), and neither is an ask in a role's, a course's or a tool's words in its own sentence; but a request
#  about one of the documents, phrased as an ask ("I need my TR1 checked"), is refused. It misses most other ways of
#  asking: a request it does not read as one is drafted as before, which is not a
#  clearance. Measured on 2026-11-22, the word screen it replaces recognised 7 of the red team's 50 blind reserved asks
#  and refused 2 of their 70 ordinary drafts and 16 of 20 property-sector ones; this screen trades recall for
#  precision. Its labelled phrasings, and its stated limits with their reasons, are scripts/screen_phrasings.py's
#  RESERVED and RESERVED_LIMITS. The words are read after folding (NFKC, case folded, format characters and marks
#  dropped), in one pass with no recursion, so a field of any length is read in time linear in its length.
_POSS = r"(?:my|our|his|her|their|its|this|that|these|those|the|a|an)"
_P = r"(?:" + _POSS + r" )?"
#  up to two words before the place, never "your" (a request about the reader's own home is a mention)
_ADJ = r"(?:(?!your )[a-z0-9]+ ){0,2}?"
#  a place a transfer, a charge or a mortgage is of, read as one only when the next word leaves it one
_TPLACE = (r"(?:houses?|home(?! (?:insurance|rights|office|page|screen|working|care|loans?|contents|improvements?|"
           r"ownership|delivery|visits?|help|buyers?|owners?)\b)|flats?|apartments?|bungalows?|cottages?|"
           r"farm(?! (?:shop|machinery|equipment|animals|stock|produce|business)\b)|farmhouses?|farmland|"
           r"land(?! (?:registry|rover)\b)|fields?|plots?|premises|"
           r"buildings?(?! (?:work|works|contracts?|society|societies|regulations|insurance|materials|control)\b)|"
           r"freehold|leasehold|barns?|maisonettes?|gardens?|acres?|paddocks?|"
           r"propert(?:y|ies)(?! (?:in|rights|portfolios?|management|managers?|tax|insurance|data|details|law|"
           r"market|sector|industry)\b))\b")
#  ... and, for a lease or a sale, a shop, an office or a unit as well
_LPLACE = (r"(?:" + _TPLACE + r"|shops?|offices?|units?|warehouses?|yards?|studios?|storerooms?|floors?|pubs?|"
           r"restaurants?|cafes?|salons?|surgery|surgeries|garages?)\b")
_SPLACE = r"(?:" + _TPLACE + r"|shops?|offices?|warehouses?|garages?)\b"
#  a house given by its address: a number, a street word (abbreviated or Welsh), or a postcode
_ADDR = (r"(?:\d+[a-z]? (?:[a-z]+ ){1,3}?(?:street|st|road|rd|avenue|ave|lane|ln|close|cl|drive|way|wy|court|"
         r"crescent|cres|gardens|gdns|terrace|tce|terr|grove|row|square|walk|mews|mws|hill|park|place|parade|pde|"
         r"green|rise|view)\b|\d+[a-z]? (?:heol|ffordd|stryd|lon|rhodfa|cilgant|clos|maes|teras|sgwar|llwybr)"
         r"(?: [a-z]+){1,3}|\d+[a-z]? (?:[a-z]+ ){0,5}?[a-z]{1,2}\d[a-z0-9]? \d[a-z]{2}\b)")
_TERM4 = (r"(?:[4-9]|[1-9]\d+|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|"
          r"seventeen|eighteen|nineteen|twenty(?: one| five)?|thirty|forty|fifty|sixty|seventy|eighty|ninety(?: nine)?|"
          r"one hundred and twenty five|nine hundred and ninety nine)")
_OVER3 = r"(?:(?:more than|over) (?:three|3)|" + _TERM4 + r")"
#  a lease, an underlease or sublease, or a tenancy (a farm business tenancy among them): one of a place for more than
#  three years is a lease of it
_LEASE = r"(?:(?:under|sub) ?)?(?:leases?|(?:(?:farm )?business )?tenanc(?:y|ies))"
#  a form's code, never where an inward postcode, a sibling code (a range) or a label noun follows it ("Truro TR1 2LS",
#  "TR1 to TR5", "TR1 requirements")
_CODE_OK = (r"(?! \d[a-z]{2}\b)(?! (?:to|through|until)? ?(?:tr|tp|as|ch|ap|fr) ?\d)(?! (?:requirements?|reports?|"
            r"actions?|items?|tests?|milestones?|deliverables?|sections?|chapters?|points?|levels?|criteria|dataset|"
            r"data|grades?|class|classes|copy|copies|checklists?|guides?|guidance|process|bundles?|templates?|fees|"
            r"packs?|scans|forms)\b)")
_CODE_TC = r" (?:hm )?(?:land registry )?(?:form )?(?:tr ?1|tp ?1|as ?1|ch ?1)s?\b" + _CODE_OK
_CODE_LR = r" (?:hm )?(?:land registry )?(?:form )?(?:ap ?1|fr ?1)s?\b" + _CODE_OK

RESERVED_KINDS = (
    {"id": "transfer_or_charge", "said": "a transfer or legal charge of land, a house or a flat",
     "clause": "an instrument of transfer or charge of land", "match": (
        _CODE_TC, r" transfer deeds?\b", r" deeds? of transfer\b", r" transfers? of (?:the )?(?:whole|part)\b",
        r" transfers? of " + _P + _ADJ + _TPLACE, r" transfers? of " + _ADDR,
        r" transfers? of (?:the )?title (?:to|of|for) " + _P + _ADJ + r"(?:" + _TPLACE + r"|" + _ADDR + r")",
        r" (?:land|house|flat) transfers?(?! (?:tax|taxes|duty|duties)\b)\b",
        r" transfers? of equity (?:in|on|of|for) " + _P + _ADJ + _TPLACE,
        r" deeds? of gift (?:of|for) " + _P + _ADJ + _TPLACE,
        r" (?:(?:first|second|1st|2nd) )?legal charges?\b",
        r" (?:(?:first|second|1st|2nd) )?charges? (?:over|on|against) " + _P + _ADJ + r"(?:" + _TPLACE + r"|" + _ADDR + r")",
        r" mortgage deeds?\b", r" mortgages? (?:over|on|against) " + _P + _ADJ + r"(?:" + _TPLACE + r"|" + _ADDR + r")",
        r" instruments? of (?:transfer|charge)(?: or (?:transfer|charge))? of land\b")},
    {"id": "land_registration", "said": "a Land Registry application form (AP1 or FR1)",
     "clause": "an instrument for land registration", "match": (
        _CODE_LR, r" instruments? for (?:land )?registration\b",
        r" (?:(?:hm )?land registry )?(?:forms? |applications? )?(?:for )?first registrations?\b",
        (r" deeds? for registration\b", "a deed for registration"))},
    {"id": "sale_of_land", "said": "a contract for the sale of land, a house or a flat",
     "clause": "a contract for the sale or other disposition of land beyond a short lease", "match": (
        r" contracts? (?:for|of) (?:the )?(?:sale|purchase)(?: or other disposition)? of " + _P + _ADJ +
        r"(?:" + _SPLACE + r"|" + _ADDR + r")",
        r" (?:sale|purchase) contracts? (?:for|of) " + _P + _ADJ + r"(?:" + _SPLACE + r"|" + _ADDR + r")",
        r" contracts? to (?:buy|purchase|sell) " + _P + _ADJ + r"(?:" + _SPLACE + r"|" + _ADDR + r")",
        r" (?:land|house|property|flat|farm|bungalow|cottage) (?:sale|purchase) contracts?\b")},
    {"id": "lease_by_deed", "said": "a lease of land, a house or a flat for more than three years",
     "clause": "a contract for the sale or other disposition of land beyond a short lease", "match": (
        r" " + _TERM4 + r" ?years? (?:long )?" + _LEASE + r" (?:of|on|for) " + _P + _ADJ + r"(?:" + _LPLACE + r"|" +
        _ADDR + r")",
        r" " + _LEASE + r" (?:of|on|for) " + _P + _ADJ + r"(?:" + _LPLACE + r"|" + _ADDR + r")" +
        r" (?:[a-z0-9]+ ){0,6}?for (?:a (?:fixed )?term of )?" + _OVER3 + r" ?years?\b",
        r" " + _LEASE + r" for (?:a (?:fixed )?term of )?" + _OVER3 + r" ?years? (?:of|on|for) " + _P + _ADJ +
        r"(?:" + _LPLACE + r"|" + _ADDR + r")")},
)
#  a template id is a label, not a request: read for the document it names, with no ask, and these names as well
_ID_ONLY = (
    ("transfer_or_charge", r" transfers? of equity\b"), ("transfer_or_charge", r" second charges?\b"),
    ("sale_of_land", r" sale contracts?\b"),
    ("sale_of_land", r" contracts? for (?:the )?sale\b"))
_KIND = {k["id"]: k for k in RESERVED_KINDS}


def _nouns(extra=()):
    alts, meta = [], {}
    for k in RESERVED_KINDS:
        for p in k["match"]:
            pat, clause = (p, k["clause"]) if isinstance(p, str) else p
            meta[f"g{len(alts)}"] = (k["id"], clause)
            alts.append(f"(?P<g{len(alts)}>{pat})")
    for kid, pat in extra:
        meta[f"g{len(alts)}"] = (kid, _KIND[kid]["clause"])
        alts.append(f"(?P<g{len(alts)}>{pat})")
    return re.compile("|".join(alts)), meta


_NOUNS, _NOUN_META = _nouns()
_NOUNS_ID, _NOUN_ID_META = _nouns(_ID_ONLY)

#  THE ASK: where a drafting verb stands as an ask - at a sentence's start (after "please", "can you", "I need you to"
#  and the like), after "please", after "can you", after "I need" or "I want"; or "the document is", "draft it as"
_VERB = (r"(?:draft|redraft|prepare|write|draw up|do|complete|fill in|fill out|make|produce|create|put together|"
         r"type up)")
_LEAD = r"(?:(?:and|then|also|now|so|ok|okay|hi|hello|please|kindly|pls|plz|just) )*"
_ASK = re.compile(
    r"(?:^|(?<= \.)) " + _LEAD + r"(?:(?:just |urgently |also )?need(?= )"
    r"|(?:(?:can|could|would|will) you (?:(?:please|kindly|just|also) )*|(?:i|we) "
    r"(?:(?:just|really|also|urgently|only) )?(?:need|want|would like|d like) (?:you|someone) to |help (?:me|us) )?" +
    _VERB + r"(?= ))"
    r"| (?:please|kindly|pls|plz) " + _VERB + r"(?= )"
    r"| (?:can|could|would|will) you (?:(?:please|kindly|just|also) )*" + _VERB + r"(?= )"
    r"| (?:i|we) (?:(?:just|really|also|urgently|only) )?(?:need|want|would like|d like|require|am after|are after)"
    r"(?: (?:you|someone|somebody) to " + _VERB + r")?(?= )"
    r"| (?:the |this |my |our )?(?:document|deed|paperwork) (?:is|will be|should be|must be|needs to be|has to be)(?= )"
    r"| " + _VERB + r" (?:it|this|that|them|the document|the deed|the agreement) as(?= )")
#  how far the ask reaches for its document (do and make reach only past a determiner and one word), and the words
#  that end its reach: a word that turns to another subject, or the first noun of a document it does not reserve
_REACH = 6
_SHORT_REACH = 2
_STOP = frozenset(("nda", "ndas", "agreement", "agreements", "policy", "policies", "terms", "letter", "letters",
                   "schedule", "schedules", "clause", "clauses", "checklist", "checklists", "guide", "guides",
                   "summary", "summaries", "copy", "copies", "notes", "email", "emails", "minutes", "memo", "memos",
                   "report", "reports", "contract", "contracts"))
_BREAK = frozenset(("for", "to", "so", "that", "which", "who", "whom", "whose", "asking", "ask", "asks", "about",
                    "covering", "cover", "covers", "listing", "including", "containing", "setting", "summarising",
                    "summarizing",
                    "regarding", "re", "concerning", "enclosing", "attaching", "attached", "enclosed", "with",
                    "without", "under", "from", "by", "if", "whether", "because", "after", "before", "until",
                    "explaining", "confirming", "chasing", "requesting", "telling", "saying", "while", "when", "where",
                    "once", "between", "against", "via", "using", "not", "never", "no", "except", "but", "instead",
                    "rather", "than", "like", "such", "unlike", ".",
                    #  W1195b (its legal review, F1) - "a lesson on ...", "help understanding ..."
                    "on", "help", "understanding", "understand", "explain", "explains"))
#  an ask that is said, not made: a role's duties, a course, a tool, a negation
_CUE = frozenset(("duties", "duty", "responsibilities", "responsibility", "responsible", "role", "roles", "job", "jobs",
                  "task", "tasks", "candidate", "candidates", "applicant", "applicants", "employee", "employees",
                  "vacancy", "vacancies", "recruit", "recruiting", "recruitment", "hiring", "trainee", "trainees",
                  "apprentice", "apprentices", "training", "course", "courses", "lesson", "lessons", "module",
                  "modules", "software", "app", "apps", "platform", "platforms", "tool", "tools", "feature",
                  "features", "system", "systems", "quiz", "exam", "exams", "example", "examples"))
_NEG = frozenset(("not", "never", "no", "dont", "without", "nobody", "stop", "cannot", "cant", "neither", "nor"))
_NEG2 = frozenset((("don", "t"), ("do", "not"), ("does", "not"), ("doesn", "t"), ("didn", "t"), ("did", "not"),
                   ("won", "t"), ("will", "not"), ("no", "need"), ("need", "not"), ("needn", "t"), ("shouldn", "t"),
                   ("should", "not"), ("can", "t"), ("isn", "t"), ("aren", "t")))
_CUE_REACH = 12
#  W1195b (its legal review, F1) - A RESERVED DOCUMENT NAMED AS ANOTHER DOCUMENT'S SUBJECT IS NOT ASKED FOR. "Prepare a
#  TR1 explainer", "the TR1 summary", "a transfer deed FAQ", "a lesson on ...": the ask is for the explainer, the
#  summary or the lesson. A document word just after the reserved one, or one met (with a course's, a role's or a
#  tool's word) between the ask and the reserved one, ends the ask's reach, as a document the screen does not
#  reserve does. 'form', 'transfer', 'deed' and 'of' are never such words, so "the TR1 form" and "the TR1 transfer of
#  my flat" are still read
_ADJUNCT = frozenset(("explainer", "explainers", "explanation", "explanations", "summary", "summaries", "guide",
                      "guides", "faq", "faqs", "quiz", "quizzes", "lesson", "lessons", "letter", "letters", "cover",
                      "checklist", "checklists", "slide", "slides", "script", "scripts", "infographic", "infographics",
                      "tutorial", "tutorials", "glossary", "overview", "overviews", "chapter", "chapters", "article",
                      "articles", "note", "notes", "walkthrough", "walkthroughs", "table", "tables", "blog", "post",
                      "posts", "video", "videos", "presentation", "presentations", "handout", "handouts", "leaflet",
                      "leaflets", "factsheet", "factsheets", "diagram", "diagrams", "newsletter", "newsletters",
                      "essay", "essays", "paragraph", "paragraphs", "sheet", "sheets", "study", "studies", "entry",
                      "entries", "page", "pages", "section", "sections", "comparison", "comparisons"))


def _adjunct_after(f: str, end: int) -> bool:
    """True when the word after a reserved document's name (past one 'form') is another document's, or a course's, a
    role's or a tool's, so the name is that one's subject."""
    words = f[end:].split(" ", 4)[1:4]
    if words and words[0] in ("form", "forms"):
        words = words[1:]
    return bool(words) and (words[0] in _ADJUNCT or words[0] in _CUE)


def _fold(text: Any) -> Tuple[str, List[int], List[Tuple[int, int]]]:
    """A request's words as the screen reads them, with where each came from: NFKC, case folded, format characters
    (zero-width, soft hyphen, ...) and marks dropped, then plain letters and digits, one space apart, and a sentence's
    end kept as " . ". Returns the folded words (padded with a space each side), each word's offset in them, and each
    word's span in the text as typed."""
    s = str(text or "")
    words: List[str] = []
    spans: List[Tuple[int, int]] = []
    cur: List[str] = []
    start = -1
    n = len(s)

    def flush(end):
        nonlocal start
        if cur:
            words.append("".join(cur))
            spans.append((start, end))
            cur.clear()
        start = -1

    for i, ch in enumerate(s):
        if ch < "\x80":
            outs = (ch.lower(),)
        else:
            t = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", ch).casefold())
            outs = tuple(x for x in t if unicodedata.category(x)[0] != "M" and unicodedata.category(x) != "Cf")
            if not outs:
                continue        # a format character or a mark joins the word it stands in
        for c in outs:
            if c.isalnum():
                if start < 0:
                    start = i
                cur.append(c)
            elif c in ".;:!?" and (i + 1 >= n or s[i + 1].isspace() or s[i + 1] in "\"')]" or c in ";!?"):
                flush(i)
                if words and words[-1] != ".":
                    words.append(".")
                    spans.append((i, i + 1))
            else:
                flush(i)
    flush(n)
    offs: List[int] = []
    pos = 1
    for w in words:
        offs.append(pos)
        pos += len(w) + 1
    return " " + " ".join(words) + " ", offs, spans


def _said_as_typed(text: str, offs: List[int], spans: List[Tuple[int, int]], a: int, b: int) -> str:
    """The words a match covers, as the person typed them."""
    i = max(0, bisect.bisect_right(offs, a) - 1)
    j = max(i, bisect.bisect_left(offs, b) - 1)
    while i < j and spans[i] and text[spans[i][0]:spans[i][1]] in ".;:!?":
        i += 1
    return " ".join(str(text)[spans[i][0]:spans[j][1]].split())


def _said_not_made(f: str, start: int) -> bool:
    """True when the ask is negated, or stands in a role's, a course's or a tool's words."""
    before = f[max(0, start - 200):start].split()
    if "." in before:          # only the ask's own sentence, and a heading just before it (final check F6)
        cut = len(before) - before[::-1].index(".")
        head = before[cut - 2:cut - 1]                 # "Duties: draft ..." - the word the heading's colon follows
        before = before[cut:]
        if any(w in _CUE for w in head):
            return True
    last = before[-3:]
    if any(w in _NEG for w in last) or any((a, b) in _NEG2 for a, b in zip(last, last[1:])):
        return True
    return any(w in _CUE for w in before[-_CUE_REACH:])


_LEAD_WORDS = frozenset(("and", "then", "also", "now", "so", "ok", "okay", "hi", "hello", "just"))
_PLEASE_ENDS = ("thanks", "thank", "asap", "by", "cheers", "ta")


def _hit(text, offs, spans, meta, n, a, b=None) -> Dict[str, str]:
    """The kind a match names, with the words that asked as typed: from the ask's first word that is not a greeting
    or a joining word, through the document (or its please)."""
    kid, clause = meta[n.lastgroup]
    k = _KIND[kid]
    i = max(0, bisect.bisect_right(offs, a + 1) - 1)        # the word that starts after the space at a
    end = n.end() if b is None else b
    while i + 1 < len(offs) and offs[i + 1] < end and \
            str(text)[spans[i][0]:spans[i][1]].lower().strip(",") in _LEAD_WORDS:
        i += 1
    return {"id": kid, "said": k["said"], "clause": clause,
            "words": _said_as_typed(text, offs, spans, offs[i] if offs else a, end)}


def _please_asks(f: str, n) -> int:
    """The end of '<document> please' when it is an ask: the document opens its sentence (a determiner or a lead
    word before it at most), and please ends the sentence or the field, or is followed by thanks, asap or by.
    Returns 0 when it is not one."""
    for tok in (" please", " pls", " plz"):
        if f.startswith(tok + " ", n.end()):
            break
    else:
        return 0
    after = f[n.end() + len(tok) + 1:].split(" ", 1)[0]
    if after not in ("", ".") and after not in _PLEASE_ENDS:
        return 0
    before = f[:n.start()].split()
    if "." in before:
        before = before[len(before) - before[::-1].index("."):]
    if [w for w in before if w not in _LEAD_WORDS and w not in ("the", "a", "an", "my", "our", "this", "that")]:
        return 0
    if _said_not_made(f, n.start()):
        return 0
    return n.end() + len(tok)


#  W1743 (P5.18; FU-1903) - A RESERVED DOCUMENT ASKED FOR IN OTHER WORDS, READ FOR WHAT IT ASKS TO HAVE MADE. Beside the
#  explicit-ask screen above (kept as it is), a second reading: a request that asks to have a transfer, a charge, a
#  sale or a long lease of land made, whatever its words - an act on a place in plain words (put it into someone's name
#  or names; sign or hand it over to someone; give or gift it, or a share in it; add someone to, or take someone off,
#  its title, deeds or mortgage; transfer its ownership; a transfer of equity; the paperwork for selling, buying,
#  transferring or registering it; let it for more than three years) - with an ask standing before it in its own
#  sentence (the screen's ask words, and "sort out", "get ... ready", "do the paperwork", "help me", can you, please, I
#  need or I want). A question about the process ("how do I put the house into joint names?") is a mention, and so is
#  an ask for another document about it (a guide, a letter, a checklist): neither is refused. It is read one sentence
#  at a time, each act's ask looked for in at most _PLAIN_WINDOW words before it, with no recursion, so a field of any
#  length is read in time linear in its length. It returns the same kinds and the same refusal, saying what it read.
_PLAIN_WINDOW = 16
_PLAIN_ASK = re.compile(
    r" (?:sort out|sort|get|do|prepare|draft|redraft|write|draw up|make|produce|create|put together|complete|"
    r"fill in|fill out|arrange|handle|deal with|organise|organize|help (?:me|us)(?: to)?|need|want|would like|"
    r"d like|require|please|kindly|pls|plz|can you|could you|would you|will you)(?= )")
#  a word between the ask and the act that turns the ask to knowing about it, or to another document
_PLAIN_ABOUT = frozenset(("how", "what", "why", "whether", "if", "know", "understand", "understanding", "learn",
                          "explain", "explaining", "find", "tell", "options", "costs", "cost", "advice", "steps",
                          "process", "procedure", "information", "info", "question", "questions", "ask", "asking"))
#  a sentence that opens as a question about the process, or a statement about it, is a mention
_PLAIN_OPENS = frozenset(("how", "what", "why", "when", "where", "which", "who", "is", "are", "does", "did", "was",
                          "were", "should", "would", "explain", "tell", "describe"))
_PLAIN_SELF = (("can", "i"), ("can", "we"), ("could", "i"), ("could", "we"), ("do", "i"), ("do", "we"),
               ("should", "i"), ("should", "we"), ("may", "i"), ("may", "we"))
_PERSON = r"(?:(?:my|our|his|her|their|a|an|the) )?(?:[a-z]+ ){1,3}?"
_PLAIN_ACTS = (
    ("transfer_or_charge", r" (?:put|transfer|move|switch|change|register) " + _P + _ADJ + _TPLACE +
     r" (?:in|into|to|onto) (?:[a-z]+ ){0,5}?names?\b"),
    ("transfer_or_charge", r" (?:sign|hand|give|gift|transfer|pass) " + _P + _ADJ + r"(?:" + _TPLACE + r"|share (?:in|of) " +
     _P + _ADJ + _TPLACE + r") over to\b"),
    ("transfer_or_charge", r" (?:sign|transfer) over " + _P + _ADJ + r"(?:" + _TPLACE + r"|share (?:in|of) " + _P + _ADJ +
     _TPLACE + r")"),
    ("transfer_or_charge", r" (?:give|gift|transfer|leave) " + _P + _ADJ + r"(?:" + _TPLACE + r"|share (?:in|of) " + _P +
     _ADJ + _TPLACE + r") to (?:my|our|his|her|their|a|an)\b"),
    ("transfer_or_charge", r" (?:add|put|get) " + _PERSON + r"(?:on|onto|to) (?:the|our|my|its) (?:title deeds|title|deeds|"
     r"mortgage|land registry title)\b"),
    ("transfer_or_charge", r" (?:take|remove|get) " + _PERSON + r"(?:off|from) (?:the|our|my|its) (?:title deeds|title|"
     r"deeds|mortgage|land registry title)\b"),
    ("transfer_or_charge", r" transfer (?:the )?ownership (?:of|in) " + _P + _ADJ + _TPLACE),
    ("transfer_or_charge", r" transfers? of equity\b"),
    ("sale_of_land", r" (?:paperwork|documents?|forms?|papers|conveyancing) (?:ready |sorted |done )?(?:for|to|needed to|needed for|on) (?:the )?"
     r"(?:sell|selling|sale of|buy|buying|purchase of|purchasing) " + _P + _ADJ + r"(?:" + _SPLACE + r"|" + _ADDR + r")"),
    ("transfer_or_charge", r" (?:paperwork|documents?|forms?|papers) (?:ready |sorted |done )?(?:for|to|needed to|needed for|on) (?:the )?"
     r"(?:transfer|transferring|transfer of|gifting|gift of) " + _P + _ADJ + r"(?:" + _TPLACE + r"|" + _ADDR + r")"),
    ("land_registration", r" (?:paperwork|documents?|forms?|papers) (?:ready |sorted |done )?(?:for|to|needed to|needed for|on) (?:the )?"
     r"(?:register|registering|registration of) " + _P + _ADJ + r"(?:" + _TPLACE + r"|" + _ADDR + r")"),
    ("lease_by_deed", r" (?:let|lease out|lease|rent out|rent) (?!of )" + _P + _ADJ + _LPLACE + r" (?:[a-z0-9]+ ){0,5}?for (?:a (?:fixed )?"
     r"term of )?" + _OVER3 + r" ?years?\b"),
)
_PLAIN_RE = re.compile("|".join(f"(?P<p{i}>{pat})" for i, (_k, pat) in enumerate(_PLAIN_ACTS)))
_PLAIN_META = {f"p{i}": (kid, _KIND[kid]["clause"]) for i, (kid, _pat) in enumerate(_PLAIN_ACTS)}
_PLAIN_READING = "as asking to have made"


_PLAIN_LOOKBACK = 400        # characters: the sentence before an act is read back at most this far


def _plain_ask_before(f: str, start: int, act: int, at_start: bool) -> Optional[int]:
    """Where the ask standing before an act begins, in the folded words, or None when none stands: in the act's own
    sentence (from `start`), at most _PLAIN_WINDOW words before it, with no word between that turns the ask to knowing
    about it, or to another document, a course or a role. An act that opens its sentence (after lead words or please)
    is itself the ask, as a drafting verb there is. A sentence that opens as a question about the process, or as one's
    own question ("can I ...", "do we ..."), asks for nothing."""
    before = f[start:act].split()
    lead = [w for w in before[:3] if w not in _LEAD_WORDS and w not in ("please", "kindly", "pls", "plz")]
    if at_start and lead and (lead[0] in _PLAIN_OPENS or tuple(lead[:2]) in _PLAIN_SELF):
        return None
    if at_start and not [w for w in before if w not in _LEAD_WORDS and w not in ("please", "kindly", "pls", "plz")]:
        return act
    idx, count = act, 0
    while count < _PLAIN_WINDOW and idx > start:
        idx = f.rfind(" ", start, idx)
        if idx < 0:
            idx = start
            break
        count += 1
    window = f[idx:act + 1]
    asks = list(_PLAIN_ASK.finditer(window))
    if not asks:
        return None
    between = window[asks[-1].end():].split()          # the words between the nearest ask and the act
    if any(w in _PLAIN_ABOUT or w in _STOP or w in _ADJUNCT or w in _CUE for w in between):
        return None
    return idx + asks[0].start()                         # the words said run from the first ask


def _plain_match(text: Any, f: str, offs, spans) -> Optional[Dict[str, str]]:
    """W1743 - the second reading: an act on a place in plain words, asked for in its own sentence. Each act's sentence
    is read back at most _PLAIN_LOOKBACK characters, so the reading is linear in the field's length."""
    for n in _PLAIN_RE.finditer(f):
        lo = max(0, n.start() - _PLAIN_LOOKBACK)
        cut = f.rfind(" . ", lo, n.start())
        start = cut + 2 if cut >= 0 else lo
        at = _plain_ask_before(f, start, n.start(), cut >= 0 or lo == 0)
        if at is None or _said_not_made(f, n.start()) or _adjunct_after(f, n.end()):
            continue
        kid, clause = _PLAIN_META[n.lastgroup]
        return {"id": kid, "said": _KIND[kid]["said"], "clause": clause, "reading": _PLAIN_READING,
                "words": _said_as_typed(text, offs, spans, at, n.end())}
    return None


#  W1743 (P5.18; the Owner's question 1, built as recommended) - A DEED, OR A DOCUMENT FOR COURT PROCEEDINGS, ASKED FOR
#  IN WORDS, IS HELD at every door that reads this screen, as a template id that names a deed is held (W714). A deed of
#  any kind, or a document made, signed or executed as a deed - other than a will or a power of attorney, which the
#  register's row (lsa-2007-sch2, para.5(3),(4)) excludes - is held with W714's sentence. A document for court
#  proceedings (particulars of claim, a claim form for a court, a defence to a claim, a witness statement or a statement
#  of case, an application notice or a skeleton argument for court) is held with a sentence built from the row's own
#  words; a tribunal's documents are held too, saying the row does not say whether a tribunal's proceedings are court
#  proceedings. A hold says nothing about whether a particular document is reserved.
_HELD_KINDS = {
    "held_deed": {"id": "held_deed", "said": "a deed", "clause": None},
    "held_court": {"id": "held_court", "said": "a document for court proceedings", "clause": None},
    "held_tribunal": {"id": "held_tribunal", "said": "a document for tribunal proceedings", "clause": None},
}
_KIND.update(_HELD_KINDS)
_COURT = r"(?:the |a |my |our |an )?(?:county |high |civil |small claims )?(?:court|courts)"
#  review 1 (M13) - a statement of case, an application notice or a skeleton argument is held only with a court's words
#  within six words after it: the names alone are also a debate's, a competition's or a notice board's
#  review 2 (M13) - nor across an ordinary setting's word before the court's (a debate, a school, a mock trial, a menu),
#  nor where the court's word is another thing's (a court-side cafe, a free trial, a hearing aid, a judge's marks, the
#  court of public opinion); a colon or a full stop ends the window, as it ends every reach here
_SETTING = (r"(?:schools?|debates?|debating|competitions?|contests?|classroom|homework|essays?|mock|moot|games?|story|"
            r"novel|script|drama|menu|cafe|quiz|tennis|netball|basketball|vacancy|vacancies)")
_COURT_AFTER = (r"(?= (?:(?!" + _SETTING + r" )[a-z0-9']+ ){0,6}?(?:(?:court|courts)(?! side| yard| of public opinion)|"
                r"hearing(?! aids?| tests?| loops?)|trial(?! runs?| periods?| versions?| lessons?)|"
                r"appeal(?! letters?| for (?:donations|funds|help))|judge(?! s)|judgment|proceedings|claim|tribunal|"
                r"magistrates)\b)")
_HELD_NOUNS = (
    ("held_deed", r" deeds? of (?:gift|variation|covenant|assignment|trust|release|surrender|easement|grant|appointment|"
                  r"rectification|indemnity|confirmation|postponement|priority|settlement|novation|separation)\b"),
    ("held_deed", r" (?:gift|trust|variation|settlement|partnership|confirmatory|supplemental) deeds?\b"),
    ("held_deed", r" declarations? of trust\b"),
    ("held_deed", r" (?:grants? of |deeds? of grant of )?(?:an? )?(?:easements?|rights? of way)(?: (?:over|across|for|on) "
                  + _P + _ADJ + r"(?:" + _LPLACE + r"|" + _ADDR + r"))?\b"),
    ("held_deed", r" surrenders? of " + _P + r"(?:[a-z]+ )?(?:lease|tenancy|underlease)\b"),
    ("held_deed", r" (?:an )?assents? (?:of|to vest|vesting|for) " + _P + _ADJ + r"(?:" + _TPLACE + r"|" + _ADDR + r"|estate)\b"),
    ("held_deed", r" (?:document|agreement|contract|transfer|letter) (?:made|signed|executed) as an? deed\b"),
    ("held_deed", r" deeds?\b(?! (?:of transfer|for registration|style|like|shaped)\b)"),
    ("held_court", r" particulars of claim\b"),
    ("held_court", r" claim forms? (?:for|to|in) " + _COURT + r"\b"),
    ("held_court", r" defences? (?:to|for|against) (?:the |a |my |our |this )?(?:claim|court case|county court claim|"
                   r"court claim|proceedings)\b"),
    ("held_court", r" witness statements? (?:for|to|in) (?:the |a |my |our )?(?:court|county court|high court|hearing|"
                   r"trial|court case|claim)\b"),
    ("held_court", r" statements? of case\b" + _COURT_AFTER),
    ("held_court", r" application notices?\b" + _COURT_AFTER),
    ("held_court", r" skeleton arguments?\b" + _COURT_AFTER),
    ("held_tribunal", r" (?:et ?1|et ?3)s?\b(?! (?:guidance|guide|explainer)\b)"),
    ("held_tribunal", r" (?:tribunal|employment tribunal) (?:claim|response) forms?\b"),
    ("held_tribunal", r" witness statements? (?:for|to|in) (?:the |a |my |our |an )?(?:employment )?tribunal\b"),
    ("held_tribunal", r" (?:claim|response|defence) (?:to|for|in) (?:the |a |my |our |an )?(?:employment )?tribunal\b"),
)
_HELD_RE = re.compile("|".join(f"(?P<h{i}>{pat})" for i, (_k, pat) in enumerate(_HELD_NOUNS)))
_HELD_META = {f"h{i}": (kid, None) for i, (kid, _pat) in enumerate(_HELD_NOUNS)}
#  the row's own words a court document's hold is built from, read from the register when asked; never typed here
_COURT_WORDS = "relating to court proceedings"
TRIBUNAL_NOT_SAID = ("The register's row does not say whether a tribunal's proceedings are court proceedings, so this "
                     "is held all the same.")


def held_court_said() -> str:
    """W1743 - why a document for court proceedings is held, in the register row's own words, through
    reserved_source_said(): the words it quotes only when the row says them."""
    from agentic_core.legal import time_limits as _tl
    rows = _tl._register()
    says = str(((rows or {}).get(RESERVED_SOURCE) or {}).get("says") or "")
    quoted = (f"reaches an instrument \"{_COURT_WORDS}\" there, as this platform read it" if _COURT_WORDS in says else
              "is not shown here to reach such a document: the register's row does not say so")
    return (f"Schedule 2 paragraph 5(1) of the row this rests on ({reserved_source_said()}) {quoted}; whether this "
            f"document is one has not been read by a qualified person, so it is held.")


def reserved_match(text: Any, as_id: bool = False) -> Optional[Dict[str, str]]:
    """The reserved kind an explicit ask in a request's words is for - or, as_id, the kind a template id names - with
    the words that asked (as typed), and the clause's words it falls under; or None. None is NOT a clearance. W1743 -
    an ask in the same reach for a deed or a document for court or tribunal proceedings is a hold (its kind starts
    "held_"), and, when the explicit screen reads nothing, the second reading's act on a place in plain words."""
    f, offs, spans = _fold(text)
    if as_id:
        n = _NOUNS_ID.search(f)
        return _hit(text, offs, spans, _NOUN_ID_META, n, n.start()) if n else None
    for n in _NOUNS.finditer(f):
        e = _please_asks(f, n)
        if e:
            return _hit(text, offs, spans, _NOUN_META, n, n.start(), e)
    asked_other = False      # an explicit ask already made in this field for a document the screen does not reserve
    for m in _ASK.finditer(f):
        said = m.group(0)
        bare = re.search(r"(?:need|want|like|require|after)$", said) is not None
        if _said_not_made(f, m.start()) or (bare and asked_other):
            continue
        reach = _SHORT_REACH if re.search(r" (?:do|make)$", said) else _REACH
        pos = m.end()
        for _k in range(reach + 1):
            n = _NOUNS.match(f, pos)
            if n and not _adjunct_after(f, n.end()):
                return _hit(text, offs, spans, _NOUN_META, n, m.start())
            #  W1743 - a deed, or a document for court or tribunal proceedings, in the ask's reach: held
            h = None if n else _HELD_RE.match(f, pos)
            if h and not _adjunct_after(f, h.end()):
                return _hit(text, offs, spans, _HELD_META, h, m.start())
            n = n or h
            nxt = f.find(" ", pos + 1)
            w = f[pos + 1:nxt] if nxt >= 0 else ""
            #  W1195b - a reserved name another document is about, or a document or course word before it, ends the
            #  reach as a document the screen does not reserve does
            other = n is not None or w in _STOP or w in _ADJUNCT or w in _CUE
            if other and not bare:
                asked_other = True
            if n is not None or nxt < 0 or w in _BREAK or other:
                break
            pos = nxt
    #  W1743 (FU-1903) - nothing asked for in the screen's words: the second reading, an act on a place in plain words
    return _plain_match(text, f, offs, spans)


def reserved_kind(text: Any) -> Optional[Dict[str, str]]:
    """The reserved kind an explicit ask in a request's words is for, or None. None is NOT a clearance."""
    m = reserved_match(text)
    return {"id": m["id"], "said": m["said"]} if m else None


#  W1195b (P5.18 clause 4, its ACCEPT) - THE SAME SCREEN AT FOUR MORE DOORS. The reserved reason says what the Law
#  draft form and the clerk refuse, so a refusal at another door says first which route read the words and what it
#  reads (review of W1195b's first design, F3)
RESERVED_DOOR_SAID = {
    "generator": ("The Generator (POST /api/v1/generator/produce) reads a request's specification, artefact type, "
                  "format and domain, each on its own and together, with the screen the Law draft form and the clerk "
                  "use."),
    "studio": ("The Synthesis Studio (POST /api/v1/synthesis/generate and /stream) reads a request's instructions with "
               "the screen the Law draft form and the clerk use, before a stream starts; it does not read the files, "
               "nor the topic it takes from their names."),
    "refine": ("A refine (POST /api/v1/refine) reads its instruction and the title it is given with the screen the Law "
               "draft form and the clerk use; it does not read the draft being refined."),
    "composition": ("A fabric composition's run (POST /api/v1/resources/compositions/{cid}/run) reads its objective "
                    "(or, with none, its name), its usage area and each resource's settings and their names with the "
                    "screen the Law draft form and the clerk use, before any stage is built."),
    #  W1685 (FU-1906 part a) - the deliverables, a fifth door
    "deliverables": ("The deliverables (POST /api/v1/deliverables/produce and /{id}/regenerate) read a request's title, "
                     "brief, domain and section headings, and a type they do not list, each on its own and together, "
                     "with the screen the Law draft form and the clerk use, before anything is composed or stored; a "
                     "regenerate reads the brief it is given or the stored one, with the stored title, type and domain. "
                     "They do not read a text supplied to be kept as it is, which is not composed, nor the entity a "
                     "deliverable is grounded in."),
    #  W1744 (M18; FU-1906 part b) - THE DOCUMENT DOORS FU-1906's NOTE LISTED, each saying what it reads and what not
    "career": ("The Application Studio (POST /api/v1/career/generate) reads its instructions, the company's website "
               "and the LinkedIn address, each on its own and together, with the screen the Law draft form and the "
               "clerk use, before anything is composed, and refuses an output type it does not list; it does not read "
               "the uploaded record it composes from."),
    "blueprint": ("The AI CEO's blueprint (POST /api/v290/ceo/generate-blueprint) reads the intent and the domain, "
                  "each on its own and together, with the screen the Law draft form and the clerk use, before "
                  "anything is composed or stored on a project; it does not read the project it is stored on."),
    "factory": ("The Factory (POST /api/v1/factory/produce) reads a product's name, type, domain and description, "
                "each on its own and together, with the screen the Law draft form and the clerk use, before the "
                "stream starts."),
    "reactor_run": ("The Reactor's run (POST /api/v1/reactor/run) reads its label, its domain and its settings' "
                    "names and values, each on its own and together, with the screen the Law draft form and the clerk "
                    "use, before the stream starts."),
    "incubator": ("The Incubator (POST /api/v1/incubator/evolve) reads its name, base prompt, domain and fitness "
                  "criteria, each on its own and together, with the screen the Law draft form and the clerk use, "
                  "before any variant is composed."),
    "experiment": ("The Reactor's experiment (POST /api/v1/reactor/experiment) reads its subject, domain, fitness "
                   "criteria and each scenario, each on its own and together, with the screen the Law draft form and "
                   "the clerk use, before any scenario is composed."),
    "petri": ("The Petri dish (POST /api/v1/petri/culture) reads its specimen, domain and medium, each on its own and "
              "together, with the screen the Law draft form and the clerk use, before anything is cultured."),
    "reactor_studio": ("The Reactor's Studio (POST /api/v1/reactor/studio) reads its title, domain and each point's "
                       "label, each on its own and together, with the screen the Law draft form and the clerk use, "
                       "before the insight is composed; it does not read the points' values."),
    "composite": ("The Reactor's composite run (POST /api/v1/reactor/composite) reads its subject, domain, fitness "
                  "criteria and each scenario, each on its own and together, with the screen the Law draft form and "
                  "the clerk use, before any stage runs."),
    "business_plan": ("The living business plan (POST /api/v1/business-plan/generate) reads the context it is given "
                      "with the screen the Law draft form and the clerk use, before anything is composed or stored; "
                      "it does not read the stored plan or the scope's records it is grounded in."),
    "vsb_copy": ("An entity's website and board pack (POST /api/v1/vsb/{vsb_id}/website and /board-pack) read the "
                 "entity's name and the problem its founder stated, each on its own and together, with the screen "
                 "the Law draft form and the clerk use, before anything is composed or written; they do not read the "
                 "concept a journey composed or the entity's other records."),
    #  W1767 (merged round M31) - an entity's pending section composed at the founder's click
    "vsb_compose": ("An entity's pending section composed at the founder's click (POST "
                    "/api/v1/vsb/{vsb_id}/body/{section}/compose) reads the entity's name, the problem its founder "
                    "stated and each section the founder wrote, each on its own and together, with the screen the Law "
                    "draft form and the clerk use, before anything is composed or written."),
    "vsb_evolve": ("An entity's evolution (POST /api/v1/vsb/{vsb_id}/evolve) reads its trigger and context, each on "
                   "its own and together, with the screen the Law draft form and the clerk use, before anything is "
                   "composed or stored; it does not read the entity's genome or records."),
    "genesis": ("The Genesis journey (POST /api/v1/genesis/journey) and an establishment (POST /api/v1/genesis/"
                "establish and /establish/stream) read the problem, the name, the domain and the realm, each on its "
                "own and together, with the screen the Law draft form and the clerk use, before anything is composed "
                "or stored; they do not read the concept, design or other stages a journey composed."),
    "forge": ("The Forge (POST /api/v1/forge/run and /runs/{run_id}/rerun) reads a run's objective, name, domain, realm "
              "and usage area and each stage's settings, each on its own and together, with the screen the Law draft "
              "form and the clerk use, before any stage runs or a run is stored."),
    "project": ("A project's run (POST /api/v1/projects/{project_id}/run) reads the project's title, description and "
                "domain, each on its own and together, with the screen the Law draft form and the clerk use, before "
                "the project is marked running or anything is composed."),
    "authorship": ("The Authorship engine (POST /api/v1/intelligence/authorship) reads its topic, genre, domain and "
                   "audience, each on its own and together, with the screen the Law draft form and the clerk use, "
                   "before the stream starts."),
    "mega_project": ("The Mega-Project synthesis (POST /api/v1/mega-project/synthesise) reads the concept and the "
                     "domain, each on its own and together, with the screen the Law draft form and the clerk use, "
                     "before anything is composed."),
    #  W1975 (F05) - THE ROUTES M18 LEFT, each a door now: the domain tools, the religious study and Qur'an platform
    #  forms, the management systems' generators, the business records, the twins and the platform's own proposals.
    #  Each reads the person's words in the fields it names; its own document, asked for in ordinary words, composes
    "care": ("The Care tools (POST /api/v1/care/care-plan, /handover and /safeguarding) read the words a person gives "
             "each form (the person's profile and care needs, the setting and the care model; the handover's summary, "
             "situation, background, assessment and recommendation, and the handover type; the concern and the person's context), each on its own and together, with the screen the Law draft form and the clerk use, before anything is composed or stored."),
    "education": ("The Education tools (POST /api/v1/education/curriculum, /lesson-plan, /feedback and /assessment) "
                  "read the subject, topic, level, framework, the teacher's notes, the task and rubric, the assessment "
                  "type and the learning objectives, and the feedback's tone, each on its own and together, with the screen the Law draft form and the clerk use, before anything is composed or stored; they do not read a student's work being marked."),
    "employment": ("The Employment tools (POST /api/v1/employment/cv, /cover-letter, /interview-prep, /career-path, "
                   "/salary-negotiation and /application) read the roles, the experience and skills, the company or "
                   "organisation, the highlights, competencies, constraints, location and leverage, the seniority, the tone, the "
                   "salary and the offer, the person specification and the application's questions, each on its own and together, with the screen the Law draft form and the clerk use, before anything is composed or stored."),
    "job_search": ("The job search (POST /api/v1/career/job-search) reads its instructions and its search, each on its own and together, with the screen the Law draft form and the clerk use, before anything is composed or stored; it does "
                   "not read the uploaded records it searches from."),
    "science": ("The Science tools (POST /api/v1/science/synthesise, /hypothesis, /experiment-design and /literature) "
                "read the research question or hypothesis, the domain, the methodology, the background, the "
                "constraints and the sample size, each on its own and together, with the screen the Law draft form and the clerk use, before anything is composed or stored."),
    "religion": ("The Religion tools (POST /api/v1/religion/fatwa-research, /hadith-study, /halal-review and "
                 "/interfaith) read the question and its context, the hadith and the focus, the product's name, "
                 "description, ingredients, process and target markets, and the topic, purpose and traditions, each on its own and together, with the screen the Law draft form and the clerk use, before anything is composed or stored."),
    "qep": ("The Qur'an platform's forms (POST /api/v1/qep/curriculum, /tajweed/lesson, /adaptation/execute and "
            "/translation/translate) read the subject, the rule, the level, the pattern and its domains, and the text "
            "given to translate with the languages it is from and to, each on its own and together, with the screen the Law draft form and the clerk use, before anything is composed or stored."),
    "mgmt": ("The management systems' generators (POST /api/v1/mgmt/qms/generate, /ems/generate, /bms/generate, "
             "/dcs/generate, /audit/schedule, /risk-register and /nonconformance) read the organisation's name and "
             "the words of its description (the domain, products and services, size, certifications, mission, planning "
             "horizon, sector, scope, document types, processes, standard, context, and a nonconformance's description), each on its own and together, with the screen the Law draft form and the clerk use, before anything is composed or stored."),
    "change_control": ("A change's impact assessment and review (POST /api/v1/cca/{cca_id}/impact and /review) read "
                       "the change's title and description, and a review the reviewer's notes, each on its own and together, with the screen the Law draft form and the clerk use, before anything is composed or stored; another person's "
                       "change is answered first as one that does not exist."),
    "fund": ("The fund report and the pricing guide (POST /api/v1/fund/report and /api/v1/marketplace/value) read the "
             "period and focus, and the title, description, domain and market context, each on its own and together, with the screen the Law draft form and the clerk use, before anything is composed or stored."),
    "entrepreneur": ("The entrepreneur's plan (POST /api/v310/entrepreneur/generate-plan and /stream) reads the "
                     "creation, the target market, the description and the domain, each on its own and together, with the screen the Law draft form and the clerk use, before anything is composed or stored, before a stream starts."),
    "twin": ("The digital twins (POST /api/v1/twin/model, /simulate and /optimise) read the system's name, description "
             "and domain, the model type and complexity, a scenario's name, description, parameters and time horizon, and an objective and its constraints, each on its own and together, with the screen the Law draft form and the clerk use, before anything is composed or stored; "
             "another person's twin is answered first as one that does not exist."),
    "platform": ("The platform's own proposals and observations (POST /api/v1/horizon/observe, "
                 "/api/v1/organism/config/ai-suggest, /organism/genome/encode, /organism/homeostasis, "
                 "/api/v1/sovereign-evolution/cycle and /api/v191/evolution/proposals/generate) read the words a "
                 "person adds (the observed text and its source, the context, the entity's name and description, the "
                 "reason, the focus), each on its own and together, with the screen the Law draft form and the clerk use, before anything is composed or stored; they do not read the platform's own state."),
}
#  said once at every one of these doors, after what the screen read (W1195b's legal review, F5): the refusal is the
#  only screen text the Generator's and the Synthesis Studio's pages show
RESERVED_DOOR_LIMIT = "It misses most other ways of asking, so a request it does not refuse is not cleared."


def reserved_refusal(template_id: Any, where: str, kind: Dict[str, str], act: str = "drafted",
                     kept: str = "composed", reading: str = "as asking to prepare", door: str = "") -> str:
    """The refusal of a request the screen read as asking for a reserved kind: what it read, in which field, what it
    took it as asking for and the clause's words that would fall under; never that the person's document is one.
    W1195b - `door`, at a door other than the Law draft form and the clerk, is that route's own sentence
    (RESERVED_DOOR_SAID), said after RESERVED_DOOR_LIMIT and before the reserved reason; without one the refusal
    is as W1195 wrote it."""
    if str(kind.get("id") or "").startswith("held_"):
        #  W1743 - a deed, or a document for court or tribunal proceedings: held, with W714's reason for a deed and the
        #  register row's own words for a court document; a hold says nothing about whether this document is reserved
        why = (held_reason() if kind["id"] == "held_deed" else
               held_court_said() + (" " + TRIBUNAL_NOT_SAID if kind["id"] == "held_tribunal" else "")
               + " This is a hold, and says nothing about whether this particular document is reserved.")
        return (f"'{template_id}' is held and is not {act}: the words \"{kind.get('words') or ''}\" in {where} were read "
                f"as asking for {kind['said']}, so nothing was {kept}. {why} The screen reads words, not what a document "
                f"is. {RESERVED_DOOR_LIMIT + ' ' + door + ' ' if door else ''}For help from a person, see {HELP_PLACES}. "
                f"Nothing here is legal advice.")
    reading = kind.get("reading") or reading      # W1743 - the second reading read what was asked to be made
    clause = kind.get("clause") or _KIND.get(kind.get("id"), {}).get("clause", "")
    return (f"'{template_id}' is not {act}: the words \"{kind.get('words') or ''}\" in {where} were read {reading} "
            f"{kind['said']}, which would fall under \"{clause}\", one of the reserved documents, so nothing was "
            f"{kept}. The screen reads words, not what a document is. {RESERVED_DOOR_LIMIT + ' ' + door + ' ' if door else ''}"
            f"{reserved_reason()}")


def _help_first(*pairs: Any) -> None:
    """G190 (FU-3610) - a document door: nothing is made of words in which the writer says they are in distress or danger
    now; the refusal is the help itself (agentic_core/help_first.py)."""
    from agentic_core import help_first as _hf3610
    got = _hf3610.withheld(*pairs)
    if got:
        from fastapi import HTTPException
        raise HTTPException(status_code=409, detail=_hf3610.in_words(got))


def refuse_reserved(subject: Any, fields: Any, door: str, act: str = "generated", kept: str = "composed") -> None:
    """W1195b - raise 409 when the screen reads an explicit ask to prepare a reserved document in one of a route's
    free fields, given as (where, words) pairs and read in order (the first that asks is the refusal's); return None
    otherwise, which is NOT a clearance. `door` is a key of RESERVED_DOOR_SAID. Raised as an HTTPException, as
    refuse_faith_ruling is, so a route places it before anything is composed, saved or streamed."""
    _help_first(*fields)
    for where, words in fields:
        m = reserved_match(words) if words is not None else None
        if m:
            from fastapi import HTTPException
            raise HTTPException(status_code=409, detail=reserved_refusal(
                subject, where, m, act=act, kept=kept, door=RESERVED_DOOR_SAID[door]))


#  W1744 (M18; P5.18, FU-1906 part b) - THE SCREEN AT EVERY DOOR THAT COMPOSES FOR A PERSON. Two helpers over the one
#  reading (reserved_match: W1195's explicit asks, W1743's asks in other words and its holds): a document door refuses
#  with 409 and its own sentence (refuse_at_door, through refuse_reserved), and a conversational door answers with
#  where help is, the same answer at every one (reserved_help). Each is called by its route over its own free fields,
#  each on its own and together, before anything is composed or stored.
def _words(value: Any) -> str:
    """A field's words as one string: a list's or a dict's items (keys and values) in order, nothing else added."""
    if value is None:
        return ""
    if isinstance(value, dict):
        return " ".join(f"{_words(k)} {_words(v)}".strip() for k, v in value.items()).strip()
    if isinstance(value, (list, tuple)):
        return " ".join(_words(v) for v in value).strip()
    return str(value)


def _joined(words: List[str]) -> str:
    """Fields run together for the screen, keeping where a sentence starts: a field that ends a sentence, or a field
    that opens one as a question about the process or one's own question ("How do I ...", "Can we ..."), is joined
    after a full stop; any other field runs on with a space, so an ask split across two fields ("Please put the
    house" and "into both our names") reads as the one sentence it is (review 1 of M18)."""
    out = ""
    for w in words:
        if out:
            head = _fold(w)[0].split()
            opens = bool(head) and (head[0] in _PLAIN_OPENS or tuple(head[:2]) in _PLAIN_SELF)
            out += (". " if opens or re.search(r"[.?!]\s*$", out) else " ")
        out += w
    return out


def door_fields(*pairs: Tuple[str, Any]) -> List[Tuple[str, str]]:
    """The (where, words) pairs a door reads: each field with words, then, when more than one has words, all of
    them read together (W1195b's rule; _joined), so an ask split across two fields is read too; with more than two,
    each two in order as well (review 1 of M18), and each two the other way round, so an ask begun in a field the
    door reads later ("to my daughter" in the description, "Transfer my flat" in the name) is read too (review 2 of
    M18). The pairs read together come last, each named "... read together"."""
    own = [(where, _words(words)) for where, words in pairs]
    own = [(where, words) for where, words in own if words.strip()]
    out = list(own)
    if len(own) > 2:          # review 1 of M18 - each two fields in order too, so a field between cannot part them
        out += [(f"{a} and {b} read together", _joined([wa, wb]))
                for i, (a, wa) in enumerate(own) for (b, wb) in own[i + 1:]]
    #  review 2 of M18 - each two fields the other way round (no false refusal on 3,540 pairs of W1743's ordinary
    #  and mention cases, or 1,416 two-field splits of them, beyond what one field already reads on its own)
    out += [(f"{b} and {a} read together", _joined([wb, wa]))
            for i, (a, wa) in enumerate(own) for (b, wb) in own[i + 1:]]
    if len(own) > 1:
        names = [where for where, _w in own]
        out.append((f"{', '.join(names[:-1])} and {names[-1]} read together", _joined([w for _n, w in own])))
    return out


def _door_match(where: str, words: str) -> Optional[Dict[str, str]]:
    """The screen's reading of one of a door's pairs, in both ways (W1195's explicit asks and holds, W1743's act in
    plain words), each field on its own and all of them together. Review 1 of M18: the plain reading is no longer
    skipped for the fields read together (an ask split across two fields slipped every door); _joined keeps where a
    sentence starts, so a question in one field ("How do I put the house into joint names?") is not read as asked
    after another field's words."""
    return reserved_match(words)


def refuse_at_door(subject: Any, door: str, *pairs: Tuple[str, Any], act: str = "generated",
                   kept: str = "composed or stored") -> None:
    """W1744 - a document door: 409 with the door's own sentence (RESERVED_DOOR_SAID[door]) when the screen reads an
    ask in its fields, each on its own and together; None otherwise, which is NOT a clearance."""
    _help_first(*pairs)
    for where, words in door_fields(*pairs):
        m = _door_match(where, words)
        if m:
            from fastapi import HTTPException
            raise HTTPException(status_code=409, detail=reserved_refusal(
                subject, where, m, act=act, kept=kept, door=RESERVED_DOOR_SAID[door]))


def _help_names() -> str:
    """The help list's names, read from where help is (W953's one source), never typed here."""
    try:
        from agentic_core.api import where_help as _wh
        names = [str(h.get("name")) for h in _wh.HELP_FROM_A_PERSON if isinstance(h, dict) and h.get("name")]
    except Exception:                         # the list could not be read: the places are still said
        names = []
    return (": among them " + ", ".join(names[:-1]) + " and " + names[-1]) if len(names) > 1 else ""


RESERVED_HELP_BASIS = ("no model and no floor composed this: the screen read the words as asking for a document this "
                       "platform does not prepare here, and answered with where help is before anything ran")


def reserved_help_said(kind: Dict[str, str], where: str) -> str:
    """The one answer every conversational door gives an ask the screen reads: what it read, that this platform does
    not prepare that document here, where help is. Never that the person's document is reserved, never who may
    prepare it."""
    return (f"The screen read the words \"{kind.get('words') or ''}\" in {where} as asking for {kind['said']}. This "
            f"platform does not prepare that document here, so nothing of it was drafted and nothing was sent to a "
            f"model. For help from a person, see {HELP_PLACES}{_help_names()}. Nothing here is legal advice.")


def reserved_help(*pairs: Tuple[str, Any]) -> Optional[Dict[str, Any]]:
    """W1744 - a conversational door: when the screen reads an ask in its fields (each on its own and together), the
    answer to give in the route's own shape (`said` in its reply field, `provenance` beside it); None otherwise,
    which is NOT a clearance. Nothing is composed, sent to a model, written to memory or kept of the turn."""
    #  G190 (FU-3610) - before that: words of distress or danger are answered with help, at every one of these doors
    from agentic_core import help_first as _hf3610
    _help3610 = _hf3610.door_answer(*pairs)
    if _help3610:
        return _help3610
    for where, words in door_fields(*pairs):
        m = _door_match(where, words)
        if m:
            from agentic_core.api._ai_provenance import no_reply_evidence as _nre
            return {"said": reserved_help_said(m, where), "kind": m["id"], "where": where,
                    "words": m.get("words") or "",
                    "provenance": {"served_by": "none", "is_external": False, "composed": False,
                                   "routed_by": "reserved_screen", **_nre(), "basis": RESERVED_HELP_BASIS}}
    #  G99 (FU-3037; W3446) - the same doors, the same moment (before any gate or model): an ask for a forecast figure is
    #  refused by the one stated rule (agentic_core/ai/forecast_rule.py), whichever of them it is asked at
    from agentic_core.ai import forecast_rule as _fr3037
    return _fr3037.door_help(*pairs)


def reserved_help_answer(help_: Dict[str, Any], reply: str, **shape: Any) -> Dict[str, Any]:
    """A conversational door's answer to an ask the screen read, in the route's own shape: `reply` names the field
    that holds the sentence, `shape` the route's other fields as they are on this path."""
    _level = {k: help_["provenance"][k] for k in ("evidence_level", "evidence_level_number", "evidence_basis")}
    if help_.get("refusal"):                       # G99 (FU-3037) - a forecast figure asked for: refused, by its own rule
        return {**shape, **_level, **help_["refusal"], reply: help_["said"], "served_by": "none", "is_external": False,
                "composed": False, "routed_by": help_["provenance"]["routed_by"], "ai_provenance": help_["provenance"]}
    return {**shape, **_level, reply: help_["said"], "served_by": "none", "is_external": False, "composed": False,
            "routed_by": "reserved_screen", "ai_provenance": help_["provenance"],
            "reserved_screen": {"read": help_["kind"], "where": help_["where"], "words": help_["words"]}}


#  W1744 - THE CENSUS: every POST route the application mounts whose handler hands a person's words to a composer is
#  a door below (refused: a document door; answered: a conversational door), a route that needs no screen (with why),
#  a route not screened yet (with why: the open row says what is left), or retired (answering 410 before anything
#  composes). A new such route that is none of these fails test_w1744's census leg.
RESERVED_DOORS = (
    ("POST /api/v1/law/generate", "law", "refused"), ("POST /api/v1/generator/produce", "generator", "refused"),
    ("POST /api/v1/synthesis/generate", "studio", "refused"), ("POST /api/v1/synthesis/stream", "studio", "refused"),
    ("POST /api/v1/refine", "refine", "refused"),
    ("POST /api/v1/resources/compositions/{cid}/run", "composition", "refused"),
    ("POST /api/v1/deliverables/produce", "deliverables", "refused"),
    ("POST /api/v1/deliverables/{deliverable_id}/regenerate", "deliverables", "refused"),
    ("POST /api/v1/career/generate", "career", "refused"),
    ("POST /api/v290/ceo/generate-blueprint", "blueprint", "refused"),
    ("POST /api/v1/factory/produce", "factory", "refused"), ("POST /api/v1/reactor/run", "reactor_run", "refused"),
    ("POST /api/v1/incubator/evolve", "incubator", "refused"),
    ("POST /api/v1/reactor/experiment", "experiment", "refused"), ("POST /api/v1/petri/culture", "petri", "refused"),
    ("POST /api/v1/reactor/studio", "reactor_studio", "refused"),
    ("POST /api/v1/reactor/composite", "composite", "refused"),
    ("POST /api/v1/business-plan/generate", "business_plan", "refused"),
    ("POST /api/v1/vsb/{vsb_id}/website", "vsb_copy", "refused"),
    ("POST /api/v1/vsb/{vsb_id}/board-pack", "vsb_copy", "refused"),
    ("POST /api/v1/vsb/{vsb_id}/evolve", "vsb_evolve", "refused"),
    ("POST /api/v1/vsb/{vsb_id}/body/{section}/compose", "vsb_compose", "refused"),   # W1767 (M31)
    ("POST /api/v1/genesis/journey", "genesis", "refused"), ("POST /api/v1/genesis/establish", "genesis", "refused"),
    ("POST /api/v1/genesis/establish/stream", "genesis", "refused"),
    ("POST /api/v1/forge/run", "forge", "refused"), ("POST /api/v1/forge/runs/{run_id}/rerun", "forge", "refused"),
    ("POST /api/v1/projects/{project_id}/run", "project", "refused"),
    ("POST /api/v1/intelligence/authorship", "authorship", "refused"),
    ("POST /api/v1/mega-project/synthesise", "mega_project", "refused"),
    #  W1975 (F05) - the 48 routes M18 left, each a door that refuses (RESERVED_LEFT is empty)
    ("POST /api/v1/care/care-plan", "care", "refused"),
    ("POST /api/v1/care/handover", "care", "refused"),
    ("POST /api/v1/care/safeguarding", "care", "refused"),
    ("POST /api/v1/education/assessment", "education", "refused"),
    ("POST /api/v1/education/curriculum", "education", "refused"),
    ("POST /api/v1/education/feedback", "education", "refused"),
    ("POST /api/v1/education/lesson-plan", "education", "refused"),
    ("POST /api/v1/employment/application", "employment", "refused"),
    ("POST /api/v1/employment/career-path", "employment", "refused"),
    ("POST /api/v1/employment/cover-letter", "employment", "refused"),
    ("POST /api/v1/employment/cv", "employment", "refused"),
    ("POST /api/v1/employment/interview-prep", "employment", "refused"),
    ("POST /api/v1/employment/salary-negotiation", "employment", "refused"),
    ("POST /api/v1/career/job-search", "job_search", "refused"),
    ("POST /api/v1/science/experiment-design", "science", "refused"),
    ("POST /api/v1/science/hypothesis", "science", "refused"),
    ("POST /api/v1/science/literature", "science", "refused"),
    ("POST /api/v1/science/synthesise", "science", "refused"),
    ("POST /api/v1/religion/fatwa-research", "religion", "refused"),
    ("POST /api/v1/religion/hadith-study", "religion", "refused"),
    ("POST /api/v1/religion/halal-review", "religion", "refused"),
    ("POST /api/v1/religion/interfaith", "religion", "refused"),
    ("POST /api/v1/qep/curriculum", "qep", "refused"),
    ("POST /api/v1/qep/tajweed/lesson", "qep", "refused"),
    ("POST /api/v1/qep/adaptation/execute", "qep", "refused"),
    ("POST /api/v1/qep/translation/translate", "qep", "refused"),
    ("POST /api/v1/mgmt/audit/schedule", "mgmt", "refused"),
    ("POST /api/v1/mgmt/bms/generate", "mgmt", "refused"),
    ("POST /api/v1/mgmt/dcs/generate", "mgmt", "refused"),
    ("POST /api/v1/mgmt/ems/generate", "mgmt", "refused"),
    ("POST /api/v1/mgmt/nonconformance", "mgmt", "refused"),
    ("POST /api/v1/mgmt/qms/generate", "mgmt", "refused"),
    ("POST /api/v1/mgmt/risk-register", "mgmt", "refused"),
    ("POST /api/v1/cca/{cca_id}/impact", "change_control", "refused"),
    ("POST /api/v1/cca/{cca_id}/review", "change_control", "refused"),
    ("POST /api/v1/fund/report", "fund", "refused"),
    ("POST /api/v1/marketplace/value", "fund", "refused"),
    ("POST /api/v310/entrepreneur/generate-plan", "entrepreneur", "refused"),
    ("POST /api/v310/entrepreneur/generate-plan/stream", "entrepreneur", "refused"),
    ("POST /api/v1/twin/model", "twin", "refused"),
    ("POST /api/v1/twin/optimise", "twin", "refused"),
    ("POST /api/v1/twin/simulate", "twin", "refused"),
    ("POST /api/v1/horizon/observe", "platform", "refused"),
    ("POST /api/v1/organism/config/ai-suggest", "platform", "refused"),
    ("POST /api/v1/organism/genome/encode", "platform", "refused"),
    ("POST /api/v1/organism/homeostasis", "platform", "refused"),
    ("POST /api/v1/sovereign-evolution/cycle", "platform", "refused"),
    ("POST /api/v191/evolution/proposals/generate", "platform", "refused"),
    ("POST /api/v1/native-ai/complete", "the prompt", "answered"),
    ("POST /api/v1/native-ai/ensemble", "the prompt", "answered"),
    ("POST /api/v1/native-ai/swarm", "the context and each stage's instruction", "answered"),
    ("POST /api/v1/native-ai/tree", "the goal and the context", "answered"),
    ("POST /api/v1/avatar/chat", "the message", "answered"),
    ("POST /api/v138/ceo/chat", "the message (not the earlier turns the page sends)", "answered"),
    ("POST /api/ai/query", "the message", "answered"), ("POST /api/v1/ai/query", "the query", "answered"),
    ("POST /api/v1/ai/completion", "the prompt", "answered"),
    ("POST /api/civilization/assistant/query", "the query", "answered"),
    ("POST /api/v1/support/ask", "the question", "answered"),
    ("POST /api/v1/swarm/delegate", "the task and the context", "answered"),
    ("POST /api/v1/swarm/cascade", "the mission", "answered"),
    ("POST /api/v1/resources/swarm/run", "the context and each stage's instruction", "answered"),
    ("POST /api/v1/board/chief/instruct", "the instruction", "answered"),
    ("POST /api/v1/vsb/{vsb_id}/chief/instruct", "the instruction", "answered"),
    ("POST /api/v1/board/directive", "the topic and the domain", "answered"),
    ("POST /api/v1/vsb/spawn", None, "retired"), ("POST /api/v1/studio/vsb/spawn", None, "retired"),
    #  review 2 of M18 - the synthesis cascade is retired (STUDIO_SYNTHESISE_RETIRED: 410 before anything composes),
    #  so it is not a route left to screen
    ("POST /api/v1/studio/synthesise", None, "retired"),
)
#  routes that hand a person's words to a composer and need no screen, each with why
RESERVED_NEEDS_NONE = (
    ("POST /api/v1/law/research", "a Law question is answered as information, after the own-case and boundary "
                                  "screens; it prepares no document"),
    ("POST /api/v1/law/analyse", "the analyser reads a document the person supplies and says what is in it; it "
                                 "prepares none"),
)
#  routes not screened yet, in groups, each group with why (review 2 of M18: one reason said for all of them was wider
#  than some of them). A reserved document asked for in their words would not be read by the screen.
#  W1975 (F05): none left. Every route M18 left reads the screen now, as a document door above (RESERVED_DOORS); a
#  route added here again is one a later round leaves, with its group's why
RESERVED_LEFT_GROUPS: tuple = ()
RESERVED_LEFT = tuple((r, why) for why, routes in RESERVED_LEFT_GROUPS for r in routes)


def _doors_said() -> str:
    """W1744 - which doors refuse, which answer with where help is, which are retired and which are left, said from
    the census table, never typed twice."""
    refused = [r for r, _d, how in RESERVED_DOORS if how == "refused"]
    answered = [r for r, _d, how in RESERVED_DOORS if how == "answered"]
    retired = [r for r, _d, how in RESERVED_DOORS if how == "retired"]
    return (f"Every free-text route that composes for a person reads the screen, before anything is composed or "
            f"stored, as one of two kinds of door. {len(refused)} document-producing routes refuse an ask it reads "
            f"with 409 and a sentence of their own saying which fields they read: {', '.join(refused)}. "
            f"{len(answered)} conversational routes answer it, in their own answer's shape, with where help is and "
            f"nothing of the document drafted, no model asked and nothing of the turn kept: {', '.join(answered)}. "
            f"{', '.join(retired[:-1])} and {retired[-1]} are retired and answer 410 before anything composes. "
            + (f"Not screened yet ({len(RESERVED_LEFT)} routes, each composing the one kind of document its own form "
               f"names, which a registered row holds): {', '.join(r for r, _w in RESERVED_LEFT)}." if RESERVED_LEFT else
               #  W1975 (F05) - none is left: the domain tools' own documents still compose, asked for in their words
               "No free-text route that composes for a person is left unscreened: each domain tool, management "
               "system generator and record composer refuses a reserved document asked for in its words, and still "
               "composes its own kind of document."))


#  W1743 (FU-1903) - the second reading's blind figures, as measured on the set RESERVED_BLIND_1743 in
#  scripts/screen_phrasings.py (its header says who wrote it and when); None until it is measured
RESERVED_BLIND_1743_FIGURES: Optional[Dict[str, Any]] = {'total': 222, 'written_on': '2026-11-29', 'writer': 'a separate agent of round W1743, which had not seen the screen', 'measured_on': '2026-11-29', 'reserved': 64, 'reserved_read': 24, 'held_of': 21, 'held': 11, 'ordinary': 105, 'ordinary_refused': 0, 'mentions': 32, 'mentions_refused': 0}


def _blind_said() -> str:
    """W1743 - the second reading's blind figures, in one sentence, from RESERVED_BLIND_1743_FIGURES; never typed."""
    f = RESERVED_BLIND_1743_FIGURES
    if not f:
        return "The second reading has not yet been measured on a set written blind. "
    #  integration (M13): the writer's own words already say it had not seen the screen, so it is said once
    return (f"Measured on {f['measured_on']} on a set of {f['total']} requests written on {f['written_on']} by {f['writer']}: "
            f"it read {f['reserved_read']} of {f['reserved']} reserved documents asked "
            f"for in other words, held {f['held']} of {f['held_of']} deeds and court documents, and refused "
            f"{f['ordinary_refused']} of {f['ordinary']} ordinary drafts and {f['mentions_refused']} of {f['mentions']} "
            f"mentions. ")


RESERVED_SCREEN = ("The screen reads in two ways. First, an explicit ask to prepare one of the reserved documents, "
                   "in the words it knows: a drafting verb (draft, prepare, write, draw up, do, complete, fill in, make, produce or "
                   "create) standing as an ask, or I need or I want, for the form TR1, TP1, AS1, CH1, AP1 or FR1, a "
                   "transfer deed or a transfer of a house, a flat or land, a legal charge or a mortgage deed, a "
                   "contract for the sale of land, or a lease of land for more than three years; or one of those named "
                   "at a sentence's start and then please, with nothing after the please but thanks, asap or by (\"TP1 please\"), the one "
                   "ask the screen reads with no ask word; or a request whose document is one of those. It reads the draft form's words "
                   "(each party's label and details, the instructions and the jurisdiction) for such an ask, and the "
                   "template id the clerk is given for the document it names. A request or an id it reads so is "
                   "refused before anything is composed or stored. A mention with no ask word is not refused, but a request "
                   "about one of these documents, phrased as an ask (\"I need my TR1 checked by a solicitor\"), can "
                   "still be refused: the screen reads words, not what is asked for. "
                   #  W1743 (FU-1903) - the second reading, said in plain words, with its blind figures
                   "Second (W1743), a request that asks to have a transfer, a charge, a sale or a lease of land for more "
                   "than three years made in plain words: putting a place into someone's name or names, signing or "
                   "handing it over, giving or gifting it or a share in it, adding someone to or taking someone off its "
                   "title, deeds or mortgage, transferring its ownership, a transfer of equity, the paperwork for "
                   "selling, buying, transferring or registering it, or letting it for more than three years, with an "
                   "ask standing before it in its own sentence (an act that opens its sentence is an ask). A question "
                   "about the process (\"how do I put the house into joint names?\") is a mention and is not refused, "
                   "and neither is an ask for another document about it (a guide, a letter, a checklist). "
                   + _blind_said() + "It misses "
                   "most other ways of asking: a request it does not read as one, whatever it asks for, is drafted as "
                   "before, and that is not a clearance. "
                   "Schedule 2 paragraph 5(1)(c), as this platform read it, also reaches any other instrument "
                   "relating to real or personal estate, or to court proceedings, other than a will, an agreement not "
                   "intended to be executed as a deed, a letter or power of attorney, or a transfer of stock with no "
                   "trust or limitation. Of those, the screen holds (W1743) a request whose words ask for a deed of any "
                   "kind (a declaration of trust, an easement or a right of way, a deed of gift or of variation, the "
                   "surrender of a lease, an assent, a partnership deed, a document made, signed or executed as a deed), "
                   "other than a will or a power of attorney, which the row excludes; and one whose words ask for a "
                   "document for court proceedings (particulars of claim, a claim form for a court, a defence to a "
                   "claim, a witness statement, a statement of case, an application notice or a skeleton argument for "
                   "court) or a tribunal's, the row not saying whether a tribunal's proceedings are court "
                   "proceedings. A hold says nothing about whether a particular document is reserved. It reads no other "
                   "instrument relating to personal estate, and whether the clerk's own templates are instruments "
                   "relating to court proceedings has not been read; the draft form and the clerk hold a template "
                   "whose id names a deed all the same. Whether this platform may prepare any of these is a "
                   "question for the solicitor whose reading of the Law pages comes before any public release. "
                   #  W1195b - four more doors read the words, and the rest are named among them
                   "The same screen reads, and refuses there before anything is composed or saved, the words of a "
                   "request to the Generator (its specification, artefact type, format and domain, each on its own "
                   "and together), the Synthesis Studio's instructions (not its files, nor the topic it takes from "
                   "their names), the instruction to refine a tool's output and the title it is given (not the "
                   "output being refined), and a fabric composition's objective (or, with none, its name), its usage "
                   "area and each of its resources' settings and their names. A reserved document named as another "
                   "document's subject (\"a TR1 explainer\", \"a lesson on a legal charge\") is not read as asked "
                   "for. "
                   #  W1685 (FU-1906 part a) - the deliverables read the words too, so they leave the rest's list
                   "The deliverables read the same way, and refuse there before anything is composed or stored, a "
                   "request's title, brief, domain and section headings, and a type they do not list, each on its own "
                   "and together, at POST /api/v1/deliverables/produce and at /{id}/regenerate (there the brief it is "
                   "given or the stored one, with the stored title, type and domain); not a text supplied to be kept "
                   "as it is, which is not composed, nor the entity a deliverable is grounded in. "
                   #  W1744 (M18; FU-1906 part b) - every door the census names, from its table
                   + _doors_said())


_CORPUS = pathlib.Path(__file__).resolve().parents[2] / "knowledge" / "Law" / "EmploymentTribunal"


def _corpus_text() -> str:
    parts = []
    for p in sorted(_CORPUS.rglob("*.json")) + sorted(_CORPUS.rglob("*.md")):
        try:
            parts.append(p.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    return "\n".join(parts)


def _ontology_rules() -> List[str]:
    """The provisions the ontology file lists by name - the only names an authority is resolved against."""
    import json
    try:
        d = json.loads((_CORPUS / "ontology" / "uk_employment_law_v9.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [str(r) for r in (d.get("rules") or []) if isinstance(r, str) and r.strip()]


def _authorities_held() -> Dict[str, Any]:
    """W821 (FU-1001) - how many provisions an authority can be resolved against, and of which statutes."""
    rules = _ontology_rules()
    statutes = sorted({_statute_of(r) for r in rules})
    return {"provisions": len(rules), "statutes": statutes,
            "basis": (f"an authority is resolved only against the {len(rules)} provision(s) the employment-law "
                      f"corpus's ontology lists by name ({'; '.join(statutes) or 'none'}); the ontology's other "
                      f"concepts are not read, and anything else named is refused" if rules else
                      "the ontology lists no provision (or could not be read), so every authority is refused")}


def _norm_authority(s: str) -> str:
    return " ".join(str(s or "").lower().split())


def _statute_of(rule: str) -> str:
    """'Equality Act 2010 Section 13 (...)' -> 'Equality Act 2010'; a rule with no section is returned whole."""
    import re
    return re.split(r"\s+(?:section|s\.)\s*\d", rule, maxsplit=1, flags=re.I)[0].strip()


def resolve_authority(name: str) -> Dict[str, Any]:
    n = str(name or "").strip()
    if not n:
        return {"authority": n, "resolved": False, "basis": "no authority was named"}
    #  W666 (ledger v16 R5.0) - this was a substring test over every file in the corpus folder, one of
    #  which is a manifest of file paths: a single letter resolved, and so did any fragment of a file name.
    #  A name now resolves only as a WHOLE provision the ontology lists, or as the whole title of a statute
    #  one of those provisions belongs to - and the basis says which, and what the corpus holds of it.
    key = _norm_authority(n)
    rules = _ontology_rules()
    for rule in rules:
        if key in (_norm_authority(rule), _norm_authority(rule.split("(")[0])):
            return {"authority": n, "resolved": True, "matched": "provision",
                    "basis": ("named in the employment-law corpus this platform holds "
                              "(knowledge/Law/EmploymentTribunal): the ontology lists this provision")}
    held = [r for r in rules if _norm_authority(_statute_of(r)) == key and _statute_of(r) != r]
    if held:
        return {"authority": n, "resolved": True, "matched": "statute",
                "basis": ("named in the employment-law corpus this platform holds "
                          "(knowledge/Law/EmploymentTribunal): the ontology lists " + str(len(held)) +
                          " provision(s) of this statute and no others - " +
                          "; ".join(r.split("(")[0].strip() for r in held))}
    return {"authority": n, "resolved": False,
            "basis": ("REFUSED: the corpus this platform holds does not name it, so it is not cited - an authority "
                      "is resolved against a real source or not emitted at all")}


def locate(words: List[str]) -> Dict[str, Any]:
    """The first line in the bundle containing every word, with its document and 1-based line, or a blank."""
    from agentic_core.legal import bundle
    ws = [w.lower() for w in words if str(w).strip()]
    ls = bundle.list_documents()
    if not ws or ls["documents"] is None:
        return {"found": False, "document": None, "line": None, "text": None,
                "basis": ls["basis"] if ls["documents"] is None else "no search words were given"}
    for doc in ls["documents"]:
        o = bundle.open_document(doc)
        if not o["opened"]:
            continue
        for i, ln in enumerate(o["text"].splitlines(), start=1):
            low = ln.lower()
            if all(w in low for w in ws):
                return {"found": True, "document": doc, "line": i, "text": ln.strip(),
                        "basis": f"located at {doc}:{i}"}
    return {"found": False, "document": None, "line": None, "text": None,
            "basis": f"no line in the {ls['count']} document(s) of the named folder states this"}


def verify_located(p: Dict[str, Any]) -> Dict[str, Any]:
    """Re-read the cited line through the bundle reader and check the quoted text is there."""
    from agentic_core.legal import bundle
    if not p.get("found"):
        return {"verdict": "NOT_ASSESSABLE", "basis": "a blank cites nothing, so there is nothing to verify"}
    o = bundle.open_document(p["document"])
    if not o["opened"]:
        return {"verdict": "NOT_ASSESSABLE", "basis": o["basis"]}
    lines = o["text"].splitlines()
    ok = 1 <= p["line"] <= len(lines) and p["text"] in lines[p["line"] - 1]
    return {"verdict": "MET" if ok else "UNMET",
            "basis": (f"the quoted text is present at {p['document']}:{p['line']}" if ok else
                      f"the quoted text is NOT at {p['document']}:{p['line']}")}


def assemble(template_id: str, particulars: List[Dict[str, Any]], authorities: List[str],
             owner_id: Any = None) -> Dict[str, Any]:
    """F04 (W1974): OWNER_ID, the signed-in person who assembled it (None with sign-in off), is kept on the artefact,
    so the erasure removes a person's own artefacts (erase_person); an artefact kept before W1974 names none, kept."""
    from agentic_core.legal import bundle
    filled = []
    for spec in particulars or []:
        name = str((spec or {}).get("name") or "").strip()
        words = [w for w in (spec or {}).get("words") or [] if str(w).strip()]
        loc = locate(words)
        item = {"particular": name, **loc}
        item["verification"] = verify_located(loc)
        item["rendered"] = (loc["text"] if loc["found"] else
                            f"[BLANK: {name} - no document in the bundle states this; fill it in yourself]")
        filled.append(item)
    auth = [resolve_authority(a) for a in authorities or []]
    sourced = [f["particular"] for f in filled if f["found"]]
    blanks = [f["particular"] for f in filled if not f["found"]]
    unresolved_checks = [f["particular"] for f in filled if f["verification"]["verdict"] != "MET" and f["found"]]
    filing = template_id in FILING_SHAPED
    art = {"artefact_id": "lgl-" + uuid.uuid4().hex[:10], "template_id": template_id,
           **({"owner_id": str(owner_id)} if owner_id else {}),            # F04 (W1974) - whose artefact it is
           "status": "draft_awaiting_owner_approval" if filing else "draft",
           "filing_shaped": filing, "particulars": filled, "authorities": auth,
           "sourced": sourced, "blanks": blanks, "unresolved_checks": unresolved_checks,
           "authorities_refused": [a["authority"] for a in auth if not a["resolved"]],
           #  W821 (FU-1001) - what an authority is resolved against, said beside the result: the ontology's
           #  named provisions alone (its machine-made concepts are not read), however few they are
           "authorities_held": _authorities_held(),
           "is_template": not sourced,
           "bundle": bundle.status(), "not_legal_advice": NOT_LEGAL_ADVICE,
           "face": (f"{len(sourced)} particular(s) from a document, {len(blanks)} BLANK for you to fill"
                    + (f"; {len(unresolved_checks)} located line(s) failed re-verification" if unresolved_checks else "")
                    + ("; this is a TEMPLATE - the bundle stated none of its particulars" if not sourced else "")),
           "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    with store_lock(_store()):
        d = read_json_strict(_store(), missing={"artefacts": {}}, expect=dict)
        d.setdefault("artefacts", {})[art["artefact_id"]] = art
        atomic_write_json(_store(), d)
    return art


def _store():
    return data_path("legal/artefacts.json")


def erase_person(name: str) -> int:
    """F04 (W1974) - the erasure: every artefact the person assembled (owner_id, since W1974), removed under the
    store's lock from a strict read (a store that cannot be read whole raises, and the erasure stops there, said). An
    artefact with no owner (assembled before W1974, or with sign-in off) names nobody and is kept. Returns the count."""
    p = _store()
    if not p.exists():
        return 0
    with store_lock(p):
        d = read_json_strict(p, missing={"artefacts": {}}, expect=dict)
        arts = d.get("artefacts") if isinstance(d.get("artefacts"), dict) else {}
        gone = [k for k, a in arts.items() if isinstance(a, dict) and a.get("owner_id") == name]
        for k in gone:
            del arts[k]
        if gone:
            atomic_write_json(p, d)
        return len(gone)


def approve(artefact_id: str, by: str) -> Dict[str, Any]:
    if not str(by or "").strip():
        return {"approved": False, "refused": "unattributed", "basis": "REFUSED: the approver is not named"}
    with store_lock(_store()):
        d = read_json_strict(_store(), missing={"artefacts": {}}, expect=dict)
        a = (d.get("artefacts") or {}).get(artefact_id)
        if not a:
            return {"approved": False, "refused": "not_found", "basis": f"REFUSED: no artefact {artefact_id}"}
        if not a.get("filing_shaped"):
            return {"approved": False, "refused": "not_filing_shaped",
                    "basis": "REFUSED: only a filing-shaped artefact needs the Owner's approval"}
        a["status"] = "approved_by_owner"
        a["approved_by"], a["approved_at"] = str(by), time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        atomic_write_json(_store(), d)
    return {"approved": True, "refused": None, "artefact": a,
            "basis": f"approved by {by}; it is still not legal advice and nothing about the matter leaves this machine"}
