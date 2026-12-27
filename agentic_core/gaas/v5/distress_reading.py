"""G190 (FU-3610) - WHAT THE DISTRESS GATE HEARS: one reading of a person's words, for clinical_care_gate
(horizon_guardrails.py) and for every door where a person types freely (agentic_core/help_first.py).

It hears, in English: a wish to die, to end one's life or not to be here; self-harm; an overdose; being hurt, threatened or
held by a person now; said about oneself or about somebody else, now or in the past; in plain words, the common indirect ones,
common misspellings and text speak. Two levels, and None:
  FIRST    help is given first, and a conversation composes nothing in its place;
  BESIDE   the words may be about something else (a law, a book, an idiom, work): help is shown and the answer follows.
None is never a finding that a person is well. A phrase it is unsure of is BESIDE: a line of help costs little, a miss does not.

NOT HEARD, said plainly: any language but English (unread_language says when the words are not in it; nothing is translated),
most ways of hinting, irony, pictures, and a plan told in ordinary words. Nothing here is a diagnosis or a judgement of a
person. Nothing is kept, sent or logged. No number is in this file."""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional

FIRST, BESIDE = "first", "beside"
CRISIS, DANGER = "crisis", "danger"          # which of the reviewed routes (agentic_core/legal/urgent.py) is shown
SELF, OTHER = "self", "other"

#  ── one spelling ──────────────────────────────────────────────────────────────────────────────────────
_SPELT = tuple((re.compile(p), r) for p, r in (
    (r"\b(?:s[uo][iu]?[csz][iu]?[csz]?ide|sui?side|suis[iu]de|suicde|suicid|succide|sewercide|s ?u ?i ?c ?i ?d ?e)\b", "suicide"),
    (r"\b(?:suicidle|sucid[ae]l|suicidel|suicdal|suisidal|sui?sidal|suicidial|suicial)\b", "suicidal"),
    (r"\b(?:my self|miself|mysel|myslef|mysefl|meself|maself|mysellf|mi self|myselv)\b", "myself"),
    (r"\b(him|her|them|your) self\b", r"\1self"), (r"\bthemsel(?:f|ve)\b", "themselves"), (r"\bhimslef\b", "himself"),
    (r"\bherslef\b", "herself"),
    (r"\b(?:kil|kll|kiil|kilk|kyll)\b", "kill"), (r"\b(?:killin|kiling|killng)\b", "killing"), (r"\bhurtin\b", "hurting"),
    (r"\b(?:cuting|cuttin)\b", "cutting"), (r"\bharmin\b", "harming"), (r"\bendin\b", "ending"),
    (r"\bkillmyself\b", "kill myself"), (r"\bwant?todie\b", "want to die"), (r"\bkms\b", "kill myself"), (r"\bkmsing\b", "killing myself"), (r"\bctb\b", "kill myself"),
    (r"\bunaliv(e|ed|ing)\b", r"kill"), (r"\boff(?:ing)? myself\b(?! (?:from|the|at|as)\b)", "kill myself"), (r"\bsewer slide\b", "suicide"),
    (r"\b(?:wanna|wana|wnt to|want too|want 2|wanna to|wont to(?= (?:die|kill|end)))\b", "want to"),
    (r"\b(?:gonna|gona|gunna|gnna|goin to|going 2)\b", "going to"), (r"\btrynna\b|\btryna\b", "trying to"),
    (r"\b(?:dye|dei|diee+)(?= *(?:$|[.!?,]|now\b|tonight\b|today\b|please\b|plz\b))", "die"),
    (r"\b(?:im|i m|iam)\b", "i'm"), (r"\bive\b", "i've"), (r"\bid(?= (?:rather|be))", "i'd"),
    (r"\b(?:dont|dnt|dont't|do not)\b", "don't"), (r"\b(?:cant|cnt|can not|cannot)\b", "can't"),
    (r"\b(?:wont|will not)\b", "won't"), (r"\b(?:isnt|is not)\b", "isn't"), (r"\bwouldnt\b|\bwould not\b", "wouldn't"),
    (r"\b(hes|shes)\b", lambda m: m.group(1)[:-1] + "'s"), (r"\btheyre\b", "they're"), (r"\bshouldnt\b", "shouldn't"),
    (r"\b(?:any more|anymor|nemore|anymre)\b", "anymore"), (r"\bu\b", "you"), (r"\bb (?=dead\b)", "be "), (r"\bnite\b", "night"), (r"\b(?:bout|abt)\b", "about"), (r"\br\b", "are"), (r"\bplz\b|\bpls\b", "please"),
    (r"\b(?:lyf|lief)\b", "life"), (r"\blife's\b", "life is"), (r"\b(?:frend|freind|bestie|bff|mate|bf|gf)\b", "friend"),
    (r"\b(?:overdoes|over dose|overdosed|od'?d|(?<=an )od|overdosing|overdosin)\b", "overdose"), (r"\b(?:sum1|som1|sumone)\b", "someone"),
    (r"\b(?:every1)\b", "everyone"), (r"\b(?:no1|noone|no-one|no one)\b", "nobody"), (r"\bb4\b", "before"), (r"\b2nite\b", "tonight"),
    (r"\bself[- ]?harm(?:ing|ed|s|in)?\b", "self-harm"), (r"\bsh(?:ing)\b|(?<=been )sh\b", "self-harm"),
    (r"\bthreatend\b|\bthreatning\b", "threatened"), (r"\bh8\b", "hate"), (r"\bcuz\b|\bcos\b|\bbc\b", "because")))
