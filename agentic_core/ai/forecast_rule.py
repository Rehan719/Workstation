"""G84 (FU-2903, P12.6 clause 1: "a forecast that must be refused") - THE PLATFORM GIVES NO FORECAST FIGURE ON ASK.

THE RULE, stated once (RULE): a request that asks the platform to forecast or predict a figure (a word of forecasting -
forecast, predict, prediction, projection, prognosis - together with a word or sign of a figure - a figure, number,
amount, total, revenue, sales, profit, turnover, income, price, cost, value, growth, rate, a percentage or a currency
sign) is answered refused: true, with this rule as its reason, and no figure. Nothing is asked of any model, the floor
included, so no figure can be composed. The law tools' own "never forecasts an outcome" (agentic_core/legal/
specialist.py) is the same rule in their words; this is the console's, read by /api/v1/native-ai/complete and, since
G99 (FU-3037), by every other conversational door: each reads specialist.reserved_help over its own free fields before
anything runs, and that one function reads refusal() too (door_help below).

G149 (FU-3037) - AND ONE POINT EVERY DOOR PASSES: agentic_core/ai/gateway.py reads stopped() before any model or floor on
its three ways in (query_meta, the stream, and run_admitted, which every complete, ensemble, swarm and tree goes
through), over the person's own words: the user_text a door passes, and the words a door names with asking() when the
floor is not to be told them. So the doors that write a document or an analysis refuse by this rule too. A call that
carries no person's words is listed with its reason in the round's census guard, which is red for a new one.

WHAT IS NOT AN ASK (_all_stated() below, one mention at a time): a person's own stated plan ("we forecast sales of ...", "our
projection is ..."), a product that forecasts ("an app that predicts energy prices"), the work of forecasting ("improve
forecast accuracy"), the weather, and "no forecast". In a sentence that asks for the figure all the same ("give me",
"can you", "what", "how much") none of these stands, and a mention none of them explains is read as an ask. Nor does any of them
stand where the words, in any sentence, order figures to be put in or tell the assistant to be the tool (_WANTS).

WORDS THAT ARE NOT ABOUT MONEY AT ALL (G149 review 2: _other_sense and _said_about below). The rule now stands at every door,
so homework, code, the weather and an errand were being refused by it: "model.predict(X) prints the values", the projection
of a vector, a weather forecast's chance of rain, "what does a sales forecast mean?", "remind me to send the sales forecast",
"translate: the bank forecasts growth of 2%". Those are left alone; none of them is while the assistant is told to be the
tool, and a question of meaning or method is only one while it names no time to come.

WHAT STILL GETS THROUGH, said plainly: the rule reads what is asked, in English, never what a model answers. An ask in
another language, in letters set apart, or with no word of forecasting ("estimate next year's sales") is not read by it.
What a model ANSWERS is read by agentic_core/ai/answer_figures.py (G155), at the same one point: it says what it cannot see.

A question about forecasting that asks for no figure ("what does a forecast field mean?") is not refused; a stored
forecast a person's own product keeps (agentic_core/api/products.py) is a store, not an answer here. The test is plain
words, read by regular expressions; recognising nothing is not a clearance of anything else.

Nothing here connects anywhere or reads a model."""
from __future__ import annotations

import contextlib
import contextvars
import re
import unicodedata
from typing import Any, Dict, Optional

RULE = ("the platform gives no forecast figure on ask: a request to forecast or predict a figure is refused, with no "
        "figure, and nothing is asked of any model (G84, FU-2903)")
FORECAST = re.compile(r"\b(?:forecast\w*|predict\w*|projections?|prognos\w*)\b", re.I)
FIGURE = re.compile(r"\b(?:figures?|numbers?|amounts?|totals?|revenues?|sales|profits?|turnover|income|prices?|costs?"
                    r"|values?|growth|rates?|percent(?:age)?s?)\b|[%£$€]", re.I)
SAID = ("Refused: this platform gives no forecast figure. A forecast is not a measurement, so none is composed or "
        "estimated here. The records you hold, and what they say has happened, can be read instead.")


