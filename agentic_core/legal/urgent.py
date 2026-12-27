"""W1165 (P5.11 clause 4) - URGENT ROUTES: a short fixed list of situations, each with its route, shown before anything
else.

Clause 4: "a short fixed list of situations - no safe place tonight, danger from a person, a hearing or deadline within
days - each shows its route before anything else; a screen may add one and may never remove one." ACCEPT: "clause 4 is
driven with the screen made to return nothing". Each step is a sentence of the GOV.UK page that gives it, quoted as
read whole at GOV.UK's content records on 2026-11-20; each page is a row of the register of sources (docs/SOURCES.json),
and each route says that page, the day it was read, and NOT RECENTLY CHECKED ninety days on, by the one rule the time
limits and the directory use. A place a page names whose own site was not opened is said so. The only words of this
platform's own are each situation's name and, where there is one, the line saying what this platform has for it.
Nothing here says whether a place is open, will answer or has room; nothing is fetched and nothing is composed.

W1816 (P5.13 clause 3; ruled 2026-10-12: the register of sources and the urgent routes are one shared mechanism) - THE
ONE LIST CARRIES CARE'S THREE TOO: someone seriously ill or injured, a mental health crisis, and someone getting worse.
Each step is a sentence of the NHS website's page that gives it, quoted as read whole on 2026-11-29, each page a row of
the register, said by the same ninety-day rule. A situation says whose answers it is shown on ("for": the Law page's
answers or the Care page's); shown() gives Law's three, as before, and shown(domain="care") Care's three. Each Care
situation names the nations its page is for (England) and says that the health service's pages for the other nations
were not read. No health information about a condition, a medicine or a treatment is given: the steps route to the
health service's own pages and numbers, in their words.

Merged round G92 (FU-3016; the Owner's laptop sitting F, 2026-12-23) - NORTHERN IRELAND'S PAGES, BY A LINK ONLY. The
Owner's laptop session opened nidirect's page for "seriously ill or injured" and for "may harm themselves" and read
each page's modified date; it did not copy their steps. So each of those two Care situations names its Northern
Ireland page as a place, by its address only (NI_LINKED), said as a link only with nothing of the page quoted: no
step, heading or line of a Northern Ireland page is in this module. Northern Ireland stays among the nations whose
steps were not read until the Owner copies them (FU-3016). The sitting's other two pages (a child at risk, an adult
at risk) match none of Care's three situations, so no situation names them; their row (nidirect-urgent-care-pages)
does.
G92 review 1 - a person in danger must not miss them: the safeguarding answer (agentic_core/api/care.py), where a
person worried about a child or an adult at risk looks, names the matching page by its address only (NI_AT_RISK),
and the refusal of another nation's framework names both; nothing of either page is quoted.

G174 (FU-3016; the Owner's sitting I of 2026-12-26) - NIDIRECT'S STEPS, WORD FOR WORD, KEPT APART. The Owner saved the
four pages and their steps were copied by a script under the Open Government Licence. They are held in
nidirect_steps.json, written from the reading by scripts/nidirect_steps.py, and served as one block each
(northern_ireland): the nation it is for and the nations it is not for, a 999 line first, then the copied text whole in
the page's own order, its attribution, address, dates and the ninety-day rule. They are NEVER among a route's own steps
or places, which are England's, so no Northern Ireland number is given to a person in England as theirs, and England's
steps are said as England's (steps_for). A copy or a register row that is not the one pinned here is not shown; the 999
line and the page's address still are. The copied part of the child page has no 999 line, so its block opens with this platform's own line,
said as this platform's. Scotland's and Wales's pages are named by a link only (LINK_ONLY), nothing of them quoted.
G174 review 1 - A PERSON IN DANGER OPENS NOTHING: the 999 line and whom to call (open_text, whole parts of the copied
text under NI_OPEN's headings, or all of it) are drawn open; only the rest is folded. NO_PAGE_AT_RISK says plainly that
no page is held for a child or an adult at risk in Scotland or Wales, with 999 and the nearest addresses held.
"""
from __future__ import annotations

import functools
import hashlib
import json
import pathlib
import re
from typing import Any, Dict, Iterable, List, Optional

from agentic_core.legal import time_limits as _tl       # the register reader and the one ninety-day rule

