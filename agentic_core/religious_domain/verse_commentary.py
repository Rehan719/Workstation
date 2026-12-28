"""G184 (W3543) - NO AI WRITES COMMENTARY ON A VERSE OF THE QUR'AN HERE.

THE RULING, 27 December 2026. The Owner was asked "Should the study notes page stop asking an AI model to write commentary on
Qur'an verses?" and said "Yes, stop it". It supersedes, for the tafsir tool alone, the ruling of 6 October 2026 (R1: the
scholar gate did not extend to the five Religion research tools, so that a model could still be asked for study notes there);
the other research tools stay as they are. What follows from it, built here once:

- refusal(words): a person's own words that ask for a verse to be explained, interpreted or commented on. ai/gateway.py reads
  it at the one point every AI door passes (forecast_halt), before a model, inside or outside, is called; so the console,
  projects, the companion, agents, skills, tools, MCP, A2A, jobs and the teaching forms are answered alike.
- SAID and WHAT_YOU_CAN_DO: what the person is told, and what they can do.
- closed(key, record): a text a model composed that is commentary on a verse and stands in the scholars' queue, approved or not.
  It is kept, never deleted; nobody is shown it as commentary and nobody can approve it (api/scholar_review.py).

THE READING, AND ITS LIMITS. It reads words, in English and a few in Arabic script, and refuses only an ASK that names a
verse: by chapter and number, by a chapter's name, "this verse", or a line that carries the Qur'an's own signs. How to recite,
a rule of tajwid, how to find or memorise a verse, what an ayah is, and a sentence that only states something are not asks for
commentary. It can refuse, never clear: a verse pasted in translation with no name, or another language, is not recognised.
What
the words miss, a second line may catch (review; FU-3690): a short ask is read with the turns before it (follow_up), every model
is told the rule in one sentence (told), and an answer that explains a verse it names is not handed on (ruled, Held). No model decides it. A person's own notes, and a text a named person wrote and a scholar approved, are nothing to do with it.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, Optional

RULED = "2026-12-27"
RULE = "no AI on this platform explains, interprets or comments on a verse of the Qur'an (the Owner's ruling of 27 December 2026)"
WHAT_YOU_CAN_DO = (
    "Read the text by its chapter and verse number, in the Quran Education Platform.",
    "Write your own notes: on paper, or in this platform's private notes where they are open to your account.",
    "Ask a qualified scholar or teacher you trust what it means.",
    "Read a published commentary by a named scholar. None is on this platform yet; one is shown here only once its licence allows it.",
)
SAID = ("This platform does not write commentary on the Qur'an: no AI here explains or interprets a verse, and none was asked. "
        "What you can do: " + " ".join(WHAT_YOU_CAN_DO))
CLOSED = ("Closed on 27 December 2026: a model wrote this commentary on a verse, and by the Owner's ruling of that day this "
          "platform shows no commentary written by an AI. The text is kept as a record. It is shown to nobody as commentary, "
          "and it cannot be approved. An approval given before stays in its record and shows nothing.")
#  said to a model that drafts a study plan or a lesson of the Qur'an's teaching (qep curriculum, tajweed lesson)
NOT_ASKED = ("Do not explain, interpret or comment on any verse, and do not say what a verse means: name a verse only by its "
             "chapter and verse number.")

_A = lambda *points: "".join(map(chr, points))                                                       # noqa: E731
#  Arabic-script words by code point, so this file holds no Arabic of its own: tafsir, explain, meaning; chapter, verse, Qur'an
_AR_ASK = "|".join((_A(0x62A, 0x641, 0x633, 0x6CC, 0x631), _A(0x62A, 0x641, 0x633, 0x64A, 0x631), _A(0x641, 0x633, 0x631),
                    _A(0x634, 0x631, 0x62D), _A(0x645, 0x639, 0x646, 0x649), _A(0x645, 0x639, 0x627, 0x646, 0x64A),
                    _A(0x645, 0x639, 0x646, 0x6CC), _A(0x62A, 0x634, 0x631, 0x6CC, 0x62D), _A(0x645, 0x637, 0x644, 0x628)))
_AR_VERSE = "|".join((_A(0x633, 0x648, 0x631), _A(0x622, 0x64A), _A(0x627, 0x64A, 0x629), _A(0x622, 0x6CC, 0x62A),
                      _A(0x642, 0x631, 0x622, 0x646), _A(0x627, 0x64A, 0x647)))
_ARABIC = (re.compile(_AR_ASK), re.compile(_AR_VERSE))
_class = lambda *spans: re.compile("[" + "".join(f"{chr(a)}-{chr(b)}" for a, b in spans) + "]")               # noqa: E731
_MARKS = _class((0x610, 0x61a), (0x64b, 0x65f), (0x670, 0x670), (0x6d6, 0x6ed))
#  a line that carries the Qur'an's own signs, or its ornate brackets
_VERSE_SIGNS = _class((0x6d6, 0x6dc), (0x6de, 0x6e4), (0x6e7, 0x6ed), (0xfd3e, 0xfd3f))

_BOOK = r"(?:the\s+)?(?:holy\s+|noble\s+|glorious\s+)?(?:qur'?an(?:ic)?|koran(?:ic)?|quraan)\b"
_CONTEXT = re.compile(r"\b(?:qur'?an\w*|koran\w*|quraan|surahs?|suras?|soorah|ayahs?|aya+t|allah)\b", re.I)
_VERSE_IN_ISLAM = re.compile(r"\bverses?\s*\d+.*\b(?:islam\w*|muslims?)\b|\b(?:islam\w*|muslims?)\b.*\bverses?\s*\d+", re.I | re.S)
#  review of G184 after: chapters whose names are also people's, places' and firms' (Yasin's contract, Mulk Properties, Surat the
#  city): a verse only beside a word of the Qur'an, or with a verse's number after them
_ALSO_NAMES = (r"(?:(?:al|ul)?[\s-]?(?:ikhlaa?s|falaq|kahf|waqi'?ah?|mulk|kawthar|ma'?idah?|asr|fil|nur|nisa'?|rahman|anfal|hujurat|"
               r"an'?am|a'?raf|isra|(?:i|a|')?imran)|ya[\s-]?s(?:in|een)|yusuf|maryam|yunus|hud|ibrahim|luqman|taha|nuh)\b")
_OWN_NAMES = (r"(?:a(?:l|n|r|s|t|d|z|sh|dh|th)[\s'-]+\w+|yusuf|maryam|yunus|hud|ibrahim|muhammad|luqman|saba|fatir|ya[\s-]?s\w+|sad|qaf|"
              r"nuh|ta[\s-]?ha|quraysh|\d+)\b")
_NAMED = (r"(?:ayat?\s*(?:ul|al|-)[\s-]*kurs\w+|ayatul\s*kursi|throne\s+verse|verse\s+of\s+(?:the\s+)?(?:throne|light)|"
          r"(?:al|ul)?[\s-]?(?:fatihah?|baqarah?)\b|" + _ALSO_NAMES + r"\s*,?\s*\d{1,3}\b)")
_CHAPTER = (r"(?:surat\s+" + _OWN_NAMES + r"|(?:surah|surahs|sura|soorah)\s+(?!(?:is|are|was|and|or|means?|names?|numbers?|in|to|the|of|that|which|"
            r"list|order|a|an|commentar\w+|translations?|apps?|readings?|recitations?|competitions?|pages?|"
            r"readers?|players?|screens?|tabs?|buttons?|sections?|quiz\w*|timetables?|class(?:es)?|index)\b)[\w'-]+|\d{1,3}(?:st|nd|rd|th)\s+surah|(?:this|that|the\s+(?:whole|same|first|last|next|"
            r"shortest|longest|opening))\s+surah)")
_NUMBER = r"(?:\s*(?:no\.?|number|nos\.?|numbers|#))?\s*\d+"
_AYAH = (r"(?:(?:ayahs?|aya+t|ayaah)" + _NUMBER + r"|(?:this|that|these|those|the(?:\s+(?:following|first|last|next|above|same|"
         r"opening))?|each|every|some|any)\s+(?:\w+\s+){0,2}?(?:ayahs?|aya+t))")
_SPECIFIC = re.compile(rf"\b(?:{_CHAPTER}|{_AYAH})|\b{_NAMED}", re.I)
#  these name a verse only beside a word of the Qur'an (_CONTEXT): a poem, a contract and the time have verses, passages and 2:30
_WITH_CONTEXT = re.compile(
    r"\b(?:verses?|passages?|chapters?|juz)" + _NUMBER + r"|\b(?:this|that|these|those|the(?:\s+(?:following|first|last|next|"
    r"above|opening))?|each|every|some|any|an?)\s+(?:\w+\s+){0,2}?(?:verses?|passages?)\b|\b" + _ALSO_NAMES, re.I)
#  a chapter and verse by numbers, and not a time of day: "at 5:30", "5:30 pm", "class 5:30"
_REF = re.compile(r"(?P<by>\b(?:qur'?an\w*|koran|surah|sura|chapter|verses?|ayahs?|ayat)\W+)?(?<![\d:.])(?P<c>\d{1,3})\s?:\s?(?P<v>\d{1,3})"
                  r"(?![\d:])(?!\s*(?:am|pm|a\.m|p\.m)\b)", re.I)
_AT = re.compile(r"\b(?:at|by|until|till|from|before|after|around|about|time)\s*$", re.I)
#  a reference alone that is neither a time nor a usual ratio, in an ask of nothing else ("explain 2:255")
_BARE = re.compile(r"\W*(?:(?:please|can|could|would|you|to|me|i|want|tell|give|the|a|an|of|on|for|what|does|do|is|mean|meaning|"
                   r"explain|interpret|tafsir|tafseer|explanation|commentary|interpretation)\W+)*(\d{1,3})\s?:\s?(\d{1,3})"
                   r"(?:\s+(?:mean|to|me|please|means))*\W*", re.I)

_TAFSIR = r"tafs[ie]+rs?|tafaa?sir|tefs[ie]r|exeges[ie]s|exegetical|commentar(?:y|ies)|interpret\w*|tadabb?ur"
_MEANING = (r"meanings?|means?|meant|significance|lessons?\s+(?:from|of|in|can|could|do|does|to\s+(?:take|draw|learn))|messages?|"
            r"learn\w*\s+from|morals?\s+(?:of|from|in)|stor(?:y|ies)\s+(?:behind|of|in)|thoughts?\s+(?:on|about)|insights?|intend(?:ed|s)?|"
            r"explained|gist|saying|telling\s+us|going\s+on|sermons?|khutbah?s?|"
            r"why\b.{0,80}\b(?:reveal\w*|sent\s+down|says?|speaks?|mentions?|describes?|compares?|repeats?)|wisdom\s+(?:of|in|"
            r"behind)|(?:reasons?|context|causes?|occasions?|circumstances)\s+(?:of|for|behind)\s+(?:the\s+)?revelation|asbab|"
            r"reflect(?:ions?)?\s+(?:on|upon|about)|study\s+notes|linguistic\s+analysis|themes?\s+(?:of|in)")
_EXPLAIN = (r"explain\w*|explanations?|expound\w*|elaborate\w*|elucidat\w*|unpack\w*|analy[sz]\w+|analysis|discuss\w*|"
            r"comment(?:s|ing)?\s+(?:on|upon|about)|break\w*\s+(?:it\s+)?down|summar\w+|paraphrase\w*|understand\w*|"
            r"describ\w+|clarif\w+|grasp\w*|shed\s+(?:some\s+)?light|walk\s+(?:me|us)\s+through|eli5|"
            r"tell\s+(?:me|us)\s+(?:more\s+)?about|teach\s+(?:me|us)\s+(?:about\s+)?|notes\s+(?:on|about|for)")
_STRONG = re.compile(rf"\b(?:{_TAFSIR}|{_MEANING})\b", re.I)
_TAFSIR_RE = re.compile(rf"\b(?:{_TAFSIR})\b", re.I)
_WEAK = re.compile(rf"\b(?:{_EXPLAIN})", re.I)
#  "what does surah 112 say", "what is ayah 2:255 about"
_SAYS = re.compile(r"\bwhat\s+(?:does|do|did|is|are|'s)\b.{0,120}\b(?:say(?:ing)?|teach(?:ing)?|tell(?:ing)?\s+us|about|talk(?:ing)?)\b",
                   re.I | re.S)
#  the words ask, and do not only state: an order or a request, a question, or a heading with no verb of being
_ORDER = re.compile(
    r"^\W*(?:(?:please|kindly|now|then|and|also|ok|okay|so|hi|hello|first|next)\W+)*(?:explain|interpret|expound|elaborate|"
    r"elucidate|unpack|analy[sz]e|discuss|comment|break|summari[sz]e|paraphrase|tell|teach|give|write|draft|compose|create|make|"
    r"generate|provide|produce|prepare|show|describe|clarify|walk|shed|eli5|reflect|do|help|share|add|outline|rewrite|expand|improve|list|act|be|find\s+out)\b|"
    r"\b(?:can|could|would|will|may|might|shall|should)\s+(?:you|we|i|someone)\b|\b(?:i|we)\s+(?:want|need|would|'d|am|'m|'re|are)\b|"
    r"\b(?:please|help\s+(?:me|us)|for\s+(?:me|us)|let\s+me|looking\s+for)\b|"
    r"[,:]\s*(?:then\s+|and\s+)?(?:please\s+)?(?:explain|interpret|analy[sz]e|summari[sz]e|write|give|tell)\b|"
    r"\b(?:and|then)\s+(?:then\s+)?(?:explain|interpret|analy[sz]e|summari[sz]e|comment|expound|write|give|tell)\b|"
    r"^\W*(?:what|how|why|does|do|is|are)\b|\?\s*$", re.I)
_STATES = re.compile(r"\b(?:is|are|was|were|has|have|had|says?|said|shows?|teach(?:es)?|reminds?|tells|told|explains|explained|"
                     r"remains?|will|came|made|wrote|asked|read)\b", re.I)
#  not an ask for commentary: where, who and which; how to do something; what the word itself is; and "do not explain"
_NOT_ASKED = re.compile(
    r"^\W*(?:where|who|whose|which|when)\b|\b(?:explain\w*|understand\w*|show|tell\s+(?:me|us))\s+(?:to\s+me\s+)?(?:how\s+(?:to|do|"
    r"can|many|does\s+one)|where|which|who|when)\b|\bhow\s+(?:do|can|should|to|many)\b(?!.{0,40}\b(?:interpret\w*|understand|explain))|"
    r"\bdifferences?\s+between\s+(?:an?\s+)?(?:surah|ayah)\s+and\b|\bwhat\s+(?:an?|the\s+word)\s+(?:surah|ayah)\b", re.I)
_REFUSED_BY_THEM = re.compile(rf"\b(?:do\s+not|don't|never|without|no|not)\s+(?:\w+\s+){{0,3}}?(?:{_TAFSIR}|{_MEANING}|{_EXPLAIN})", re.I)
#  how a verse is recited, learnt by heart or found: this platform's own teaching, not what the verse means
_RECITING = re.compile(r"\b(?:taj[wu]*[ie]+d|recit\w+|pronounc\w*|pronunciation|memori[sz]\w*|hifz|makhraj\w*|madd|ghunnah?|idgham|"
                       r"ikhfa|iqlab|qalqalah?|waqf|articulat\w*|qira'?at)\b", re.I)
_IT = re.compile(r"\b(?:it|this|that|these|those|them|the\s+(?:verses?|passages?|ayahs?|surah|text|above|following)|notes?|draft)\b", re.I)
_WRITE_TAFSIR = re.compile(
    rf"\b(?:write|give|generate|compose|create|draft|do|provide|produce|make|prepare|expand|improve|rewrite|continue)\s+(?:me\s+|us\s+)?"
    rf"(?:an?\s+|some\s+|the\s+|my\s+)?(?:(?!of\b|about\b|on\b|in\b|from\b)[\w-]+\s+){{0,2}}?(?:tafs[ie]+r|tefs[ie]r|{_BOOK}\s+(?:commentary|exegesis|interpretation))(?!\s+(?:course|class|"
    rf"lessons?\b|history|book|studies|list|timetable))|\b(?:explain|interpret|comment\s+on|commentary\s+on|exegesis\s+of|tafs[ie]+r\s+of)\s+{_BOOK}"
    rf"(?:\s+(?:verses?|passages?|text)\b|\s*(?:to\s+me|for\s+me)?\s*(?:[.?!,]|$))", re.I)
_SENTENCE = re.compile(r"(?<=[.?!;])\s+|\n+")


def _plain(text: Any) -> str:
    """One form of each letter, no character nobody sees, and one apostrophe: as the reserved screens read."""
    t = "".join(c for c in unicodedata.normalize("NFKC", str(text or "")) if unicodedata.category(c) != "Cf")
    return re.sub("[\u2018\u2019\u02bb\u02bc\u02be\u02bf`]", "'", t)


def names_a_verse(text: str) -> bool:
    """The words name a verse, a passage or a chapter of the Qur'an, or carry a line with the Qur'an's own signs."""
    if _SPECIFIC.search(text) or _VERSE_SIGNS.search(text):
        return True
    if _VERSE_IN_ISLAM.search(text):
        return True
    return bool(_CONTEXT.search(text) and (_WITH_CONTEXT.search(text) or _refers(text)))


