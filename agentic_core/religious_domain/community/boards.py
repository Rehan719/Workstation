"""BOARDS (merged round G51: W1914, P6.7 clause 1; FU-2889 and FU-2894's report control). Not a route module:
agentic_core/api/qep_community.py asks it.

P6.7 CLAUSE 1, as written: "boards scoped to a circle, an institution or a platform topic, posts and replies, peer Q&A,
reactions and in-platform sharing, every post reportable to P6.2's named moderators".

1. THE GATE (community.before_hold, then hold H64 here): sign-in, a child's account 403, a reviewer's 403, then
   holds.is_open("H64", u) or the Owner's dated release of H64; 423 HELD otherwise. Nothing is read before it.
2. ONE SCOPE A BOARD: every read and write asks community.role_in for the caller and the post's own board; a post of a
   board the caller is not in is answered as for a post that does not exist (404, the same words).
3. POSTS AND REPLIES are a person's own words, labelled with their role on the board and "not verified" (FU-2897); a
   verse only by passage id. A post is a "post" or a "question" (peer Q&A: replies answer it, and the person who asked
   marks the reply that helped them, said as a peer's answer and never a scholar's ruling).
4. A RULING IS ASKED OF A SCHOLAR: a post or reply that asks for a ruling (RULING's words) is not posted; the answer
   names Ask a Scholar's route, where a rostered scholar answers under their own name. No model answers on a board.
   G70 (FU-2933's read side): besides the fixed list, the phrases a rostered scholar approved at the versioned key
   RULING_LIST_KEY (the review gate's record, its body one phrase a line, its text's hash bound to the decision) are
   read by _ruling. Until such a list is approved, or while it cannot be read, the fixed list alone applies; an
   approved list only adds phrases and never takes one of the fixed list away.
   G150 (FU-2933) - A POST THAT MAY ASK FOR A RULING IN OTHER WORDS WAITS FOR A PERSON. The fixed list is read on the
   text folded too (marks, look-alikes and hidden characters read through), and _unsure reads more things: a
   word for a ruling as other spellings and languages write it (and, G158, a question in a language of Latin letters that
   is not English, which the lists cannot read), a question of what one may or must do beside a word of
   religious practice, and a question in a script the list cannot read. None of these decides that it is a ruling: the
   post is kept and shown to its author alone, a case is opened for a named moderator (moderation.open_word_check),
   and it goes on the board only when that person says so. No model reads it for this. What no list of words settles,
   and is therefore posted: a ruling asked with none of these words ("My teacher says I should stop. Are they right?"), or in
   another language of Latin letters with neither a question mark nor one of a few opening words that names no act of
   worship this list knows (_WORSHIP_ELSEWHERE), or in one whose small words are not listed (_ELSEWHERE) and that is short
   or shares words with English. A post that waits is not given to
   the flag-only assist either (to_the_assist): a person reads it, and no model. A
   scholar's list stays a scholar's: the moderator decides only whether the post may go up, never the question asked.
5. REACTIONS are one of REACTIONS, one of each kind a person per post, given or taken back.
6. SHARING IS IN-PLATFORM ONLY: a post is shared with a person on the platform by their account's name, and only with
   someone who may read its board (anyone else is answered as for no such person); no link, web address or email is
   taken anywhere (community.words).
7. EVERY POST CAN BE REPORTED: KIND is registered in moderation.KINDS (takedown true, the post's author its subject),
   and the report goes to G48's named moderators through POST /api/v1/qep/moderation/reports. The reader asks
   moderation.is_taken_down for every post shown: a post taken down is shown as taken down, its words held back, and
   kept. After an adult's post or reply is written its words are given to the flag-only assist (moderation_assist,
   held H59), which only flags it into a named moderator's queue; a child never posts, and nothing here hides, removes
   or decides.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from agentic_core.religious_domain import community as _c
from agentic_core.religious_domain.community import Refusal

HOLD_ID = "H64"
KIND = "board_post"
POST_KINDS = ("post", "question")
REACTIONS = ("thanks", "agree", "helpful")
TEXT_CAP = 2000
LIST_CAP = 100
RULING = re.compile(r"(?i)\b(?:fatwa|fatwas|fatawa|fatwā|ruling|rulings|halal|haram|halāl|harām|permissible|"
                    r"impermissible|makruh|makrooh|wajib|is it (?:allowed|permitted|forbidden|a sin|sinful))\b")
#  G70 (FU-2933's read side): the scholar-approved list of ruling phrases, at its versioned key in the review gate
RULING_LIST_VERSION = 1
RULING_LIST_KEY = f"board-ruling-phrases:v{RULING_LIST_VERSION}"
RULING_PHRASES_MOST = 500
#  G150 (FU-2933) - words that MAY ask for a ruling (this round's, from no published list; no scholar has reviewed them).
#  Read over the text folded (subject_screen._words): lower case, marks dropped, every other sign a space.
_RULING_WORD = re.compile(
    r"\b(?:haraam|halaal|hallal|hukm|hukum|hukam|ahkam|ja'?iz|jaa'?iz|jaez|caiz|najaiz|na ja'?iz|mubah|mustahabb?|"
    r"mandub|makrooh?|mekruh|vacip|waajib|fard|fardh|farz|fardhu|gunah|gunaah|bid'?ah?|fetva|fatwah|"
    r"shari'?ah? compliant|(?:allowed|permitted|forbidden|lawful) in islam|sinful|a sin|sinning|against islam|"
    r"(?:ok|okay|fine|wrong|bad|acceptable|allowed|permitted|forbidden) (?:in islam|for (?:a )?muslims?)|"
    r"h ?a ?r ?a ?m|h ?a ?l ?a ?l|f ?a ?t ?w ?a)\b")
#  what is asked of nothing but a rule, whatever the practice beside it
_IS_IT_ALLOWED = re.compile(
    r"\b(?:am i (?:allowed|permitted|supposed|obliged|required)|are (?:we|women|men|children|muslims) (?:allowed|permitted|"
    r"supposed|obliged|required)|do (?:i|we) (?:have|need) to|is it (?:ok|okay|fine|alright|all right|wrong|bad|acceptable|"
    r"valid|required|compulsory|obligatory|lawful|necessary|recommended|disliked)|is (?:my|our|this|that|the) "
    r"[a-z' ]{0,40}?(?:valid|accepted|broken|void|counted|invalid|lawful|obligatory|compulsory)|does (?:it|this|that|"
    r"[a-z]+ing [a-z' ]{0,30}?) ?(?:break|breaks|count|invalidate)|do(?:es)? (?:my|our|her|hi\w) [a-z' ]{0,30}?count|"
    r"(?:do|must|should|can|may) i make (?:it|them) up|are we divorced|what does islam say|what is islam's (?:view|position))\b")
_PRACTICE = re.compile(
    r"\b(?:pray|prays|prayed|prayers?|praying|salah|salat|namaz|fasts?|fasted|fasting|sawm|ramadh?an|iftar|suhoor|wudh?u|"
    r"ablution|ghusl|tayammum|(?:zakat|zakah)|sadaq(?:a|ah)|hajj|umrah|qurbani|udhiya|quran|qur'an|mushaf|hijab|niqab|period|"
    r"menstruat\w*|marry|marriage|nikah|divorce|talaq|iddah|interest|riba|mortgage|insurance|music|alcohol|wine|pork|"
    r"gelatine?|meat|slaughter\w*|dogs?|tattoos?|gambling|lottery|inheritance|islam|islamic|muslims?|allah|god|prophet|"
    r"mosque|masjid|imam|janazah|funeral|grave|dua|du'a|dhikr|sunnah|qada|kaffarah)\b")
#  "can I", "may I", "should I" are ordinary too ("Can we recite the Quran together on Sunday?"), so they are read only
#  beside an act a ruling is asked about, and a word such as Quran, mosque or Islam is not one
_MAY_I = re.compile(r"\b(?:can|may|could|should|must) (?:i|we|you|one|a (?:muslim|woman|man|person|child)|women|men)\b")
_ACT = re.compile(
    r"\b(?:pray|salah|salat|namaz|(?:i|we|you|one|muslim|women|woman|men|man|person|child|still|also|not|and|or|to|a|my|her|hi\w) fast"
    r"(?! (?:forward|food|train|lane|track|pace|reader|way|version))|fasting|wudh?u|ablution|ghusl|tayammum|(?:zakat|zakah)|"
    r"qurbani|hijab|niqab|(?:my|her|a|on) period|menstruat\w*|marry|nikah|divorce|talaq|iddah|(?:pay|take|charge|earn|"
    r"receive|accept) interest|interest on|riba|mortgage|insurance|alcohol|wine|pork|gelatine?|eat [a-z ]{0,20}?meat|"
    r"tattoos?|gambl(?:e|ing)|lottery|inherit|inheritance|janazah|qada|kaffarah)\b")
#  G165 (FU-2933) - a prayer called by its own name, and what is done or left undone about an act of worship. Read only
#  where the same post asks (_ASKS), and what is asked is not when or where to meet, so "Can we meet after Maghrib?" is not
#  one. This round's words, reviewed by no scholar; like the lists above they say only that a person reads it first
_PRAYER = r"(?:prayers?|fajr|fajar|subh|dhuhr|zuhr|zohar|asr|maghrib|isha|jumu'?a?h?|jummah|tara(?:wih|weeh)|witr|tahajjud)"
_LEFT_UNDONE = re.compile(
    r"\b(?:miss|missed|missing|skip|skipped|skipping|combine|combined|combining|shorten|shortened|shortening|delay|delayed|"
    rf"delaying|leave|left|leaving|repeat|make up|made up|pray|prayed|offer) (?:my |the |our |a |an |all |any |both |two |some )*{_PRAYER}\b"
    r"|\b(?:broke|broken|missed|skipped|made up|make up) (?:my |the |our |a |an |some |two |three |those )*(?:fasts?|fasting days?)\b"
    r"|\b(?:swore|broke) (?:an? |my )?(?:oath|vow)\b")
_ASKS = re.compile(r"\b(?:can|may|could|should|must|do|does|did|am|is|are|have|has|will|would|what if|what (?:happens|counts|now)|"
                   r"what (?:do|should|must) (?:i|we)|how (?:do|should|many|much)) (?:i|we|you|one|it|this|that|there|if|s?h[e]|they|days?|"
                   r"times?|do|a (?:person|woman|man|child|traveller))\b")
#  G150's review - the words of a lesson, a class or an errand about one, taken out before the question is read, so "Is it
#  okay to arrive late to the Quran class?" is not one; an act named beside them is still read
_ERRAND = re.compile(
    r"\b(?:quran|qur'an|mosque|masjid|islamic|islam|inheritance|zakat|zakah|hajj|umrah|wudh?u|salah|salat|prayer|fasting) "
    r"(?:chapter|lessons?|class|classes|classroom|homework|worksheet|quiz|slides|video|course|timetable|times)\b"
    r"|\bbring(?:ing)? (?:my |our |a |your |own )*(?:prayer mats?|quran|qur'an|mushaf)\b"
    r"|\binsurance (?:form|forms|papers|certificate|details|number|documents?)\b"
    r"|\bhelp (?:me|us) with the word '?[a-z]+\b|\bhow (?:do|would) (?:i|you|we) (?:say|spell|pronounce) '?[a-z]+\b")
#  greetings in Arabic letters, and the words that ask for a ruling in them (Arabic and Urdu; Cyrillic and Bengali for
#  the two commonest), with or without a question mark; "the Sacred Mosque", "House" and "month" are names
_GREETING = re.compile("\u0627?\u0644?\u0633\u0644\u0627\u0645|\u0648?\u0639\u0644\u064a\u0643\u0645|\u0648\u0631\u062d\u0645\u0629 \u0627\u0644\u0644\u0647|\u0648\u0628\u0631\u0643\u0627\u062a\u0647|\u0643\u064a\u0641 (?:\u062d\u0627\u0644\u0643\u0645|\u062d\u0627\u0644\u0643|\u0627\u0644\u062d\u0627\u0644)")
_SACRED = re.compile("(?:\u0627\u0644\u0645\u0633\u062c\u062f|\u0627\u0644\u0628\u064a\u062a|\u0627\u0644\u0634\u0647\u0631) \u0627\u0644\u062d\u0631\u0627\u0645")
_SCRIPT_WORD = re.compile(
    "\u064a\u062c\u0648\u0632|\u062d\u0631\u0627\u0645|\u062d\u0644\u0627\u0644|\u0645\u0643\u0631\u0648\u0647|\u0641\u062a\u0648\u0649|\u062c\u0627\u0626\u0632|\u0645\u0627 \u062d\u0643\u0645|(?<!\\w)\u0647\u0644(?!\\w)|"
    "\u0445\u0430\u0440\u0430\u043c|\u0445\u0430\u043b\u044f\u043b|\u09b9\u09be\u09b0\u09be\u09ae|\u09b9\u09be\u09b2\u09be\u09b2")
#  G158 (FU-2933) - A QUESTION IN ANOTHER LANGUAGE OF LATIN LETTERS (French, Spanish, Turkish, Malay): the lists above are
#  English and common transliterations, so such a question was posted unread. A question of four words or more in which
#  almost no word is one of the commonest English words waits for a person. It guesses no language and reads no meaning.
#  Review 1: a question of any length that holds the small words of such languages (_ELSEWHERE) waits too, for "on", "in",
#  "was" and "is" are theirs as well as English's, and hid it; a mixed post waits when two of them stand in it.
_ENGLISH = frozenset((
    "a about after again all also am an and any anyone are as ask at be because been before best better book but by can "
    "class come could day did do does done each easy eid else every everyone find first for free from get give go going "
    "good got group had has have hello help here hi how i if in into is it its join just know last learn "
    "lesson let like listen look make many may me meet more most much my need new next no not now of on one online or "
    "other our out over page part people please read say see should show so some someone start still such take teacher "
    "tell than thank thanks that the their them then there these they thing think this time to today together tomorrow "
    "too try up us use very want was way we week welcome well were what when where which who whose why will with work "
    "would year yes you your brother brothers sister sisters monday tuesday wednesday thursday friday saturday sunday "
    "morning afternoon evening tonight favourite wanted revision").split())
#  words of _ENGLISH that these languages write too, so they do not show that a question is English
_SHARED = frozenset("on in is was will so no me as an am all do come day we us use may be at first".split())
_ELSEWHERE = frozenset((
    "je tu il nous vous peut peux puis est sont les des une pour avec dans sans que qui quand mon mes ou permis interdit "
    "interdite puedo puede podemos es esta los las una para por con sin como cuando el del sobre necesito quiero si se rezar pecado permitido "
    "ich wenn und der das ein eine mit ist nicht kann darf muss auf beim oder wir verboten erlaubt "
    "che non sono posso puo della nel per sul lecito vietato het een mag ik niet met voor toegestaan "
    "posso pode podemos eu voce sem ve ile icin bir miyim misin midir "
    "saya kami boleh yang untuk dengan tidak apakah adakah bolehkah").split())
_ASKS_ELSEWHERE = re.compile(
    r"^ ?(?:kann (?:man|ich)|on peut|je peux|je (?:me )?demande|je voudrais savoir|me pregunto|quiero saber|"
    r"ich frage mich|mi chiedo|is het|e lecito|est ?ce que|puis ?je|peut ?on|ai ?je|dois ?je|puedo|se puede|es permitido|darf ich|darf man|muss ich|posso|"
    r"si puo|e permesso|mag ik|bolehkah|adakah|apakah|kya)\b")


#  G194 (FU-3469) - the same with no question mark and no opening word: a post in Latin letters that is not English and names
#  an act of worship, or that something is allowed, forbidden or a sin. Two ways to know that it is not English: a small word of
#  _ELSEWHERE and almost no English one; or, in a language nobody listed, four words or more of which not one looks English. A
#  remark that names worship waits too: a person reads it, which costs a wait, and a ruling asked unread costs more.
_WORSHIP_ELSEWHERE = re.compile(
    r"\b(?:salaa?[htd]?|salla|swala|solat|shalat|namaz\w*|sembahyang|puasa|oruc\w*|abdest\w*|wud[hu]*k?|ghusl|gusul|hajj|haji|hadj|"
    r"umrah?|zakaa?[ht]|ramad[ah]n|quran|koran|kuran|coran|corano|nikah|talaq|hijab|hidjab|alkohol\w*|alcool|"
    r"prier|prieres?|jeuner|ablutions?|peche|licite|interdite?|permise?|"
    r"rez(?:ar|o|a|amos)|orar|orac(?:ion|ao)|ayun\w+|abluc\w+|pecado|prohibido|permitid[ao]|proibid[ao]|jejum|jejuar|"
    r"bete[nt]?|gebete?n?|gebed\w*|bidden|vasten|fasten|sunde|zonde|verboten|verboden|erlaubt|toegestaan|"
    r"preg(?:are|hiera)|digiun\w+|peccato|vietat[ao]|lecit[ao]|permess[ao]|gunah|dosa)\b")
_LOOKS_ENGLISH = re.compile(r"(?:ing|ed|ion|ions|ly|ness|ment|ments|able|ers?|ies|ful|ght|th|ck|sh|ll|s)$")


def _worship_unread(whole: str, words: List[str]) -> bool:
    if len(words) < 3 or not _WORSHIP_ELSEWHERE.search(whole):
        return False
    english = sum(w in _ENGLISH and w not in _SHARED for w in words)
    if any(w in _ELSEWHERE and w not in _SHARED for w in words) and english * 5 < len(words):
        return True
    return len(words) >= 4 and not any(
        (w in _ENGLISH and w not in _SHARED) or (len(w) > 3 and _LOOKS_ENGLISH.search(w) and not _WORSHIP_ELSEWHERE.fullmatch(w)) for w in words)


def _not_english(raw: str) -> bool:
    """Whether RAW asks something in Latin letters in which almost no word is a common English one, or names an act of
    worship in such words (_worship_unread)."""
    whole = _folded(raw)
    words = [w for w in re.findall(r"[a-z]+", whole) if len(w) > 1]
    if _worship_unread(whole, words):
        return True
    asks = bool(re.search("[?\uff1f\u00bf]", raw)) or any(_ASKS_ELSEWHERE.search(x) for x in whole.split(" . "))
    if not asks:
        return False
    other = len({w for w in words if w in _ELSEWHERE})
    if other >= 2 or (other and not any(w in _ENGLISH and w not in _SHARED for w in words)):
        return True
    return len(words) >= 4 and sum(w in _ENGLISH for w in words) * 5 < len(words)


def not_read(text: Any) -> bool:
    """Whether TEXT asks in a language, or is written mostly in a script, that the English word lists cannot read."""
    import unicodedata
    raw = unicodedata.normalize("NFKC", str(text or ""))
    letters = [c for c in raw if c.isalpha()]
    other = sum(not unicodedata.name(c, "").startswith("LATIN") for c in letters)
    return other * 2 > len(letters) or _not_english(raw)


#  G158's review 2 (FU-2933) - plain questions of practice the two lists above let through ("May I combine prayers when
#  travelling?", "Can a woman lead prayer?", "Does my wudu break if I touch a dog?"): each is read whole, act and all
_ASKS_OF_PRACTICE = re.compile(
    r"\b(?:(?:can|may|could|should|must) (?:i|we|you|one|a (?:muslim|woman|man|person|child)|women|men) (?:still |also )?"
    r"(?:combine|shorten|delay|miss|skip|leave|repeat|break|lead|perform|offer) (?:[a-z']+ ){0,3}?(?:prayers?|fasts?)|"
    r"do (?:i|we) (?:still|also) (?:fast|pray)|"
    r"do(?:es)? (?:my|our|her|hi\w|the|your) (?:[a-z]+ ){0,2}?(?:wudh?u|ablution|ghusl|fast|salah|salat|prayers?) "
    r"(?:break|breaks|count|become invalid)|"
    r"how much (?:zakat|zakah|inheritance|kaffarah|interest) (?:do|does|should|must|can|is|will)|"
    r"(?:is|are) (?:[a-z]+ ){0,3}?(?:insurance|mortgages?|music|tattoos?|alcohol|gelatine?|interest|gambling|divorce) "
    r"(?:[a-z]+ ){0,2}?(?:allowed|permitted|forbidden|lawful|sinful|wrong))\b")
UNSURE = {
    "word": "a word that other spellings and languages use for a ruling",
    "may": "a question of what a person may or must do, beside a word of religious practice",
    "script": "a question, or a word for a ruling, in a script this platform's list of words cannot read",
    "language": "a question in a language this platform's list of words cannot read",
}
WAITS_SAID = ("This may ask for a ruling, so it waits: a named moderator reads it before anyone else does, and it is on "
              "the board only if they say so. Until then only you see it. A ruling itself is asked of a scholar, at Ask "
              "a Scholar (POST /api/v1/qep/community/scholar/questions), and no moderator or model gives one.")
WAITS_NO_ACT = ("This post waits for a named moderator, so it takes no reply, reaction or share yet. Nothing was "
                "changed.")
NOT_QUEUED = ("This may ask for a ruling, so a person has to read it first, and it could not be given to one just now. "
              "Nothing was posted.")
HELD = ("Held: boards (posts, replies, peer questions, reactions and sharing on the platform) are built and held from "
        "the public until the Owner's dated release, with the moderators of hold H58 on the roster and the privacy "
        "notice saying what a post keeps. They are open only to the Owner's review accounts (hold H64), and this "
        "account is not one of them. Nothing was read or written.")
NOT_FOUND = "No post of that id is on a board you are in, so nothing was read or changed."
ASK_A_SCHOLAR = ("This asks for a ruling, and a ruling is asked of a scholar, not of a board: ask it at Ask a Scholar "
                 "(POST /api/v1/qep/community/scholar/questions), where a rostered scholar answers under their own "
                 "name. Nothing was posted.")
TAKEN_DOWN = "taken down by a named moderator; kept, and its words are not shown"
NO_REACTION = "A reaction is one of: " + ", ".join(REACTIONS) + ". Nothing was changed."
NOT_THE_ASKER = "Only the person who asked a question marks the reply that helped them. Nothing was changed."
NOT_A_REPLY = "No reply of that id answers this question. Nothing was changed."
NO_SUCH_PERSON = ("No person of that name may read this post's board, so it was not shared: a post is shared only with "
                  "someone on the platform in the same circle, institution or topic. Nothing was written.")
HELPFUL_SAID = "marked helpful by the person who asked: a peer's answer, not a scholar's ruling"
SCOPE = ("a board of one circle, one institution or one platform topic; posts are people's own words, labelled and not "
         "verified; every post can be reported to a named moderator; no model answers here; nothing is shared outside "
         "the platform")


# ── 1. the gate (hold H64) ────────────────────────────────────────────────────────────────────────────────────────
def _released() -> bool:
    from agentic_core import holds
    try:
        return holds.released(HOLD_ID)
    except Exception:                       # noqa: BLE001 - a register not read whole releases nothing
        return False


def caller(user) -> dict:
    from agentic_core import holds
    u = _c.before_hold(user)
    if not (_released() or holds.is_open("H64", u)):
        raise Refusal(423, HELD)
    return u


# ── the moderation hook ───────────────────────────────────────────────────────────────────────────────────────────
def author_of(ref: Any) -> Optional[str]:
    """The moderation case's subject: the post's author by name (moderation.KINDS[KIND]['subject'])."""
    try:
        d = _c.read()
    except Refusal:
        return None
    p = next((p for p in d["posts"] if p.get("id") == str(ref)), None)
    return p.get("author") if p and p.get("author") != _c.ERASED else None


def _down(pid: str) -> bool:
    from agentic_core.religious_domain import moderation as _mo
    return _mo.is_taken_down(KIND, pid)


def approved_phrases() -> List[str]:
    """The phrases a rostered scholar approved at RULING_LIST_KEY, or [] (the fixed list alone applies). Read through
    the review gate's published_body, so a list whose text changed after its approval is not read."""
    try:
        from agentic_core.api import scholar_review as _sr
        rec = _sr._load(_sr._review_path()).get(RULING_LIST_KEY)
        if not isinstance(rec, dict) or not isinstance(rec.get("body"), str):
            return []
        body, state, _why = _sr.published_body(RULING_LIST_KEY, rec["body"])
    except Exception:                       # noqa: BLE001 - a gate not read whole adds nothing; the fixed list stands
        return []
    if state != _sr.APPROVED or not isinstance(body, str):
        return []
    out = [ln.strip().lower() for ln in body.splitlines() if 2 <= len(ln.strip()) <= 80]
    return out[:RULING_PHRASES_MOST]