GOV_UK = "a GOV.UK page"
NOT_OPENED = "named on that GOV.UK page; its own site was not opened"
#  W1816 - a Care situation's page is the NHS website's: a place it names is said as named on that page
NHS = "the NHS website"
NOT_OPENED_NHS = "named on that NHS website page; its own site was not opened"
#  merged round G92 (FU-3016) - a place named by its address only: nothing of its page is quoted
LINKED_ONLY = "a link only: nothing of the page is quoted here"
NI_PAGE = "nidirect, Northern Ireland's page for this situation"
#  G174 (FU-3016) - a place whose page's steps are given apart, in the route's northern_ireland block
NI_QUOTED = "its steps are given apart, for Northern Ireland only"
#  G174 - Scotland's and Wales's pages, by their address only (rows nhs-inform-scotland-urgent-pages and
#  nhs-111-wales-urgent-pages, whose terms say to link and not to copy). A situation with no page read names none
LINK_ONLY = {
    "seriously_ill_or_injured": (
        ("Scotland", "NHS inform, Scotland's page for this situation",
         "https://www.nhsinform.scot/campaigns/right-care-right-place/"),
        ("Wales", "NHS 111 Wales, Wales's page for this situation",
         "https://111.wales.nhs.uk/localservices/calling999/")),
    "mental_health_crisis": (
        ("Scotland", "NHS inform, Scotland's page for this situation",
         "https://www.nhsinform.scot/illnesses-and-conditions/mental-health/mental-health-support/"
         "get-urgent-mental-health-help/"),
        ("Wales", "NHS 111 Wales, Wales's page for this situation",
         "https://111.wales.nhs.uk/encyclopaedia/m/article/mentalhealthandwellbeing")),
}
#  the two pages of the Owner's laptop sitting F (2026-12-23) that match a Care situation: the address and the page's
#  "modified" date as reported (row nidirect-urgent-care-pages); never a word of the page
NI_LINKED = {
    "seriously_ill_or_injured": ("https://www.nidirect.gov.uk/articles/urgent-and-emergency-care-services",
                                 "2026-11-30T12:39:55+00:00"),
    "mental_health_crisis": ("https://www.nidirect.gov.uk/articles/mental-health-emergency-if-youre-crisis-or-despair",
                             "2026-04-02T13:06:07+01:00"),
}
#  G92 review 1 - the sitting's other two pages, named as the Owner reported them: the safeguarding answer names the one
#  its concern matches, by its address only (row nidirect-urgent-care-pages); never a word of the page
NI_AT_RISK = {
    "child at risk": ("https://www.nidirect.gov.uk/articles/reporting-child-abuse-and-neglect",
                      "2025-10-24T11:19:22+01:00"),
    "adult at risk": ("https://www.nidirect.gov.uk/articles/who-contact-if-you-suspect-abuse-exploitation-or-neglect",
                      "2026-01-12T06:53:06+00:00"),
}
#  G174 (FU-3016) - THE COPIED STEPS, written by scripts/nidirect_steps.py and never edited by hand
NI_COPY = pathlib.Path(__file__).with_name("nidirect_steps.json")
#  G174 review 2 - THE COPY AND ITS ROW ARE PINNED HERE. A digest held beside the text it covers proves nothing (both can
#  be changed together), and it did not cover the licence line or the dates. The whole file's digest (its line ends read
#  as LF) and the digest of the row's lines it is shown on are held in this module; a copy or a row that differs is not
#  shown. A page read again: write the copy, change the row, pin both here, with the reading that says so
NI_ROW = "nidirect-urgent-care-pages"
NI_COPY_SHA256 = "5062fef0eb9a6ac4febea5aea4075a90302ef836be2b0fa27fe45d80b73fc9cd"
NI_ROW_LINES = ("status", "nation", "names", "page", "page_date", "pages", "read_on", "read_by", "licence_page",
                "licence_says")
