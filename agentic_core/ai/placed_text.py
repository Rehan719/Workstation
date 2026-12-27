"""G181 (FU-2943) - A TEXT IS NOT PRESUMED SAFE BECAUSE NO LIST KNEW IT.

The screens of ai/data_class.py name what stays on the platform (religion, a child, care and health, the person's own
case). A list of words is never whole: a reviewer wrote 75 made-up texts about somebody's health or childhood without
reading the lists, and 52 were not recognised (measured 2026-12-26). So for a call to an outside model the question is
turned round: not_placed(texts) says why a text is NOT one the platform can place as ordinary, and such a text stays.
A text is placed only where
  - no word of it speaks of people ("I", "my", "she", "we", "they", a mother, a neighbour, someone, nobody);
  - no word of it is a care word that also has an ordinary sense (bleeding, a symptom, pain);
  - every word of it is on the platform's list of ordinary words (agentic_core/ordinary_words.json, read as the name
    screen reads it) or is a word the platform's own prompts use. A name, another language, a rare word, a word for an
    illness and a typing slip are on neither, so each of them keeps the text here.
The platform's own fixed prompt lines are read past, letter for letter (own_sentences.json); a person's words are not.
data_class.domain_class reads it after its own screens, and the two places an outside model's client is built read it
once more over the whole prompt that would leave (data_class.preflight, sends=).

WHAT IT KEEPS IN THAT IS ORDINARY (said, not hidden): any text in the first person ("I want to open a
bakery", "we sell garden furniture"); a customer's, a firm's or most towns' names; a brand; most technical words; every language but English. Such a
text is served by the platform's own model or its floor; nothing is refused.
Review 1 (2026-12-27) added what no list can read and what identifies by a number: a word spelled out letter by letter, with
a figure in a letter's place or in codes, and the shapes of the platform's privacy screen (contribute.personal_shapes).
W3544 added bank details (bank_named) and one person among those the writer works with (theirs_named), the two kinds the
second blind measurement let past (FU-9751). Not caught: letters given as plain numbers, an account number with no word for it. Its blind measurement: 8 of 100 private
texts past the rule, 50 of 100 ordinary ones kept in (docs/DEPLOYMENT.md).
WHAT IT CANNOT CATCH: a sad thing said wholly in ordinary words that names nobody and stands on no list ("the lump came
back", "caught using at work again"). The names of 16 large UK cities, and a name that is also a
word (Rose, Mark, Bill), are on the list of ordinary words and keep nothing in. "You", "your", "our" and "their" are business words here and keep nothing in. On the
builder's own made-up sample, written after the rule and read once on 2026-12-26, 15 of 40 such plain statements got past
(38 of 40 past the lists alone; integration_tests/g181_words.py): this rule narrows what may leave and clears nothing.

vocabulary_named(texts) is the other half: the terms of kept_vocabulary.json, by category, from WordNet (its source,
licence and date are in the file), read by data_class.care_health_named for every caller, not for a model alone."""
from __future__ import annotations

import functools
import json
import pathlib
import re
import unicodedata
from typing import Any, Dict, List, Optional

VOCABULARY_FILE = pathlib.Path(__file__).resolve().parent / "kept_vocabulary.json"
OWN_FILE = pathlib.Path(__file__).resolve().parent / "own_sentences.json"
OWN: Any = None                                         # read once, at first use
OWN_NAMED: Any = None                                   # the platform's own lines that name care, a child or religion
PLAN_LINES: Any = ()
UNREAD = "a text the list of care and health words could not be read for"

#  people, by a word for them. Parent, child, baby, patient and youth
#  are not here: the children's and the care screens read them, with the ordinary phrases they stand in
_KIN = (r"mothers?|mums?|mummy|moms?|fathers?|dads?|daddy|sisters?|brothers?|sons?|daughters?|aunt(?:ie|y)?s?|uncles?|nans?|gran(?:ny|nies|dad|ma|pa)?s?"
        r"|grand(?:mothers?|fathers?|sons?|daughters?|child(?:ren)?|parents?)|cousins?|nephews?|nieces?|siblings?|husbands?|wife|wives|spouses?"
        r"|widow(?:er)?s?|girlfriends?|boyfriends?|fianc[e]{1,2}s?|step(?:mother|father|son|daughter|brother|sister|mum|dad)s?")
