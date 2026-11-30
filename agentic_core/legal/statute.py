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
W1970 (F01): words the publisher sets out in a list, a block of text or a block amendment are shown in their place, and
closing words after a part's limbs after the limbs, with the parts they sit in saying so; both readings agree on them,
and the whole text shown is compared with the provision's words read whole, so only what neither reading can show as
words (a numbered list's display-made numbers, a figure, a formula, an image, words outside every part) is refused.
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


#  W1970 (F01) - what holds a part's words, in both readings: a Text, a block amendment's closing AppendText, and,
#  inside a block amendment only, a quoted heading (Title); and the containers whose words are shown in their place and
#  said to be set out so
_NUMBERED = ("P1", "P2", "P3", "P4", "P5")
_WORDS = ("Text", "AppendText")
_SET_OUT_AS = {"UnorderedList": "a list", "OrderedList": "a numbered list", "BlockText": "a block of text",
               "BlockAmendment": "a block amendment (quoted words)"}
#  what neither reading can show as words: a numbered list's numbers are made by the publisher's display, not written
#  in its text, and a figure, a formula or an image is not words; a provision holding one is refused, saying so
_CANNOT_READ = {"OrderedList": "a numbered list whose numbers the publisher's display makes",
                "Figure": "a figure", "Formula": "a formula", "Image": "an image"}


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
    Words are taken from the publisher's nodes and whitespace-normalised; none is added or dropped.
    W1970 (F01): a part's words are every Text (and a block amendment's AppendText and quoted headings) it holds that
    no deeper numbered part holds, in the publisher's order: words in a list, a block of text or a block amendment are
    shown in their place and said to be set out so (`set_out_as`), and words that come after one of the part's own
    numbered sub-parts (closing words after its limbs) are shown after them, as an entry of the part's level with no
    number (`after_its_parts`). A numbered part quoted inside a block amendment is a part too, marked `quoted`. A
    table is set aside, as the provision's answer says."""
    out: List[Dict[str, Any]] = []
    opened: set = set()                        # the parts a numbered sub-part has opened inside, so far
    after: Dict[int, int] = {}                 # a part -> its entry of words after its latest sub-part

    def add(owner, words: str, held: List[str]) -> None:
        if owner is None or not words:
            return                             # words outside every numbered part: verbatim's whole reading refuses
        if owner in opened:
            if owner not in after:
                out.append({"level": out[owner]["level"], "number": "", "text": "", "after_its_parts": True})
                if out[owner].get("quoted"):
                    out[-1]["quoted"] = True
                after[owner] = len(out) - 1
            owner = after[owner]
        out[owner]["text"] = " ".join(x for x in (out[owner]["text"], words) if x)
        for h in held:
            if h not in out[owner].setdefault("set_out_as", []):
                out[owner]["set_out_as"].append(h)

    def walk(el: ET.Element, owner, quoted: bool, held: List[str]) -> None:
        for child in el:
            tag = child.tag.replace(_L, "") if isinstance(child.tag, str) else ""
            if tag in _NUMBERED:
                if owner is not None:
                    opened.add(owner)
                    after.pop(owner, None)
                num = child.find(_L + "Pnumber")
                out.append({"level": int(tag[1]), "number": ("".join(num.itertext()).strip() if num is not None else ""),
                            "text": ""})
                if quoted:
                    out[-1]["quoted"] = True
                walk(child, len(out) - 1, quoted, held)
            elif tag == "Pnumber" or tag == "Tabular" or tag.endswith("}table"):
                continue
            elif tag in _WORDS or (tag == "Title" and quoted):
                add(owner, " ".join("".join(child.itertext()).split()), held)
            elif tag != "Title":
                walk(child, owner, quoted or tag == "BlockAmendment",
                     held + ([_SET_OUT_AS[tag]] if tag in _SET_OUT_AS else []))
    walk(group, None, False, [])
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


def _group_span(s: str):
    """W1970 (F01): the provision's own P1group in the raw answer, from its opening tag to the closing tag that closes
    IT (a block amendment may quote a whole section, with a P1group of its own, inside it): (start, end), or None."""
    opened = re.search(r"<(?:[\w.-]+:)?P1group\b", s)
    if not opened:
        return None
    depth = 0
    for m in _TAG.finditer(s, opened.start()):
        if _local(m.group(2)) != "P1group":
            continue
        if m.group(1) == "/":
            depth -= 1
            if depth == 0:
                return opened.start(), m.end()
        elif m.group(4) != "/":
            depth += 1
    return None