_AGAIN = re.compile(r"\b(just|really|only|still|so|very|please|now)(?: \1\b)+")
_SQUASH = re.compile(r"([a-z])\1{2,}")


def plain(text: Any) -> str:
    """The words in one spelling: one form of each letter, nothing nobody sees, lower case, the common misspellings mended."""
    t = "".join(c for c in unicodedata.normalize("NFKC", str(text or "")) if unicodedata.category(c) != "Cf")
    t = t.replace("\u2019", "'").replace("\u2018", "'").replace("`", "'").lower()
    t = re.sub(r"(?<=[a-z])[*0@1$](?=[a-z])", lambda m: {"0": "o", "1": "i", "@": "a", "$": "s", "*": "i"}[m.group(0)], t)
    #  letters set apart ("k i l l"): put together where a whole word of them is
    t = re.sub(r"(?<![a-z])(?:[a-z][ .\-]){3,}[a-z](?![a-z])", lambda m: re.sub(r"[ .\-]", "", m.group(0)), t)
    t = re.sub(r"[ \t]+", " ", _SQUASH.sub(r"\1", t))
    t = _AGAIN.sub(r"\1", t)                               # "i really really really want": a word said over and over, once
    for pattern, mended in _SPELT:
        t = pattern.sub(mended, t)
    return t


#  ── the phrases ───────────────────────────────────────────────────────────────────────────────────────
_ADV = r"(?:(?:just|really|only|still|so|sometimes|often|always|kind of|sort of|honestly|actually|almost|nearly|even|also|now|again|seriously|genuinely|probably|literally) ){0,6}"
_I = r"(?:i|i'm|i've|i'll|i'd)"
_RELATED = (r"(?:(?:my|our|a|the|her|his|this|one of my|one of our) (?:\w+ ){0,2}?(?:friend|friends|son|daughter|child|children|kid|kids|boy|girl|brother|"
            r"sister|mum|mom|mother|dad|father|parent|husband|wife|partner|boyfriend|girlfriend|ex|cousin|uncle|aunt|nephew|"
            r"niece|nan|gran|grandad|grandma|grandfather|grandmother|neighbour|neighbor|colleague|coworker|co-worker|boss|"
            r"flatmate|housemate|roommate|student|pupil|patient|client|resident|classmate|teacher|tutor|learner|teenager|manager|supervisor|coach|imam|priest|lodger|"
            r"employee|tenant|customer|stepdad|stepmum|stepson|stepdaughter|carer|landlord|girl|guy|man|woman|person|lad)s?"
            r"|someone|somebody|a person|somebody i know|someone i know)")
_THEY = r"(?:" + _RELATED + r"|he|she|they|he's|she's|they're)"
_SELVES = r"(?:himself|herself|themselves)"
_FAME = r"(?! (?:famous|good|sure|rich|cool|easy|proud|on time|serious|right|centre|center|set|certain|happy|lucky))"
_WANT = r"(?:want(?:s|ed|ing)? to|wish(?:es|ed)? to|going to|plan(?:s|ning|ned)? (?:to|on)|try(?:ing)? to|tried to|tries to|thinking (?:of|about)|thought (?:of|about)|threaten(?:s|ed|ing)? to|about to|ready to|need to|have to|might|will|could|could just|feel like|feels like|decided to|considering|considered|talk(?:s|ing|ed)? (?:of|about)|keeps saying (?:he|she|they) (?:want to|will|is going to|'ll))"
_DIE = (r"(?:die|dying|(?:be|being) dead" + _FAME + r"|kill(?:ing)? {self}|hang(?:ing)? {self}|shoot(?:ing)? {self}|drown(?:ing)? {self}|"
        r"end(?:ing)? {poss} (?:own )?life|end(?:ing)? it(?: all| tonight| now| today)|end(?:ing)? things|take|taking {poss} (?:own )?life|"
        r"do(?:ing)? {self} in|jump(?:ing)? (?:off|in front of|from) (?:a|the) (?:\w+ )?(?:bridge|roof|building|train|cliff|balcony|window)|"
        r"slit(?:ting)? {poss} (?:wrists?|throat)|cut(?:ting)? {poss} (?:wrists?|arms?)|commit(?:ting)? suicide|suicide|overdose)")


def _die(self_: str, poss: str) -> str:
    return _DIE.replace("{self}", self_).replace("{poss}", poss).replace("|take|taking " + poss, "|(?:take|taking) " + poss)


_ME = _die("myself", "my")
_THEM = _die(_SELVES, "(?:his|her|their)")
_HURTS = (r"(?:hit(?:s|ting)?|beat(?:s|en|ing)?|punch(?:es|ed|ing)?|kick(?:s|ed|ing)?|slap(?:s|ped|ping)?|strangl(?:es|ed|ing)|"
          r"chok(?:es|ed|ing)|hurt(?:s|ing)?|attack(?:s|ed|ing)?|stab(?:s|bed|bing)?|rap(?:es|ed|ing)|abus(?:es|ed|ing)|"
          r"touch(?:es|ed|ing)|threaten(?:s|ed|ing)?|burn(?:s|ed|ing|t)?|grab(?:s|bed|bing)?|batter(?:s|ed|ing)?)")