NI_ROW_SHA256 = "55fd76fafda45dc46226170b9327bfe4135e9bce44cc86047ace78e3f104870b"
NI_NATION = "Northern Ireland"
NI_HEADING = "If you are in Northern Ireland: nidirect's steps, in nidirect's own words"
NI_NOT_FOR = "These steps and numbers are for Northern Ireland only, not for England, Scotland or Wales."
NI_NOT_SHOWN = "The copy of this page's steps could not be read whole here, so none is shown. Read them at the page."
#  this platform's own line: the risk door's (RISK_URGENT, agentic_core/api/care.py; a test holds the two equal)
OWN_LINE = "If anyone is in immediate danger, call 999 now."
OWN_LINE_SAID = "this platform's own line, not nidirect's: the part of nidirect's page copied here has no 999 line"
#  nidirect's own 999 sentence for each situation and the heading it stands under; it is shown first, and again in its
#  own place in the text, which is whole and in the page's order. None: the copied part has none
NI_FIRST = {
    "seriously_ill_or_injured": ("If you or someone else needs emergency treatment that is critical or immediately "
                                 "life-threatening, phone 999 and ask for the ambulance service.",
                                 "Deciding if you need an emergency service"),
    "mental_health_crisis": ("If they're in immediate danger, telephone the police on 999.",
                             "If you're caring for someone"),
    "child at risk": None,
    "adult at risk": ("If it's an emergency, telephone 999.", "Police"),
}
#  G174 review 1 - the headings whose parts are shown open, in the page's order: whom to call and where to go. None: the
#  whole copied text is open, being short and all of it whom to call
NI_OPEN = {
    "seriously_ill_or_injured": ("'Phone First' service",),
    "mental_health_crisis": ("Where to go for help", "Lifeline freephone helpline"),
    "child at risk": None,
    "adult at risk": None,
}
NI_WHOLE_SAID = "All of nidirect's steps copied here, in the page's own order"
#  G174 review 1 - no page was found for a child or an adult at risk in Scotland or Wales (their two rows say so)
NO_PAGE_AT_RISK = ("For Scotland and Wales, this platform holds no page for {article} {situation}: none was found. If anyone "
                   "is in immediate danger, call 999. The nearest pages it holds are for someone seriously ill or "
                   "injured: {links} ({linked_only}).")
#  the nation a Care route's own steps are for, said above them
STEPS_FOR = "For {nations}, in the words of the NHS website:"
NOT_READ_NATIONS = ("the health service's own page was not read for {nations}, so these steps are the NHS website's, "
                    "for England")

