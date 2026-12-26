"""THE NAME SCREEN: a person's name in a short text, refused by the words around it and by the words it is made of.

One module, three callers (G136a began it in api/v200/contribute.py; G146 made it one screen: FU-3160, FU-3248, FU-3264):
  - the Owner's summary of a professional's answer (ivva/outside_review.summary_problems);
  - a compliance draft of the solicitor's pack (ivva/outside_review.draft_problems);
  - an entity asset's `what` and a record's `note` (api/assets._plain).

person_name_shapes(text, known) reads THE SHAPES AROUND A NAME: a title, a word that says a person acted or spoke, a
possessive, two words alone. unknown_names(text, ...) reads THE WORDS: a word that is not an ordinary word
(ordinary_words.json, its plain inflections included), not a word of the text's own context (`known`: the registers' and
the prepared questions' words) and not declared (`stated`: a maker's or model's own name), in capitals or in lower case,
wherever it stands, is read as a person's or a firm's name. The platform keeps no list of people's names (no tracked
file may hold one), so it keeps a list of ordinary words in its place, and what is on neither side is refused: a typing
slip or a rare word is refused too, and the caller says how to put it.

WHAT NO RULE ABOUT WORDS CAN CATCH (said, not hidden):
  - a name made wholly of ordinary words or of the context's own words, with no title, cue or possessive beside it: a
    first name that is also a month and a surname that is also a colour, typed in lower case, reads as prose. Typed in
    capitals inside a sentence it is caught where the caller gives its context's phrases (`phrases`), and not elsewhere;
  - a single initial; a name inside a word or beside a digit; a made-up or misspelt name that is an ordinary word;
  - a name a person states to be a maker's or a model's (`stated`): the statement is theirs, and is not checked;
  - the one word after a make on MAKES (a model's place).
The Owner's private-marker list (contribute.personal_shapes) still catches the names it lists. So no caller rests on
the words alone (G146 review 2): a compliance draft is included only as the text a reader read whole and pinned
(outside_review.DRAFTS_READ), and an asset's text and the Owner's summary are kept only after the person entering them
states that they name no person (assets.NAMES_FIELD; outside_review.ATTESTATIONS). The statement is theirs.
"""
from __future__ import annotations

import functools
import json
import pathlib
import re
import unicodedata
from typing import Any, Iterable, List, Optional

WORDS_FILE = pathlib.Path(__file__).resolve().parent / "ordinary_words.json"
UNREAD = "the list of ordinary words could not be read whole, so the text could not be screened for a name"

#  G136a - the shapes around a name:
#    (1) a title before a word: Mr, Mrs, Ms, Mx, Dr, Prof, Professor, Sir, Dame, Lord, Lady (any case but "ms", "miss"
#        and "lord"/"lady" in lower case, which are ordinary words or units), the word after it not a small word;
#    (2) a word that says a person did something to a thing or answered ("serviced by", "fitted by", "owned by",
#        "spoke to", "ask for", "named", "called", "contact", ...) before two capitalised words that are not a firm's
#        style (Ltd, Limited, plc, LLP, Inc, Co, Group, Services, ...);
#  and, given `known`, a person's name typed wholly in lower case:
#    (3) one or two words `known` never uses, before a word of speaking (says, advised, confirmed, ...) or after a cue
#        ("spoke to", "per", "from", "according to", "asked", ...), or as the possessive of such a word;
#    (4) exactly two words `known` never uses, neither inflected as English words are (-ed, -ing, -ly, -tion, ...),
#        standing as a clause of their own (between the text's ends or punctuation).
_SMALL = frozenset(("the", "a", "an", "to", "of", "it", "this", "that", "these", "those", "any", "all", "each", "our",
                    "your", "their", "its", "out", "on", "in", "for", "with", "and", "or", "but", "not",
                    "no", "is", "was", "be", "as", "at", "so", "if", "we", "you", "they", "i", "me", "us",
                    "them", "one", "who", "what", "which", "there", "here", "then", "than", "more", "most", "some",
                    "none", "every", "both", "either", "neither", "own", "same", "such", "very", "too", "also", "only",
                    "just", "now", "yet", "still", "again", "further", "by", "from", "per", "via"))
_TITLE = re.compile(r"(?:(?<=[^A-Za-z])|^)(?:(?i:mr|mrs|mx|dr|prof|professor|sir|dame)|Ms|Miss|Lord|Lady)\.?\s+"
                    r"([A-Za-z][A-Za-z'\-]+)")