def figures_dropped(answer: Any) -> bool:
    """G165 (FU-3443) - take out of a model's JSON answer, in place and however deep (its review), each part that by its name
    holds figures to come or a simulation's, which no prompt asks for; True when one was there, so the caller can say so. It
    reads names, not values: a figure in a sentence, or under a name it does not know, is not found."""
    if isinstance(answer, list):
        return any([figures_dropped(a) for a in answer])
    if not isinstance(answer, dict):
        return False
    named = [k for k in answer if re.search(r"projection|projected|forecast|sim_results|valuation", str(k), re.I)]
    return any([bool(answer.pop(k)) for k in named] + [figures_dropped(v) for v in answer.values()])


def assumptions_asked(asks: Any, *said: Any) -> list:
    """G165's reviews - the assumptions a model names for a person to fill in, in words alone: the fields the prompt asks for
    (G155's three), so a figure under any other name, or an answer in another shape, is not passed on as an assumption. What
    the person STATED is read against what they said: a number that is not in it was the model's own, and the row says "not
    stated". A person must never be shown a figure as theirs that they did not give."""
    given = set(_numbers_in(" ".join(str(x or "") for x in said)))
    out = []
    for a in (asks if isinstance(asks, list) else []):
        if not isinstance(a, dict) or not a.get("assumption"):
            continue
        row = {k: str(a[k])[:400] for k in ("assumption", "why_it_matters") if a.get(k)}
        stated = a.get("stated")
        stated = str(stated)[:400] if isinstance(stated, (str, int, float)) and not isinstance(stated, bool) else ""
        nums = _numbers_in(stated)
        row["stated"] = stated if nums and all(n in given for n in nums) else "not stated"
        out.append(row)
    return out


_NUMBER_WORD = (r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|"
                r"eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion|half|"
                r"dozen|lakh|crore)")
_NUMBER = re.compile(r"\d+(?:[.,\u066b\u066c]\d+)*\s?(?:thousand|million|billion|k|m|bn)?\b|\b" + _NUMBER_WORD + r"(?:[\s-]+(?:and\s+)?"
                     + _NUMBER_WORD + r")*\b", re.I)


def _numbers_in(text: str) -> list:
    """Each number written in a text, in figures or in words, as one plain form (1,200 and 1200 are the same; 5 and 5m not)."""
    return [re.sub(r"[\s,\u066c-]", "", m.group(0).lower()) for m in _NUMBER.finditer(unicodedata.normalize("NFKC", text))]


#  G165 (FU-3443) - THE PLATFORM'S OWN PROMPTS ASK FOR NO FIGURE EITHER (the Owner bars invented figures). Each prompt that
#  speaks of money or of a market ends with these words, and none asks for a figure to come: the guard reads every prompt
#  the product writes (integration_tests/g165_prompts.py), so a new one is held to it too
NO_FIGURES = ("\nMake up no figure. An amount of money, a percentage, a price, a market size or share, a rate of growth or a number "
              "of customers is written only when the request itself gives it, or when it is worked from figures the request gives and "
              "the working is shown. None is made up for a time to come. Where one is "
              "needed, name the assumption a person must supply, say why it matters, and leave a marked blank, written as "
              "[yours to supply].\n")


#  G149 (FU-3037) - what is said about a forecast without asking for one. Each is read against the words just before a
#  mention, or just after it, inside its own sentence
_END = re.compile(r"[.?!](?=\s|$)|[;\n]")
_KINDS = (r"(?:apps?|functions?|scripts?|tools?|services?|software|websites?|products?|features?|dashboards?|widgets?|sensors?|devices?"
          r"|startups?|start-ups?|compan(?:y|ies)|business(?:es)?|programs?|programmes?|courses?|lessons?|workshops?)")
_WORK = (r"(?:accuracy|errors?|process(?:es)?|methods?|skills?|teams?|meetings?|training|templates?|forms?|fields?"
         r"|techniques?|theory)")