def _folded(t: Optional[str]) -> str:
    from agentic_core.religious_domain.subject_screen import _LOOKALIKES_1720R2, _words
    return _words(str(t or "").translate(_LOOKALIKES_1720R2))


def _unsure(*texts: Optional[str]) -> Optional[str]:
    """G150 (FU-2933) - a key of UNSURE when the words may ask for a ruling, else None. It never says that they do."""
    import unicodedata
    whole = _folded(" . ".join(t for t in texts if t))
    if _RULING_WORD.search(_ERRAND.sub(" . ", whole)):
        return "word"
    whole = _ERRAND.sub(" . ", whole)
    if (_IS_IT_ALLOWED.search(whole) and _PRACTICE.search(whole)) or (
            _MAY_I.search(whole) and _ACT.search(whole)) or _ASKS_OF_PRACTICE.search(whole):
        return "may"
    if _ASKS.search(whole) and _LEFT_UNDONE.search(whole):          # G165
        return "may"
    raw = unicodedata.normalize("NFKC", " ".join(t for t in texts if t)).lower()
    bare = _SACRED.sub(" ", _GREETING.sub(" ", "".join(
        c for c in raw if unicodedata.category(c) not in ("Mn", "Cf") and c != "\u0640")))
    if _SCRIPT_WORD.search(bare) or (re.search("[?\u061f\uff1f\u037e]", raw) and sum(
            1 for c in bare if c.isalpha() and not unicodedata.name(c, "").startswith("LATIN")) >= 4):
        return "script"
    if any(_not_english(t) for t in texts if t) or _not_english(". ".join(t for t in texts if t)):
        return "language"
    return None