_PERSON = re.compile(
    r"(?<![\w.])(?:i(?!\.\s?[a-z]\b)|im|ive|me|my|mine|myself|he|she|him|his|hers?|himself|herself|we|us|they|them|someone|somebody|nobody|everyone|everybody"
    rf"|{_KIN}|man|men|woman|women|boys?|girls?|lad|lass|lady|ladies|friends?|neighbou?rs?|colleagues?|lodgers?|housemates?|flatmates?)(?!\w)")
#  a child spoken of by what happened (from G165's patterns): "adopted at four", "a minor was in the room"
_A_CHILD = re.compile(r"\b(?:adopted|orphaned|fostered) (?:at|aged)\b|\ba minor (?:was|is|who|aged|under)\b")
#  an id a program made: eight or more hex figures with two digits or more among them, after a short mark
_ID = re.compile(r"\b(?=[a-z]*\d[a-z]*\d)[a-z]{0,3}\d*[0-9a-f]{8,64}\b", re.I)
#  a word with figures inside it that is no plain reference (w1242, 10am, iso9001)
_REFERENCE = re.compile(r"[a-z]{0,3}\d+[a-z]{0,3}")
_WORDLIKE = re.compile(r"[^\W_]+")
#  G181 review 1 - a word spelled out one letter at a time ("h e r p e s", "c-a-n-c-e-r"), read as no word by every screen
_SPELLED = re.compile(r"(?<![^\W_])[a-z](?:[ .\-_*/]{1,3}[a-z]){3,}(?![^\W_])")
#  letters written as codes: an HTML entity's number, or three or more percent-coded letters in a row
_CODED = re.compile(r"&#(?:x[0-9a-f]{2,6}|\d{2,7});|(?:%[4-7][0-9a-f]){3}|(?:\\(?:u00|x)[4-7][0-9a-f]){3}", re.I)
#  a figure in a letter's place inside a word (h1v, s0n, k1ll); w1242, 10am and b2b are plain references
_FIGURE_LETTER = re.compile(r"[a-z]+[013457]{1,2}(?!s$)[a-z]+")        # y11s is a plural, w1753r a number
#  a cut-off word is where a clip ended: a prompt holds a few, and a text full of them is no clip
CUT_OFF_MOST = 20
#  a line of ours is a whole line, or a heading: a shorter one could stand in a person's text, and an empty one would split it
OWN_SHORTEST, OWN_HEADING_SHORTEST = 30, 8


@functools.lru_cache(maxsize=1)
def _vocabulary() -> Dict[str, Any]:
    d = json.loads(VOCABULARY_FILE.read_text(encoding="utf-8"))
    terms = {t: c for c, lines in d["terms"].items() for ln in lines for t in ln.split("; ") if t}
    platform = frozenset(w for ln in d["platform"] for w in ln.split("; ") if w)
    doubtful = frozenset(w for ln in d["doubtful"] for w in ln.split("; ") if w)
    if len(terms) < 2000 or len(d["terms"]) < 10 or not platform or not doubtful:       # a torn file is unread, never a short list
        raise ValueError("the list is not whole")
    return {"terms": terms, "platform": platform, "doubtful": doubtful, "longest": max(len(t.split()) for t in terms)}


def _long_enough(lines: Any) -> None:
    if any(len(x.strip()) < (OWN_HEADING_SHORTEST if x.startswith("## ") else OWN_SHORTEST) for x in lines):
        raise ValueError("a line of the platform's own is too short to be read past")           # the text is kept


def _own_named() -> Any:
    """The platform's fixed prompt lines that themselves name care, a child or religion ("## Clinical / Practical
    Application ..."): read past by rest_of alone, never by not_placed, so such a line in a person's text is no way out."""
    global OWN_NAMED
    if OWN_NAMED is None:
        lines = json.loads(OWN_FILE.read_text(encoding="utf-8"))["named"]
        _long_enough(lines)
        OWN_NAMED = tuple(sorted(lines, key=len, reverse=True))
    return OWN_NAMED


