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
"""
from __future__ import annotations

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
     "nations": ("England",), "not_read": ("Wales", "Scotland", "Northern Ireland"),
     "steps": ("999 is for life-threatening emergencies like serious road traffic accidents, strokes and heart attacks.",),
     "places": ({"nation": "UK-wide", "name": "999", "number": "999", "link": None},),
     "here": None,
     "sources": ("nhs-when-to-call-999",)},
    {"id": "mental_health_crisis", "for": "care", "publisher": NHS,
     "situation": "Someone is in a mental health crisis",
     "nations": ("England",), "not_read": ("Wales", "Scotland", "Northern Ireland"),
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
              "ninety days on; the health service's pages for Wales, Scotland and Northern Ireland were not read "
              "for their steps (Northern Ireland's page is named by a link only where one matches). "
              "Nothing here is composed, and nothing here is about a condition, a medicine or a treatment.")


def _place(p: Dict[str, Any], publisher: str = "GOV.UK") -> Dict[str, Any]:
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


def _said(s: Dict[str, Any], rows: Any) -> Dict[str, Any]:
    out = {"id": s["id"], "situation": s["situation"], "nations": list(s.get("nations") or ()),
           "steps": list(s["steps"]),
           "places": [_place(dict(p), s.get("publisher") or "GOV.UK") for p in s.get("places") or ()]
           + [_place({"nation": "Northern Ireland", "name": NI_PAGE, "number": None, "link": link,
                      "modified": modified, "linked_only": True})
              for link, modified in ([NI_LINKED[s["id"]]] if s.get("for") == "care" and s["id"] in NI_LINKED
                                     else [])],
           "here": s.get("here"), "sources": _sources(s.get("sources") or (), rows)}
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