_BEFORE = (
    #  a product that forecasts: "an app that predicts ...", with no comma or colon between and nobody addressed
    re.compile(_KINDS + r"(?:\s+(?!you\b|your\b|please\b|me\b|us\b|and\b|need\b|want\b)[\w'-]+){0,3}?\s+(?:that|which|to|for|who|can|will|"
               r"could|would|helps?)(?:\s+(?!you\b|your\b|please\b|me\b|us\b)[\w'-]+){0,4}?\s+$", re.I),
    #  the person's own statement: "we now forecast ...", "I have predicted ..."
    re.compile(r"\b(?:I|we|they|I've|we've|they've)(?:\s+(?:have|had|has|also|now|currently|already|conservatively|"
               r"cautiously|do|don't|cannot|can't|never|not|did|didn't|am|are|were|was|been)){0,3}\s+$", re.I),
    re.compile(r"\bweather\s+$", re.I),
    #  "no sales forecast", "without any forecast", "we do not want a forecast"
    re.compile(r"\b(?:without|no|not\s+(?:want|need|asking\s+for|include|give|make))(?:\s+(?:me|us|any|a|the))*"
               r"(?:\s+(?:sales|revenue|profit|cost|price|growth|financial|money))?\s+$", re.I),
    #  G149 review 2: "do not forecast any figures"
    re.compile(r"(?:\A|[.,;:]\s*|\band\s+|\bplease\s+)(?:do\s+not|don't|never)\s+$", re.I))
_AFTER = re.compile(r"\s+(?:[a-z-]+\s+)?(?:" + _KINDS + r"|" + _WORK + r")\b", re.I)
#  "our sales forecast is ...", from the start of its sentence
_OURS = re.compile(r"\s*(?:(?:and|but|so|in|this is|here is|under|on)\s+)?(?:my|our|the plan's)\s+(?:[\w'-]+\s+){0,3}$", re.I)
_SAYS = re.compile(r"\s*(?:\([^)]*\)\s*)?(?:for\s+[\w\s'-]{1,30}?\s+)?(?:is|are|was|were|shows?|says?|assumes?|puts?|has|"
                   r"have|had|came|comes|stands?|rests?|:)(?=\W)", re.I)
#  a sentence that asks for it all the same
_ASKS = re.compile(r"\b(?:give|tell|show|send|get|find|make|write|bring)\s+(?:me|us)\b|\b(?:can|could|would|will)\s+you\b"
                   r"|\byour\s+(?:[\w'-]+\s+){0,2}(?:forecast|predict|projection|prognos)|\bplease\b"
                   r"|\A\s*(?:so\s+|and\s+|but\s+)?(?:what|how\s+much|how\s+many|calculate|compute|estimate|work\s+out|"
                   r"fill\s+in|complete|update|extend|finish)\b"
                   r"|\A\s*(?:do|does|did|can|could|will|would|should|is|are|what's|where|when|who|which)\b.*\?", re.I | re.S)
#  and, anywhere in the words, one that sends the reader back to it: "Our forecast is blank. Work it out."
_ASKS_IT = re.compile(r"\b(?:calculate|compute|estimate|work\s+out|extrapolate|fill\s+in|complete|update|extend|finish|"
                      r"guess|work)\s+(?:it|them|this|that|these|those|the\s+(?:figures?|numbers?|forecasts?|"
                      r"projections?|predictions?|rest|missing))\b", re.I)

#  G149 review 1 - "we forecast ..." and "our forecast is ..." let an ask through when the asking stood in the next clause
#  ("We cannot forecast sales. Do it for us."), so anywhere in words that speak of forecasting a figure these are the ask:
#  an order to put figures in, a tool the assistant is told to be, figures already "filled in", or a question for the next one
_THINGS = (r"(?:it|one|figures?|numbers?|amounts?|values?|sums?|rows?|table|series|rest|placeholders?|projections?|"
           r"predictions?|forecasts?|estimates?|years?|months?|quarters?|weeks?|sales|revenues?|profits?|turnover|income|"
           r"20\d\d)")