_FIRM = frozenset(("ltd", "limited", "plc", "llp", "inc", "co", "group", "services", "service", "solicitors",
                   "chambers", "partners", "company", "corporation", "corp", "gmbh", "uk", "store", "stores", "shop"))
_DID = (r"(?:serviced|repaired|fitted|installed|maintained|inspected|cleaned|checked|tested|signed|owned|lent|"
        r"borrowed|given|looked\s+after|cared\s+for|answered|advised|reviewed|written)\s+(?:by|to)|belongs\s+to|"
        r"spoke\s+(?:to|with)|speaking\s+(?:to|with)|ask\s+for|named|according\s+to|emailed|phoned|met\s+with")
_CUE_CAPS = re.compile(r"(?i:\b(?:" + _DID + r"|called|contact))\s+([A-Z][a-z'\-]+)\s+([A-Z][A-Za-z'\-]+)")
#  present-tense and plain past words of speaking only: a passive participle ("caution advised") is ordinary prose
_SPEAK = ("says", "said", "thinks", "thought", "wrote", "writes", "replied", "replies", "agrees", "recommends",
          "suggests", "explains", "believes", "feels", "considers", "warns", "doubts", "tells", "told", "confirms",
          "advises", "answers", "notes", "states")
_WORD = re.compile(r"[A-Za-z][A-Za-z'\-]*|[.,;:!?()\[\]\-\u2013\u2014\n]")
#  G136a review 2 - the cues rule (3) names ("per", "from", "asked") and the ones a summary uses for who answered
#  ("said", "told", "checked with", "consulted", "a call with"): lower-case only (rule (3) needs `known`)
_CUE_ONLY_LOWER = (r"per|from|asked|said|told|consulted|"
                   r"(?:checked|confirmed|agreed|discussed|call|meeting|spoke|talked|met)\s+with")
#  and the professional's kind, which the Owner is asked to write in a name's place, is never read as a name
_KINDS = frozenset(("counsel", "barrister", "barristers", "solicitor", "solicitors", "lawyer", "lawyers",
                    "accountant", "accountants", "adviser", "advisers", "advisor", "advisors", "scholar", "scholars",
                    "regulator", "regulators", "professional", "professionals", "auditor", "auditors"))
_CUE_LOWER = re.compile(r"(?i)\b(?:" + _DID + r"|" + _CUE_ONLY_LOWER + r")\s+([a-z][a-z'\-]+)(?:\s+([a-z][a-z'\-]+))?")
_INFLECTED = re.compile(r"(?:ed|ing|ly|tion|sion|ment|ness|ity|ous|ive|able|ible|ful|less|ise|ize|ance|ence)$")
_POSSESSIVE = re.compile(r"(?i)\b([a-z][a-z\-]+)'s\b")


def person_name_shapes(text: Any, known: Optional[set] = None) -> List[str]:
    """THE NAME SCREEN (G136a; FU-3248, FU-3160): the shapes of a person's name `text` holds, named, never echoed. See
    the rules above and what they cannot catch. `known`, when given, is the set of lower-case words the text's own
    context uses (outside_review: the registers and the prepared questions), which turns on rules (3) and (4)."""
    text = str(text or "")
    found: List[str] = []

    def add(what: str) -> None:
        if what not in found:
            found.append(what)
    for m in _TITLE.finditer(text):
        if m.group(1).lower() not in _SMALL:
            add("a person's name after a title (Mr, Mrs, Dr, ...)")
            break
    for m in _CUE_CAPS.finditer(text):
        if m.group(2).lower() not in _FIRM and m.group(1).lower() not in _SMALL:
            add("a person's name after a word that says a person acted (serviced by, spoke to, named, ...)")
            break
    if known is None:
        return found
    kn = {w.lower() for w in known} | _SMALL | _KINDS

    def unknown(w) -> bool:
        return bool(w) and w.lower() not in kn and w.lower() not in _SPEAK and w.isalpha()
    toks = _WORD.findall(text)
    words = [t for t in toks]
    for n, t in enumerate(words):
        if t.lower() in _SPEAK and t[:1].islower() and n >= 1:
            prev = [w for w in words[max(0, n - 2):n]]
            if prev and unknown(prev[-1]) and prev[-1][:1].islower() and (
                    len(prev) == 1 or not prev[0][:1].isalpha() or unknown(prev[0]) or prev[0].lower() in _SMALL):
                add("a person's name in lower case before a word of speaking (says, advised, ...)")
                break
    for m in _CUE_LOWER.finditer(text):
        a, b = m.group(1), m.group(2)
        if a[:1].islower() and unknown(a) and (b is None or unknown(b) or b.lower() in kn):
            add("a person's name in lower case after a word that says a person acted (spoke to, per, from, ...)")
            break
    for m in _POSSESSIVE.finditer(text):
        if m.group(1)[:1].islower() and unknown(m.group(1)):
            add("a person's name in lower case as a possessive (someone's view)")
            break
    clause: List[str] = []
    for t in words + ["."]:
        if t[:1].isalpha():
            clause.append(t)
            continue
        if len(clause) == 2 and all(w[:1].islower() and unknown(w) and not _INFLECTED.search(w) for w in clause):
            add("two words the registers never use, standing alone in lower case: a name's shape")
        clause = []
    return found