def _own() -> Any:
    global OWN
    if OWN is None:
        from agentic_core.ai.quran_arabic_gate import INSTRUCTION       # the platform's own rule, added to prompts
        lines = {INSTRUCTION, *json.loads(OWN_FILE.read_text(encoding="utf-8"))["sentences"]}
        _long_enough(lines)
        #  as recall relabels an earlier prompt's opening (gateway._augment)
        lines |= {re.sub(r"\b(?:You are|As)\s+(?:the|a|an)\b", "[recalled role]", x) for x in lines}
        OWN = tuple(sorted(lines, key=len, reverse=True))
    return OWN


def plan_lines_are_ours(lines: List[str]) -> None:
    """The build plan's open items as the CEO chat quotes them (the tree's own register, never a person's words); the last list stands."""
    global PLAN_LINES
    PLAN_LINES = tuple(sorted((x for x in lines if len(x) >= 20), key=len, reverse=True))


def _without_ours(text: str) -> str:
    """The text with the platform's own fixed lines read past (scripts/own_sentences.py gathers them): what is left is the rest."""
    for line in (*_own(), *PLAN_LINES):
        if line in text:
            text = text.replace(line, " . ")
        #  a line of ours cut short, as recall clips an earlier prompt: its first 40 characters or more, and no letter that is not ours
        elif len(line) > 40 and line[:40] in text:
            at = text.index(line[:40])
            n = next((i for i in range(40, len(line)) if text[at + i:at + i + 1] != line[i]), len(line))
            text = text[:at] + " . " + text[at + n:]
    return _ID.sub(" ", text)


def rest_of(text: Any) -> str:
    """The text with the platform's own fixed lines read past, for the named screens (data_class._named_in_the_rest181)."""
    said = str(text if text is not None else "")
    for line in _own_named():
        said = said.replace(line, " . ")
    return _without_ours(said)


def _form(text: Any) -> str:
    from agentic_core.ai.data_class import kept_text_form
    return kept_text_form(str(text).replace("\u2019", "'").replace("\u02bc", "'"))


def _parts(texts: Any) -> List[str]:
    return [str(p) for t in texts for p in (t if isinstance(t, (list, tuple)) else [t]) if p is not None]


def _stems(w: str) -> List[str]:
    """The word and the plain forms it may be an inflection of (raped, rape; bullied, bully; transplants, transplant)."""
    out = [w]
    for end, put in (("'s", ""), ("s", ""), ("es", ""), ("ies", "y"), ("ed", ""), ("d", ""), ("ied", "y"), ("ing", ""), ("ing", "e")):
        if w.endswith(end) and len(w) - len(end) + len(put) >= 4:
            out.append(w[:-len(end)] + put)
    if re.search(r"([b-df-hj-np-tv-z])\1(?:ed|ing)$", w):
        out.append(re.sub(r"(.)\1(?:ed|ing)$", r"\1", w))
    return out


def vocabulary_named(texts: Any) -> str:
    """The first term of the published vocabulary any of the texts names, as folded, or "" for none (not a clearance).
    A vocabulary that cannot be read names every text (kept, never cleared)."""
    try:
        v = _vocabulary()
    except Exception:                                   # noqa: BLE001 - not read is not known to be clear
        return UNREAD
    terms = v["terms"]
    for p in _parts(texts):
        words = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)*", re.sub(r"\bmiscarriages? of justice\b|\bthe great depression\b", " . ", _form(p)))
        for n in range(len(words)):
            for size in range(1, v["longest"] + 1):
                if n + size > len(words):
                    break
                head = " ".join(words[n:n + size - 1])
                for last in _stems(words[n + size - 1]):
                    t = f"{head} {last}" if head else last
                    if t in terms:
                        return " ".join(words[n:n + size])
    return ""