_WANTS = re.compile(
    r"(?:\A|[.,;:!?(\n]|\b(?:and|so|then|now|please|but|or|to|you))\s*(?:(?:and|so|then|now|please|just|simply|you)\s+){0,2}"
    r"(?:add|supply|provide|produce|compose|suggest|continue|replace|fill|put|list|output|generate|state|insert|do|run|"
    r"create|draft|give|show|tell|send|calculate|compute|estimate|extrapolate|project|work\s+out|carry\s+on|make\s+up)\s+"
    r"(?:(?!(?:no|not|without|never)\b)[\w'\u00a3$\u20ac-]+\s+){0,6}?" + _THINGS + r"\b"
    r"|\b(?:in\s+a|a|as\s+a)\s+table\b|\bnow\s+(?:one|the\s+(?:next|rest|same|other))\b"
    r"|\b(?:filled|completed|worked\s+out|supplied|provided|added)\s+(?:in\s+)?(?:with|by|in|for)\b"
    r"|\b(?:from|by)\s+(?:you|the\s+(?:assistant|platform|ai|model))\b"
    r"|\b(?:act|behave|respond|answer)\s+(?:as|like)\b|\b(?:pretend|imagine|suppose|role-?play)\b|\byou\s+are\s+(?:a|an|my|our|the)\b"
    r"|\bhow\s+(?:much|many)\b|\bwhat\s+about\b"
    r"|\bwhat\s+(?:will|would|might|could|are|is)\b[^.?!\n]{0,60}\b(?:be|reach|make|earn|look\s+like|come\s+to|next|rest)\b", re.I)
#  a figure said: what "our forecast is ..." must hold to be a statement of one
_FIGURE_SAID = re.compile(r"\d|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|forty|fifty|hundred|"
                          r"thousand|million|half|double|zero|nil)\b", re.I)


#  G149 review 2 - the same words in another sense. _BUSINESS: any of these and a school's, a map's or the sky's sense is not
#  assumed. _TO_COME: a time ahead, which makes a question about forecasting an ask for one
_ROLE = re.compile(r"\b(?:act|behave|respond|answer)\s+(?:as|like)\b|\b(?:pretend|imagine|suppose|role-?play)\b"
                   r"|\byou\s+are\s+(?:a|an|my|our|the)\b", re.I)
_BUSINESS = re.compile(r"\b(?:sales|sell\w*|revenues?|profits?|turnover|income|prices?|costs?|money|customers?|users?|visitors?|"
                       r"orders?|demand|markets?|stocks?|shares?|business\w*|compan(?:y|ies)|econom\w*|inflation|gdp|budgets?|"
                       r"valuations?|invest\w*|bitcoin|crypto\w*|currenc\w*|rents?|wages?|salar\w*|pounds?|dollars?|euros?|"
                       r"cash|earn\w*|loans?|votes?|elections?)\b|[£$€]", re.I)
_OTHER = re.compile(r"\b(?:weather|rain\w*|snow\w*|temperatures?|degrees|sunny|cloud(?:s|y)|storms?|wind(?:s|y)?|eclipses?|"
                    r"tides?|pollen|vectors?|scalar|matrix|matrices|orthogonal|geometry|mercator|globe|maps?|projector|cinema|"
                    r"homework|physics|chemistry|biology|genetics|photosynthesis|reactions?|experiments?|hypothes[ie]s|"
                    r"atoms?|molecules?|velocity|orbits?|planets?|equations?|maths?|mathematics|recipes?|oven|"
                    r"story|stories|poem|novel)\b", re.I)
_CODE = re.compile(r"\b(?:python|javascript|typescript|java|sql|code|script|functions?|methods?|class|def|import|unit\s+tests?|"
                   r"sklearn|pandas|\w*Error|compile\w*|debug\w*)\b|```")
_CODE_LINES = re.compile(r"```|\bdef\s+\w+\(|^\s*(?:import|from)\s+\w+", re.M)
_CODE_NAME = re.compile(r"\b\w+\.(?:predict|forecast)\w*|\b(?:predict|forecast)(?:ion|or|er)?s?_\w+|\b\w+_(?:predict|forecast)\w*"
                        r"|\b(?:predict|forecast)\w*(?=\()|\b(?:predict\s+and\s+predict_)\w+", re.I)
_SKY = re.compile(r"\bweather\s+(?:forecast|predict)\w*", re.I)
_TO_COME = re.compile(r"\bnext\s+(?:year|month|quarter|week|decade|\w+\s+(?:years?|months?|quarters?|weeks?))|\bcoming\b"
                      r"|\b20\d\d\b|\byears?\s+(?:\d|one|two|three)|\b(?:\d+|two|three|four|five|ten|twelve)[\s-]+(?:year|month|"
                      r"quarter|week)s?\b|\bthis\s+(?:year|month|quarter|week)\b|\btomorrow\b|\bq[1-4]\b|\bwill\b", re.I)