def second_reading(xml_text: str) -> List[Dict[str, Any]]:
    """The provision read a second way, from the raw answer by its tags: each numbered part (P1 to P5) in the order
    its tag opens, its number (its own Pnumber) and its words (every Text or AppendText it holds that no deeper numbered
    part holds, and inside a block amendment a quoted Title, a table set aside). Not through ElementTree, _lines or
    shown_text. W1970 (F01): words that come after one of the part's own numbered sub-parts (closing words after its
    limbs) are read as an entry of the part's level with no number, after those sub-parts (`after_its_parts`), where the
    publisher puts them; words held in a list, a block of text or a block amendment are said to be set out so
    (`set_out_as`), and a part quoted inside a block amendment is marked `quoted`, as the first reading marks them."""
    s = _NOISE.sub("", xml_text)
    span = _group_span(s)
    if span is None:
        raise PublisherRefused("the publisher's answer has no provision to read a second time", 200)
    seg = s[span[0]:span[1]]
    stack: List[str] = []
    owners: List[int] = []                     # the numbered parts open, innermost last (indexes into out)
    out: List[Dict[str, Any]] = []
    texts: Dict[int, List[str]] = {}
    grab = None                                # (what, part, depth, start, set out as) while a Pnumber or words are read
    parents: set = set()                       # the parts a numbered sub-part has opened inside, so far
    after: Dict[int, int] = {}                 # a part -> its entry of words after its latest sub-part
    for m in _TAG.finditer(seg):
        closing, name, selfclosing = m.group(1) == "/", _local(m.group(2)), m.group(4) == "/"
        if not closing:
            if grab is None and name in _NUMBERED:
                if owners:
                    parents.add(owners[-1])
                    after.pop(owners[-1], None)
                out.append({"level": int(name[1]), "number": "", "text": ""})
                if "BlockAmendment" in stack:
                    out[-1]["quoted"] = True
                owners.append(len(out) - 1)
            elif grab is None and (name in ("Pnumber",) + _WORDS or (name == "Title" and "BlockAmendment" in stack)) \
                    and not selfclosing and owners and not any(a in _SET_ASIDE for a in stack):
                if name != "Pnumber" or (stack and stack[-1] in _NUMBERED):
                    held = []
                    for a in stack:
                        if a in _SET_OUT_AS and _SET_OUT_AS[a] not in held:
                            held.append(_SET_OUT_AS[a])
                    grab = (name, owners[-1], len(stack), m.end(), held)
            if not selfclosing:
                stack.append(name)
            elif name in _NUMBERED and grab is None:
                owners.pop()
            continue
        while stack:
            top = stack.pop()
            if grab is not None and len(stack) == grab[2] and top == grab[0]:
                words = plain(seg[grab[3]:m.start()])
                at = grab[1]
                if grab[0] == "Pnumber":
                    out[at]["number"] = words
                elif words:
                    if at in parents:
                        if at not in after:
                            out.append({"level": out[at]["level"], "number": "", "text": "", "after_its_parts": True})
                            if out[at].get("quoted"):
                                out[-1]["quoted"] = True
                            after[at] = len(out) - 1
                        at = after[at]
                    texts.setdefault(at, []).append(words)
                    for h in grab[4]:
                        if h not in out[at].setdefault("set_out_as", []):
                            out[at]["set_out_as"].append(h)
                grab = None
            if top in _NUMBERED and grab is None and owners:
                owners.pop()
            if top == name:
                break
    for i, said in texts.items():
        out[i]["text"] = " ".join(said)
    return out


#  W1970 (F01) - THE WHOLE READING: every tag that starts a new run of words leaves a space; inline mark-up leaves none
_BLOCKS = ("P1group", "P1", "P2", "P3", "P4", "P5", "P1para", "P2para", "P3para", "P4para", "P5para", "Pnumber", "Text",
           "AppendText", "Title", "Para", "ListItem", "UnorderedList", "OrderedList", "BlockText", "BlockAmendment", "P",
           "Pblock", "PsubBlock", "Part", "Chapter", "Number", "Tabular", "table", "Figure", "Formula", "Image")


