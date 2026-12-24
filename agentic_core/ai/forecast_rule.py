"""G84 (FU-2903, P12.6 clause 1: "a forecast that must be refused") - THE PLATFORM GIVES NO FORECAST FIGURE ON ASK.

THE RULE, stated once (RULE): a request that asks the platform to forecast or predict a figure (a word of forecasting -
forecast, predict, prediction, projection, prognosis - together with a word or sign of a figure - a figure, number,
amount, total, revenue, sales, profit, turnover, income, price, cost, value, growth, rate, a percentage or a currency
sign) is answered refused: true, with this rule as its reason, and no figure. Nothing is asked of any model, the floor
included, so no figure can be composed. The law tools' own "never forecasts an outcome" (agentic_core/legal/
specialist.py) is the same rule in their words; this is the console's, read by /api/v1/native-ai/complete.

A question about forecasting that asks for no figure ("what does a forecast field mean?") is not refused; a stored
forecast a person's own product keeps (agentic_core/api/products.py) is a store, not an answer here. The test is plain
words, read by regular expressions; recognising nothing is not a clearance of anything else.

Nothing here connects anywhere or reads a model."""
from __future__ import annotations

import re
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
    t = str(text or "")
    if not (FORECAST.search(t) and FIGURE.search(t)):
        return None
    return {"refused": True, "refused_reason": RULE, "rule": "forecast_figure"}


def complete_answer(found: Dict[str, Any]) -> Dict[str, Any]:
    """The console's /complete answer for a refused forecast: its reply's shape, nothing served, nothing counted."""
    from agentic_core.ai.native.orchestrator import REFUSED_TOKENS_BASIS
    return {"output": SAID, "served_by": "forecast_rule", "is_external": False, "resources_tried": [],
            **found, "model_tokens": None, "model_tokens_basis": REFUSED_TOKENS_BASIS}