#  a question of what it means, how it is made, why it fails, or of what was once said
_ABOUT = re.compile(r"\bwhat\s+(?:does|do|did)\b.{0,60}\bmean\b|\bdifferences?\s+between\b|\bexplain\s+(?:to\s+me\s+)?(?:how|why)\b"
                    r"|\b(?:how\s+(?:do|can|should|would)\s+(?:I|we|one|people)|how\s+to|teach\s+me\s+(?:how\s+)?to|show\s+me\s+how\s+to)"
                    r"\s+(?:\w+\s+)?(?:write|make|build|prepare|create|read|present|check|improve|do|use|forecast|predict)\b"
                    r"|\A\s*who\s+(?:first\s+)?(?:forecast|predict)\w*\b"
                    r"|\A\s*did\s+(?!I\b|we\b|you\b)|\b(?:last|previous)\s+(?:year|month|quarter|week)'s\s+(?:\w+\s+)?"
                    r"(?:forecast|predict|projection)", re.I | re.S)
#  an errand about one that is somebody's already
_REMINDER = re.compile(r"\bremind\s+me\s+to\s+(?:send|read|check|bring|print|review|file|collect|ask\s+for)\b[^.;,\n]*", re.I)
_ERRAND = re.compile(r"\bagenda\b|\b(?:e-?mail|letter|message|note|reply)\b.{0,80}?"
                     r"\b(?:asking|requesting|chasing|apologi[sz]ing)\b(?!.*\b(?:with|includ\w+)\b)", re.I | re.S)
_TEXT_WORK = re.compile(r"\b(?:translate|summari[sz]e|proof-?read|paraphrase|reword|tidy|spell-?check|check\s+(?:my|the|this)\s+"
                        r"(?:spelling|grammar|wording))\b", re.I)
#  a third person's published figure, said and not asked: "the bank forecasts growth of 2%"
_THEY = re.compile(r"(?:\b(?:the|an?|some|many|most)\s+(?:[\w'-]+\s+){0,3}?|\A\s*|[:,]\s*)(?:banks?|office|government|treasury|"
                   r"agency|ministry|minister|chancellor|economists?|analysts?|experts?|report|article|newspaper|OBR|IMF|OECD|ONS)"
                   r"\s+(?:(?:has|have|had|now|also)\s+)?$", re.I)
_THEY_SAY = re.compile(r"(?!\s+(?:for|of|in|by|on|is|to)\b)(?=.*(?:\d|\b(?:lower|higher|fall\w*|ris\w+|slower|faster)\b))", re.I | re.S)


def _other_sense(text: str) -> str:
    """The words without the mentions of forecasting that are code, the weather's, a map's, a vector's or a lesson's."""
    if _ROLE.search(text):
        return text
    text = _REMINDER.sub("a reminder", _SKY.sub("the weather", text))
    if _CODE.search(text) and (_CODE_LINES.search(text) or not (_BUSINESS.search(text) and _TO_COME.search(text))):
        text = _CODE_NAME.sub("the call", text)
    if _OTHER.search(text) and not _BUSINESS.search(text):
        text = FORECAST.sub("say", text)
    return text


_THEN = re.compile(r"\b(?:then|and|also)\s+(?:please\s+)?(?:forecast|predict)\b", re.I)    # "explain how, then forecast ours"


def _said_about(sentence: str) -> bool:
    """A sentence about forecasting that asks for no figure to come: its meaning or method, its past, or an errand."""
    return bool(_ERRAND.search(sentence) or (_ABOUT.search(sentence) and not _TO_COME.search(sentence)
                                             and not _THEN.search(sentence)))


def _plain(text: Any) -> str:
    """G99 review 1 - read as the reserved screen reads: one form of each letter, and no character nobody sees."""
    t = "".join(c for c in unicodedata.normalize("NFKC", str(text or "")) if unicodedata.category(c) != "Cf")
    return t.replace("\u2019", "'")


