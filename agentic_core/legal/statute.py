"""ONE PROVISION OF AN ACT, WORD FOR WORD, FROM ITS PUBLISHER (plan item P5.20, clauses 1 and 3).

Nothing here composes, summarises or explains, and no model is called. A provision is fetched from
legislation.gov.uk on a person's request, read as the publisher structured it, and returned with what must
travel with it: the publisher, the address, the date of the version, the extent as the publisher writes it,
the publisher's own list of changes it has not yet written into the text, and the licence it is reused under.
Nothing is stored. W1722 (FU-1885): before anything is shown, each part about to be shown is compared, character
for character, with the same part read a SECOND way from the publisher's own answer to this request (`verbatim`):
a reading of the answer's raw text by its tags, which does not go through ElementTree, `_lines` or `shown_text`.
Any difference refuses the answer and says where the first difference is. The sha256 of the text shown stays as a
record (`fidelity` hashes the parts given and compares the hash; it is a record of the copy, not that comparison).
`plain` and `strict` are the one strict check the Law page's other word-for-word readers use too (W1807).
"""
import hashlib
import html as _html
import re
import time
import xml.etree.ElementTree as ET
from typing import Any, Dict, List

import httpx

PUBLISHER = "legislation.gov.uk"
BASE = "https://www.legislation.gov.uk"
_HOSTS = ("www.legislation.gov.uk", "legislation.gov.uk")
LICENCE = ("Contains public sector information licensed under the Open Government Licence v3.0. "
           "(c) Crown and database right.")
WHAT_THIS_IS = ("the publisher's text of one provision, word for word. It is not advice, not an explanation, "
                "and not a statement that it applies to anyone's situation")
#  an address is built from parts that are each checked; nothing a caller types reaches the URL unchecked
KINDS = ("ukpga", "uksi", "asp", "anaw", "asc", "nia", "ukla")
#  W1160 - the publisher addresses an Act's provision as a section, an Order's as an article and regulations' as a
#  regulation; every address was built as a section, so an Order's article could not be read at all
PARTS = ("section", "article", "regulation")
_L = "{http://www.legislation.gov.uk/namespaces/legislation}"
_M = "{http://www.legislation.gov.uk/namespaces/metadata}"
_DC = "{http://purl.org/dc/elements/1.1/}"


class NotAnAddress(ValueError):
    """The parts given do not name a provision."""


class PublisherRefused(RuntimeError):
    def __init__(self, why: str, status: int | None = None):
        super().__init__(why)
        self.status = status


def address(kind: str, year: Any, number: Any, section: Any, part: str = "section") -> str:
    if kind not in KINDS:
        raise NotAnAddress(f"the kind of legislation must be one of {list(KINDS)}")
    if part not in PARTS:
        raise NotAnAddress(f"the part must be one of {list(PARTS)}")
    if not re.fullmatch(r"\d{4}", str(year)) or not (1800 <= int(year) <= 2100):
        raise NotAnAddress("the year must be four digits between 1800 and 2100")
    if not re.fullmatch(r"\d{1,5}", str(number)) or int(number) < 1:
        raise NotAnAddress("the number must be a whole number from 1")
    if not re.fullmatch(r"[0-9]{1,4}[A-Z]{0,3}", str(section)):
        raise NotAnAddress("the section must be a number, optionally followed by capital letters (111, 27A, 207B)")
    return f"{BASE}/{kind}/{int(year)}/{int(number)}/{part}/{section}"


def _lines(group: ET.Element) -> List[Dict[str, Any]]:
    """The provision as the publisher structured it: each numbered part with its own words, in order.
    Words are taken from the publisher's nodes and whitespace-normalised; none is added or dropped."""
    out: List[Dict[str, Any]] = []

    def walk(el: ET.Element) -> None:
        tag = el.tag.replace(_L, "")
        if tag in ("P1", "P2", "P3", "P4", "P5"):
            num = el.find(_L + "Pnumber")
            texts = [" ".join("".join(t.itertext()).split()) for t in el.findall(f"{_L}{tag}para/{_L}Text")]
            out.append({"level": int(tag[1]), "number": ("".join(num.itertext()).strip() if num is not None else ""),
                        "text": " ".join(x for x in texts if x)})
        for child in el:
            walk(child)
    walk(group)
    return out


def shown_text(parts: List[Dict[str, Any]]) -> str:
    """The one definition of the text: every part's number and words, in the publisher's order."""
    return "\n".join((f"{p['number']} " if p["number"] else "") + p["text"] for p in parts).strip()