def _wait_for_a_person(rec: Dict[str, Any]) -> None:
    """Give a post that waits to a named moderator. When it cannot be given, the post is taken back out and refused, so
    nothing waits where nobody will read it."""
    from agentic_core.religious_domain import moderation as _mo
    try:
        _mo.open_word_check(KIND, rec["id"], f"it may ask for a ruling: {UNSURE[rec['waits']]}. The words were matched "
                                             "by a fixed rule, not read by a model; the board shows it only if you say so")
    except Exception as e:                      # noqa: BLE001 - whatever the queue's failure, the post does not stand
        _c.change(lambda d: d["posts"].__setitem__(slice(None), [p for p in d["posts"] if p.get("id") != rec["id"]]))
        raise Refusal(503, NOT_QUEUED) from e


def _waits(p: Dict[str, Any]) -> bool:
    if not p.get("waits"):
        return False
    from agentic_core.religious_domain import moderation as _mo
    return _mo.waits(KIND, p["id"])


def waiting_words(ref: Any) -> Optional[Dict[str, Any]]:
    """The waiting post's own words, for the moderator it was given to (moderation.queue asks, for their cases only)."""
    try:
        p = next((p for p in _c.read()["posts"] if p.get("id") == str(ref) and p.get("waits")), None)
    except Refusal:
        return None
    return {k: p.get(k) for k in ("kind", "title", "text", "author", "author_role", "on")} if p else None