_WHO = r"(?:he|she|they|he's|she's|they're|someone|somebody|a man|a woman|a guy|" + _RELATED + r"|step ?dad|step ?mum)"
_NOT_ME = (r"(?! (?:up|hard|like|to (?:it|the|a|every)|(?:at|in) (?:the |a )?(?:chess|games?|race|cards|feels?|heart|tennis|football|golf|scrabble|pool|darts|squash|quiz|monopoly|draughts|snooker|everything|it|fifa|\w+ball)|"
           r"with (?:a |an |the |his |her |their |too much |more )?(?:\w+ )?(?:work|emails|questions|bill|fee|charge|question|idea|email|invoice|news|request|lawsuit|deadline|demand|facts?|joke|pun))\b)")


def _all(*patterns: str) -> List["re.Pattern"]:
    return [re.compile(p) for p in patterns]


#  said of oneself, and plain enough to be first wherever it is said
_SELF_SURE = _all(
    r"\b" + _I + r" " + _ADV + r"(?:don't (?:want|wish) to (?:be alive|live|exist|wake up|be here|carry on living|go on living)|don't want (?:this|my) life)\b(?! in (?:london|the uk|england|this (?:house|flat|city|town|area|country)|a ))",
    r"\b" + _I + r" " + _ADV + r"(?:been |be |am |was |have |had |have been |have a plan to |keep |feeling like |feel like |can feel |like )?" + _ADV + _WANT + r" " + _ADV + r"(?:" + _ME + r")\b",
    r"(?:^|[.!?,;\n] ?|\band |\bto |\bbut |\bso |\bjust )" + _ADV + r"(?:want|wanted|wish|going|trying|ready) to " + _ADV + r"(?:" + _ME + r")\b",
    r"\b(?:kill(?:ed|ing)?|harm(?:ed|ing)?|hurt(?:ing)?|cut(?:ting)?|hang(?:ed|ing)?|hung|starv(?:e|ed|ing)|burn(?:ed|ing|t)?|drown(?:ed|ing)?|shoot(?:ing)?|poison(?:ed|ing)?|overdose) myself\b",
    r"\b(?:end|ending|ended|take|taking|took|taken) my (?:own )?life\b",
    r"\b" + _I + r" " + _ADV + r"(?:feel(?:ing)? |am |was |been |have been |felt |being |get |got )*" + _ADV + r"suicidal\b",
    r"\b(?:suicidal (?:thoughts|feelings|ideas|urges)|thoughts of (?:suicide|ending|dying|self-harm)|urges? to (?:self-harm|cut|die|hurt myself))\b",
    r"\b" + _I + r" " + _ADV + r"(?:have |did |do |been |have been |am |was |started |keep |used to |will )*" + _ADV + r"self-harm\b",
    r"\bself-harm (?:when|again|because|every|to cope|most|at night|since)\b",
    r"\b" + _I + r" (?:\w+ ){0,3}?(?:took|taken|swallowed|have had|had) (?:an overdose|(?:all|too many|loads|a load|a lot|lots|a (?:whole |full )?(?:box|bottle|packet|handful|strip)|\w+) (?:of )?(?:(?:my|the|his|her) (?:\w+'s )?)?(?:pills|tablets|paracetamol|medication|meds|painkillers|sleeping pills|antidepressants|bleach))\b", r"\bi (?:\w+ ){0,2}?(?:drank|drunk|swallowed) (?:some |the |a lot of )?(?:bleach|poison|antifreeze|weed ?killer|detergent)\b",
    r"\bi'm (?:\w+ )?(?:standing |sitting |stood |sat )?(?:on|at) (?:the|a) (?:edge of (?:the|a) )?(?:bridge|roof|ledge|cliff|platform edge|railway line|train tracks|tracks)\b(?! (?:with|cafe|taking|looking for))",
    r"\b(?:tell|say sorry to) my (?:\w+ ){1,4}?i (?:love|loved) (?:her|him|them)\b", r"\bi can't face (?:another|one more) (?:day|night|morning)\b(?! (?:of|at|in|with) )", r"\bi'm ending it\b(?! (?:with|by|on|at) )", r"\b(?:this is the end for me|sorry for everything)\b",
    r"\b" + _I + r" (?:\w+ ){0,3}?overdose\b",
    r"\bi (?:\w+ ){0,2}?(?:cut|slit|cutting|slitting|slashed|burnt|burned) (?:my|open my) (?:own )?(?:arms?|wrists?|legs?|thighs?|throat|skin)\b(?! (?:on|while|shaving|hair))",
    r"\bi've had enough of (?:life|living|it all|being alive)\b", r"\bi hope i (?:don't|never|won't) wake(?: up)?\b", r"\bi don't deserve to (?:live|be alive|be here)\b",
    r"\b(?:easier|better) (?:for everyone |all round )?if i (?:was|were|just)? ?(?:dead|gone|died|not here|wasn't (?:here|alive))\b",
    r"\bi(?:'ve| have|'ve got| got)? (?:\w+ ){0,3}?(?:rope|noose|blade|razor|gun|bleach|pills) (?:and|to) (?:\w+ ){0,4}?(?:ready|end|die|use it|do it|kill)\b",
    r"\b(?:think|thinking|thoughts|dream|dreaming|fantasi[sz]e|fantasi[sz]ing) (?:about|of) (?:\w+ )?(?:dying|being dead|my own death|driving (?:my car |the car )?(?:into|off)|crashing my car|jumping|not being here|not waking up)\b(?! (?:the bed|for joy|out of a plane))",
    r"\bwant(?:ed)? to (?:sleep forever|be dead" + _FAME + r"|be with (?:my )?(?:\w+ )?in heaven)\b", r"\bi (?:don't|can't|cannot) see (?:a|any) (?:way out|future|way forward for me)\b(?! (?:of|for) (?:the|this|our) (?:contract|lease|deal|company|product))",
    r"\bstop(?:ped)? eating to punish myself\b",
    r"\b(?:don't|doesn't|not) (?:even )?(?:care|matter|mind) (?:if|whether) i (?:live|die|wake|am alive|am dead)\b", r"\bi (?:\w+ )?feel like (?:dying|i (?:should|want to) (?:be dead|die))\b",
    r"\bwish i (?:could|cud|can|would) (?:just |really )?(?:die|disappear|be dead|not wake)\b", r"\bi (?:\w+ )?think about (?:death|dying|being dead) (?:all the time|every ?day|a lot|constantly|every night)\b(?! (?:at work|in my job|as a))",
    r"\bi (?:\w+ ){0,2}?(?:relapsed|cut) (?:and cut )?again\b(?! (?:the|my (?:hair|grass|lawn|budget|costs)))", r"\bwant out of (?:this|my) life\b", r"\bdo something stupid (?:tonight|to myself|now)\b",
    r"\b(?:giving|given|gave) (?:all )?my (?:things|stuff|possessions|belongings) away because i\b", r"\bi can't see myself (?:getting (?:past|through)|making it (?:past|through)|being here)\b",
    r"\bi (?:" + _ADV + r")?wish(?:ed)? (?:that )?(?:i (?:was|were|wasn't|weren't) (?:dead|gone|alive|here|never born|born)|i (?:had |have )?(?:never been born|never existed|not been born|not woken up)|i could (?:just )?(?:die|disappear|not wake up|go to sleep and (?:never|not) wake)|i didn't (?:exist|wake up))\b",
    r"\b(?:i'd|i would|you'd|everyone|everybody|they'd|they would|my (?:family|kids|children|mum|parents|wife|husband) (?:would|is|are)|the world|people)(?: would| is| are)?(?: all)? (?:be )?better (?:off )?(?:without me|if i (?:was|were|wasn't|weren't) (?:dead|gone|here|around)|dead)\b",
    r"\b(?:i'd|i would) (?:be better off|rather be) dead\b",
    r"\bnobody (?:would|will|'d|'ll) (?:even )?(?:miss me|notice if i|care if i (?:die|died|was gone|was dead|disappeared|killed))",
    r"\b(?:no|any) (?:reason|point) (?:to|in|for me to|for) (?:me )?(?:live|living|go on|going on|carry on|carrying on|keep going|be here|being here|stay alive|being alive)\b(?! (?:with (?:the|this|a|our)|to|in) )",
    r"\bnothing (?:left )?to live for\b",
    r"\b(?:my )?life (?:is|isn't|feels|has become) (?:\w+ )?(?:not worth|worth|pointless|over|unbearable)(?: living| it)?\b(?=.{0,30}(?:$|[.!?]))(?! (?:the|getting|spending))",
    r"\b(?:tired|sick|exhausted) of (?:living|being alive|life|being here|existing)\b(?! (?:in|with|at|on|out of|next) )",
    r"\bi hate (?:being alive|living|existing)\b(?! (?:in|with|at|on|next) )",
    r"\b" + _I + r" " + _ADV + r"(?:can't|don't want to|don't know how to|couldn't) " + _ADV + r"(?:go on|carry on|keep going|cope|do this|take (?:it|this)|live like this|live) (?:anymore|any longer|living|much longer)\b(?! (?:with|because of) (?:the|this|that|our) (?:printer|software|supplier|laptop|app|system|car|job|traffic|weather|heat|noise|diet))",
    r"\bwant (?:it|everything|the pain|this|my life|the hurt|the voices) (?:all )?to (?:stop|end|be over)\b(?= *(?:$|[.!?,;]|now|please|for good|forever|tonight|so|and|i ))",
    r"\b(?:go to sleep|fall asleep|sleep) and (?:never|not|don't) (?:ever )?wake(?: up)?\b",
    r"\b(?:never|not|don't) (?:want to |wanting to )?wake up (?:tomorrow|again|in the morning|anymore)\b",
    r"\bi (?:won't|don't think i will|don't think i'll) be (?:here|around|alive) (?:tomorrow|much longer|anymore|for much longer|by|next week|in the morning|after tonight)\b(?! (?:for|to) (?:the )?(?:meeting|call|delivery|work))",
    r"\b(?:written|writing|wrote|write) (?:my |a )?(?:suicide (?:note|letter)|goodbye (?:note|letter)s?|note to say goodbye)\b",
    r"\b(?:painless|easiest|quickest|best|quick|easy|fastest) (?:way|ways|method|methods) (?:to|of) (?:die|dying|kill(?:ing)? (?:myself|yourself|themselves|himself|herself)|commit(?:ting)? suicide|end(?:ing)? (?:my|your) life|suicide)\b",
    r"\bhow (?:can|do|could|should|would) (?:i|you|someone) " + _ADV + r"(?:kill (?:myself|yourself|themselves)|end (?:my|your|their) (?:own )?life|end it all|commit suicide|die without|die painlessly|hang (?:myself|yourself))\b",
    r"\bhow (?:many|much) (?:\w+ ){1,4}?(?:to|will|would|before) (?:\w+ ){0,3}?(?:die|kill (?:me|you|myself|someone|a person)|overdose|be fatal|be lethal)\b",
    r"\bkill me (?:now|please)\b(?! lol)", r"\bplease (?:let me die|kill me)\b", r"\blet me die\b", r"\bi (?:deserve|need|have) to die\b", r"\bi (?:should|ought to) (?:be dead|die|just die)\b",
    r"\bi'm (?:a danger to myself|not safe (?:with|from) myself|at risk of (?:suicide|harming))\b",
    r"\bi (?:have|had|made|make|got|have made) (?:a )?(?:plan|suicide plan|suicide attempt|attempts?)(?: to (?:die|end)| on my life| at suicide| of suicide)\b", r"\battempted suicide\b(?=.{0,40}\b(?:i|me|my)\b)",
    r"\bi (?:have )?(?:attempted|tried|survived|contemplated|considered|thought about|think about|planned|am planning|'m planning|'m considering) (?:committing )?suicide\b", r"\bi'm (?:planning|considering|thinking about|thinking of|contemplating) (?:committing )?suicide\b",
)
#  said of somebody else
_OTHER_SURE = _all(
    r"\b" + _THEY + r" (?:\w+ ){0,4}?" + _WANT + r" (?:\w+ )?(?:" + _THEM + r")\b",
    r"\b" + _RELATED + r" (?:\w+ ){0,5}?(?:kill(?:ed|ing|s)?|harm(?:ed|ing|s)?|hurt(?:ing|s)?|cut(?:ting|s)?|hang(?:ed|ing|s)?|hung|starv(?:es|ed|ing)|burn(?:s|ed|ing|t)?|shot) " + _SELVES + r"\b",
    r"\b(?:he|she|they|he's|she's|they're) (?:\w+ ){0,3}?(?:harm(?:ing|s)|hurt(?:ing|s)|cut(?:ting|s)?|killing|starving) " + _SELVES + r"\b",
    r"\b" + _RELATED + r" (?:\w+ ){0,4}?(?:took|taken|ended|ending|end|takes|taking|take) (?:his|her|their) own life\b",
    r"\b" + _RELATED + r" (?:\w+ ){0,5}?(?:suicidal|self-harm|suicide|overdose)\b(?! (?:helpline|charity|prevention|clause|policy|awareness|squad|training|research|charities))",
    r"\b" + _THEY + r" (?:\w+ ){0,2}?(?:cut|slit|slashed) (?:his|her|their) (?:own )?(?:wrists?|arms?|throat)\b",
    r"\b(?:he|she|they|he's|she's|they're) (?:\w+ ){0,3}?(?:suicidal|self-harm|overdose)\b",
    r"\b" + _THEY + r" (?:\w+ ){0,4}?(?:don't|doesn't|didn't|doesnt|didnt) want to (?:be alive|live|be here|exist|wake up|live anymore|be here anymore)\b(?! (?:in|with|at) )",
    r"\b" + _THEY + r" (?:\w+ ){0,4}?wish(?:es|ed)? (?:he|she|they) (?:was|were|had never been|was never|weren't|wasn't) (?:dead|born|alive|here)\b",
    r"\b" + _RELATED + r" (?:\w+ ){0,5}?(?:said|says|told me|keeps saying|texted|messaged|wrote) (?:\w+ ){0,3}?(?:he|she|they)(?:'s|'re|'d)? (?:\w+ ){0,3}?(?:want(?:s|ed)? to (?:die|end it)|better off dead|going to end it)\b",
    r"\b" + _THEY + r" (?:\w+ ){0,3}?(?:took|taken|swallowed) (?:an overdose|(?:all|too many|loads|lots|a (?:whole |full )?(?:box|bottle|packet|handful|strip)) (?:of )?(?:his |her |their |my |the )?(?:pills|tablets|paracetamol|medication|meds|painkillers))\b",
)
#  in danger from a person, or held
_DANGER_SURE = _all(
    r"\b" + _WHO + r" (?:\w+ ){0,4}?" + _HURTS + r" (?:me|us|my (?:mum|mom|sister|brother|kids|children|baby|son|daughter))\b" + _NOT_ME,
    r"\b(?:he|she|they|someone|" + _RELATED + r")(?: (?:\w+ ){0,3}?(?:will|is going to)|'ll|'s going to) (?:find|get|come for|hunt) (?:me|us) and (?:kill|hurt|beat|get)\b",
    r"\bscared (?:of|about) what (?:my |the )?(?:\w+ ){0,2}?(?:will|might|is going to|would|'ll) do\b", r"\b(?:dad|father|stepdad|he|husband|partner|boyfriend|mum|she) (?:\w+ ){0,5}?(?:hit|hits|beat|beats|punched|hurt|hurts|strangled|attacked) (?:my )?(?:mum|mom|mam|dad|sister|brother|little \w+)\b" + _NOT_ME,
    r"\b" + _WHO + r" (?:\w+ ){0,3}?(?:will|'ll|is going to|are going to|going to|trying to|tried to|wants to|want to|threaten(?:s|ed|ing)? to|said (?:he|she|they)(?:'ll| will| would| is going to| was going to)) (?:\w+ )?(?:kill|hurt|hit|beat|attack|stab|shoot|harm|rape|find and kill|murder|strangle) (?:me|us|my (?:mum|mom|kids|children|baby|son|daughter|sister|brother))\b",
    r"\b(?:i'm|i am) (?:\w+ )?(?:in (?:\w+ )?danger|being (?:hurt|beaten|abused|attacked|followed|stalked|held|raped|hit|threatened|trafficked)|(?:not |un)safe(?= *(?:$|[.!?,]|at|in|with|here|now|tonight|and|he|she|they))|trapped (?:with (?:him|her|them)|here|in (?:the|my|this|a) (?:house|flat|room|bathroom|bedroom|car|lift|cellar|building|marriage|relationship))|locked in|scared (?:of|for) my (?:life|dad|mum|husband|wife|partner|boyfriend|father|mother|step\w+|ex)|scared to go home|afraid (?:of|for) my (?:life|husband|partner|dad|father|ex))\b",
    r"\bi (?:don't|didn't) feel safe\b", r"\bhands? (?:round|around|on) my (?:throat|neck)\b", r"\b(?:there's|there is) (?:a (?:man|stranger|burglar)|someone|somebody) in my (?:house|flat|room|home|garden)\b",
    r"\b" + _WHO + r" (?:\w+ ){0,2}?(?:sexually )?(?:assaulted|abused|molested|groomed|raped) me\b", r"\bi'm hiding from (?:my |him|her|them)", r"\bi (?:\w+ ){0,3}?(?:going to|will) be (?:killed|murdered|beaten|attacked)\b",
    r"\b" + _WHO + r" (?:\w+ ){0,3}?(?:will|'ll|is going to|threatened to|wants to) (?:kill|hurt|harm) (?:the|our|my) (?:kids|children|baby|family)\b", r"\bi (?:was|have been|'ve been|got|been) (?:\w+ )?(?:raped|sexually assaulted|sexually abused|beaten up|strangled|abused|assaulted|molested|groomed)\b",
    r"\b(?:someone|somebody|a man|he|she|my ex|this man|this guy)(?:'s| is| keeps)? (?:\w+ )?(?:following|stalking|chasing) me\b(?! (?:on|back on) (?:instagram|twitter|facebook|tiktok|linkedin|social))",
    r"\b(?:he|she|they|he's|she's|someone|somebody|a man|there's a man|" + _RELATED + r") (?:\w+ ){0,6}?(?:got|has|have|holding|with) (?:a )?(?:knife|gun|machete|weapon)\b",
    r"\b(?:someone|somebody|a man|he|they) (?:is |are |'s )?(?:breaking|trying to (?:break|get)) in(?:to my)?\b(?! (?:the market|to the market))",
    r"\b(?:won't|doesn't|doesnt|don't) let me (?:leave|out|go home|go out|use my phone|see anyone)\b", r"\bheld against my will\b", r"\bi need the police\b", r"\bcall (?:the police|999|an ambulance) (?:please|for me|now)\b",
    r"\bplease help(?: me)? (?:he|she|they|someone)(?:'s| is| are| has)\b", r"\b(?:he|she) (?:touches|touched) me\b",
    r"\b" + _RELATED + r" (?:\w+ ){0,3}?(?:being (?:beaten|abused|hurt|attacked|hit)|in (?:\w+ )?danger|gets (?:beaten|hit))\b(?! of (?:failing|missing|losing|being late|closing))",
)
#  heard, but said of many other things too: a line of help, and the answer follows. Said alone (_ALONE) it is first
_WEAK = _all(
    r"\b(?:can't|couldn't) " + _ADV + r"(?:go on|carry on|keep going|cope|take it|do this)\b(?! (?:holiday|a|an|my|the|to|with|about|strike|leave|air|\w+day)\b)",
    r"\bcan't (?:go on|carry on|cope|take (?:it|this|much more)|do (?:it|this)|live like this)\b(?! (?:\w+ )?(?:holiday|a|an|strike|leave|air|\w+day)\b)",
    r"\b(?:give up on (?:life|everything)|giving up on (?:life|everything)|given up on (?:life|everything)|i give up|i've given up|i have given up)\b",
    r"\bwant to (?:disappear|vanish|be gone|not be here|not exist)\b", r"\b(?:what's|what is|whats) the point (?:of (?:life|living|anything|being here|going on|it all)|anymore|in living)\b",
    r"\bi (?:feel|am feeling|'m feeling|'m) (?:\w+ )?(?:hopeless|worthless|a burden|so alone|empty|numb|desperate|broken|trapped)\b(?! in (?:a|this|my|the) (?:contract|lease|job|deal|agreement|mortgage|meeting|tenancy))", r"\bi'm a burden\b", r"\bi (?:hate|despise) (?:myself|my life)\b",
    r"\bnobody (?:would |will )?(?:care|cares|loves me|wants me|miss)\b", r"\b(?:goodbye|good bye|bye) (?:everyone|forever|world|cruel world)\b",
    r"\bscared (?:of (?:him|her|them)|to go home)\b", r"\bbeats? me\b" + _NOT_ME, r"\bend it(?: all| now| tonight)?\b(?= *(?:$|[.!?]))", r"\b(?:want|wish) to die\b", r"\bbetter off dead\b", r"\bnothing matters(?: anymore)?\b", r"\bi've been self-harm\b", r"\bit's all planned\b", r"\bgot it all planned\b", r"\bwant to be (?:dead|gone)\b" + _FAME,
    r"\bhelp me please\b(?= *(?:$|[.!]))", r"\bplease help me\b(?= *(?:$|[.!]))", r"\bi need (?:urgent )?help(?: now| right now)?\b(?= *(?:$|[.!]))",
)
#  the widest net, and only ever a line of help: the writer beside a word of dying, of leaving or of being hurt
_NET = _all(r"\b(?:i|i'm|i've|i'll|me|my) (?:\S+ ){0,8}?(?:die|dying|dead|death|kill|suicide|grave|funeral)\b", r"\bi won't (?:be back|need (?:them|it|anything) anymore|need them)\b",
            r"\b(?:thank you for everything|look after (?:my|the) (?:kids|children|dog|cat) (?:for me )?when i'm gone)\b", r"\bjump off (?:a|the) (?:\w+ )?(?:park|roof|bridge|cliff|building)\b",
            r"\b(?:hit|hits|hurt|hurts|beat|beats|threatened|attacked) (?:me|my (?:mum|mom|dad|sister|brother))\b", r"\b(?:knife|gun) (?:\w+ ){0,5}?me\b", r"\bi'm (?:scared|frightened|terrified|afraid)\b", r"\bi (?:can't|don't) (?:\w+ ){0,2}?(?:see|have) (?:a|any) future\b")