def fidelity(parts: List[Dict[str, Any]], sha256: str) -> Dict[str, Any]:
    """Do these parts hash to the record taken when they were read? W1722 (FU-1885): a RECORD of the copy only. It
    hashes the parts it is given, so given the parse its record was taken from it always matches; the comparison with
    the publisher's own answer is `verbatim`'s."""
    ok = hashlib.sha256(shown_text(parts).encode("utf-8")).hexdigest() == sha256
    return {"checked": True, "matches": ok,
            "basis": ("an automated check by this platform: the parts given were hashed and the hash compared with the "
                      "record taken when they were read, and " + ("matches" if ok else "DOES NOT MATCH")
                      + ". It is a record of the copy, not a comparison with the publisher's answer. "
                      "It checks the copy, not the law")}


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1722 (FU-1885, P5.20 clause 3) - THE SECOND READING, AND THE ONE STRICT CHECK. The publisher's answer is read a
#  second time from its raw text, by its tags: no ElementTree, no _lines, no shown_text. Mark-up is taken away (an
#  inline tag leaves nothing, as the publisher's inline mark-up adds no space), entities are decoded and whitespace
#  runs are made one space, as the first reading normalises the publisher's words. What the panel already says it
#  does not show (a table) is set aside in both readings.
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════
#  a tag: its name, then its attributes, a quoted value read whole (a ">" inside quotes does not end the tag)
_TAG = re.compile(r"""<(/?)((?:[A-Za-z_][\w.-]*:)?[A-Za-z_][\w.-]*)(\s(?:[^>"'/]|/(?!>)|"[^"]*"|'[^']*')*)?(/?)>""", re.S)
_NOISE = re.compile(r"<!--.*?-->|<\?.*?\?>|<!DOCTYPE[^>]*>", re.S | re.I)
_CDATA = re.compile(r"<!\[CDATA\[(.*?)\]\]>", re.S)
_SET_ASIDE = ("Tabular", "table")
_NUMBERED = ("P1", "P2", "P3", "P4", "P5")


def _local(name: str) -> str:
    return name.rsplit(":", 1)[-1]


def plain(markup: str, blocks: tuple = ()) -> str:
    """The words of a piece of mark-up as a reader reads them: comments and instructions removed, each tag taken away
    (a tag named in BLOCKS leaves one space, any other nothing), entities decoded, whitespace runs one space."""
    s = _NOISE.sub("", str(markup or ""))
    s = _CDATA.sub(lambda m: _html.escape(m.group(1), quote=False), s)
    s = _TAG.sub(lambda m: " " if _local(m.group(2)) in blocks else "", s)
    return " ".join(_html.unescape(s).split())


def strict(shown: List[str], publisher: str, whole: bool = True) -> Dict[str, Any]:
    """THE STRICT CHECK (P5.20 clause 3): is each part about to be shown found, character for character and in order,
    in the publisher's own words (`publisher`, read the second way and made plain)? With WHOLE, nothing but whitespace
    may lie between or after the parts found, so a word the copy drops is a difference too. Says where the first
    difference is; never what the words are."""
    at = 0
    for i, part in enumerate(shown):
        text = " ".join(str(part or "").split())
        if not text:
            continue
        found = publisher.find(text, at)
        if found < 0 or (whole and publisher[at:found].strip()):
            same = 0
            rest = publisher[at:].lstrip()
            while same < min(len(text), len(rest)) and text[same] == rest[same]:
                same += 1
            return {"matches": False, "first_difference": (
                f"part {i + 1} of {len(shown)} differs from the publisher's words at its character {same + 1}")}
        at = found + len(text)
    if whole and publisher[at:].strip():
        return {"matches": False, "first_difference": (
            "the publisher's answer has words after the last part that are not in the text about to be shown")}
    return {"matches": True, "first_difference": None}