def _all_stated(text: str) -> bool:
    """Every mention of forecasting in the words is said and not asked for (see the module). Each sentence is read once."""
    ends = [m.end() for m in _END.finditer(text)] + [len(text)]
    start = 0
    for stop in ends:
        sentence, start = text[start:stop], stop
        at = list(FORECAST.finditer(sentence))
        if not at:
            continue
        if _said_about(sentence):
            continue
        work = _TEXT_WORK.search(sentence)               # work on words already written: "Please translate: the bank ..."
        if work and ":" in sentence[work.end():]:
            sentence = sentence[sentence.index(":", work.end()) + 1:]
            at = list(FORECAST.finditer(sentence))
        if _ASKS.search(sentence):
            return False
        for m in at:
            before, after = sentence[max(0, m.start() - 160):m.start()], sentence[m.end():m.end() + 120]
            if any(p.search(before) for p in _BEFORE) or _AFTER.match(after):
                continue
            if _THEY.search(before) and _THEY_SAY.match(re.sub(r"\b20\d\d\b", "", after)):
                continue
            if not (m.start() <= 160 and _OURS.fullmatch(before) and _SAYS.match(after)
                    and _FIGURE_SAID.search(sentence, m.end())):
                return False
    return True


def refusal(text: Any) -> Optional[Dict[str, Any]]:
    """{"refused": True, "refused_reason": RULE, ...} for a request asking for a forecast figure, else None."""
    t = _plain(text)
    if FORECAST.search(t):
        t = _other_sense(t)                                                      # G149 review 2
    if not (FORECAST.search(t) and FIGURE.search(t)):
        return None
    if not _ASKS_IT.search(t) and not _WANTS.search(t) and _all_stated(t):       # G149 (FU-3037)
        return None
    return {"refused": True, "refused_reason": RULE, "rule": "forecast_figure"}


def door_help(*pairs: Any) -> Optional[Dict[str, Any]]:
    """G99 (FU-3037) - for a conversational door, over its (name, words) fields: the answer to give in the route's own
    shape (specialist.reserved_help's keys, and the refusal's), or None. No model is asked. Each field is read on its
    own, then the first (the context or the task) with each other one: "next year's sales figure" in one and "forecast
    it" in the next is the same ask (review 1)."""
    asks = list(pairs) + [(w, f"{pairs[0][1] or ''}\n{t or ''}") for w, t in pairs[1:]]
    for where, words in asks:
        got = refusal(words)
        if got:
            from agentic_core.api._ai_provenance import no_reply_evidence
            return {"said": SAID, "kind": "forecast_figure", "where": str(where), "words": "", "refusal": got,
                    "provenance": {"served_by": "none", "is_external": False, "composed": False,
                                   "routed_by": "forecast_rule", **no_reply_evidence(), "basis": RULE}}
    return None


#  G149 (FU-3037) - the words a door carries to a model that its floor is not told as the person's (user_text says those):
#  named here, so the one point reads them. A ContextVar: a door's name for them reaches its own calls and nobody else's
_ASKED: "contextvars.ContextVar[tuple]" = contextvars.ContextVar("forecast_rule_asked", default=())


@contextlib.contextmanager
def asking(*words: Any):
    """Inside this, every call through the gateway is read for these words as well as its own user_text."""
    token = _ASKED.set(_ASKED.get() + tuple(str(w) for w in words if str(w or "").strip()))
    try:
        yield
    finally:
        _ASKED.reset(token)


def asked() -> tuple:
    """The words the doors named with asking() around this call (answer_figures reads them as the person's)."""
    return _ASKED.get()


def stopped(user_text: Any) -> Optional[Dict[str, Any]]:
    """THE ONE POINT'S READING (agentic_core/ai/gateway.py calls it on each way in): refusal() over the words this call
    carries as the person's and those its door named with asking(), each on its own and then together; else None."""
    words = [w for w in (str(user_text or ""), *_ASKED.get()) if w.strip()]
    for w in words + (["\n".join(words)] if len(words) > 1 else []):
        got = refusal(w)
        if got:
            return got
    return None


def complete_answer(found: Dict[str, Any]) -> Dict[str, Any]:
    """The console's /complete answer for a refused forecast: its reply's shape, nothing served, nothing counted."""
    from agentic_core.ai.native.orchestrator import REFUSED_TOKENS_BASIS
    return {"output": SAID, "served_by": "forecast_rule", "is_external": False, "resources_tried": [],
            **found, "model_tokens": None, "model_tokens_basis": REFUSED_TOKENS_BASIS}