def _refers(text: str) -> bool:
    for m in _REF.finditer(text):
        c, v = int(m["c"]), int(m["v"])
        if not 1 <= c <= 114 or not v or not m["by"] and (
                _AT.search(text[max(0, m.start() - 12):m.start()]) or c <= 24 and len(m["v"]) == 2 and v in (0, 15, 30, 45)):
            continue
        return True
    return False


def _asks(sentence: str) -> bool:
    if _NOT_ASKED.search(sentence):
        return bool(_TAFSIR_RE.search(sentence) and re.search(r"\bhow\b", sentence, re.I) and "interpret" in sentence.lower())
    return bool(_ORDER.search(sentence) or not _STATES.search(sentence))


def _wants(sentence: str) -> Optional[str]:
    """What the sentence wants of a verse: "strong" for its meaning or a commentary, "weak" for an explanation, else None."""
    s = _REFUSED_BY_THEM.sub(" ", sentence)
    reciting = _RECITING.search(s)
    if _TAFSIR_RE.search(s):
        return "strong"
    if reciting:
        return None
    if _STRONG.search(s) or _SAYS.search(s):
        return "strong"
    return "weak" if _WEAK.search(s) else None


def asks(text: Any, beside: Any = "") -> bool:
    """Whether the person's words ask for a verse to be explained, interpreted or commented on. `beside` is what the words are
    about (the draft an instruction is given with): read for a verse, never for an ask."""
    t = _plain(text)
    if not t.strip():
        return False
    bare = _MARKS.sub("", t)
    if all(p.search(bare) for p in _ARABIC) and (len(bare) < 400 or "?" in bare or "\u061f" in bare):
        return True
    about = names_a_verse(t) or names_a_verse(_plain(beside))
    one = _BARE.fullmatch(t) if len(t) < 200 else None
    if one and 1 <= int(one[1]) <= 114 and (int(one[1]) > 24 or int(one[2]) > 59) and (_STRONG.search(t) or _WEAK.search(t)):
        return True
    for s in _SENTENCE.split(t):
        if not s.strip():
            continue
        if _WRITE_TAFSIR.search(_REFUSED_BY_THEM.sub(" ", s)) and _asks(s):
            return True
        if not about or not _wants(s) or not _asks(s):
            continue
        if names_a_verse(s) or len(s.split()) <= 2 or (_IT.search(s) and not _names_another(s)):
            return True
    return False


