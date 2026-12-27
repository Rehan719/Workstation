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
_MIXED = re.compile(r"[^\W_]*\d[^\W_]*")


@functools.lru_cache(maxsize=1)
def _vocabulary() -> Dict[str, Any]:
    d = json.loads(VOCABULARY_FILE.read_text(encoding="utf-8"))
    terms = {t: c for c, lines in d["terms"].items() for ln in lines for t in ln.split("; ") if t}
    platform = frozenset(w for ln in d["platform"] for w in ln.split("; ") if w)
    doubtful = frozenset(w for ln in d["doubtful"] for w in ln.split("; ") if w)
    if len(terms) < 2000 or len(d["terms"]) < 10 or not platform or not doubtful:       # a torn file is unread, never a short list
        raise ValueError("the list is not whole")
    return {"terms": terms, "platform": platform, "doubtful": doubtful, "longest": max(len(t.split()) for t in terms)}


def _own() -> Any:
    global OWN
    if OWN is None:
        from agentic_core.ai.quran_arabic_gate import INSTRUCTION       # the platform's own rule, added to prompts
        lines = {INSTRUCTION, *json.loads(OWN_FILE.read_text(encoding="utf-8"))["sentences"]}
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
    return any(not _cut_off(w, p, platform) for w in pn.unknown_names(p, known=platform))


def not_placed(texts: Any) -> Optional[str]:
    """Why the platform cannot place the texts as ordinary, in words that repeat none of theirs but a pronoun or a word for
    a relation, or None. A screen that cannot run keeps the text here."""
    try:
        platform, doubtful = _vocabulary()["platform"], _vocabulary()["doubtful"]
        for p in map(_without_ours, _parts(texts)):
            f = _form(p)
            m = _PERSON.search(f)
            if m:
                return f"speaks of a person ({m.group(0)})"
            if _A_CHILD.search(f) or any(x in doubtful for w in re.findall(r"[^\W\d_]+", f) for x in _stems(w)):
                return "holds a word that can be about an illness or a child"
            if any(c.isalpha() and ord(c) > 0x24F for c in f):
                return "holds a script this platform's list of ordinary words does not cover"
            if any(not _REFERENCE.fullmatch(w) for w in _MIXED.findall(f)) or _unknown(p, platform):
                return ("holds a word that is not on this platform's list of ordinary words, which can be a name, another "
                        "language or an illness")
            #  the folded text too: a word spelled with full-width or marked letters is read as its plain form
            if f != p.lower() and _unknown(f, platform):
                return ("holds a word that is not on this platform's list of ordinary words, which can be a name, another "
                        "language or an illness")
    except Exception as e:                              # noqa: BLE001 - not read is not known to be clear
        return f"could not be read against the list of ordinary words ({type(e).__name__})"
    return None