def whole_words(xml_text: str) -> str:
    """W1970 (F01) - the provision's words read a third way, whole: the raw answer's own P1group with its heading (the
    group's own Title) and any table taken out, made plain (each block tag a space, inline mark-up nothing). Every part
    shown, its number then its words, must be these words in this order with nothing left over, so a word held in a
    shape neither part-by-part reading takes (outside every numbered part, or in an element neither reads) is a
    difference, not a silent omission."""
    s = _NOISE.sub("", xml_text)
    span = _group_span(s)
    if span is None:
        return ""
    seg = s[span[0]:span[1]]
    keep: List[str] = []
    at, stack, cut = 0, [], None               # cut: (the depth whose close ends what is taken out)
    for m in _TAG.finditer(seg):
        closing, name, selfclosing = m.group(1) == "/", _local(m.group(2)), m.group(4) == "/"
        if not closing:
            if cut is None and not selfclosing and (name in _SET_ASIDE or (name == "Title" and stack == ["P1group"])):
                keep.append(seg[at:m.start()])
                cut = len(stack)
            if not selfclosing:
                stack.append(name)
            continue
        while stack:
            top = stack.pop()
            if cut is not None and len(stack) == cut:
                cut, at = None, m.end()
                keep.append(" ")
                break
            if top == name:
                break
    if cut is None:
        keep.append(seg[at:])
    return plain("".join(keep), blocks=_BLOCKS)


def cannot_read(xml_text: str):
    """W1970 (F01) - what in the provision neither reading can show as words (a numbered list's display-made numbers, a
    figure, a formula, an image), by its kind, or None."""
    s = _NOISE.sub("", xml_text)
    span = _group_span(s)
    for m in _TAG.finditer(s[span[0]:span[1]] if span else ""):
        if m.group(1) != "/" and _local(m.group(2)) in _CANNOT_READ:
            return _CANNOT_READ[_local(m.group(2))]
    return None


def verbatim(parts: List[Dict[str, Any]], xml_text: str) -> Dict[str, Any]:
    """W1722 (FU-1885) - is each part about to be shown, its level, its number and its words, character for character
    the same part read the second way from the publisher's answer to this request? Says where the first difference
    is, and says no more than it compared. W1970 (F01): words after a part's own sub-parts are compared where the
    publisher puts them (an entry of their own, after the sub-parts), and then the whole: every part shown, number and
    words, must be the provision's words read whole a third way, in order, with nothing left over; a provision holding
    what neither reading can show as words (`cannot_read`) is refused, saying what it holds."""
    try:
        second = second_reading(xml_text)
    except PublisherRefused:
        second = None
    diff = None
    if second is None:
        diff = "the publisher's answer could not be read a second time"
    elif cannot_read(xml_text):
        diff = f"the provision holds {cannot_read(xml_text)}, which this reading cannot show as words"
    elif len(second) != len(parts):
        diff = (f"the publisher's answer has {len(second)} numbered part(s) and {len(parts)} are about to be shown")
    else:
        for i, (a, b) in enumerate(zip(parts, second)):
            if (a.get("level"), " ".join(str(a.get("number") or "").split())) != (b["level"], b["number"]):
                diff = f"part {i + 1} of {len(parts)} has another level or number than the publisher's"
                break
            if bool(a.get("after_its_parts")) != bool(b.get("after_its_parts")):
                diff = (f"part {i + 1} of {len(parts)} puts words in another place than the publisher's, before or "
                        f"after its own numbered sub-parts")
                break
            got = strict([a.get("text") or ""], b["text"])
            if not got["matches"]:
                diff = (f"part {i + 1} of {len(parts)} leaves out words the publisher's answer has in that part"
                        if got["first_difference"].startswith("the publisher's answer has words after") else
                        got["first_difference"].replace("part 1 of 1", f"part {i + 1} of {len(parts)}"))
                break
        if diff is None:
            lines = [" ".join(x for x in (str(p.get("number") or ""), str(p.get("text") or "")) if x) for p in parts]
            got = strict(lines, whole_words(xml_text))
            where = re.match(r"part (\d+) of (\d+) differs .* at its character (\d+)", got["first_difference"] or "")
            if not got["matches"]:
                diff = (f"read whole, the provision has words that are not where line {where.group(1)} of "
                        f"{where.group(2)} of the text about to be shown puts them (its character {where.group(3)})"
                        if where else "the publisher's provision has words after the last part about to be shown")
    ok = diff is None
    return {"checked": True, "matches": ok, "first_difference": diff,
            "basis": ("an automated check by this platform: each part shown, its number and its words, was compared "
                      "character for character with the same part read a second time from the publisher's answer to "
                      "this request, by a separate reading of that answer's raw text (its mark-up taken away and its "
                      "whitespace made single spaces, as the shown words are; a table is set aside, as this answer "
                      "says when there is one), and the whole text shown with the provision's words read whole, and "
                      + ("matches" if ok else f"DOES NOT MATCH ({diff})")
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
    #  W1970 (F01): a P1group quoted inside a block amendment is the amendment's words, not another provision
    quoted = {id(q) for ba in root.iter(_L + "BlockAmendment") for q in ba.iter(_L + "P1group")}
    groups = [g for g in root.iter(_L + "P1group") if id(g) not in quoted]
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
