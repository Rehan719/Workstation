"""THE RATING A CUSTOMER GIVES (merged round G56: W1926, P6.15 clause 1; FU-2835). Never inferred.

1. A rating is the customer's own: a whole score from 1 to 5 that the customer gave, the date they gave it (not after
   today), how they gave it (HOW_GIVEN), and their own words if they gave any; the entity's owner records it as given.
   It is kept on an answered or closed request, once (a second is refused; a rating stands as it was given).
2. NOTHING HERE INFERS ONE. No rating is made from a request's words, its state, its time to answer, a model or
   anything else: there is no function that does, and a request the customer did not rate is counted as not rated,
   never filled in. The summary is counts of the scores customers gave, and of requests not rated; no average or
   estimate stands in for a customer's word.
"""
from __future__ import annotations

import datetime
import re
from typing import Any, Dict

from agentic_core.config import store_lock
from agentic_core.customers import records as _rc
from agentic_core.customers import requests as _rq
from agentic_core.customers.records import CustomerRefused

SCORES = (1, 2, 3, 4, 5)
HOW_GIVEN = ("in writing", "in person", "by telephone", "on the customer's own form")
RATABLE = ("answered", "closed")
GIVEN_BY = "the customer, as they gave it; recorded by the entity's owner"
NEVER_INFERRED = ("A rating is only what a customer gave: none is inferred from a request, its words or its timing, and "
                  "a request the customer did not rate is counted as not rated.")


def give(vsb_id: str, request_id: Any, given: Any, who: str) -> Dict[str, Any]:
    if not isinstance(given, dict) or set(given) - {"score", "given_on", "how_given", "customer_words"}:
        raise CustomerRefused("A rating is {score, given_on, how_given, customer_words}: what the customer gave.")
    score = given.get("score")
    if isinstance(score, bool) or not isinstance(score, int) or score not in SCORES:
        raise CustomerRefused("A score is the whole number the customer gave, from 1 to 5.", field="score")
    on = given.get("given_on")
    if not isinstance(on, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", on):
        raise CustomerRefused("given_on is the date the customer gave it (YYYY-MM-DD).", field="given_on")
    try:
        datetime.date.fromisoformat(on)
    except ValueError:
        raise CustomerRefused("given_on is a real date (YYYY-MM-DD).", field="given_on") from None
    if on > datetime.datetime.now(datetime.timezone.utc).date().isoformat():
        raise CustomerRefused("given_on is after today: a rating is recorded once the customer gave it.",
                              field="given_on")
    how = given.get("how_given")
    if how not in HOW_GIVEN:
        raise CustomerRefused(f"How the customer gave it is one of: {', '.join(HOW_GIVEN)}.", field="how_given")
    rating = {"score": score, "given_on": on, "how_given": how,
              "customer_words": _rc.text(given.get("customer_words"), "customer_words", need=False),
              "given_by": GIVEN_BY, "recorded_by": str(who or "")[:120], "recorded_at": _rc.now()}
    with store_lock(_rc.path(vsb_id)):
        doc = _rc.read(vsb_id)
        r = _rq.request_of(doc, request_id)
        if r["state"] not in RATABLE:
            raise CustomerRefused(f"A request is rated by its customer once it is {' or '.join(RATABLE)}.", 409)
        if r.get("rating"):
            raise CustomerRefused("This request's rating is recorded already; it stands as the customer gave it.", 409)
        r["rating"] = rating
        _rc.write(vsb_id, doc)
    return r


def summary_of(doc: Dict[str, Any]) -> Dict[str, Any]:
    rated = [r["rating"]["score"] for r in doc["requests"].values() if isinstance(r.get("rating"), dict)]
    ratable = [r for r in doc["requests"].values() if r.get("state") in RATABLE]
    return {"given": {str(s): rated.count(s) for s in SCORES}, "rated": len(rated),
            "not_rated": sum(1 for r in ratable if not isinstance(r.get("rating"), dict)),
            "said": NEVER_INFERRED}


def blank_words(request: Dict[str, Any]) -> int:
    """FU-2922 (merged round G71) - a customer's erasure: the words they gave with a rating are blanked; the score, its
    date and how it was given stay, so the counts of scores given do not change after the fact. 1 if a rating was there."""
    rating = request.get("rating") if isinstance(request, dict) else None
    if not isinstance(rating, dict):
        return 0
    rating["customer_words"] = None
    rating["words_erased"] = True
    return 1