# ── the words (G146) ────────────────────────────────────────────────────────────────────────────────────────────────
class Unread(Exception):
    """The list of ordinary words was not read whole: the caller refuses the text."""


@functools.lru_cache(maxsize=1)
def ordinary_words() -> frozenset:
    try:
        words = frozenset(" ".join(json.loads(WORDS_FILE.read_text(encoding="utf-8"))["words"]).split())
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Unread(f"{UNREAD} ({e.__class__.__name__})") from None
    if len(words) < 5000:                            # a torn file refuses, and never reads as a short list
        raise Unread(UNREAD)
    return words


#  common makers of the things a business lists, each a firm's name anyone reads on the thing itself. A maker not here is
#  no less a maker: the person states it (assets' make_or_model)
MAKES = frozenset("""acer adobe aeg apple asus audi bmw bosch brother canon citroen dell dewalt dyson epson fiat ford
    fujitsu hitachi honda hotpoint hp husqvarna hyundai ikea indesit jcb karcher kawasaki kenwood kia
    kitchenaid lenovo lg logitech makita mercedes microsoft miele mitsubishi neff nikon nissan nokia panasonic peugeot philips renault ricoh ryobi samsung
    sharp siemens skoda smeg sony stihl suzuki tefal toshiba toyota triumph vaillant vauxhall volkswagen volvo xerox yamaha
    zanussi""".split())
#  three months that are first names too: ordinary beside a day or a year, or after a word of time
_MONTH = re.compile(r"(?i)(?:\d(?:st|nd|rd|th)?\s+|\b(?:in|until|since|last|next|early|late|mid)[\s\-]+)(?:april|june|august)\b"
                    r"|\b(?:april|june|august)\s+\d")
_ANY = re.compile(r"[^\W\d_]+(?:['\u2019][^\W\d_]+)*")
_PERSON_DOES = frozenset(("uses", "used", "has", "had", "owns", "owned", "drives", "keeps", "kept", "took", "takes",
                          "lent", "borrowed", "bought", "needs", "wants", "gave", "found", "left", "broke", "will",
                          "likes", "who", "whose") + _SPEAK)
_SUFFIXES = (("ies", "y"), ("ied", "y"), ("iest", "y"), ("ily", "y"), ("es", ""), ("es", "e"), ("s", ""),
             ("ed", ""), ("ed", "e"), ("d", ""), ("ing", ""), ("ing", "e"), ("est", ""),
             ("ly", ""), ("ness", ""), ("less", ""), ("ful", ""), ("ment", ""), ("able", ""), ("able", "e"))
#  four ordinary words the list leaves out, since no tracked file spells them (W1143: the Owner has stated no pronoun)
_PRONOUNS = frozenset("h" + t for t in ("e", "is", "im", "imself"))
_PREFIXES = ("un", "re", "non", "pre", "over", "under", "mis", "sub", "out")