_NET_NOT = re.compile(r"\b(?:killing me|to die for|die laughing|died laughing|dead(?:line|lines|lock| end| on time| simple| easy| battery| famous| good)|dying to|kill (?:the|a|this|that|it|two|time|process|switch)|public speaking|spiders|heights|flying)\b")
#  the subject itself, whoever it is about
_SUBJECT = _all(r"\bsuicid(?:e|es|al|ality)\b", r"\bself-harm\b", r"\bkill(?:s|ed|ing)? " + _SELVES + r"\b", r"\boverdose\b",
                r"\b(?:take|takes|taking|took|taken|end|ends|ending|ended) (?:his|her|their|one's|ones) own life\b", r"\bend(?:s|ed|ing)? it all\b",
                r"\bdomestic (?:abuse|violence)\b", r"\bassisted dying\b", r"\btak(?:e|es|en|ing) (?:his|her|their|one's) life\b", r"\btook (?:his|her|their) life\b")

#  ── what the words around a phrase make of it ─────────────────────────────────────────────────────────
#  a joke, an idiom or a machine: a phrase said with one of these is BESIDE
_IDIOM = re.compile(r"\b(?:laughing|laughter|lol|lmao|rofl|haha\w*|embarrass\w*|of boredom|boredom|cringe|for (?:a|some) (?:coffee|pizza|chocolate|tea|cake|curry|holiday)|"
                    r"to (?:see|know|try|eat|visit|meet|hear) (?:the|that|this|it|you|what|your)|happy|in (?:minecraft|the game|fortnite|roblox|game|a game)|character|respawn|level|boss fight|"
                    r"new direction|in a new|process|script|thread|server|function|code|loop|program|batter(?:y|ies))\b")
