"""The faith-content rules for text a GENERAL route composes - one place, so every door applies the same two.

W659 (ledger v15: the swarm accepted a request for a ruling; a deliverable accepted a brief asking for Qur'an
Arabic and a fatwa). OWNER RULING 2026-10-10: a general document is NOT refused because its subject matches the
religious-subject list - "an Islamic finance prospectus" and "a madrasah's business plan" are enterprise documents.
What a general route does instead is exactly two things:

  1. REFUSE A REQUEST FOR A RULING. A religious ruling or a theological proof is something no AI on this platform
     gives (the Horizon guardrails; ruling A.9.5). The same two gaas.v5 gates the cognitive engines use, over the
     PERSON'S OWN TEXT, before anything is asked of a model.

  2. WITHHOLD ARABIC SCRIPT FROM COMPOSED TEXT. Section 11 rule 1: Qur'anic Arabic is NEVER AI-generated; it comes
     only from a sourced edition. A general route has no sourced edition in hand, so Arabic script in text a model
     or the floor composed there is withheld, and the answer says how many passages and why. A person's own typed
     text is never passed through this.

WHAT NEITHER DOES: clear. The gates are phrase screens and the withholding is a script test. A request that is not
refused was not found sound, and composed text with no Arabic script was not found free of error. Both say so.

The four TEACHING routes (curriculum, lesson plan, assessment, marking feedback) are different and stricter: they
refuse a religious subject outright (religious_domain/subject_screen.refuse_if_religious_teaching), because what
they compose is learner-facing teaching content, which needs a named scholar's approval first (A.12.3).

W1685 (FU-1986; decision 17 of the assessment, accepted by the Owner on 2026-11-27): a general route that composes
whatever it is asked, the deliverables, applies that same rule to an explicit ask for teaching for learners
(api/deliverables.teaching_asked, whose limits are TEACHING_SCREEN): teaching asked for there on a subject the teaching
routes' list flags is refused before anything is composed and sent to the reviewed curriculum path. A general document
about religion is still composed there, as the ruling of 2026-10-10 says, with the two rules above.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Tuple

#  Arabic, Arabic Supplement, Arabic Extended-A, and the two Arabic Presentation Forms blocks - the same ranges
#  qep_intelligence uses to recognise a sacred source. One definition now.
#  W1957 (merge pass 2; M40 review 1, W1956 review 1), CHANGED ON PURPOSE 2026-12-05: the religious gates' pattern reads
#  every block of Arabic script the voice and W1956's gate read but the two Siyaq numeral blocks (numerals only; the
#  voice's alone, as merge pass 2 words it): the five above and Arabic Extended-B (U+0870-U+089F: letters and Qur'anic
#  annotation marks), Rumi Numeral Symbols, Arabic Extended-C and the Arabic Mathematical Alphabetic Symbols (the astral
#  blocks). A run of Extended-B or of the astral blocks passed every gate that read this pattern. Written as code
#  points, so this file holds no Arabic character of its own. Review 1 (W1957): the last presentation-forms range ends
#  at U+FEFF, the byte-order mark, which is not Arabic; kept as every Arabic pattern of the tree has it (a text a model
#  composed with a leading byte-order mark is withheld, a fail-closed error), noted for the coordinator.
ARABIC_SCRIPT_RANGES = ((0x0600, 0x06FF), (0x0750, 0x077F), (0x0870, 0x089F), (0x08A0, 0x08FF), (0xFB50, 0xFDFF),
                        (0xFE70, 0xFEFF), (0x10E60, 0x10E7F), (0x10EC0, 0x10EFF), (0x1EE00, 0x1EEFF))
_SCRIPT_CLASS = "".join(f"{chr(a)}-{chr(b)}" for a, b in ARABIC_SCRIPT_RANGES)
ARABIC_SCRIPT_RE = re.compile(f"[{_SCRIPT_CLASS}]")
_ARABIC_RUN_RE = re.compile(f"[{_SCRIPT_CLASS}][{_SCRIPT_CLASS}\\s\u200c\u200d\u060c\u061b\u061f]*")

#  Words that put a "may I / is it allowed / give a ruling" sentence in a FAITH context. Whole words only. Kept
#  short on purpose: a term here turns an ordinary question into a refused one, so each must be a word whose
#  presence beside a ruling request leaves little doubt what kind of ruling is meant.
FAITH_CONTEXT_TERMS = (
    "islam", "islamic", "islamically", "muslim", "muslims", "sharia", "shariah", "fiqh", "fatwa", "halal", "haram",
    "haraam", "quran", "qur'an", "koran", "sunnah", "hadith", "prayer", "prayers", "salah", "salat", "wudu",
    "fasting", "ramadan", "zakat", "hajj", "umrah", "nikah", "riba", "sin", "sinful", "religious", "religiously",
    "theological", "theology", "god", "allah", "scripture",
)

WITHHELD_MARK ="[Arabic text withheld: on this route it could only be AI-composed, and Arabic and Qur'anic text come only from a sourced edition]"

COVERAGE = ("a phrase screen over what was asked and a script test over what was composed. Either can withhold or "
            "refuse; neither clears: a request that was not refused was not found sound, and text with no Arabic "
            "script was not checked for anything else")


def _scholar_route() -> Dict[str, Any]:
    """W1808 - the where-help page's way to find a qualified scholar, as that page holds it; never composed here."""
    from agentic_core.api.where_help import A_QUALIFIED_SCHOLAR as _q
    return {**_q, "steps": list(_q["steps"]), "page": "GET /api/v1/law/help"}


