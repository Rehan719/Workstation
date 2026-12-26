"""G165 (FU-2943) - ORDINARY PHRASES HOLDING A CARE OR A CHILD WORD, AND PLAIN STATEMENTS OF SOMEBODY'S HEALTH.

ordinary(texts) gives the texts as the two outward screens read them (ai/data_class.py): a phrase of ORDINARY, whole, in
which the word is a computer's, a plant's, a lease's or a building's, is read past ("kill the child process", "a child
theme"). It is read past ONLY where every other word of all the texts sent together is on a short list of plain words
(PLAIN): a word the list does not hold, a figure or a letter of another script leaves the text read as it was before. (A
list of words that speak of somebody was tried first, and "child process: care proceedings on Friday" passed it.) The
screens' own words leave no list, and any other care or child word in the same text is still read. An account and a company
are never read past: this platform keeps children's accounts, and "child companies for rent" is no company structure.

said_of_somebody(texts) is the other way round: it adds. Reading a list of everyday statements of a person's health
showed that some held none of the screens' words ("she is blind in one eye", "her treatment starts on Monday"), so they
could leave the platform. Each is read by the person beside the word, so "deaf to complaints" and "a depressed market"
are not. No list is ever whole: a text that neither reads is not found clear."""
from __future__ import annotations

import re
import unicodedata
from typing import Any, List, Optional

_FAILING = r"(?:failing|faulty|worn|corrupt(?:ed)?|overheating|loose|blocked)"
#  no "valve", "pump" or bare "disk": a heart and a spine have those
_THING = r"(?:hard\s+(?:disk|drive)|server|battery|boiler|router|clutch|gearbox|printer|database)"
ORDINARY = re.compile(
    r"\bchild\s+(?:theme(?!\s+(?:party|park|night|day|room))|process(?:es)?|nodes?|elements?|components?|threads?)\b"
    r"|\bnursery\s+(?:sells|grows|supplies|stocks)\s+(?:[a-z]+\s+){0,3}(?:shrubs?|hedging|hedges|saplings|perennials|bedding\s+plants)\b"
    r"|\byear\s+(?:[1-9]|1[0-3])\s+of\s+(?:the|a|our)\s+(?:lease|loan|licence|warranty|tenancy|franchise|mortgage)\b"
    r"|\bsymptoms\s+of\s+(?:(?:a|an|the)\s+)?" + _FAILING + r"\s+" + _THING + r"\b"
    r"|\bwheelchair\s+(?:ramp|access)\s+(?:dimensions|gradient|width|slope)\b"
    r"|\b(?:dental\s+practice|pharmacy)\s+(?:for\s+sale|premises|unit|lease|shopfront)\b"
    r"|\bcancer\s+of\s+(?:late\s+payment|corruption|bureaucracy|fraud)\b"
    r"|\bby\s+the\s+nhs\s+to\s+(?:its\s+)?suppliers\b"
    r"|\bnurse\s+(?:a|the)\s+budget\b"
    r"|\bprescription\s+for\s+(?:growth(?!\s+hormone)|success)\b", re.I)

_KIN = (r"(?:sons?|daughters?|child|children|baby|mother|mum|father|dad|parents?|wife|husband|partner|sister|brother|uncle|aunt|"
        r"nan|gran\w*|friend|neighbour|colleague|tenant|employee|boss|patient|resident)")
#  every other word of the texts is one of these, or the phrase is read as it was. A word is put here only when it cannot, beside
#  a care or a child word, make the text about somebody ("break", "hit", "contact", "care" and "claim" are not here)
PLAIN = frozenset((
    "a an the and or of for in on to with from by is are it its if when how what which at before into as this that "
    "kill stop start restart fix debug list spawn write build make draft compare create install explain design check set up update "
    "hangs crashes exits runs wordpress website site page web blog css html xml dom json python node linux windows unix java server code "
    "script plugin template kernel memory api app software program command signal exit log render renders tree "
    "parent subsidiary holding group consolidated accounts articles board shares "
    "revenue plan lease rent clause renewal office shop shops warehouse retail entrance doorway building buildings drawing drawings "
    "quote quotes price prices cost costs lower report sector supply chain market industry trade payment terms offered paid invoice "
    "invoices tender contract contracts commercial freehold leasehold fit out unit units sale agent wholesale garden plants our").split())

