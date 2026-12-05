"""ONE JUDGMENT, QUOTED WORD FOR WORD, ON REQUEST (plan item P5.20, clause 1; W1807).

The Owner's ruling of 2026-10-13: one judgment may be fetched on request and quoted; NO index, bulk fetch or vector
store of judgments exists until the publisher's licence for computational analysis has been granted to the Owner and
entered as a row. So this module fetches ONE judgment, named by its neutral citation (or the service's own address
for it), when a person asks, and quotes the paragraphs asked for, at most ten, word for word: with the publisher,
the address, the date fetched and the licence, said from the register's own row. There is no search, no list, no
feed and no store of judgment text here: a search, list or feed path is refused, and the only thing kept is a row
saying what was read and when (legal/reads.py). Before anything is shown, each quoted part is found, character for
character and in order, in the publisher's answer read a second way (statute.strict, the one strict check, W1722).
Nothing is composed, summarised or explained, and nothing says what the judgment decided beyond its quoted words. No
model is called, and a person's question never reaches this module: only the citation does.

This is the only module that names the service's host (test_w1807).
THE ADDRESS SHAPE IS READ (the Owner's local session, 2026-11-28, entered by W1730 in register row
tna-find-case-law-permission's address_shape): a judgment's address is https://caselaw.nationalarchives.gov.uk/
{court}/{year}/{number} (for example /uksc/2023/1), with data.xml (its text in its published mark-up), data.pdf and
press-summary beside it. If the service answers otherwise the route says what it answered and shows nothing. Whether
the strict check is computational analysis under the Open Justice Licence v2.0's exclusion is a question for the
solicitor (docs/business/FORMATION_WORKPACK.md, question 11); the route stays as built.
"""
import json
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

from agentic_core.legal import reads as _reads
from agentic_core.legal import statute as _st

SERVICE = "https://caselaw.nationalarchives.gov.uk"
_HOSTS = ("caselaw.nationalarchives.gov.uk",)
PUBLISHER = "The National Archives (Find Case Law)"
LICENCE_ROW = "tna-find-case-law-permission"
LICENCE_TEXT_ROW = "open-justice-licence"
MOST_PARAGRAPHS = 10
WHAT_THIS_IS = ("the publisher's text of the paragraphs asked for of one judgment, word for word. It is not advice, "
                "not a summary of what the court decided, and not a statement that it applies to anyone's situation")
NO_INDEX = ("A judgment is fetched one at a time, by its neutral citation, when a person asks: there is no search, "
            "list, feed or store of judgments here, because no licence for computational analysis has been granted "
            "to the Owner and entered as a row of the register")
REGISTER = Path(__file__).resolve().parents[2] / "docs" / "SOURCES.json"
PublisherRefused = _st.PublisherRefused
_AKN = "{http://docs.oasis-open.org/legaldocml/ns/akn/3.0}"

#  the courts a neutral citation names, and the service's path for each (the address shape READ 2026-11-28: the module's
#  docstring; which courts the service holds is the platform's own list)
COURTS = {
    ("UKSC", None): "uksc", ("UKPC", None): "ukpc", ("EWCA", "Civ"): "ewca/civ", ("EWCA", "Crim"): "ewca/crim",
    ("EWHC", "Admin"): "ewhc/admin", ("EWHC", "Ch"): "ewhc/ch", ("EWHC", "KB"): "ewhc/kb", ("EWHC", "QB"): "ewhc/qb",
    ("EWHC", "Fam"): "ewhc/fam", ("EWHC", "Comm"): "ewhc/comm", ("EWHC", "TCC"): "ewhc/tcc", ("EWHC", "Pat"): "ewhc/pat",
    ("EWHC", "IPEC"): "ewhc/ipec", ("EWFC", None): "ewfc", ("EWCOP", None): "ewcop", ("EAT", None): "eat",
    ("UKUT", "IAC"): "ukut/iac", ("UKUT", "LC"): "ukut/lc", ("UKUT", "TCC"): "ukut/tcc", ("UKUT", "AAC"): "ukut/aac",
    ("UKFTT", "TC"): "ukftt/tc", ("UKFTT", "GRC"): "ukftt/grc",
}
_PATHS = set(COURTS.values())
_CITE = re.compile(r"\[(\d{4})\]\s+([A-Z]{2,5})(?:\s+(Civ|Crim))?\s+(\d{1,5})(?:\s+\(([A-Za-z]{2,5})\))?")
_PATH = re.compile(r"([a-z]{2,5}(?:/[a-z]{2,5})?)/(\d{4})/(\d{1,5})")
_NOT_ONE = re.compile(r"search|atom|feed|list|index|query|\?|\*|bulk|all", re.I)


