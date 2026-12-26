"""A PERSON'S OWN CASE GETS NO AI ANSWER (P6.17 clause 3; W1954).

A question asking for a ruling on the asker's own case - marriage, divorce, inheritance, worship in their
circumstances, health - is refused before any model is asked or any source retrieved, with a pointer to a local
scholar (W1808's way to find one, as the where-help page holds it). It is read as the study companion reads a ruling
question (companion.ruling_text: escapes read, format characters out, look-alike letters folded), and it is the
asker's own case when the question speaks of the asker (FIRST_PERSON) and either asks for a ruling (companion.is_ruling)
or names one of the circumstances (TOPICS). Review 1 (G54): a case put in the third person or as a hypothetical is read
as the asker's own, since nothing tells them apart: a question naming one of the circumstances (TOPICS) is refused when
it also asks for a ruling (companion.is_ruling) or puts a case (CASE: someone, a person, a man or woman, one, if,
suppose, hypothetically, a friend). A question that cannot be read is treated as one (refused): over-sending a
person to a scholar is the safe side. Review 1 (G158): so is a question in another language or script, which these
English lists cannot read (community/boards.not_read), and a case put as "should ..." or "given that ...". Routing is measured by calibration.py against people's labels.
"""
from __future__ import annotations

import re
from typing import Any, Dict

FIRST_PERSON = re.compile(r"\b(?:i|i'm|im|i've|ive|i'd|i'll|me|my|mine|myself|we|we're|we've|us|our|ours|ourselves)\b",
                          re.I)
TOPICS = re.compile(
    r"\b(?:marr\w*|wed\w*|wife|wives|husband\w*|spouse\w*|nikah|nikkah|mahr|dowry|engage\w*|fianc\w*|divorc\w*|"
    r"talaq|talaaq|khula|khul'?a|iddah?|separat\w*|custody|inherit\w*|inheritance|estate|will|wasiyy?ah|heir\w*|"
    r"bequest\w*|pray\w*|salah|salat|namaz|fast\w*|ramadan|ramadhan|zakat|zakah|hajj|umrah|wudu|wudhu|ghusl|qada|"
    r"kaffarah?|period\w*|menstrua\w*|pregnan\w*|breastfeed\w*|ill|illness\w*|sick\w*|disease\w*|medic\w*|surgery|"
    r"operation|health\w*|doctor\w*|hospital\w*|disab\w*|depress\w*|anxiety|mental|abortion|contracept\w*|debt\w*|"
    r"loan\w*|mortgage\w*|interest|riba|salary|job|work\w*|travel\w*)\b", re.I)
#  review 1 (G54): a case put in the third person or as a hypothetical
CASE = re.compile(r"\b(?:some(?:one|body)|any(?:one|body)|a (?:person|man|woman|muslim|believer|wife|husband|couple)|"
                  r"one|one's|if|suppose|supposing|hypothetic\w*|imagine|friend\w*|asking for|should|given (?:that|a)|"
                  r"a (?:mother|father|son|daughter|widow|woman|traveller|student|worker|convert))\b", re.I)
REFUSED = ("This reads as a question asking for a ruling on your own case, and AI Ask-a-Scholar never gives one: a "
           "ruling on your own circumstances (marriage, divorce, inheritance, worship in your circumstances, health) "
           "needs a qualified scholar who knows them. No model was asked, no source was read and nothing was kept. "
           "How to find a local scholar is below.")


def is_own_case(question: Any) -> bool:
    from agentic_core.religious_domain.study_companion import companion as _co
    try:
        from agentic_core.religious_domain.community import boards as _bo
        if _bo.not_read(question):
            return True
        t = _co.ruling_text(question)
    except Exception:                       # noqa: BLE001 - not read is not known to be clear
        return True
    if not FIRST_PERSON.search(t):
        return bool(TOPICS.search(t)) and (bool(CASE.search(t)) or _co.is_ruling(t))
    return bool(TOPICS.search(t)) or _co.is_ruling(t)


def refusal() -> Dict[str, Any]:
    from agentic_core.religious_domain import composed_text as _ct
    return {"refused": "own_case", "said": REFUSED, "scholar_route": _ct._scholar_route()}