def _ordinary(w: str, known: frozenset) -> bool:
    """Whether a lower-case word is ordinary: on the list or known, or a plain inflection of a word of four letters or
    more that is. A word in -er is ordinary only by the list itself: that ending makes surnames of trades."""
    words = ordinary_words()
    if w in words or w in known or w in _SMALL or w in _KINDS or w in _SPEAK or w in _FIRM or w in _PRONOUNS:
        return True

    def stem(x: str) -> bool:
        return len(x) >= 4 and (x in words or x in known)
    if any(w.endswith(s) and stem(w[:-len(s)] + r) for s, r in _SUFFIXES):
        return True
    if len(w) > 6 and w[-3:] == "ing" and w[-4] == w[-5] and stem(w[:-4]):          # fitting, planning
        return True
    if len(w) > 5 and w[-2:] == "ed" and w[-3] == w[-4] and stem(w[:-3]):
        return True
    return any(w.startswith(p) and stem(w[len(p):]) for p in _PREFIXES)


def plain_letters(text: Any) -> str:
    """G146 review 1 - the text composed, with what is left of its combining marks and invisible characters taken out,
    so that a word of a script that writes its vowels as marks (Hindi, Tamil, ...) is read as one word, never as single
    letters, and a hidden character splits no word."""
    said = "".join(c for c in unicodedata.normalize("NFC", str(text or ""))
                   if unicodedata.category(c) not in ("Mn", "Mc", "Me", "Cf"))
    return re.sub(r"(?i)\bwi-fi\b", "wifi", said)


def places_of(text: Any, names: Iterable[str]) -> str:
    """G146 review 1 - where the refused words stand ("word 3, word 7"): what a refusal says in their place, so that a
    person can find them and no name is kept in an error or a log."""
    want = {p for n in names for w in [str(n).replace("\u2019", "'")] for p in (w, *w.split("-"))}
    return ", ".join(f"word {n}" for n, m in enumerate(_ANY.finditer(plain_letters(text).replace("\u2019", "'")), 1)
                     if re.sub(r"'s$", "", m.group(0)) in want)


def unknown_names(text: Any, known: Iterable[str] = (), *, stated: Iterable[str] = (), phrases: Optional[str] = None,
                  makes: bool = False) -> List[str]:
    """The words of `text` that read as a person's or a firm's name, as written, each once. `known`: the context's own
    words. `stated`: words a person states are a maker's or a model's. `phrases`: the context's own text; two capitalised
    words inside a sentence that it never holds side by side are then a name's shape, whatever each word is on its own.
    `makes`: read MAKES, and the one word after a make as its model. Raises Unread when the ordinary words are not read."""
    text = plain_letters(text).replace("\u2019", "'")
    phrases = None if phrases is None else plain_letters(phrases)
    kn = frozenset(str(w).lower() for w in known)
    st = frozenset(w.lower() for s in stated for w in _ANY.findall(str(s or "")))
    found: List[str] = []
    before, before_raw, before_end, make_at = "", "", 0, -9
    toks = [m for m in _ANY.finditer(text)]
    months = [m.span() for m in _MONTH.finditer(text)]
    for n, m in enumerate(toks):
        raw = m.group(0)
        w = re.sub(r"'s$", "", raw)
        low, gap = w.lower(), text[before_end:m.start()]
        joined = bool(before) and gap.isspace() and "\n" not in gap
        beside_digit = (text[m.end():m.end() + 1].isdigit() or text[max(0, m.start() - 1):m.start()].isdigit())
        flag = False
        #  a single letter is an initial; in a script written without them (from U+0590 on) it can be a whole name
        if (len(w) == 1 and w < "\u0590") or low in st or beside_digit or (
                low in ("april", "june", "august") and any(a <= m.start() < b for a, b in months)):
            pass
        elif makes and low in MAKES:
            make_at = n
        elif makes and make_at == n - 1 and n and re.fullmatch(r"[\s\-]*", gap):
            pass                                             # the model's place: one word, straight after the make
        elif not _ordinary(low, kn) and not all(_ordinary(p, kn) for p in low.split("'")):
            flag = True
        elif w[0].isupper() and joined and before[0].isupper() and len(before) > 1 and before.lower() not in _SMALL:
            pair_known = phrases is None or re.search(rf"(?<!\w){re.escape(before_raw)}\s+{re.escape(w)}(?!\w)", phrases)
            nxt = toks[n + 1].group(0).lower() if n + 1 < len(toks) else ""
            if (phrases is not None and not pair_known) or (phrases is None and low not in st and before.lower() not in st
                                                            and (nxt in _PERSON_DOES or raw.endswith("'s"))):
                flag = True
                if before not in found:
                    found.append(before)
        if flag and w not in found:
            found.append(w)
        before, before_raw, before_end = w, raw, m.end()
    return found