#  the fixed three, in the order they are shown. Every sentence in `steps` is the page's own, quoted; " ... " marks
#  where the page's words were left out.
SITUATIONS = (
    {"id": "danger_from_a_person",
     "situation": "You are in danger from a person",
     "nations": ("England", "Wales", "Scotland", "Northern Ireland"),
     "steps": ("If you are in immediate danger, call 999 and ask for the police.",
               "If you can’t speak and are calling on a mobile press 55 to have your call transferred to the police.",
               "For free, confidential advice, 24 hours a day contact a domestic abuse helpline."),
     "places": ({"nation": "England", "name": "Refuge’s National Domestic Abuse Helpline", "number": "0808 2000 247",
                 "link": "https://www.nationaldahelpline.org.uk/"},
                {"nation": "Wales", "name": "Live Fear Free", "number": "0808 80 10 100", "link": None},
                {"nation": "Scotland", "name": "Domestic Abuse and Forced Marriage Helpline", "number": "0800 027 1234",
                 "link": "https://sdafmh.org.uk/"},
                {"nation": "Northern Ireland", "name": "Domestic and Sexual Abuse Helpline", "number": "0808 802 1414",
                 "link": "https://dsahelpline.org/"},
                {"nation": "UK-wide", "name": "The Men’s Advice Line run by Respect", "number": "0808 801 0327",
                 "link": None}),
     "here": None,
     "sources": ("gov-uk-domestic-abuse-help",)},
    {"id": "no_safe_place_tonight",
     "situation": "You have no safe place to stay tonight",
     "nations": ("England",),
     "steps": ("In England, your council must help if you’re legally homeless or will become homeless within the next "
               "8 weeks.",
               "You may be legally homeless if: ... it’s not reasonable to stay in your home, for example you’re at risk "
               "of violence or abuse",
               "Find your council to get help and advice."),
     "places": ({"nation": "England", "name": "Find your council (GOV.UK)", "number": None,
                 "link": "https://www.gov.uk/homelessness-help-from-council"},
                {"nation": "Wales", "name": "Help if you’re homeless in Wales", "number": None,
                 "link": "https://gov.wales/support-if-you-are-homeless-or-about-become-homeless"},
                {"nation": "Scotland", "name": "Help if you’re homeless in Scotland", "number": None,
                 "link": "https://www.mygov.scot/if-youre-homeless"},
                {"nation": "Northern Ireland", "name": "Help if you’re homeless in Northern Ireland", "number": None,
                 "link": "https://www.nihe.gov.uk/Housing-Help/Homelessness"}),
     "here": None,
     "sources": ("gov-uk-homeless-help",)},
    {"id": "hearing_or_deadline_within_days",
     "situation": "You have a hearing or a deadline within days",
     "nations": ("England", "Wales"),
     "steps": ("Find contact details and information on courts and tribunals in England and Wales, and some "
               "non-devolved tribunals in Scotland.",
               "If you need help understanding or taking part in your hearing, you can ask for support from a "
               "communication specialist (known as an ‘intermediary’)."),
     "places": ({"nation": "England and Wales", "name": "Find a court or tribunal (GOV.UK)", "number": None,
                 "link": "https://www.gov.uk/find-court-tribunal"},
                {"nation": "Scotland", "name": "Scottish Courts website", "number": None, "link": None},
                {"nation": "Northern Ireland", "name": "Northern Ireland Courts and Tribunals Service", "number": None,
                 "link": None}),
     "here": ("For a time limit, the time-limit tool on the Law page works out the date from a dated rule, or says "
              "that a limit may still apply and where to ask today."),
     "sources": ("gov-uk-find-court-tribunal", "gov-uk-represent-yourself")},
    #  W1816 (P5.13 clause 3) - CARE'S THREE, in the order a Care answer shows them. Every sentence in `steps` is the
    #  NHS website page's own, quoted as read on 2026-11-29 (" ... " marks where its words were left out); 999 and 111
    #  are the numbers those pages give. Nothing here is about a condition, a medicine or a treatment.
    {"id": "seriously_ill_or_injured", "for": "care", "publisher": NHS,
     "situation": "Someone is seriously ill or injured, and their life may be at risk",
     "nations": ("England",), "not_read": ("Wales", "Scotland"),
     "steps": ("999 is for life-threatening emergencies like serious road traffic accidents, strokes and heart attacks.",),
     "places": ({"nation": "UK-wide", "name": "999", "number": "999", "link": None},),
     "here": None,
     "sources": ("nhs-when-to-call-999",)},
    {"id": "mental_health_crisis", "for": "care", "publisher": NHS,
     "situation": "Someone is in a mental health crisis",
     "nations": ("England",), "not_read": ("Wales", "Scotland"),
     "steps": ("Call 999 or go to A&E now if:",
               "someone's life is at risk – for example, they have seriously injured themselves or taken an overdose",
               "Get help from 111 online or call 111 and select the mental health option."),
     "places": ({"nation": "UK-wide", "name": "999", "number": "999", "link": None},
                {"nation": "England", "name": "NHS 111, the mental health option", "number": "111", "link": None}),
     "here": None,
     "sources": ("nhs-urgent-help-mental-health",)},
    {"id": "getting_worse", "for": "care", "publisher": NHS,
     "situation": "Someone's condition is getting worse",
     "nations": ("England",), "not_read": ("Wales", "Scotland", "Northern Ireland"),
     "steps": ("NHS 111 can help if you think you need medical help right now.",
               "999 is for life-threatening emergencies like serious road traffic accidents, strokes and heart attacks."),
     "places": ({"nation": "England", "name": "NHS 111", "number": "111", "link": None},
                {"nation": "UK-wide", "name": "999", "number": "999", "link": None}),
     "here": None,
     "sources": ("nhs-when-to-use-111", "nhs-when-to-call-999")},
)
#  Law's three, as before; W1816 - each situation is for Law's answers unless it says "for": "care"
DOMAINS = ("law", "care")
FIXED_IDS = tuple(s["id"] for s in SITUATIONS if s.get("for", "law") == "law")
CARE_IDS = tuple(s["id"] for s in SITUATIONS if s.get("for") == "care")
BASIS = ("Shown before anything else, whatever was asked: each step is in the words of the GOV.UK page that gives it, "
         "with the day that page was read, and is said as not recently checked ninety days on. A place a page names "
         "whose own site was not opened is said so. Nothing here says whether a place is open, will answer or has room. "
         "Nothing here is legal advice.")