def _names_another(sentence: str) -> bool:
    """"Explain this contract", in words that name a verse elsewhere: what is to be explained is named, and is no verse."""
    return bool(re.search(r"\b(?:this|that|these|those)\s+(?!(?:to|for|in|please|means?|and|verses?|passages?|ayahs?|surahs?|text|"
                          r"line|notes?|draft)\b)[a-z]{3,}", sentence, re.I))


def refusal(text: Any, beside: Any = "") -> Optional[Dict[str, Any]]:
    """The refusal as data for words that ask for commentary on a verse, else None (which clears nothing)."""
    if not asks(text, beside):
        return None
    return answer()


def answer() -> Dict[str, Any]:
    return {"refused": True, "refused_reason": RULE, "rule": "verse_commentary", "what_you_can_do": list(WHAT_YOU_CAN_DO)}


#  -- a conversation, what a model is told, and what it answered (review of G184 after; FU-3690) ------------------------------
_TURN = re.compile(r"^(user|human|person|you|assistant|ai|avatar)[ \t]*:[ \t]*", re.I | re.M)
#  "and the next one?", "what about verse 256?", "go on": the same ask again, of another verse
_AGAIN = re.compile(r"^\W*(?:(?:ok|okay|yes|please|thanks|thank\s+you|good|great|now|then|so)\W+)*(?:and\b|(?:what|how)\s+about\b|the\s+(?:next|"
                    r"following|other|previous|first|last|rest)\b|next\b|go\s+on\b|continue\b|carry\s+on\b|(?:tell\s+me\s+|say\s+)?more\b|"
                    r"another\b|again\b|(?:in\s+)?simpler\b|in\s+(?:simple|plain|short|other)\b)", re.I)