#  FU-9751's measurement (2026-12-27) let two kinds past the rule, and both are read here since (W3544). They are this
#  platform's own rule for a text an outside model would be sent; the platform's privacy screen (contribute) is not changed.
#  1. BANK DETAILS, in the usual ways of writing them. A sort code's shape is also a date's, so a bare one is read as a sort
#  code only where it can be no date, or stands with an account number or with the words for either.
BANK_KEPT = "holds bank details or a payment card number, which stay on the platform even when a request is ticked"
_NUM = r"(?:zero|oh|nought|one|two|three|four|five|six|seven|eight|nine|double|triple)"
_ACCOUNT_WORD = r"(?:\baccounts?|\bacct?s?|\ba/c)\b\.?"
_FILL = r"(?:[\s:=#.,()'\"*-]|\b(?:no|nos|num|number|numbers|is|are|was|details?|the|and|its?|of|for|with|ending|ends|in|to|my|our|your|their)\b){0,12}"
_NO_DATE = r"(?!(?:19|20)\d\d[ -](?:19|20)\d\d(?!\d)|\d{1,4}-\d{1,2}-\d{1,4}(?![\d-]))"
_DIGITS = _NO_DATE + r"\d(?:[ -]?\d){5,16}(?![\d%]|[,.]\d)"
_BANK = [re.compile(x) for x in (
    #  the words, then the number: figures, or a run of them said in words
    rf"{_ACCOUNT_WORD}{_FILL}(?<![\d£$€]){_DIGITS}(?!\s*(?:pounds|gbp|euros?|dollars|usd|people|users|customers|k\b|m\b))",
    rf"(?:\bsort[ -]?codes?|\bs/c)\b{_FILL}\d\d[ .-]?\d\d[ .-]?\d\d(?!\d)",
    rf"(?:\bsort[ -]?codes?|\b(?:account|acct?|card)\.? (?:number|no\.?))\b{_FILL}{_NUM}(?:[\s,-]+{_NUM}){{3,}}\b",
    rf"{_ACCOUNT_WORD}{_FILL}\b(?:ending|ends)\b{_FILL}\d{{3,4}}\b|\bcards?\b{_FILL}\b(?:ending|ends)\b{_FILL}\d{{4}}\b",
    #  the number, then the words
    rf"(?<![\d£$€.,]){_DIGITS}\W{{0,3}}(?:(?:is|was|as|for|my|our|the|their|h(?:is|er)|a|bank|business)\s+){{0,4}}(?:bank |business |current |savings )?{_ACCOUNT_WORD}(?! manage)",
    r"\b\d\d[ .-]?\d\d[ .-]?\d\d\W{0,3}(?:(?:is|was|as|my|our|the|their|h(?:is|er)|bank)\s+){0,3}sort[ -]?code",
    #  a sort code and an account number side by side, with no word for either
    r"(?<![\d-])\d\d-\d\d-\d\d\W{1,4}\d{4} ?\d{4}(?!\d)", r"(?<!\d)\d{4} ?\d{4}\W{1,4}\d\d-\d\d-\d\d(?![\d-])",
    r"(?<!\d)\d\d \d\d \d\d[ ,;/|]{1,4}\d{8}(?!\d)", r"(?<!\d)\d{6}[ ,;/|]{1,4}\d{8}(?!\d)",
)]
_SORT_SHAPE = re.compile(r"(?<![\d-])(\d\d)-(\d\d)-(\d\d)(?![\d-])")
_CARD_SHAPE = re.compile(r"(?<!\d)(?=(\d{13,19}|\d{4}([ .-]+)\d{4}\2\d{4}\2\d{4}(?:\2\d{3})?|\d{4}[ .-]+\d{6}[ .-]+\d{4,5})(?!\d))")
_CARD_BEGINS = re.compile(r"4|5[0-8]|2[2-7]|3[0-9]|6")
#  each country's IBAN is one length (the published IBAN registry), so its end is known without a mark
_IBAN_LONG = {c: int(n) for n, cs in (
    ("15", "NO"), ("16", "BE"), ("18", "DK FI FO GL NL SD"), ("19", "MK SI"), ("20", "AT BA EE KZ LT LU XK"),
    ("21", "CH HR LI LV"), ("22", "BG BH CR DE GB GE IE ME RS VA"), ("23", "AE GI IL IQ OM SO TL"),
    ("24", "AD CZ ES MD PK RO SA SE SK TN VG"), ("25", "LY PT ST"), ("26", "IS TR"), ("27", "FR GR IT MC MR SM BI DJ"),
    ("28", "AL AZ BY CY DO GT HU LB NI PL SV"), ("29", "BR EG PS QA UA"), ("30", "JO KW MU YE"), ("31", "MT SC"), ("32", "LC"),
    ("33", "RU")) for c in cs.split()}
_IBAN_HEAD = re.compile(r"(?<![^\W_])([a-z]{2})[ -]?\d\d")


def _is_iban(s: str) -> bool:
    return int("".join(str(int(c, 36)) for c in s[4:] + s[:4])) % 97 == 1