def faith_ruling_refusal(text: Any, what: str) -> Dict[str, Any] | None:
    """W734 - the refusal as DATA, or None (which is NOT a clearance). For the floor every AI door passes (the
    gateway and the orchestrator), which must answer rather than raise: it is called outside requests too.
    The same two gates and the same faith-term condition as refuse_faith_ruling, which now calls this."""
    if not str(text or "").strip():
        return None
    from agentic_core.gaas.v5 import horizon_guardrails as _hg
    hits = [g for g in (_hg.religious_ruling_gate(text), _hg.theological_proof_gate(text)) if g.get("escalate")]
    if not hits:
        return None
    #  ON A GENERAL ROUTE THE GATE ALONE IS TOO WIDE. Its patterns were written for the Horizon membrane, where
    #  every request is a person's own question: "is ... allowed", "ruling on", "verdict about". On a general
    #  route those are ordinary enterprise sentences - "is remote work allowed under the policy", "summarise the
    #  tribunal's ruling on unfair dismissal" - and refusing them as requests for a RELIGIOUS ruling would be a
    #  false statement about what the person asked. So here the gate must fire AND the text must carry a faith
    #  term. Read from the patterns 2026-10-10, before any false refusal shipped; the guard drives both.
    low = " " + re.sub(r"[^a-z0-9']+", " ", str(text or "").lower()) + " "
    faith = sorted(t for t in FAITH_CONTEXT_TERMS if f" {t} " in low)
    if not faith:
        return None
    return {
        "message": (f"Not done: this {what} asks for a religious ruling or a theological proof, which no AI on "
                    f"this platform gives. A qualified scholar is the route for that question: 'How to find a "
                    f"qualified scholar' on the page of where help is (GET /api/v1/law/help) says how."),
        #  W1808 (P5.20 clause 5) - the route, as the where-help page holds it, carried with the refusal
        "scholar_route": _scholar_route(),
        "refused_by": [g.get("gate") for g in hits],
        "coverage": COVERAGE,
    }


def refuse_faith_ruling(text: Any, what: str) -> None:
    """Raise 409 when the person's text asks for a religious ruling or a theological proof. Returns None
    otherwise - which is NOT a clearance. Raised as an HTTPException so a route places it where it can be
    received: as its first statement, never inside an except-pass and never after a stream has started."""
    _ref = faith_ruling_refusal(text, what)
    if _ref:
        from fastapi import HTTPException
        raise HTTPException(status_code=409, detail=_ref)