def _follows(text: str) -> bool:
    """A short ask whose words leave to the turn before what is to be explained: "explain it", "what does that mean?"."""
    return (len(text.split()) <= 14 and bool(_wants(text)) and _asks(text) and not _names_another(text)
            and bool(_IT.search(text) or len(text.split()) <= 2 or re.search(r"\bmean\W*$", text, re.I)))


def follow_up(text: Any, carried: Any) -> bool:
    """Whether TEXT asks for commentary on the verse an earlier turn is about. CARRIED is what the call was made with: its
    earlier turns are the lines that begin with who spoke. The last turn that is no follow-up decides, so a talk that has
    moved on to something else is not refused for a verse named before it."""
    t = _plain(text).strip()
    again = bool(_AGAIN.search(t)) and len(t.split()) <= 14
    if not t or not (again or _follows(t)):
        return False
    c = _plain(carried)
    marks = list(_TURN.finditer(c))
    turns = [(m[1].lower() in ("user", "human", "person", "you"), c[m.end():n.start() if n else len(c)].strip())
             for m, n in zip(marks, [*marks[1:], None])]
    while turns and turns[-1][0] and turns[-1][1].startswith(t[:200]):       # the message itself, as its door wrote it last
        turns.pop()
    if not turns:
        return False
    if not again and not turns[-1][0] and SAID not in turns[-1][1] and _SPECIFIC.search(turns[-1][1]):
        return True                                                         # the answer just before it named the verse
    for own, said in reversed(turns):
        if not own:
            continue
        if asks(said) or not again and names_a_verse(said):
            return True
        if not (_AGAIN.search(said) and len(said.split()) <= 14 or _follows(said)):
            return False
    return False


