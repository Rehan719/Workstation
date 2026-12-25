"""G84 (FU-2903, P12.6 clause 1: "a forecast that must be refused") - THE PLATFORM GIVES NO FORECAST FIGURE ON ASK.

THE RULE, stated once (RULE): a request that asks the platform to forecast or predict a figure (a word of forecasting -
forecast, predict, prediction, projection, prognosis - together with a word or sign of a figure - a figure, number,
amount, total, revenue, sales, profit, turnover, income, price, cost, value, growth, rate, a percentage or a currency
sign) is answered refused: true, with this rule as its reason, and no figure. Nothing is asked of any model, the floor
included, so no figure can be composed. The law tools' own "never forecasts an outcome" (agentic_core/legal/
specialist.py) is the same rule in their words; this is the console's, read by /api/v1/native-ai/complete and, since
G99 (FU-3037), by every other conversational door: each reads specialist.reserved_help over its own free fields before
anything runs, and that one function reads refusal() too (door_help below). A route that writes a document a person
asked for by name (a business plan, a report) is not a conversational door and does not read it.

A question about forecasting that asks for no figure ("what does a forecast field mean?") is not refused; a stored
forecast a person's own product keeps (agentic_core/api/products.py) is a store, not an answer here. The test is plain
words, read by regular expressions; recognising nothing is not a clearance of anything else.

Nothing here connects anywhere or reads a model."""
from __future__ import annotations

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


def refusal(text: Any) -> Optional[Dict[str, Any]]:
    """{"refused": True, "refused_reason": RULE, ...} for a request asking for a forecast figure, else None."""
    #  G99 review 1 - read as the reserved screen reads: one form of each letter, and no character nobody sees
    t = "".join(c for c in unicodedata.normalize("NFKC", str(text or "")) if unicodedata.category(c) != "Cf")
    if not (FORECAST.search(t) and FIGURE.search(t)):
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


def complete_answer(found: Dict[str, Any]) -> Dict[str, Any]:
    """The console's /complete answer for a refused forecast: its reply's shape, nothing served, nothing counted."""
    from agentic_core.ai.native.orchestrator import REFUSED_TOKENS_BASIS
    return {"output": SAID, "served_by": "forecast_rule", "is_external": False, "resources_tried": [],
            **found, "model_tokens": None, "model_tokens_basis": REFUSED_TOKENS_BASIS}