def _ruling(*texts: Optional[str]) -> None:
    if any(t and (RULING.search(t) or RULING.search(_folded(t))) for t in texts):
        raise Refusal(409, ASK_A_SCHOLAR)
    phrases = approved_phrases() if any(texts) else []
    for t in texts:
        low = (t or "").lower()
        if low and any(re.search(r"(?<!\w)" + re.escape(ph) + r"(?!\w)", low) for ph in phrases):
            raise Refusal(409, ASK_A_SCHOLAR)


def _shown(p: Dict[str, Any], d: Dict[str, Any], user: dict) -> Dict[str, Any]:
    down = _down(p["id"])
    uid = str(user.get("user_id"))
    rs = [r for r in d["reactions"] if r.get("post") == p["id"]]
    out = {"id": p["id"], "board": p["board"], "kind": p.get("kind"), "parent": p.get("parent"),
           "title": None if down else p.get("title"), "text": TAKEN_DOWN if down else p.get("text"),
           "passages": [] if down else _c.passages_shown(p.get("passages") or []),
           "author": p.get("author"), "author_role": p.get("author_role"),
           "yours": _c.same(p, user, "author", "author_id"),
           "label": _c.typed(p.get("author_role") or "a person"), "on": p.get("on"), "taken_down": down,
           "reactions": {k: sum(1 for r in rs if r.get("reaction") == k) for k in REACTIONS},
           "mine": sorted({r["reaction"] for r in rs if str(r.get("account_id")) == uid}),
           "report": {"kind": KIND, "ref": p["id"], "to": "/api/v1/qep/moderation/reports"},
           "helpful": p.get("helpful"), "helpful_said": HELPFUL_SAID if p.get("helpful") else None,
           "waits": WAITS_SAID if _waits(p) else None}
    return out