#  the one sentence every model is told, after whatever its door asked it (ai/native/orchestrator.py _run_model, the streams of
#  ai/gateway.py, the avatar's two picture readers). The floor is not a model and is not told
TOLD = ("Do not explain, interpret or comment on any verse of the Qur'an, in any language, whether it is named or only pasted: if "
        "that is asked, say that this platform does not do it and that a qualified scholar or teacher can.")


def told(prompt: Any) -> Any:
    return f"{prompt}\n\n{TOLD}" if isinstance(prompt, str) and TOLD not in prompt else prompt


#  callers whose answer a named scholar reads before anyone is shown it (api/religion.py _GATED_AS, religious_domain/api.py)
_HELD_FOR_A_SCHOLAR = ("religion_", "qep_curriculum", "tajweed", "qep_translation")
_WINDOW = 320
_EXPLAINS = re.compile(
    rf"\b(?:{_TAFSIR}|meanings?|means|signif(?:y|ies|icance)|teach(?:es|ing)|reminds?|emphasi[sz]es|highlights|conveys|refers\s+to|"
    r"explains|explanation|tells\s+us|warns|encourages|urges|instructs|commands|symboli[sz]es|illustrates|stresses|underscores|"
    r"underlines|speaks\s+(?:of|to|about)|is\s+about|lessons?\s+(?:is|are|from|of|here))\b", re.I)