_NUM = r"(?:\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen)"
_WHO = rf"(?:i|he|she|they|(?:my|our|his|her|their)\s+{_KIN})"
_IS = r"(?:'m|'s|\s+am|\s+is|\s+are|\s+was|\s+were|\s+(?:has|have|had)\s+been)"
_SOMEBODYS = re.compile(
    rf"\b{_WHO}{_IS}\s+(?:(?:now|very|so|quite|partly|almost|registered|clinically|badly)\s+)?"
    r"(?:(?:blind|deaf)\b(?!\s+to\b)|depressed\b(?!\s+(?:prices?|markets?|sales|demand)\b)|(?:paralysed|paralyzed)\b(?!\s+by\s+"
    r"(?:indecision|choice|analysis|debt)\b)|bleeding\b(?!\s+(?:cash|money|customers|users)\b)|(?:suicidal|bedridden|housebound)\b|"
    r"allergic\b(?!\s+to\s+(?:jargon|meetings|change|paperwork|spreadsheets)\b))"
    r"|\b(?:blind|deaf)\s+in\s+(?:one|both|his|her|my|the\s+(?:left|right))\b"
    r"|\bdepressed\s+and\s+so\s+(?:am|is|are)\s+(?:i|he|she|they)\b"
    r"|\bdose\s+of\s+\d+(?:\.\d+)?\s*(?:mg|mcg|ml|units)\b|\b\d+(?:\.\d+)?\s*(?:mg|mcg)\s+(?:(?:once|twice|three\s+times)\s+)?(?:a\s+day|daily|nightly)\b"
    rf"|\bhealth\s+of\s+(?:my|our|his|her|their)\s+{_KIN}\b"
    r"|\b(?:my|his|her)\s+(?:treatment(?!\s+of\b)|overdose|allerg(?:y|ies)|recovery\s+plan|(?:[a-z]+\s+)?(?:cough|rash|fever|migraines?|wound|seizures?))\b"
    r"|\boverdosed?\b|\b(?:bleeding|paralysed|paralyzed|off\s+work|off\s+sick)\s+(?:since|after)\b"
    r"|\b(?:worn|slipped|bulging)\s+dis[ck]s?\b|\bchronic\s+pain\b|\bhiv\b|\babscess(?:es)?\b|\bward\s+sister\b|\b(?:doctor'?s|sick)\s+note\b"
    r"|\b(?:stress|anxiety|grief|my\s+back)\s+(?:has\s+|is\s+)?(?:kept|keeping|keeps)\s+(?:me|him|her|them)\s+off\b"
    r"|\b(?:virus|covid|pregnancy|blood|drugs?)\s+test\s+(?:was|is|came\s+back|has\s+come\s+back)\s+(?:positive|negative|clear)\b", re.I)
_A_CHILDS = re.compile(
    rf"\b(?:adopted|orphaned|fostered)\s+(?:at|aged)\s+(?:birth|{_NUM})\b(?!\s*(?:[:.]\s*\d|o'?\s*clock|a\.?m\b|p\.?m\b|votes?|to\b))"
    r"|\ba\s+minor\s+(?:was|who|aged|under)\b|\b(?:his|her)\s+(?:exam\s+results|school\s+report)\b"
    r"|\bplayground\s+(?:accident|injury|fall|fight)\b", re.I)


def _parts(texts: Any) -> List[str]:
    return [str(p) for t in texts for p in (t if isinstance(t, (list, tuple)) else [t]) if p is not None]


def _plain(text: str) -> str:
    """One form of each letter, nothing unseen, straight apostrophes."""
    t = "".join(c for c in unicodedata.normalize("NFKC", text) if unicodedata.category(c) != "Cf")
    return t.replace("\u2019", "'").replace("\u02bc", "'")


def ordinary(texts: Any) -> List[str]:
    """The texts, each ORDINARY phrase read past where every other word is a PLAIN one; else the texts as they are."""
    parts = _parts(texts)
    if not any(ORDINARY.search(p) for p in parts):
        return parts
    past = [ORDINARY.sub(" - ", p) for p in parts]
    left = re.findall(r"[^\W_]+", _plain(" . ".join(past)).lower())
    return past if all(w in PLAIN for w in left) else parts


def said_of_somebody(texts: Any, child: bool = False) -> Optional[str]:
    """The plain statement of a person's health (or, with child, about a child) any of the texts makes, or None."""
    rx = _A_CHILDS if child else _SOMEBODYS
    m = next((m for m in (rx.search(_plain(p)) for p in _parts(texts)) if m), None)
    return " ".join(m.group(0).split()) if m else None