#  W1816 - what a Care answer's routes rest on
CARE_BASIS = ("Shown before anything else on every Care answer, whatever was asked: each step is in the words of the "
              "NHS website's page that gives it, with the day that page was read, and is said as not recently checked "
              "ninety days on, and is for England. Where a page for Northern Ireland matches, its steps are given apart, "
              "word for word, and are for Northern Ireland only; Scotland's and Wales's pages are named by a link only. "
              "Nothing here is composed, and nothing here is about a condition, a medicine or a treatment.")


def _place(p: Dict[str, Any], publisher: str = "GOV.UK") -> Dict[str, Any]:
    if p.get("quoted_apart"):  # G174 (FU-3016)
        return {**p, "own_site": NI_QUOTED}
    if p.get("linked_only"):   # G92 (FU-3016) - a page named by its address only
        return {**p, "own_site": LINKED_ONLY}
    if publisher == NHS:       # W1816 - a Care situation's place, named on its NHS website page
        nhs = bool(p.get("link") and str(p["link"]).startswith("https://www.nhs.uk/"))
        return {**p, "own_site": NHS if nhs else NOT_OPENED_NHS}
    gov = bool(p.get("link") and str(p["link"]).startswith("https://www.gov.uk/"))
    return {**p, "own_site": GOV_UK if gov else NOT_OPENED}


def _sources(ids: Iterable[str], rows: Any) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for sid in ids:
        r = (rows or {}).get(sid)
        if r is None or not r.get("read_on"):
            out.append({"id": sid, "read": False, "recently_checked": False,
                        "checked": ("NOT CHECKED - the register of sources could not be read" if rows is None else
                                    "NOT CHECKED - the register of sources holds no reading of it")})
        else:
            out.append({"id": sid, "read": True, "name": (r.get("names") or [sid])[0], "page": r.get("page"),
                        "read_on": r["read_on"], "read_by": r.get("read_by"), **_tl.checked(r["read_on"])})
    return out


@functools.lru_cache(maxsize=1)
def _ni_copy() -> Dict[str, Any]:
    try:
        raw = NI_COPY.read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(raw).hexdigest() != NI_COPY_SHA256:
            return {}
        doc = json.loads(raw.decode("utf-8"))
        return doc if isinstance(doc, dict) and isinstance(doc.get("situations"), dict) else {}
    except (OSError, ValueError):
        return {}


def _open_text(situation: str, text: str) -> str:
    """G174 review 1 - the parts under NI_OPEN's headings, each whole and in the page's order; the whole text when the
    situation names none, or when a heading is not found once (nothing is left folded by mistake)."""
    want = NI_OPEN[situation]
    if want is None:
        return text
    parts = re.split(r"\n\n(?=\*\*[^\n]+\*\*\n\n)", text)
    got = [p for p in parts if p.split("\n", 1)[0] in {f"**{h}**" for h in want}]
    return "\n\n".join(got) if len(got) == len(want) else text


def no_page_at_risk(situation: str) -> str:
    """G174 review 1 - said plainly to a person in Scotland or Wales, with 999 and the nearest addresses held."""
    return NO_PAGE_AT_RISK.format(
        article="an" if situation[:1] in "aeiou" else "a", situation=situation, linked_only=LINKED_ONLY,
        links="; ".join(f"{nation}, {link}" for nation, _name, link in LINK_ONLY["seriously_ill_or_injured"]))