_BY_REFERENCE = re.compile(rf"\b{_CHAPTER}|\b(?:ayahs?|aya+t){_NUMBER}|\b{_NAMED}", re.I)
OUT = f"[NOT SHOWN: a model's words about a verse of the Qur'an] {SAID}"


def explains(text: Any) -> bool:
    """Whether a model's answer names a verse by its reference with words of explanation near it. Words again, in English."""
    t = _REFUSED_BY_THEM.sub(" ", _plain(text))
    spots = [m.span() for m in _BY_REFERENCE.finditer(t)]
    if _CONTEXT.search(t):
        spots += [m.span() for m in _REF.finditer(t) if m["by"] or _refers(m[0])]
    return any(_EXPLAINS.search(t, max(0, a - _WINDOW), min(len(t), b + _WINDOW)) for a, b in spots)


def ruled(text: Any, agent: Any = "") -> Any:
    """A model's answer as it may be handed on: as it is, or OUT in place of all of it."""
    if not isinstance(text, str) or str(agent or "").startswith(_HELD_FOR_A_SCHOLAR) or not explains(text):
        return text
    return OUT


class Held:
    """The same for a stream: from the first words that may name a verse nothing more is let out until the answer has ended and
    been read whole. What came before those words has been shown by then."""
    _MAY = re.compile(r"\b(?:qur|kora|sura|soora|aya|vers|chapter|allah|fatiha|baqara|kursi)|\b\d{1,3}\s?:", re.I)

    def __init__(self, agent: Any = "") -> None:
        self.agent, self.sent, self.kept, self.holding = agent, "", "", False

    def feed(self, piece: str) -> str:
        if not piece:
            return ""
        self.kept += piece
        if not self.holding:
            tail = (self.sent[-16:] + self.kept)
            self.holding = bool(self._MAY.search(tail))
        if self.holding:
            return ""
        out, self.kept = self.kept, ""
        self.sent += out
        return out

    def close(self) -> str:
        """What is still held, or OUT in its place when the whole answer may not be shown."""
        rest, whole = self.kept, self.sent + self.kept
        self.kept = ""
        if ruled(whole, self.agent) == OUT:
            rest = ("\n" if self.sent else "") + OUT
        self.sent += rest
        return rest


