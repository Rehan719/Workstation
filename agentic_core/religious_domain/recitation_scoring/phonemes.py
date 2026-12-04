"""THE PASSAGE'S SOUNDS, DERIVED BY RULE FROM THE VERIFIED TEXT'S BYTES (W1951, P6.16 clause 2).

The text read here is the verse as the platform's text routes fetched and cached it (the verified dataset's edition);
nothing here holds, composes, types or changes Qur'an text. Every letter and mark is named by its code point, never
typed. Before any rule reads the text each character with a compatibility form is folded (NFKC, character by character:
a presentation form reads as its letter; letters and marks are never composed, review 2); the byte-order
mark the source prepends and the signs that carry no sound (the end-of-ayah signs, the rub el hizb and the place of
sajdah) give no sound (a sign standing alone is still a word, as the page counts words); the text itself is unchanged. Everything else these rules do not read refuses the passage whole
rather than being skipped (review 1): a letter of Arabic script (the voice's ranges, composed_text.VOICE_ARABIC_RANGES,
Extended-B included) or any other letter; a mark not in KNOWN_MARKS (a mark that changes a sound, such as the small
high noon, the small high seen or the subscript alef, and any mark outside Arabic, the combining grapheme joiner and
the variation selectors among them); any other format character (a zero-width or bidi control: an invisible character
in a verse is not read past); and any other sign. The small waw and small ya (category Lm) are marks of the letter
before them (madd silah: lengthened, not assessed), and a noon or tanween carrying the small meem of iqlab is said as
a meem (iqlab: not assessed), so a correct iqlab is never heard as a substituted letter.

Review 2 read the edition's own spelling (the cached edition is the Uthmani text as the text source serves it), where
a misread made a correct recitation look wrong: a noon sakinah or tanween before ba is said as a meem however it is
written (the edition writes the tanween of iqlab as tanween and a small meem); a hamza written on a tatweel is a hamza;
a dotless ya carrying a vowel, shaddah or sukun is the consonant ya, and bare after kasra it is a long i; a waw or ya
written only as the seat of a superscript alef is a long a, not a consonant; a letter written bare before a letter
with shaddah (the lam of the article before a sun letter, a noon or tanween merging into the next word, like and near
letters) is not said, and a noon or meem with shaddah that a noon or tanween merged into is idgham with ghunnah (a
meem merged into a meem is idgham shafawi: not assessed); a tanween or noon meeting a word that begins with an
unsounded hamzat al-wasl is joined by a vowel and carries no nasal rule; no rule reaches across a pause sign where the
reciter may stop (as at the verse's end: what happens there depends on the stop, not assessed); a long vowel on a hamza is madd badal (not
assessed), never a natural madd, unless a hamza or sukun after it makes it connected, separated or necessary.

What comes out is a sequence of sound units (a consonant, or a vowel with its expected length in counts) numbered by
the word of the verse they belong to (the verse split on spaces, as the page splits the text it shows), and the
instances of each scoped rule found in it (scope.json). A rule this version does not assess is not an instance: it is
said in the scope's not-assessed list. The rules here are the platform's reading for alignment, waiting for a scholar's
reading of the scope (question 53); they decide nothing about the text.
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from typing import List, Optional

from agentic_core.religious_domain.composed_text import VOICE_ARABIC_RE

#  letters, by code point
HAMZA, ALEF_MADDA, ALEF_HAMZA_A, WAW_HAMZA, ALEF_HAMZA_B, YA_HAMZA = 0x0621, 0x0622, 0x0623, 0x0624, 0x0625, 0x0626
ALEF, TA_MARBUTA, ALEF_WASLA, MAKSURA, WAW, YA = 0x0627, 0x0629, 0x0671, 0x0649, 0x0648, 0x064A
NOON, MEEM, BA, TATWEEL, HEH = 0x0646, 0x0645, 0x0628, 0x0640, 0x0647
CONSONANT = {0x0628: "b", 0x062A: "t", 0x0629: "t", 0x062B: "th", 0x062C: "j", 0x062D: "hh", 0x062E: "kh",
             0x062F: "d", 0x0630: "dh", 0x0631: "r", 0x0632: "z", 0x0633: "s", 0x0634: "sh", 0x0635: "ss",
             0x0636: "dd", 0x0637: "tt", 0x0638: "zz", 0x0639: "ain", 0x063A: "gh", 0x0641: "f", 0x0642: "q",
             0x0643: "k", 0x0644: "l", 0x0645: "m", 0x0646: "n", 0x0647: "h", 0x0648: "w", 0x064A: "y"}
HAMZA_FORMS = {HAMZA, ALEF_HAMZA_A, WAW_HAMZA, ALEF_HAMZA_B, YA_HAMZA}
LETTERS = set(CONSONANT) | HAMZA_FORMS | {ALEF_MADDA, ALEF, ALEF_WASLA, MAKSURA}
#  marks, by code point
FATHA, DAMMA, KASRA, SHADDA, MADDAH = 0x064E, 0x064F, 0x0650, 0x0651, 0x0653
SUKUN = {0x0652, 0x06E1}                               # the sukun, and the Uthmani script's small high head of khah
TAN_A, TAN_U, TAN_I = {0x064B, 0x08F0}, {0x064C, 0x08F1}, {0x064D, 0x08F2}   # tanween, and its open forms
HAMZA_MARKS = {0x0654, 0x0655}
SUP_ALEF, SMALL_WAW, SMALL_YA, SMALL_HIGH_YA = 0x0670, 0x06E5, 0x06E6, 0x06E7
SMALL_LETTERS = {SMALL_WAW, SMALL_YA}                   # category Lm: read as marks of the letter before them
LENGTHENING = {SMALL_WAW, SMALL_YA, SMALL_HIGH_YA}      # madd silah and the elided madd letter: lengthened, not assessed
IQLAB = {0x06E2, 0x06ED}                                # the small high and low meem of iqlab: the nasal said as a meem
NOT_SOUNDED = {0x06DF, 0x06E0}                          # small high rounded and upright rectangular zero
PAUSE_MARKS = set(range(0x06D6, 0x06DC))                # the small high pause signs over a word: no sound
STOP_MARKS = PAUSE_MARKS - {0x06D9}                     # where a reciter may (or must) stop: all but "do not stop"
SIGNS = {0xFEFF, 0x06DD, 0x08E2, 0x06DE, 0x06E9}        # the byte-order mark, end-of-ayah signs, rub el hizb, sajdah
QALQALAH = {0x0642, 0x0637, 0x0628, 0x062C, 0x062F}
IKHFA = {0x062A, 0x062B, 0x062C, 0x062F, 0x0630, 0x0632, 0x0633, 0x0634, 0x0635, 0x0636, 0x0637, 0x0638, 0x0641,
         0x0642, 0x0643}
IDGHAM_WITH_GHUNNAH = {YA, NOON, MEEM, WAW}
KNOWN_MARKS = (set(range(0x064B, 0x0656)) | SUKUN | TAN_A | TAN_U | TAN_I | {SUP_ALEF, SMALL_HIGH_YA} | IQLAB
               | NOT_SOUNDED | PAUSE_MARKS)
VOWELS = ("a", "i", "u")
#  the sound classes an acoustic model is asked about, in a fixed order
CLASSES = tuple(sorted(set(CONSONANT.values()) | {"hamza"})) + VOWELS + ("sil",)


class NotReadable(ValueError):
    """The passage holds a letter the version 1 rules do not read, or no word at all."""


@dataclass
class Unit:
    word: int                      # the verse's word number, 1-based (the text split on spaces)
    cls: str                       # one of CLASSES
    kind: str                      # "c" a consonant, "v" a vowel
    counts: float                  # the expected length in counts (a consonant 1, doubled 2; a vowel 1, a madd its own)
    rule: Optional[str] = None     # the scoped rule this unit is an instance of, if any
    #  W1952: a reading left for the scholar (calibration.FOR_THE_SCHOLAR: never calibrated until it is confirmed), or
    #  calibration.MAY_DROP (a last short vowel where the reciter may stop: not a basis of the count)
    reading: Optional[str] = None


@dataclass
class Passage:
    units: List[Unit]
    words: int                                         # how many words the verse has (pause marks counted, empty)
    from_dataset: bool                                 # True only when read from the platform's cached verse text
    instances: List[int] = field(default_factory=list)  # indexes of units that carry a rule


def clean(text: str) -> str:
    """The text as the rules read it: each character with a compatibility decomposition NFKC-folded on its own (a
    presentation form reads as its letter), nothing composed - whole-text NFKC composed an alef and the madd sign
    after it (the maddah the edition writes on every connected, separated and necessary madd) into the letter alef
    with madda, read as a hamza and a long a (review 2); a format character other than SIGNS (a zero-width or bidi control)
    refuses the passage (review 1). SIGNS stay in the text, so a sign standing alone is still a word, as the page
    counts it; they carry no sound and _clusters passes over them."""
    folded = "".join(unicodedata.normalize("NFKC", ch) if unicodedata.decomposition(ch).startswith("<") else ch
                     for ch in str(text or ""))
    for ch in folded:
        if unicodedata.category(ch) == "Cf" and ord(ch) not in SIGNS:
            raise NotReadable(f"the passage holds an invisible or direction character (U+{ord(ch):04X}) the version 1 "
                              "rules do not read")
    return folded


def _is_mark(ch) -> bool:
    return unicodedata.category(ch) in ("Mn", "Me", "Mc") or ord(ch) in SMALL_LETTERS


def _clusters(token: str):
    """[(letter code point, set of mark code points)] for one word. A tatweel carrying a hamza mark is the hamza's seat
    (the edition writes a hamza on a tatweel: a hamza, with the marks after it, review 2); any other tatweel carries
    its marks to the letter before."""
    out = []
    for k, ch in enumerate(token):
        cp = ord(ch)
        cat = unicodedata.category(ch)
        if cp in SIGNS:
            continue                                   # no sound, and no mark of the letter before it
        if cat in ("Mn", "Me", "Mc") or cp in SMALL_LETTERS:
            if cp not in KNOWN_MARKS and cp not in SMALL_LETTERS:
                raise NotReadable(f"the passage holds a mark (U+{cp:04X}) the version 1 rules do not read")
            if out:
                out[-1][1].add(cp)
            continue
        if cp == TATWEEL:
            j = k + 1
            while j < len(token) and _is_mark(token[j]):
                if ord(token[j]) in HAMZA_MARKS:
                    out.append((HAMZA, set()))         # the marks that follow attach to this hamza
                    break
                j += 1
            continue
        if cp not in LETTERS:
            if VOICE_ARABIC_RE.search(ch) or cat.startswith("L"):
                raise NotReadable(f"the passage holds a letter (U+{cp:04X}) the version 1 rules do not read")
            raise NotReadable(f"the passage holds a sign (U+{cp:04X}) the version 1 rules do not read")
        out.append((cp, set()))
    return out


def _vowel(marks: set) -> Optional[str]:
    if FATHA in marks or marks & TAN_A:
        return "a"
    if DAMMA in marks or marks & TAN_U:
        return "u"
    if KASRA in marks or marks & TAN_I:
        return "i"
    return None


def _tanween(marks: set) -> bool:
    return bool(marks & (TAN_A | TAN_U | TAN_I))


def _sakin(marks: set) -> bool:
    return bool(marks & SUKUN)


def _is_hamza(cp: int, marks: set) -> bool:
    return cp in HAMZA_FORMS or cp == ALEF_MADDA or (cp in (ALEF, WAW, YA, MAKSURA) and bool(marks & HAMZA_MARKS))


def _sounded(cl) -> bool:
    cp, marks = cl
    return not (marks & NOT_SOUNDED) and cp != ALEF_WASLA


def derive(text: str, from_dataset: bool = False) -> Passage:
    """The sound units and rule instances of one verse's text (see the module's words)."""
    tokens = clean(text).split()
    words = [_clusters(t) for t in tokens]
    #  review 2: a word followed by a pause sign where the reciter may stop: what the next word does to its last
    #  letter depends on whether they stop (waqf, not assessed in version 1), so no rule reaches across it
    stops = set()
    for wi, tok in enumerate(tokens):
        if any(ord(ch) in STOP_MARKS for ch in tok):
            k = wi if words[wi] else wi - 1            # a sign standing alone belongs to the word before it
            while k >= 0 and not words[k]:
                k -= 1
            if k >= 0:
                stops.add(k)
    if not any(words):
        raise NotReadable("the passage holds no word these rules read")
    def next_cluster(wi, ci):
        """The letter written right after (wi, ci): in the same word, else the first of the next word that has one."""
        if ci + 1 < len(words[wi]):
            return words[wi][ci + 1]
        if wi in stops:
            return None
        for wj in range(wi + 1, len(words)):
            if words[wj]:
                return words[wj][0]
        return None

    def merges(wi, ci) -> bool:
        """Whether the sound written at (wi, ci) merges into the next letter: that letter carries shaddah (the
        edition's spelling of a complete idgham: the lam of the article before a sun letter, a noon or tanween before
        a letter it merges into, like and near letters), review 2."""
        nxt = next_cluster(wi, ci)
        return nxt is not None and SHADDA in nxt[1]

    units: List[Unit] = []
    pending_madd = []                                  # (unit index, word index, cluster index) of each long vowel
    nasal = []                                         # (unit index, word index, cluster index) of each noon sakinah
    qal = []
    merged_from = None                                 # the letter whose sound merged into the next one (review 2)
    for wi, cls_ in enumerate(words):
        prev_vowel = None
        for ci, (cp, marks) in enumerate(cls_):
            if not _sounded((cp, marks)):
                continue
            w = wi + 1
            if cp == ALEF_MADDA:                       # a hamza and a long a (madd badal: not assessed)
                units.append(Unit(w, "hamza", "c", 1.0))
                units.append(Unit(w, "a", "v", 2.0))
                prev_vowel, merged_from = None, None
                continue
            #  review 2: a dotless ya carrying a vowel, shaddah or sukun is the consonant ya (the edition writes the
            #  ya undotted at a word's end); bare, it is a madd letter after fatha or kasra
            seat = cp == MAKSURA and (_vowel(marks) or SHADDA in marks or _sakin(marks))
            if cp in (ALEF, MAKSURA) and not _is_hamza(cp, marks) and not seat:
                want = "i" if cp == MAKSURA and prev_vowel == "i" else "a"
                if prev_vowel == want and units and units[-1].cls == want and not _tanween_prev(cls_, ci):
                    units[-1].counts = 2.0             # the madd letter lengthens the vowel before it
                    pending_madd.append((len(units) - 1, wi, ci))
                prev_vowel = None
                continue
            if cp in (WAW, YA) and not _is_hamza(cp, marks) and _vowel(marks) is None and SHADDA not in marks \
                    and not _sakin(marks):
                if SUP_ALEF in marks:                  # review 2: a waw or ya written only as the superscript alef's
                    if prev_vowel == "a" and units and units[-1].cls == "a":    # seat: a long a, no consonant
                        units[-1].counts = 2.0
                    else:
                        units.append(Unit(w, "a", "v", 2.0))
                    pending_madd.append((len(units) - 1, wi, ci))
                    prev_vowel = None
                    continue
                want = "u" if cp == WAW else "i"
                if prev_vowel == want and units and units[-1].cls == want:
                    units[-1].counts = 2.0
                    pending_madd.append((len(units) - 1, wi, ci))
                    prev_vowel = None
                    continue
            if not (marks - PAUSE_MARKS) and not _is_hamza(cp, marks) and merges(wi, ci):
                merged_from = cp                       # review 2: written bare before a shaddah, it is not said
                prev_vowel = None
                continue
            #  a consonant
            name = "hamza" if _is_hamza(cp, marks) else "y" if cp == MAKSURA else \
                "m" if cp == NOON and marks & IQLAB else CONSONANT[cp]
            units.append(Unit(w, name, "c", 2.0 if SHADDA in marks else 1.0))
            if SHADDA in marks and cp in (NOON, MEEM):
                #  a noon or tanween merged into it: idgham with ghunnah; a meem merged into a meem: idgham shafawi,
                #  not assessed in version 1 (review 2)
                units[-1].rule = "ghunnah_idgham" if merged_from == NOON else None if merged_from == MEEM \
                    else "ghunnah_shaddah"
                units[-1].counts = 2.0
            merged_from = None
            if cp in QALQALAH and _sakin(marks):
                qal.append((len(units) - 1, wi, ci))
            if cp == NOON and SHADDA not in marks and _vowel(marks) is None and not marks & IQLAB:
                nasal.append((len(units) - 1, wi, ci))
            v = _vowel(marks)
            if v:
                units.append(Unit(w, v, "v", 1.0))
                if _tanween(marks) and merges(wi, len(cls_) - 1):
                    merged_from = NOON                 # review 2: the tanween merges into the next word's letter
                elif _tanween(marks):                  # its next letter is the next word's (an alef or dotless
                    units.append(Unit(w, "n", "c", 1.0))   # ya after it is not said: review 2)
                    nasal.append((len(units) - 1, wi, len(cls_) - 1))
                elif marks & IQLAB:                    # the tanween of iqlab, written as a vowel and a small meem
                    units.append(Unit(w, "m", "c", 1.0))
            if SUP_ALEF in marks:                      # a superscript alef: the vowel before it is long
                if units[-1].kind == "v":
                    units[-1].counts = 2.0
                else:
                    units.append(Unit(w, "a", "v", 2.0))
                pending_madd.append((len(units) - 1, wi, ci))
            elif marks & LENGTHENING:                  # madd silah: lengthened, not assessed in version 1
                if units[-1].kind == "v":
                    units[-1].counts = 2.0
            prev_vowel = units[-1].cls if units[-1].kind == "v" else None

    def next_sounded(wi, ci):
        """(word index, cluster) of the next sounded letter after (wi, ci), across words; None at the verse's end."""
        for k in range(ci + 1, len(words[wi])):
            if _sounded(words[wi][k]):
                return wi, words[wi][k]
        if wi in stops:                                # a possible stop: as at the verse's end (review 2)
            return None
        for wj in range(wi + 1, len(words)):
            for cl in words[wj]:
                if _sounded(cl):
                    return wj, cl
        return None

    def natural(ui):
        """madd_natural, unless the long vowel is a hamza's (madd badal: not assessed in version 1, review 2)."""
        return None if ui and units[ui - 1].kind == "c" and units[ui - 1].cls == "hamza" else "madd_natural"

    for ui, wi, ci in pending_madd:
        nxt = next_sounded(wi, ci)
        if nxt is None:                                # at the verse's end: a stop, not assessed
            continue
        wj, (cp, marks) = nxt
        if wj == wi:
            if _is_hamza(cp, marks):
                units[ui].rule, units[ui].counts = "madd_connected", 4.5
                if ci == 0 and words[wi][0][0] in (YA, HEH) and SUP_ALEF in words[wi][0][1]:
                    units[ui].reading = "joined_vocative"      # W1952: separated in the books; for the scholar
            elif _sakin(marks) or SHADDA in marks:
                units[ui].rule, units[ui].counts = "madd_necessary", 6.0
            else:
                units[ui].rule = natural(ui)
        else:
            if _is_hamza(cp, marks):
                units[ui].rule, units[ui].counts = "madd_separated", 4.5
            elif not _sounded_start(words[wj]):        # the next word begins unsounded: the madd meets a sakin
                units[ui].counts = 1.0
            else:
                units[ui].rule = natural(ui)
    for ui, wi, ci in nasal:
        nxt = next_sounded(wi, ci)
        if nxt is None:
            continue
        wj, (cp, marks) = nxt
        if wj != wi and not _sounded_start(words[wj]):
            continue                                   # review 2: it meets a sakin and is joined by a vowel
        if cp == BA and not _is_hamza(cp, marks):
            units[ui].cls = "m"                        # review 2: iqlab however the edition writes it (not assessed)
            continue
        if cp in IKHFA and not _is_hamza(cp, marks):
            units[ui].rule, units[ui].counts = "ghunnah_ikhfa", 2.0
        elif cp in IDGHAM_WITH_GHUNNAH and wj != wi and not _is_hamza(cp, marks):
            units[ui].rule, units[ui].counts = "ghunnah_idgham", 2.0
            if cp in (YA, WAW) and SHADDA not in marks:
                units[ui].reading = "idgham_no_shaddah"        # W1952: measured on the noon alone; for the scholar
    for ui, wi, ci in qal:
        if next_sounded(wi, ci) is not None:           # a qalqalah letter ending the verse is a stop: not assessed
            units[ui].rule = "qalqalah_sakin"
    #  W1952: the last short vowel of a word where the reciter may stop (a pause sign, the verse's end) may be dropped
    ends = {wi + 1 for wi in stops} | ({units[-1].word} if units else set())
    for w in ends:
        last = [u for u in units if u.word == w]
        if last and last[-1].kind == "v" and last[-1].counts == 1.0 and not last[-1].rule:
            last[-1].reading = "may_drop_at_stop"
    return Passage(units=units, words=len(tokens), from_dataset=bool(from_dataset),
                   instances=[i for i, u in enumerate(units) if u.rule])


def _tanween_prev(cls_, ci) -> bool:
    """Whether the letter before this alef carries tanween (the alef after a fathatan is not sounded)."""
    for k in range(ci - 1, -1, -1):
        if _sounded(cls_[k]):
            return _tanween(cls_[k][1])
    return False


def _sounded_start(word) -> bool:
    return bool(word) and _sounded(word[0])