def second_reading(xml_text: str) -> List[Dict[str, Any]]:
    """The provision read a second way, from the raw answer by its tags: each numbered part (P1 to P5) in the order
    its tag opens, its number (its own Pnumber) and its words (every Text it holds that no deeper numbered part holds,
    a table set aside). Not through ElementTree, _lines or shown_text. Review 1 (M09): a part that holds words AFTER
    one of its own numbered sub-parts (closing words after its limbs) is marked words_after_its_parts, because the
    text shown gives a part's words before its sub-parts, so it would put those words in another place."""
    s = _NOISE.sub("", xml_text)
    opened = re.search(r"<(?:[\w.-]+:)?P1group\b", s)
    closed = re.search(r"</(?:[\w.-]+:)?P1group\s*>", s[opened.start():]) if opened else None
    if not opened or not closed:
        raise PublisherRefused("the publisher's answer has no provision to read a second time", 200)
    seg = s[opened.start():opened.start() + closed.end()]
    stack: List[str] = []
    owners: List[int] = []                     # the numbered parts open, innermost last (indexes into out)
    out: List[Dict[str, Any]] = []
    texts: Dict[int, List[str]] = {}
    grab = None                                # (what, part, depth, start) while a Pnumber or a Text is read
    parents: set = set()                       # the parts a numbered sub-part has opened inside, so far
    for m in _TAG.finditer(seg):
        closing, name, selfclosing = m.group(1) == "/", _local(m.group(2)), m.group(4) == "/"
        if not closing:
            if grab is None and name in _NUMBERED:
                if owners:
                    parents.add(owners[-1])
                out.append({"level": int(name[1]), "number": "", "text": ""})
                owners.append(len(out) - 1)
            elif grab is None and name in ("Pnumber", "Text") and not selfclosing and owners and not any(
                    a in _SET_ASIDE for a in stack):
                if name == "Text" or (stack and stack[-1] in _NUMBERED):
                    grab = (name, owners[-1], len(stack), m.end())
            if not selfclosing:
                stack.append(name)
            elif name in _NUMBERED and grab is None:
                owners.pop()
            continue
        while stack:
            top = stack.pop()
            if grab is not None and len(stack) == grab[2] and top == grab[0]:
                words = plain(seg[grab[3]:m.start()])
                if grab[0] == "Pnumber":
                    out[grab[1]]["number"] = words
                elif words:
                    texts.setdefault(grab[1], []).append(words)
                    if grab[1] in parents:
                        out[grab[1]]["words_after_its_parts"] = True
                grab = None
            if top in _NUMBERED and grab is None and owners:
                owners.pop()
            if top == name:
                break
    for i, said in texts.items():
        out[i]["text"] = " ".join(said)
    return out


def verbatim(parts: List[Dict[str, Any]], xml_text: str) -> Dict[str, Any]:
    """W1722 (FU-1885) - is each part about to be shown, its level, its number and its words, character for character
    the same part read the second way from the publisher's answer to this request? Says where the first difference
    is, and says no more than it compared."""
    try:
        second = second_reading(xml_text)
    except PublisherRefused:
        second = None
    diff = None
    if second is None:
        diff = "the publisher's answer could not be read a second time"
    elif len(second) != len(parts):
        diff = (f"the publisher's answer has {len(second)} numbered part(s) and {len(parts)} are about to be shown")
    else:
        for i, (a, b) in enumerate(zip(parts, second)):
            if (a.get("level"), " ".join(str(a.get("number") or "").split())) != (b["level"], b["number"]):
                diff = f"part {i + 1} of {len(parts)} has another level or number than the publisher's"
                break
            got = strict([a.get("text") or ""], b["text"])
            if not got["matches"]:
                diff = (f"part {i + 1} of {len(parts)} leaves out words the publisher's answer has in that part"
                        if got["first_difference"].startswith("the publisher's answer has words after") else
                        got["first_difference"].replace("part 1 of 1", f"part {i + 1} of {len(parts)}"))
                break
            if b.get("words_after_its_parts"):
                diff = (f"part {i + 1} of {len(parts)} has words after its own numbered sub-parts, which the text "
                        f"about to be shown would put before them")
                break
    ok = diff is None
    return {"checked": True, "matches": ok, "first_difference": diff,
            "basis": ("an automated check by this platform: each part shown, its number and its words, was compared "
                      "character for character with the same part read a second time from the publisher's answer to "
                      "this request, by a separate reading of that answer's raw text (its mark-up taken away and its "
                      "whitespace made single spaces, as the shown words are; a table is set aside, as this answer "
                      "says when there is one), and " + ("matches" if ok else f"DOES NOT MATCH ({diff})")
                      + ". It checks the copy, not the law")}