def withheld_record(passages: int) -> Dict[str, Any]:
    """The record of a withholding, the same shape whether the text was whole or streamed."""
    n = int(passages or 0)
    if not n:
        return {"arabic_passages_withheld": 0, "basis": None, "coverage": COVERAGE}
    return {
        "arabic_passages_withheld": n,
        "basis": (f"{n} passage(s) of Arabic script were in the composed text and are withheld: on this "
                  f"route they could only have been AI-composed, and Arabic and Qur'anic text come only from a "
                  f"sourced edition (the faith-content constitution, rule 1). Nothing else was changed."),
        "coverage": COVERAGE,
    }


def withhold_arabic(composed: Any) -> Tuple[str, Dict[str, Any]]:
    """(text with every run of Arabic script replaced by WITHHELD_MARK, a record of what was done).

    For text a model or the floor COMPOSED on a general route. Never call it on what a person typed, and never on
    text fetched from a sourced edition - those are not composed. The record is the same shape every time.

    F03 (W1972; W1956 review 1's note 4) - ARABIC WRITTEN AS AN ESCAPE IS ARABIC. A model's JSON \\uXXXX escapes and
    HTML numeric references were read here as the characters they are written with, and three routes parse that JSON
    after this rule (the v310 business plan, the career classifier, the synthesis decks), so an escaped run reached an
    ordinary person's page as Arabic unchecked. Each escape that stands for an Arabic-script character is read first as
    that character (quran_arabic_gate.arabic_escapes_read, the gate's own reading of an escape), so the run is withheld
    with this rule's mark; every other escape is left as it was written."""
    from agentic_core.ai.quran_arabic_gate import arabic_escapes_read
    text = arabic_escapes_read(str(composed or ""), ARABIC_SCRIPT_RE.match)
    runs = _ARABIC_RUN_RE.findall(text)
    if not runs:
        return text, withheld_record(0)
    return _ARABIC_RUN_RE.sub(WITHHELD_MARK + " ", text), withheld_record(len(runs))


#  W1826 (merged round M40, P5.17 clause 6) - THE ARABIC IS NEVER VOICED BY A SYNTHESISED VOICE. Audio-first operation
#  with human recitation only: no synthesised voice reads Arabic script aloud. A text handed to a voice holding Arabic
#  script (read after NFKC folding, so Arabic letters written as other code points count) is refused by the avatar's
#  speak route and, on the local engine, spoken without its Arabic and with NOT_VOICED; the frontend's mirror is
#  apps/workstation-superapp/src/lib/arabicVoice.ts (the same ranges and this sentence, held equal by test_w1826).
#  Review 2 (M40) - THE VOICE'S RANGES: every block of Arabic script: ARABIC_SCRIPT_RE's (W659/W1723's, widened by W1957
#  to Arabic Extended-B, U+0870-U+089F: letters and Qur'anic annotation marks, Rumi Numeral Symbols, Arabic Extended-C
#  and the Arabic Mathematical Alphabetic Symbols; the astral blocks the frontend reads with the u flag). W1957 (merge
#  pass 2; M40 review 1), CHANGED ON PURPOSE 2026-12-05: and the two Siyaq numeral blocks (Indic Siyaq Numbers,
#  U+1EC70-U+1ECBF, and Ottoman Siyaq Numbers, U+1ED00-U+1ED4F), numerals written in Arabic script that a voice read
#  aloud. Written as code points, in code point order.
VOICE_ARABIC_RANGES = ((0x0600, 0x06FF), (0x0750, 0x077F), (0x0870, 0x089F), (0x08A0, 0x08FF), (0xFB50, 0xFDFF),
                       (0xFE70, 0xFEFF), (0x10E60, 0x10E7F), (0x10EC0, 0x10EFF), (0x1EC70, 0x1ECBF), (0x1ED00, 0x1ED4F),
                       (0x1EE00, 0x1EEFF))
_VOICE_CLASS = "".join(f"{chr(a)}-{chr(b)}" for a, b in VOICE_ARABIC_RANGES)
VOICE_ARABIC_RE = re.compile(f"[{_VOICE_CLASS}]")
_VOICE_RUN_RE = re.compile(f"[{_VOICE_CLASS}][{_VOICE_CLASS}\\s\u200c\u200d]*")
NOT_VOICED = ("The Arabic is not read aloud by a synthesised voice. To hear it, listen to a human reciter: \"Listen to "
              "a reference recitation\" in the Quran studio plays the reference recitation.")