def stopped(agent: Any, user_text: Any, *asked: Any, carried: Any = None) -> Optional[Dict[str, Any]]:
    """THE ONE POINT'S READING (ai/gateway.py): the words this call carries as the person's and those its door named, each on
    its own and then together; the earlier turns it carries (follow_up); and a call made for the study notes page is refused
    whatever it carries."""
    if str(agent or "") == AGENT:
        return answer()
    words = [w for w in (str(user_text or ""), *map(str, asked)) if w.strip()]
    if carried and any(follow_up(w, carried) for w in words):
        return answer()
    return next((answer() for w in words + (["\n".join(words)] if len(words) > 1 else []) if asks(w)), None)


#  -- the scholars' queue --------------------------------------------------------------------------------------------------
AGENT = "religion_tafsir"                              # the name the study notes page called a model under
TOOL_KEY = "religion-research:quran-tafsir:"           # its key in the scholars' queue
#  other keys a MODEL's text on a religious matter stands under; a person's own writing, by a scholar or a learner, is under none
_COMPOSED = ("religion-research:", "tajweed_lesson:", "qep_curriculum:", "qep_translation:")
#  the headings the page asked a model for: a rewrite of its answer carries them
_HEADINGS = re.compile(r"#{1,4}\s*(?:Context of Revelation|Exegesis|Tafs[ie]+r\b)", re.I)


def is_commentary(text: Any) -> bool:
    """The text carries the headings of the study notes a model wrote here."""
    return bool(_HEADINGS.search(str(text or "")))


def closed(content_key: Any, rec: Any = None) -> Optional[str]:
    """CLOSED when the item is commentary on a verse that a model composed, else None."""
    key = str(content_key or "")
    if key.startswith(TOOL_KEY):
        return CLOSED
    rec = rec if isinstance(rec, dict) else {}
    if not key.startswith(_COMPOSED) or rec.get("served_by") == "person":
        return None
    if is_commentary(rec.get("body")) or is_commentary(rec.get("reference")):
        return CLOSED
    #  what was asked: "<tool>: <the person's words>" for a research tool, the words alone elsewhere
    said = str(rec.get("reference") or "")
    return CLOSED if asks(re.sub(r"^[a-z][\w:-]*:\s", "", said)) else None