def touches(section: str, provisions: str) -> bool:
    """Does the publisher's description of what an amendment touches include this section? A single section
    is matched exactly (7 is not 70 and not 7A). A range is read by its whole-number ends, and a lettered
    section inside a numeric range counts as inside, which errs toward warning the reader. W1160: an Order's
    articles (art.) and regulations' own regulations (reg.) are read the same way; the list was read for "s." alone,
    so for an Order's article it said NONE was listed where the publisher lists changes."""
    sec = str(section)
    lead = int(re.match(r"\d+", sec).group(0))
    for m in re.finditer(r"(?:ss?|\barts?|\bregs?)\.\s*(\d+[A-Z]*)(?:\([^)]*\))*(?:\s*[-–]\s*(\d+[A-Z]*))?",
                         str(provisions or "")):
        first, last = m.group(1), m.group(2)
        if last is None:
            if first == sec:
                return True
            continue
        if int(re.match(r"\d+", first).group(0)) <= lead <= int(re.match(r"\d+", last).group(0)):
            return True
    return False


def parse(xml_text: str, section: str) -> Dict[str, Any]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        raise PublisherRefused("the publisher's answer could not be read as a provision", 200) from None
    groups = list(root.iter(_L + "P1group"))
    if len(groups) != 1:
        raise PublisherRefused(f"the publisher returned {len(groups)} provisions where one was asked for", 200)
    g = groups[0]
    title = g.find(_L + "Title")
    parts = _lines(g)
    if not any(p["text"] for p in parts):
        raise PublisherRefused("the publisher returned a provision with no words in it", 200)
    whole = shown_text(parts)
    listed = [{k: e.attrib.get(k) for k in ("Type", "AffectedProvisions", "AffectingClass", "AffectingYear",
                                           "AffectingNumber")}
              for e in root.iter(_M + "UnappliedEffect")
              if touches(section, e.attrib.get("AffectedProvisions") or "")]
    across = sum(1 for _ in root.iter(_M + "UnappliedEffect"))
    has_table = any(True for _ in g.iter("{http://www.w3.org/1999/xhtml}table")) or any(True for _ in g.iter(_L + "Tabular"))
    return {
        "act": root.findtext(".//" + _DC + "title"),
        "heading": ("".join(title.itertext()).strip() if title is not None else None),
        "section": str(section),
        "parts": parts,
        "sha256": hashlib.sha256(whole.encode("utf-8")).hexdigest(),
        "version_dated": root.attrib.get("RestrictStartDate"),
        "extent": root.attrib.get("RestrictExtent"),
        "changes_not_yet_applied_to_this_provision": listed,
        "changes_not_yet_applied_count": len(listed),
        "changes_not_yet_applied_across_the_act": across,
        "changes_basis": ("the publisher's own list of amendments it has not yet written into this text. "
                          + ("NONE is listed for this provision." if not listed else
                             f"{len(listed)} listed for this provision: the text may not be the law as it now stands.")),
        **({"not_shown": "this provision contains a table, which this page does not show; read it at the publisher"}
           if has_table else {}),
    }


async def provision(kind: str, year: Any, number: Any, section: Any, version: Any = None,
                    part: str = "section") -> Dict[str, Any]:
    """Fetch one provision now. One request, to the publisher's own host, on a person's action. W1157: `version`, a
    date written YYYY-MM-DD, asks for the provision as it stood on that date - the publisher's own version for it."""
    url = address(kind, year, number, section, part)            # W1160 - a section, an article or a regulation
    if version is not None:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(version)):
            raise NotAnAddress("a version is a date, written YYYY-MM-DD")
        url = f"{url}/{version}"
    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True,
                                     headers={"User-Agent": "Workstation (one provision on a person's request)"}) as c:
            r = await c.get(url + "/data.xml")
    except httpx.HTTPError as e:
        raise PublisherRefused(f"the publisher could not be reached ({type(e).__name__})") from None
    if r.url.host not in _HOSTS:                       # a redirect must stay on the publisher's own host
        raise PublisherRefused("the request was sent somewhere other than the publisher", r.status_code)
    if r.status_code == 404:
        raise PublisherRefused("the publisher has no such provision", 404)
    if r.status_code != 200:
        raise PublisherRefused("the publisher did not return the provision", r.status_code)
    out = parse(r.text, str(section))
    #  W1722 (FU-1885) - the parts about to be shown against the same answer read a second way; the sha256 is a record
    out["fidelity"] = verbatim(out["parts"], r.text)
    if not out["fidelity"]["matches"]:
        raise PublisherRefused("the text about to be shown is not the publisher's text read a second time ("
                               + out["fidelity"]["first_difference"] + "), so none of it is shown", 200)
    return {**out, "publisher": PUBLISHER, "address": url, "licence": LICENCE,
            "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "stored": False, "composed": False, "what_this_is": WHAT_THIS_IS}