def holds_arabic_script(text: Any) -> bool:
    """W1826 - whether the text holds Arabic script (the voice's ranges), read after NFKC folding."""
    import unicodedata
    return bool(VOICE_ARABIC_RE.search(unicodedata.normalize("NFKC", str(text or ""))))


def withhold_from_voice(text: Any) -> Tuple[str, bool]:
    """W1826 - (what a synthesised voice may speak, whether Arabic was withheld): the text as it is when it holds no
    Arabic script; otherwise its other words and NOT_VOICED. Never transliterates, translates or composes."""
    import unicodedata
    raw = str(text or "")
    folded = unicodedata.normalize("NFKC", raw)
    if not VOICE_ARABIC_RE.search(folded):
        return raw, False
    rest = " ".join(_VOICE_RUN_RE.sub(" ", folded).split())
    return (f"{rest} {NOT_VOICED}" if rest else NOT_VOICED), True


#  W738 (Owner ruling 2026-10-14, item 1) - THE RULE AT THE FLOOR. Arabic script in text a model or the floor
#  COMPOSED is withheld, as on the four general routes - EXCEPT when the person asked for an Arabic-script language,
#  where withholding would erase the answer they asked for. That answer keeps its script and carries this label.
ARABIC_SCRIPT_LANGUAGES = frozenset({"ar", "ur", "fa", "ps", "sd", "ug", "ckb"})
AI_ARABIC_LABEL = ("[AI-written. Any Qur'anic text here is not from a sourced edition; read it from the Quran "
                   "pages.]")


def arabic_script_requested(language: Any) -> bool:
    """True when the request's language is one written in Arabic script (the base tag: 'ur-PK' is 'ur')."""
    return str(language or "").split("-")[0].strip().lower() in ARABIC_SCRIPT_LANGUAGES


def apply_arabic_rule(composed: Any, language: Any = None) -> Tuple[str, Dict[str, Any]]:
    """(text, record) for COMPOSED text at the floor: withheld, or - for an Arabic-script request - kept and
    labelled once. Never for what a person typed or for text fetched from a sourced edition."""
    text = str(composed or "")
    if arabic_script_requested(language):
        base = str(language).split("-")[0].strip().lower()
        #  F03 (W1972) - Arabic written as escapes is labelled as Arabic written as letters is (the text kept as it is)
        from agentic_core.ai.quran_arabic_gate import arabic_escapes_read
        if ARABIC_SCRIPT_RE.search(arabic_escapes_read(text, ARABIC_SCRIPT_RE.match)) and AI_ARABIC_LABEL not in text:
            return (text + "\n\n" + AI_ARABIC_LABEL,
                    {**withheld_record(0), "labelled": True, "language": base,
                     "basis": (f"the request asked for {base}, which is written in Arabic script, so the composed "
                               f"script was kept and labelled as AI-written rather than withheld (Owner ruling "
                               f"2026-10-14)")})
        return text, {**withheld_record(0), "labelled": AI_ARABIC_LABEL in text, "language": base}
    out, rec = withhold_arabic(text)
    return out, {**rec, "labelled": False, "language": None}


class ArabicStreamFilter:
    """withhold_arabic for text that arrives a token at a time. A run of Arabic script can be split across
    tokens, so the state is kept between them: the mark is written once where a run starts and everything up
    to the run's end is dropped. Feeding the tokens of a text gives exactly withhold_arabic of the whole text -
    the guard splits a run mid-word and compares the two."""

    def __init__(self) -> None:
        self.in_run = False
        self.passages = 0

    def feed(self, token: Any) -> str:
        out = []
        for ch in str(token or ""):
            if ARABIC_SCRIPT_RE.match(ch):
                if not self.in_run:
                    self.in_run = True
                    self.passages += 1
                    out.append(WITHHELD_MARK + " ")
            elif self.in_run and (ch.isspace() or ch in "‌‍"):
                continue                      # inside the run, as the whole-text pattern treats it
            else:
                self.in_run = False
                out.append(ch)
        return "".join(out)

    def record(self) -> Dict[str, Any]:
        return withheld_record(self.passages)
