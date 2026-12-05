"""W1824 + W1825 (merged round M45) - the blinds: each reverts one fix and the guards go red.

    python scripts/round_tools/blinds.py .lane/blinds_w1824.py -k "test_w1824_ or test_w1825_"
"""

#  agentic_core/api/deliverables.py is a CRLF file: its anchors are written with "\r\n", as stored
BLINDS = [
    # W1824 L1 - a stage that does not read back: the acceptance is answered but never stored
    ("w1824 L1: the acceptance is not written to the deliverables store",
     "agentic_core/api/deliverables.py",
     '        d.setdefault("acceptances", []).append(rec)\r\n',
     "        pass\r\n"),
    # W1824 L2 - a typed price, where the ruled arithmetic computes it from the declared cost
    ("w1824 L2: a typed price",
     "agentic_core/api/pricing.py",
     "    price = round(cost_wst / (1.0 - r - m), 2)\n",
     "    price = 100.0\n"),
    # W1824 L3 - a double consumption: the peek a cycle takes its intake from counts events already consumed, so a
    # second cycle takes the same sale again
    ("w1824 L3: a consumed sale is offered to the next cycle again",
     "agentic_core/economy/revenue.py",
     '        if ev.get("vsb_id") == vsb_id and not ev.get("consumed"):\n            if ev.get("kind") == "revenue":\n',
     '        if ev.get("vsb_id") == vsb_id:\n            if ev.get("kind") == "revenue":\n'),
    # W1824 L3 - the cycle ignores the recorded events, so the sale is left pending
    ("w1824 L3: the cycle does not take the recorded sale",
     "agentic_core/api/economy.py",
     '            _events1824 = _p1824 if int(_p1824.get("events") or 0) > 0 else None\n',
     "            _events1824 = None\n"),
    # W1824 L4 - a cross-read: another person can accept a version of the founder's deliverable
    ("w1824 L4: the acceptance route reads another person's deliverable",
     "agentic_core/api/deliverables.py",
     '    _require_deliverable_access(found, u)\r\n    if not found.get("vsb_id"):\r\n',
     '    if not found.get("vsb_id"):\r\n'),
    # W1825 L4 - a cross-read: another person's journey summary is answered
    ("w1825 L4: the summary answers another person's journey",
     "agentic_core/api/genesis.py",
     "    if not isinstance(rec, dict) or not _journey_visible1736(rec, u):\n",
     "    if not isinstance(rec, dict):\n"),
    # W1824 L5 - an export without its provenance
    ("w1824 L5: the JSON export drops the deliverable's provenance",
     "agentic_core/api/deliverables.py",
     '                "ai_provenance", "created_at", "updated_at")\r\n',
     '                "created_at", "updated_at")\r\n'),
    # W1825 - a stored figure: the summary writes its figures into the journey's record
    ("w1825: the summary stores its figures",
     "agentic_core/api/genesis.py",
     "    return journey_summary1825(rec, u)\n",
     "    _s = journey_summary1825(rec, u)\n"
     "    from agentic_core.config import atomic_write_json as _aw\n"
     '    _aw(_journey_store() / f"{journey_id}.json", {**rec, "summary_figures": _s["figures"]})\n'
     "    return _s\n"),
    # W1825 - a figure read from a stored record, not computed from the stores
    ("w1825: the price figure is read from the journey's record",
     "agentic_core/api/genesis.py",
     '                    "price_wst": priced[0]["price_wst"] if priced else None,\n',
     '                    "price_wst": rec.get("price_wst"),\n'),
    # W1825 - the empty stage's sentence typed: "produced nothing" without the server's reason
    ("w1825: an empty stage says only 'produced nothing'",
     "agentic_core/api/genesis.py",
     '            "what": what if produced else (what if what.startswith(NOTHING1825) else f"{NOTHING1825}: {what}"),\n',
     '            "what": what if produced else NOTHING1825,\n'),
]