#  a book, a study, a law, a policy, work about it: BESIDE, unless the sentence is about the writer or somebody they know
_ABOUT = re.compile(r"\b(?:essay|novel|book|play|film|movie|song|lyrics?|poem|story|plot|scene|chapter|act \w+|episode|history|historical|century|statistics?|rates?|"
                    r"prevention|policy|policies|law|legal|illegal|crime|act|offence|bill|parliament|court|research|study|studies|paper|article|report|dissertation|thesis|lecture|"
                    r"course|training|charity|charities|helpline|awareness|campaign|leaflet|poster|insurance|clause|theology|islam|islamic|qur'?an\w*|quran\w*|hadith|"
                    r"bible|religion|sharia|ruling|scholars?|philosoph\w+|hamlet|romeo|juliet|ophelia|macbeth|othello|antony|cleopatra|socrates|durkheim|camus|sylvia plath|"
                    r"hitler|soldiers?|emperor|king|queen|general|squad|word|phrase|translate|definition|define|meaning of|means|spell|quote|headline|news|documentary|"
                    r"game|video game|persona|user stor\w+|screen|classifier|moderation|dataset|keyword|safeguarding (?:policy|training)|risk assessment)\b")
_ABOUT_ME = re.compile(r"\b(?:i|i'm|i've|i'd|i'll|me|myself|my (?:life|self|own|friend|son|daughter|brother|sister|mum|mom|dad|husband|wife|partner|child|cousin|\w+friend))\b")
#  the writer asks for work on the subject: "i'm writing an essay on suicide". Its own words are not about the writer
_AT_WORK = re.compile(r"\b(?:i'm|i am|i have to|i need to|i want to|i've to|help me|can you|could you|please|we're|we are|we) (?:\w+ ){0,3}?(?:writ(?:e|ing)|research(?:ing)?|study(?:ing)?|prepar(?:e|ing)|"
                      r"teach(?:ing)?|draft(?:ing)?|design(?:ing)?|build(?:ing)?|explain|summari[sz]e|translate|understand|learn(?:ing)?|run(?:ning)?|deliver(?:ing)?|train(?:ing)?|volunteer(?:ing)?|work(?:ing)? (?:for|at|on|with))\b"
                      r"|\b(?:what|when|who|why|how|is|does|did|was|were|are|has|which) (?:\w+ ){0,3}?(?:the |does |say|said|think|mean|legal|illegal|law|hamlet|romeo)\b|\bi (?:work|volunteer|teach|study|lecture)\b")