class NotACitation(ValueError):
    """What was given does not name one judgment."""


class NotThere(LookupError):
    """The judgment has no such paragraph."""


def address(citation: str) -> Tuple[str, str]:
    """The service's address for one judgment, and the citation as given. Anything that is not one judgment's
    citation or address - a search, a list, a feed, several - is refused."""
    c = " ".join(str(citation or "").split())
    m = _CITE.fullmatch(c)
    if m:
        year, court, div, num, sub = m.groups()
        key = (court, div or sub)
        if key not in COURTS:
            raise NotACitation(f"the court in {c!r} is not one this page can address")
        return f"{SERVICE}/{COURTS[key]}/{year}/{int(num)}", c
    m = _PATH.fullmatch(c.strip("/"))
    if m and m.group(1) in _PATHS:
        return f"{SERVICE}/{m.group(1)}/{m.group(2)}/{int(m.group(3))}", c
    if _NOT_ONE.search(c):
        raise NotACitation(NO_INDEX)
    raise NotACitation("a judgment is named by its neutral citation, for example [2099] UKSC 1 or [2099] EWHC 1 (Ch), "
                       "or by the service's address for it, for example uksc/2099/1")


def licence() -> Dict[str, Any]:
    """The licence a quoted judgment is reused under, said from the register's rows, never typed here."""
    rows = {r.get("id"): r for r in json.loads(REGISTER.read_text(encoding="utf-8"))["rows"]}
    row, text = rows.get(LICENCE_ROW), rows.get(LICENCE_TEXT_ROW)
    if not row or row.get("status") != "current":
        raise PublisherRefused("the service's permission page has no current row in the register, so nothing is quoted")
    name = next((n for n in row.get("names") or [] if "Licence" in n), None)
    if not name or not text:
        raise PublisherRefused("the licence a judgment is reused under has no row in the register, so nothing is quoted")
    return {"row": row["id"], "name": name, "says": row["says"], "page": row["page"], "read_on": row["read_on"],
            "licence_text": {"row": text["id"], "status": text["status"], "not_read": text.get("not_read")}}


#  THE FIRST READING: the published mark-up, by ElementTree; a paragraph's words block by block, footnotes and tables
#  set aside
_SKIP = ("authorialNote", "table")


def _words(el: ET.Element) -> str:
    out: List[str] = []

    def walk(e: ET.Element) -> None:
        if e.tag.replace(_AKN, "") in _SKIP:
            return
        if e.text:
            out.append(e.text)
        for ch in e:
            walk(ch)
            if ch.tail:
                out.append(ch.tail)
    walk(el)
    return " ".join("".join(out).split())


def _num(el: ET.Element) -> str:
    n = el.find(_AKN + "num")
    return " ".join("".join(n.itertext()).split()).rstrip(".") if n is not None else ""


def first_reading(xml_text: str, frm: int, to: int) -> Dict[str, Any]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        raise PublisherRefused("the publisher's answer could not be read as a judgment", 200) from None
    work = root.find(f".//{_AKN}FRBRWork")
    name = work.find(_AKN + "FRBRname") if work is not None else None
    date = work.find(_AKN + "FRBRdate") if work is not None else None
    by_num = {}
    for para in root.iter(_AKN + "paragraph"):
        by_num.setdefault(_num(para), para)
    quoted, set_aside = [], 0
    for n in range(frm, to + 1):
        para = by_num.get(str(n))
        if para is None:
            if n == frm:
                raise NotThere(f"the judgment has no paragraph {n}")
            break
        blocks = []
        for e in para.iter():
            tag = e.tag.replace(_AKN, "")
            if tag in _SKIP:
                set_aside += 1
            if tag == "p" and not _inside_skip(para, e):
                t = _words(e)
                if t:
                    blocks.append(t)
            elif tag == "num" and e is not para.find(_AKN + "num") and not _inside_skip(para, e):
                t = _words(e)
                if t:
                    blocks.append(t)
        quoted.append({"paragraph": n, "blocks": blocks})
    return {"name": name.attrib.get("value") if name is not None else None,
            "date": date.attrib.get("date") if date is not None else None, "quoted": quoted, "set_aside": set_aside}


