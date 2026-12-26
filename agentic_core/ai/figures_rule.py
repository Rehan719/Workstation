"""G155 (FU-3443) - NO PROMPT OF THE PLATFORM'S OWN ASKS A MODEL FOR A FIGURE IT CANNOT KNOW.

agentic_core/ai/forecast_rule.py refuses a PERSON's ask for a forecast figure. The platform's own prompts asked for them
all the same: a year's revenue, the size of a market, a valuation, a budget. A model has no source for any of these, so
each was an invented figure shown as an answer. The Owner's standing rulings exclude valuations, investors' material and
invented figures.

THE RULE, stated once (SAID_TO_THE_MODEL) and put into every prompt that touches money: use the figures the person stated,
and simple arithmetic on them, shown; for any other figure write "not stated" and name what the person must fill in.
Nothing here checks a model's answer: a model can still write a figure it was told not to, so what a page shows stays
labelled as what a model wrote.

THE CENSUS (asks_in, the guard's reading; integration_tests/test_g155_audit_gaps.py): every string in the code that asks
for a forecast, a projection, a valuation, a market's size or a number for its own sake is found by its words, and one
that is not under the rule or named with a reason is red. It reads words, so a new way of asking can pass it; it is a net,
not a proof."""
from __future__ import annotations

import re
from typing import List

SAID_TO_THE_MODEL = (
    "Figures: use only the figures the person stated above, and simple arithmetic on them, shown. State no other figure of "
    "money, market size, share, growth or return: where one is needed, write \"not stated\" and name what the person must "
    "fill in.")

_ASK = re.compile(
    r"\b(?:forecasts?|projections?|projected|project\s+(?:the\s+)?(?:revenue|outcome|sales|costs?)|valuations?|"
    r"market\s+siz\w+|market\s+share|T\.?A\.?M\b|S\.?A\.?M\b(?=\s*/)|SOM\b|ARR\b|MRR\b|EBITDA\b|ROI\b|IRR\b|NPV\b|LTV\b|CAC\b|"
    r"break[- ]?even|burn\s+rate|runway|exit\s+multiple|unit\s+economics|payback|gross\s+margin|growth\s+rate|"
    r"(?:revenue|sales|budget|cost)\s+(?:estimate|target|trajectory)s?|estimated\s+(?:cost|budget|revenue)|"
    r"(?:specific|with|use|be\s+specific\s+with)\s+numbers|use\s+of\s+funds|funding\s+requirements|"
    r"realistic\s+unit\s+costs?|investor-(?:ready|grade)|investment[/ ]funding)\b", re.I)
_NOT_AN_ASK = re.compile(
    r"\bnot\s+stated\b|\bno\s+(?:[\w,]+\s+){0,4}(?:forecast|figure|projection|valuation|number)|\bnever\b|\bdo(?:es)?\s+not\b"
    r"|\bdid\s+not\b|\bthe\s+person(?:'s)?\b|\bwithout\s+(?:a|any)\b|\bnothing\b", re.I)


def asks_in(text: str) -> List[str]:
    """The lines of a prompt, template or tool description that ask for a figure a model cannot know: a line that names
    one and does not, in the same line, leave it to the person."""
    out = []
    for line in re.split(r"\n|(?<=[.;])\s", str(text or "")):
        if _ASK.search(line) and not _NOT_AN_ASK.search(line):
            out.append(" ".join(line.split()))
    return out