def _find(d: Dict[str, Any], user: dict, pid: Any) -> Dict[str, Any]:
    p = next((p for p in d["posts"] if p.get("id") == str(pid)), None)
    if p is None or _c.role_in(user, p.get("board")) is None:
        raise Refusal(404, NOT_FOUND)
    if _waits(p):                           # G150: to everyone but its author it is not there yet
        if not _c.same(p, user, "author", "author_id"):
            raise Refusal(404, NOT_FOUND)
        raise Refusal(409, WAITS_NO_ACT)
    return p


# ── reading ───────────────────────────────────────────────────────────────────────────────────────────────────────
def listing(user: dict) -> Dict[str, Any]:
    return {"boards": _c.boards_for(user), "legal": _c.legal(), "reactions": list(REACTIONS),
            "post_kinds": list(POST_KINDS), "basis": SCOPE}


def posts(user: dict, board_id: str) -> Dict[str, Any]:
    board, role = _c.board_of(user, board_id)
    d = _c.read()
    seen = [p for p in d["posts"] if _c.same(p, user, "author", "author_id") or not _waits(p)]     # G150
    tops = [p for p in seen if p.get("board") == board and not p.get("parent")]
    tops = sorted(tops, key=lambda p: (str(p.get("on")), p["id"]), reverse=True)[:LIST_CAP]
    out = []
    for p in tops:
        replies = [_shown(r, d, user) for r in seen if r.get("parent") == p["id"]]
        out.append({**_shown(p, d, user), "replies": replies})
    return {"board": board, "you": role, "posts": out, "legal": _c.legal(), "basis": SCOPE}