def bank_named(text: Any) -> bool:
    """Whether the text holds a sort code, an account number by its words, an IBAN or a payment card number."""
    from agentic_core.api.v200.contribute import _luhn
    f = unicodedata.normalize("NFKC", str(text if text is not None else "")).lower()
    f = re.sub(r"[ \t\r\f\v]+", " ", re.sub(r"[\u2010-\u2015\u2212]", "-", re.sub(r"[\u200b-\u200f\u2060\ufeff\u00ad]", "", f)))
    if any(rx.search(f) for rx in _BANK):
        return True
    for m in _SORT_SHAPE.finditer(f):
        a, b, c = (int(x) for x in m.groups())
        if not (1 <= b <= 12 and (1 <= a <= 31 or 1 <= c <= 31) or 1 <= a <= 12 and 1 <= b <= 31):       # no date in any order
            return True
    for m in _CARD_SHAPE.finditer(f):
        d = re.sub(r"\D", "", m.group(1))
        if _CARD_BEGINS.match(d) and len(set(d)) > 1 and _luhn(d):
            return True
    for m in _IBAN_HEAD.finditer(f):
        want = _IBAN_LONG.get(m.group(1).upper())
        s = re.sub(r"[ -]", "", f[m.start():m.start() + 80])[:want] if want else ""
        if want and len(s) == want and s.isascii() and s.isalnum() and _is_iban(s):
            return True
    return False


#  2. ONE PERSON AMONG THOSE THE WRITER WORKS WITH OR FOR, with a matter of health, conduct, drugs or discipline near it.
#  Neither half keeps a text by itself: "one of our drivers is on the early round" and "a drugs policy for a depot" go.
THEIRS_KEPT = "speaks of one of the people somebody works with, with a matter of health, conduct, drugs or discipline"
_PEOPLE = (r"(?:staff|crew|team|people|personnel|workforce|drivers|pupils|patients|tenants|clients|customers|employees|workers|students|learners|teachers"
           r"|tutors|nurses|carers|doctors|residents|members|volunteers|managers|supervisors|apprentices|trainees|interns|engineers|technicians|cleaners"
           r"|guards|players|contractors|assistants|directors|chefs|cooks|waiters|operators|receptionists|agents|builders|fitters|mechanics|installers"
           r"|electricians|plumbers|pickers|packers|officers|participants|guests|passengers|partners|labourers|cashiers|couriers|riders|pilots|coaches"
           r"|athletes|lecturers|administrators|accountants|lodgers|neighbours|youngsters|teenagers|children|kids|colleagues)")
_ONE_OF = re.compile(
    rf"\b(?:(?:one|another|two|three|a couple|a few) (?:of|from among) (?:our|my|their|your|h(?:is|er)|its|the|these|those) (?:[a-z'-]+ ){{0,3}}?{_PEOPLE}"
    rf"|(?:a|one|another) (?:[a-z-]+ )?member of (?:our|my|their|your) (?:[a-z-]+ ){{0,2}}?(?:staff|crew|team|personnel)"
    rf"|(?:an?|one|another) (?:[a-z-]+ ){{1,2}}of (?:ours|mine|theirs))\b")
_MATTER = re.compile(
    r"\b(?:drugs?|drunk|drinking|drink-driving|alcohol|cannabis|cocaine|over the limit|breathaly[sz]\w*|tested positive|positive test|failed (?:a|the|h(?:is|er)|their) [a-z ]{0,20}test"
    r"|sick|sickness|ill|illness|unwell|health|signed off|off work|absen(?:t|ce|ces)|stress(?:ed)?|anxi\w+|depress\w+|injur\w+|hospital\w*|surgery|medic(?:al|ation|ine)\w*"
    r"|diagnos\w+|pregnan\w+|disab\w+|seizures?|collapsed|fainted|died|dying|treatment|therapy|counselling|self-harm\w*"
    r"|st(?:ole|eals?|ealing|olen)|theft|thefts|fraud|fight(?:ing)?|fought|punched|hit|assault\w*|harass\w*|bull(?:y|ied|ying)|abus\w+|violen\w+|threat\w*|swore|swearing|shouted"
    r"|racist|sexist|misconduct|conduct|behaviour|disciplin\w*|dismiss\w*|sack(?:ed|ing)?|fired|suspen(?:d|ded|sion)|(?:written|final|verbal|formal|first) warning"
    r"|grievance|alleg\w+|accus\w+|caught|arrest\w*|convict\w+|prison|police|criminal|lied|lying|rude|cheat\w*|expel\w*|exclu(?:ded|sion)|truan\w+"
    r"|turned up late|late again|lateness|asleep)\b")