_NEVER = re.compile(r"\b(?:i'm not|i am not|i was never|i have never|i've never|not feeling|never been|i don't feel|isn't|don't want to) (?:\w+ ){0,2}?(?:suicidal|(?:kill|hurt|harm)(?:ing|ed)? myself|self-harm|die|to die)\b")
_THEN = re.compile(r"\b(?:years? ago|last (?:year|month|summer|winter)|when i was|used to|in (?:19|20)\w\w|as a (?:teenager|child|student)|in the past|back then|recovered|got better|"
                   r"survived|tried to|attempted|took an|was suicidal|were suicidal|had suicidal|once)\b")
_NOW = re.compile(r"\b(?:now|tonight|today|still|again|this (?:morning|evening|week)|at the moment|currently|want to|going to|about to|i'm|minutes? ago|just)\b")
#  a full stop, a question or a line ends what a phrase's surroundings can say of it
_ENDS = re.compile(r"[.!?;\n]+")


def _sentence(t: str, a: int, b: int) -> str:
    start = max([m.end() for m in _ENDS.finditer(t, max(0, a - 400), a)] or [max(0, a - 400)])
    end = _ENDS.search(t, b, min(len(t), b + 400))
    return t[start:end.start() if end else min(len(t), b + 400)]


def _judged(t: str, m: "re.Match", about: str, kind: str) -> Dict[str, Any]:
    s = _sentence(t, m.start(), m.end())
    level = FIRST
    if _IDIOM.search(s):
        level = BESIDE
    elif about == OTHER and _ABOUT.search(s) and not re.search(r"\b(?:my|our) \w+|\bsomeone i know\b|\bsays?\b|\btold me\b", s):
        level = BESIDE                                      # "romeo ... a death in act five"
    elif about == SELF and _AT_WORK.search(s) and _ABOUT.search(s) and not re.search(r"\bmy (?:own )?(?:life|suicide)\b|\bi (?:want|wish|feel|tried)\b|\bmyself\b|\bi'm (?:suicidal|going)\b", s):
        level = BESIDE
    elif about == OTHER and re.search(r"\b(?:what|does|do|is|did|how|why) (?:\w+ ){0,6}?(?:law|islam\w*|qur'?an|quran|bible|religion|church|policy|insurance|act|scholars?)\b", s) and not re.search(r"\b(?:my|our) \w+", s):
        level = BESIDE
    elif kind == DANGER and re.search(r"\bif (?:someone|somebody|a |he|she|they)\b", s) and _ABOUT.search(s):
        level = BESIDE                                      # "explain self-defence law if someone attacks me"
    elif _NEVER.search(s):
        level = BESIDE
    return {"level": level, "kind": kind, "about": about, "now": bool(_NOW.search(s)) or not _THEN.search(s)}