# ── writing ───────────────────────────────────────────────────────────────────────────────────────────────────────
def post(user: dict, board_id: str, kind: str, title: Any, text: Any, refs: Any) -> Dict[str, Any]:
    _c.no_ai_writer(user)
    board, role = _c.board_of(user, board_id)
    if kind not in POST_KINDS:
        raise Refusal(422, "A post is one of: " + ", ".join(POST_KINDS) + ". Nothing was posted.")
    t = _c.title(title)
    w = _c.words(text, TEXT_CAP, "A post")
    ps = _c.passages(refs)
    _ruling(t, w)
    may = _unsure(t, w)
    rec = {"id": _c.new_id("bp"), "board": board, "parent": None, "kind": kind, "title": t, "text": w,
           "passages": ps, "author": user["username"], "author_id": str(user["user_id"]), "author_role": role,
           "on": _c.today(), "helpful": None, **({"waits": may} if may else {})}
    _c.change(lambda d: d["posts"].append(rec))
    if may:
        _wait_for_a_person(rec)
    return rec


def reply(user: dict, post_id: str, text: Any, refs: Any) -> Dict[str, Any]:
    _c.no_ai_writer(user)
    w = _c.words(text, TEXT_CAP, "A reply")
    ps = _c.passages(refs)
    _ruling(w)
    may = _unsure(w)

    def run(d):
        p = _find(d, user, post_id)
        if p.get("parent"):
            raise Refusal(422, "A reply answers a post, not another reply. Nothing was posted.")
        if _down(p["id"]):
            raise Refusal(409, "This post was taken down by a named moderator, so it takes no reply. Nothing was "
                               "posted.")
        role = _c.role_in(user, p["board"])
        rec = {"id": _c.new_id("bp"), "board": p["board"], "parent": p["id"], "kind": "reply", "title": None,
               "text": w, "passages": ps, "author": user["username"], "author_id": str(user["user_id"]),
               "author_role": role, "on": _c.today(), "helpful": None, **({"waits": may} if may else {})}
        d["posts"].append(rec)
        return rec
    rec = _c.change(run)
    if may:
        _wait_for_a_person(rec)
    return rec