def _inside_skip(top: ET.Element, target: ET.Element) -> bool:
    path: List[ET.Element] = []

    def find(e: ET.Element) -> bool:
        if e is target:
            return True
        for ch in e:
            path.append(ch)
            if find(ch):
                return True
            path.pop()
        return False
    find(top)
    return any(p.tag.replace(_AKN, "") in _SKIP for p in path[:-1])


#  THE SECOND READING: the raw answer, by its tags, through statute.plain; each paragraph's span found by its own
#  number, its own number, footnotes and tables taken away
_SECOND_BLOCKS = ("p", "num", "paragraph", "subparagraph", "level", "content", "intro", "wrapUp", "blockList",
                  "listIntroduction", "item", "table", "tr", "td", "th", "br", "hcontainer", "heading", "subheading",
                  "list", "point", "blockContainer")
_PARA = re.compile(r"<(?:[\w.-]+:)?paragraph\b[^>]*>(.*?)</(?:[\w.-]+:)?paragraph\s*>", re.S)
_OWN_NUM = re.compile(r"^\s*<(?:[\w.-]+:)?num\b[^>]*>(.*?)</(?:[\w.-]+:)?num\s*>", re.S)
_ASIDE = re.compile(r"<((?:[\w.-]+:)?(?:authorialNote|table))\b.*?</\1\s*>", re.S)


def second_reading(xml_text: str) -> Dict[int, str]:
    out: Dict[int, str] = {}
    for m in _PARA.finditer(_st._NOISE.sub("", xml_text)):
        inner = m.group(1)
        own = _OWN_NUM.search(inner)
        if not own:
            continue
        num = _st.plain(own.group(1)).rstrip(".")
        if num.isdigit() and int(num) not in out:
            out[int(num)] = _st.plain(_ASIDE.sub(" ", inner[own.end():]), _SECOND_BLOCKS)
    return out


def _paragraphs(paragraph: Any, to: Any) -> Tuple[int, int]:
    if not re.fullmatch(r"\d{1,4}", str(paragraph or "")) or int(paragraph) < 1:
        raise NotACitation("a paragraph is asked for by its number, a whole number from 1")
    frm = int(paragraph)
    if to in (None, ""):
        return frm, frm
    if not re.fullmatch(r"\d{1,4}", str(to)) or not frm <= int(to) < frm + MOST_PARAGRAPHS:
        raise NotACitation(f"at most {MOST_PARAGRAPHS} paragraphs are quoted at once, from the first asked for")
    return frm, int(to)


async def quote(citation: str, paragraph: Any, to: Any = None) -> Dict[str, Any]:
    """Fetch one judgment now and quote the paragraphs asked for. One request, to the service's own host."""
    url, said = address(citation)
    frm, last = _paragraphs(paragraph, to)
    lic = licence()
    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True,
                                     headers={"User-Agent": "Workstation (one judgment on a person's request)"}) as c:
            r = await c.get(url + "/data.xml")
    except httpx.HTTPError as e:
        raise PublisherRefused(f"the publisher could not be reached ({type(e).__name__})") from None
    if r.url.host not in _HOSTS:
        raise PublisherRefused("the request was sent somewhere other than the publisher", r.status_code)
    if r.status_code == 404:
        raise PublisherRefused("the publisher has no such judgment", 404)
    if r.status_code != 200:
        raise PublisherRefused("the publisher did not return the judgment", r.status_code)
    got = first_reading(r.text, frm, last)
    second = second_reading(r.text)
    for q in got["quoted"]:
        check = _st.strict(q["blocks"], second.get(q["paragraph"], ""))
        if not q["blocks"] or not check["matches"]:
            raise PublisherRefused(
                f"paragraph {q['paragraph']} about to be quoted is not the publisher's text read a second time ("
                + (check["first_difference"] or "no words") + "), so none of it is shown", 200)
    _reads.record("judgment", url)
    return {
        "citation": said, "name": got["name"], "judgment_dated": got["date"], "quoted": got["quoted"],
        "publisher": PUBLISHER, "address": url, "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "licence": lic,
        "fidelity": {"checked": True, "matches": True, "basis": (
            "an automated check by this platform: each part quoted was found character for character, in order, in "
            "the same paragraph of the publisher's answer to this request read a second time (its mark-up taken "
            "away), with nothing of that paragraph left out but what is set aside, and matches. It checks the copy, "
            "not the law")},
        **({"not_shown": "footnotes and tables in the paragraphs asked for are not shown; read them at the publisher"}
           if got["set_aside"] else {}),
        "no_index": NO_INDEX, "stored": False, "kept": _reads.SAID, "composed": False, "what_this_is": WHAT_THIS_IS,
    }