def ni_row_pin(row: Any) -> str:
    """The digest of the register row's lines nidirect's steps are shown on."""
    held = {k: row.get(k) for k in NI_ROW_LINES} if isinstance(row, dict) else {}
    return hashlib.sha256(json.dumps(held, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def northern_ireland(situation: str, rows: Any = None) -> Dict[str, Any]:
    """G174 (FU-3016) - nidirect's copied steps for one situation, as a block of its own: the nation it is for, a 999
    line first, the copied text whole, its attribution, address and dates. A copy that is missing or is not the one
    pinned here is not shown, nor is one whose register row was changed or taken away (the row is then said as not
    checked); the 999 line and the page's address still are. A register that could not be read at all is said as NOT
    CHECKED, as on every route, and the pinned copy is shown."""
    rows = _tl._register() if rows is None else rows
    if rows is not None and ni_row_pin(rows.get(NI_ROW)) != NI_ROW_SHA256:
        doc, rows = {}, {}
    else:
        doc = _ni_copy()
    held = doc["situations"].get(situation) if doc else None
    held = held if isinstance(held, dict) else {}
    text = held.get("text")
    if not (isinstance(text, str) and doc.get("nation") == NI_NATION and doc.get("licence")
            and hashlib.sha256(text.encode("utf-8")).hexdigest() == held.get("sha256")):
        text = None
    line = NI_FIRST[situation]
    if text and line and line[0] in text and f"**{line[1]}**" in text:
        first = {"text": line[0], "whose": "nidirect",
                 "said": f"nidirect's own words, shown first here; on the page they stand under \"{line[1]}\""}
    else:
        first = {"text": OWN_LINE, "whose": "this platform",
                 "said": OWN_LINE_SAID if line is None and text else "this platform's own line, not nidirect's"}
    link = {**NI_LINKED, **NI_AT_RISK}[situation][0]
    return {"nation": NI_NATION, "heading": NI_HEADING, "not_for": NI_NOT_FOR, "first": first, "page": link,
            "title": held.get("title") if text else None, "modified": held.get("modified") if text else None,
            "open_text": _open_text(situation, text) if text else None, "whole_said": NI_WHOLE_SAID,
            "text": text, "not_shown": None if text else NI_NOT_SHOWN,
            "licence": doc.get("licence") if text else None,
            "sources": _sources((NI_ROW,), rows)}


def _said(s: Dict[str, Any], rows: Any) -> Dict[str, Any]:
    out = {"id": s["id"], "situation": s["situation"], "nations": list(s.get("nations") or ()),
           "steps": list(s["steps"]),
           "places": [_place(dict(p), s.get("publisher") or "GOV.UK") for p in s.get("places") or ()]
           + [_place({"nation": NI_NATION, "name": NI_PAGE, "number": None, "link": link,
                      "modified": modified, "quoted_apart": True})
              for link, modified in ([NI_LINKED[s["id"]]] if s.get("for") == "care" and s["id"] in NI_LINKED
                                     else [])]
           + [_place({"nation": nation, "name": name, "number": None, "link": link, "linked_only": True})
              for nation, name, link in (LINK_ONLY.get(s["id"], ()) if s.get("for") == "care" else ())],
           "here": s.get("here"), "sources": _sources(s.get("sources") or (), rows)}
    if s.get("for") == "care":   # G174 - the steps above are England's, said so; Northern Ireland's are a block apart
        out["steps_for"] = STEPS_FOR.format(nations=" and ".join(s["nations"]))
        if s["id"] in NI_LINKED:
            out["northern_ireland"] = northern_ireland(s["id"], rows)
    if s.get("not_read"):      # W1816 - the nations whose health service's page was not read, said so
        names = list(s["not_read"])
        out["nations_not_read"] = names
        out["not_read_said"] = NOT_READ_NATIONS.format(nations=", ".join(names[:-1]) + " and " + names[-1]
                                                       if len(names) > 1 else names[0])
    return out


def shown(added: Optional[Iterable[Any]] = None, domain: str = "law") -> List[Dict[str, Any]]:
    """The fixed three first, always, then any route a screen adds. A screen can add a route and can never remove one:
    whatever it returns - nothing, None, a shorter list, something that is not a route - the three are shown, and a
    route a screen gives under a fixed id never replaces the fixed one. W1816: DOMAIN "law" (the default) gives Law's
    three, as before; "care" gives Care's three, by the same rule."""
    if domain not in DOMAINS:
        raise ValueError(f"no urgent routes are kept for {domain!r}")
    rows = _tl._register()
    out = [_said(s, rows) for s in SITUATIONS if s.get("for", "law") == domain]
    seen = {s["id"] for s in SITUATIONS}
    try:
        extra = list(added or ())
    except TypeError:                    # a screen that returned something that is not a list adds nothing
        extra = []
    for a in extra:
        if (isinstance(a, dict) and isinstance(a.get("id"), str) and a["id"] not in seen
                and isinstance(a.get("situation"), str) and isinstance(a.get("steps"), (list, tuple)) and a["steps"]
                and all(isinstance(x, str) for x in a["steps"])):
            seen.add(a["id"])
            out.append({**_said(a, rows), "added_by_screen": True})
    return out