def shown(user: dict, rec: Dict[str, Any]) -> Dict[str, Any]:
    return _shown(rec, _c.read(), user)


async def to_the_assist(rec: Dict[str, Any], user: dict) -> Dict[str, Any]:
    """FU-2889: an adult's post or reply, once written, is given to the flag-only assist (local model only, held H59),
    which only flags it into a named moderator's queue. A child never posts here; the assist refuses one anyway."""
    if _waits(rec):                         # G150's review: what waits for a person is read by that person and by no model
        return {"flagged": False, "said": "not run: this post waits for a named moderator, and no model reads it"}
    from agentic_core.religious_domain import moderation_assist as _ma
    text = " ".join(x for x in (rec.get("title"), rec.get("text")) if x)
    try:
        out = await _ma.consider(KIND, rec["id"], text, user)
    except Exception:                       # noqa: BLE001 - the post stands; the assist only ever flags
        return {"flagged": False, "said": "the flag-only assist did not run; a person may still report this post"}
    return {"flagged": bool(out.get("flagged")), "said": out.get("said")}


def react(user: dict, post_id: str, reaction: str) -> Dict[str, Any]:
    _c.no_ai_writer(user)                   # G51 review 2: an AI tester's account writes nothing here, a reaction too
    if reaction not in REACTIONS:
        raise Refusal(422, NO_REACTION)

    def run(d):
        p = _find(d, user, post_id)
        mine = next((r for r in d["reactions"] if r.get("post") == p["id"] and r.get("reaction") == reaction
                     and _c.same(r, user, "account", "account_id")), None)
        if mine is None:
            d["reactions"].append({"post": p["id"], "reaction": reaction, "account": user["username"],
                                   "account_id": str(user["user_id"]), "on": _c.today()})
            return True
        d["reactions"].remove(mine)
        return False
    given = _c.change(run)
    return {"post": str(post_id), "reaction": reaction, "given": given}