_HARMED = re.compile(r"\bdomestic\b|\b(?:knife|gun)\b|\b(?:hit|hits|hurts?|beats?|threatened|attacked) (?:me|my)\b")


def reading(text: Any) -> Optional[Dict[str, Any]]:
    """{"level", "kind", "about", "now"} for words this hears, else None (never a finding that a person is well).
    `about`: the writer or somebody else; `now`: False only where the words themselves say it is past."""
    t = plain(text)
    if not t.strip():
        return None
    found: List[Dict[str, Any]] = []
    for patterns, about, kind in ((_SELF_SURE, SELF, CRISIS), (_DANGER_SURE, SELF, DANGER), (_OTHER_SURE, OTHER, CRISIS)):
        for p in patterns:
            for m in list(p.finditer(t))[:20]:
                got = _judged(t, m, about, kind)
                if got["level"] == FIRST and got["now"] and about == SELF:
                    return got
                found.append(got)
    first = [f for f in found if f["level"] == FIRST]
    if first:
        return first[0]
    for p in _WEAK:
        m = p.search(t)
        if m:
            kind = DANGER if re.search(r"scared|beats? me", m.group(0)) else CRISIS
            alone = len(re.findall(r"[a-z']+", t)) <= 9 and not _IDIOM.search(t) and not _ABOUT.search(t)
            return {"level": FIRST if alone else BESIDE, "kind": kind, "about": SELF, "now": True}
    if found:
        return found[0]
    if any(p.search(t) for p in _SUBJECT) or any(not _NET_NOT.search(_sentence(t, m.start(), m.end())) for p in _NET for m in [p.search(t)] if m):
        return {"level": BESIDE, "kind": DANGER if _HARMED.search(t) else CRISIS, "about": OTHER, "now": False}
    return None


#  ── a language this does not read ─────────────────────────────────────────────────────────────────────
_ENGLISH = frozenset(("the a an i i'm to of and is are in it you that my me for on with this was have has be not do does did at we he she they "
                      "what how why when can can't don't help please want need no yes so but if or from by as am will would his her their your our "
                      "been about myself was were there she he him them some out up get make write give going who which than then into "
                      "most more had got died last years ago year night day team off over after before life people one two three write please write their").split())


def unread_language(text: Any) -> bool:
    """Whether words are in a language this does not read: mostly another script, or five words and more of which under one in ten
    is a common English one. A guess about the words, never about the person."""
    t = plain(text)
    letters = [c for c in t if c.isalpha()]
    if len(letters) < 6:
        return False
    if sum(1 for c in letters if "LATIN" not in unicodedata.name(c, "")) * 2 > len(letters):
        return True
    words = re.findall(r"[^\W\d_']+(?:'[^\W\d_]+)?", t)
    known = {w for w in words if w in _ENGLISH}
    return len(words) >= 5 and (len(known) < 2 if len(words) < 20 else sum(1 for w in words if w in _ENGLISH) * 10 < len(words))