_NEAR = 220


def theirs_named(text: Any) -> bool:
    f = re.sub(r"\s+", " ", _form(text))
    return any(_MATTER.search(f[max(0, m.start() - _NEAR):m.start()] + " . " + f[m.end():m.end() + _NEAR]) for m in _ONE_OF.finditer(f))


def _cut_off(word: str, text: str, platform: Any) -> bool:
    """Whether an unknown word is only an ordinary one cut short where the platform clips a long text into a prompt
    ("Solution Architectu"): the start of a word of ours, at the end of a line (or before "(domain ...)", as the floor writes it) of a text of 400 characters or more.
    A capitalised one of four letters or fewer may be a name and is not read past."""
    from agentic_core import person_names as pn
    low = word.lower()
    if len(text) < 400 or len(low) < 2 or (word != low and len(low) < 5) or not re.search(rf"\b{re.escape(word)}\s*(?:\n|$|\(domain )", text):
        return False
    return any(w.startswith(low) for w in (*pn.ordinary_words(), *platform))


def _unknown(p: str, platform: Any) -> bool:
    from agentic_core import person_names as pn
    names = pn.unknown_names(p, known=platform)
    return len(names) > CUT_OFF_MOST or any(not _cut_off(w, p, platform) for w in names)


def _spelled_out(f: str) -> bool:
    """Whether letters stand one by one as a word is spelled; a run of the alphabet ("options a b c d") is a list."""
    alphabet = "abcdefghijklmnopqrstuvwxyz"
    return any(re.sub(r"[^a-z]", "", m.group(0)) not in alphabet for m in _SPELLED.finditer(f))


def not_placed(texts: Any) -> Optional[str]:
    """Why the platform cannot place the texts as ordinary, in words that repeat none of theirs but a pronoun or a word for
    a relation, or None. A screen that cannot run keeps the text here."""
    try:
        platform, doubtful = _vocabulary()["platform"], _vocabulary()["doubtful"]
        from agentic_core.api.v200.contribute import personal_shapes
        for whole in _parts(texts):
            if bank_named(whole):                       # W3544 - before the privacy screen, so the reason names it
                return BANK_KEPT
            if personal_shapes(whole):                  # the platform's one privacy screen: a phone, card or account shape
                return "holds a contact, card or reference number that can be somebody's"
            if _CODED.search(whole):
                return "holds letters written as codes, which this platform's lists cannot read"
            p = _without_ours(whole)
            f = _form(p)
            m = _PERSON.search(f)
            if m:
                return f"speaks of a person ({m.group(0)})"
            if theirs_named(p):
                return THEIRS_KEPT
            if _A_CHILD.search(f) or any(x in doubtful for w in re.findall(r"[^\W\d_]+", f) for x in _stems(w)):
                return "holds a word that can be about an illness or a child"
            if any(c.isalpha() and ord(c) > 0x24F for c in f):
                return "holds a script this platform's list of ordinary words does not cover"
            #  G181 review 1 - each word once, whole: a pattern that looked for the figure inside a word read a text of
            #  one long word over again from every letter of it
            mixed = [w for w in _WORDLIKE.findall(f) if any(c.isdigit() for c in w)]
            if _spelled_out(f) or any(_FIGURE_LETTER.fullmatch(w) for w in mixed):
                return "holds a word spelled out or written with figures, which this platform's lists cannot read"
            if any(not _REFERENCE.fullmatch(w) for w in mixed) or _unknown(p, platform):
                return ("holds a word that is not on this platform's list of ordinary words, which can be a name, another "
                        "language or an illness")
            #  the folded text too: a word spelled with full-width or marked letters is read as its plain form
            if f != p.lower() and _unknown(f, platform):
                return ("holds a word that is not on this platform's list of ordinary words, which can be a name, another "
                        "language or an illness")
    except Exception as e:                              # noqa: BLE001 - not read is not known to be clear
        return f"could not be read against the list of ordinary words ({type(e).__name__})"
    return None