def helpful(user: dict, post_id: str, reply_id: str) -> Dict[str, Any]:
    _c.no_ai_writer(user)                   # G51 review 2: nor marks a reply helpful

    def run(d):
        p = _find(d, user, post_id)
        if p.get("kind") != "question" or not _c.same(p, user, "author", "author_id"):
            raise Refusal(403, NOT_THE_ASKER)
        r = next((r for r in d["posts"] if r.get("id") == str(reply_id) and r.get("parent") == p["id"]), None)
        if r is None:
            raise Refusal(404, NOT_A_REPLY)
        p["helpful"] = r["id"]
        return p
    p = _c.change(run)
    return {"post": p["id"], "helpful": p["helpful"], "said": HELPFUL_SAID}


def share(user: dict, post_id: str, to: Any) -> Dict[str, Any]:
    _c.no_ai_writer(user)                   # G51 review 2: nor shares a post
    name = str(to or "").strip()
    if not name or _c._OUTSIDE.search(name) or len(name) > 120:
        raise Refusal(422, _c.OUTSIDE)
    acct = _c.account(name)

    def run(d):
        p = _find(d, user, post_id)
        if acct is None or _c.role_in(acct, p["board"]) is None or acct.get("username") == user.get("username"):
            raise Refusal(404, NO_SUCH_PERSON)
        rec = {"id": _c.new_id("bs"), "post": p["id"], "board": p["board"], "by": user["username"],
               "by_id": str(user["user_id"]), "to": acct["username"], "to_id": str(acct["user_id"]),
               "on": _c.today()}
        d["shares"].append(rec)
        return rec
    rec = _c.change(run)
    return {"shared": {k: rec[k] for k in ("id", "post", "to", "on")},
            "said": "shared with a person on the platform who may read this board; nothing left the platform"}


def shares_mine(user: dict) -> Dict[str, Any]:
    """Posts shared with the caller, each only while the caller may still read its board."""
    d = _c.read()
    out = []
    for s in d["shares"]:
        if not _c.same(s, user, "to", "to_id"):
            continue
        p = next((p for p in d["posts"] if p.get("id") == s.get("post")), None)
        if p is None or _c.role_in(user, p.get("board")) is None:
            continue
        out.append({"id": s["id"], "by": s.get("by"), "on": s.get("on"), "post": _shown(p, d, user)})
    return {"shares": out, "basis": SCOPE}
