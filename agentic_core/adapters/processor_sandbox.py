"""G97 (FU-2794; AP-28, P17.27) - THE PROCESSOR SANDBOX: an adapter shaped to a payment processor's TEST API, answered
ONLY from recorded fixtures. No processor is called, no money moves, and nothing here can reach a network.

call(operation, params, key=...) -> {"mode": "processor_sandbox", "recorded": True, "object": {...}, "said"}. In order,
the first failure answering:
  1. THE SWITCH: PROCESSOR_SANDBOX exactly "true"; OFF (absent) by default and protected (docs/PROTECTED_PATHS.json
     settings, contain.SWITCHES);
  2. THE KEY: W3200's one classifier (api/v310/payments.key_class) says "test": sk_test_ or rk_test_ followed by plain
     letters and digits, exactly. Any other key (sk_live_, rk_live_, padded, mixed case, unknown, none) is refused BEFORE
     the recording is opened. The key is an argument, never read from the environment; it is not kept, logged or echoed:
     a refusal names its class only;
  3. the operation is one of OPERATIONS and its params exactly its members: amounts whole minor units, no float;
  4. the recording (RECORDING, read whole) holds this exact request, else refused: nothing is made up for a request
     that was not recorded, and there is no other place to ask;
  5. the recorded object says livemode false (a refund, which carries no such member, says none) and repeats the
     request's own amount and currency under the names its object gives them (ECHOED), else refused.

THE RECORDINGS ARE STAND-INS, written by hand to the shape of a processor's test API; their file says so. No processor
is chosen (P17.41, the Owner's), so none was recorded (FU-3059). Their answers carry only members one processor's own
published sample objects have (G166: fixtures/processor_samples.json, with its source, date and licence; it is read by
the guard alone, never by a call, and it is a sample of each object, not a recording of an exchange). No checkout is made in this mode (modes.usable refuses
it whatever is set) and no route, tool or loop calls this module. The real-money switch is never read here: nothing
here would act on it. No float.

WHY HERE and not under interop/commerce: this module reads a processor key's class through the payments route, and no
module of the protocol layer may (W3302's static guard). The recording says its basis and that it was not verified in the
one kit's own words (adapters/recorded.py) and is refused without them; it is not in the kit's exchange format, which
matches a method, a path and a query and has no request body, and whose marker says the fixture maker made it."""
from __future__ import annotations

import json
import os
import pathlib
from typing import Any, Dict, Tuple

from agentic_core.adapters import recorded
from agentic_core.interop.commerce import modes, types

SWITCH = "PROCESSOR_SANDBOX"
RECORDING = pathlib.Path(__file__).resolve().parent / "fixtures" / "processor_sandbox.json"
#  operation -> the members its request carries, all of them, and nothing else
OPERATIONS: Dict[str, Tuple[str, ...]] = {
    "checkout_session.create": ("amount", "currency", "reference"),
    "payment_intent.create": ("amount", "currency", "reference"),
    "payment_intent.confirm": ("payment_intent",),
    "refund.create": ("payment_intent", "amount"),
}
#  (operation, what was asked) -> the answer's member that repeats it, where its object names it otherwise
ECHOED = {("checkout_session.create", "amount"): "amount_total"}
UNMARKED = ("refund.create",)                       # a refund object has no livemode member
OFF = f"refused: the processor sandbox is off ({SWITCH} is not exactly \"true\"); nothing was read"
KEY_REFUSED = ("refused: {cls}; the processor sandbox takes only an explicit test key (sk_test_ or rk_test_), and "
               "nothing was read or called")
KEY_CLASSES = {"none": "no key was given", "live": "the key is not a test key"}
NOT_RECORDED = "refused: no recording answers this exact request; nothing is made up for it and nothing was called"
SAID = "Answered from a recorded fixture: no payment processor was called and no money moved."


class Refused(ValueError):
    """A fixed sentence; nothing was called."""


def enabled() -> bool:
    return os.environ.get(SWITCH) == "true"


def _params(operation: Any, params: Any) -> Dict[str, Any]:
    if operation not in OPERATIONS:
        raise Refused("refused: not an operation of the processor sandbox (" + ", ".join(OPERATIONS) + ")")
    if not isinstance(params, dict) or set(params) != set(OPERATIONS[operation]):
        raise Refused(f"refused: {operation} carries exactly " + ", ".join(OPERATIONS[operation]))
    for k, v in params.items():
        if k == "amount":
            if type(v) is not int or v <= 0:
                raise Refused(modes.NOT_MINOR)
        elif not isinstance(v, str) or not types.ITEM_ID.match(v):
            raise Refused(f"refused: {k} is a short plain id")
    if str(params.get("currency") or "").upper() == modes.FORBIDDEN_CURRENCY:
        raise Refused("refused: WST is this platform's own unit and is never given to a processor")
    return params


def _exchanges() -> list:
    """The recording, read whole now; Refused when it cannot be."""
    try:
        d = types.parse_json(RECORDING.read_bytes())
    except (OSError, types.Refused):
        raise Refused("refused: the recording could not be read whole") from None
    rows = d.get("exchanges") if isinstance(d, dict) else None
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise Refused("refused: the recording could not be read whole")
    if recorded.basis_refusal(d.get("basis")) or d.get("verified") != recorded.NOT_VERIFIED:
        raise Refused("refused: the recording does not say its basis")
    if recorded.synthetic_refusal(rows):
        raise Refused("refused: the recording holds what looks like a person's record")
    return rows


def call(operation: Any, params: Any, *, key: Any) -> Dict[str, Any]:
    """One request of the test API, answered from the recording (see the module), or Refused."""
    if not enabled():
        raise Refused(OFF)
    from agentic_core.api.v310.payments import key_class
    cls = key_class(key)
    if cls != "test":
        raise Refused(KEY_REFUSED.format(cls=KEY_CLASSES[cls]))
    asked = _params(operation, params)
    hit = [r for r in _exchanges() if r.get("operation") == operation and r.get("request") == asked]
    if len(hit) != 1 or not isinstance(hit[0].get("response"), dict):
        raise Refused(NOT_RECORDED)
    obj = json.loads(json.dumps(hit[0]["response"]))
    if obj.get("livemode", False if operation in UNMARKED else None) is not False:
        raise Refused("refused: the recorded answer does not say it is test mode")
    if any(k in asked and obj.get(ECHOED.get((operation, k), k)) != asked[k] for k in ("amount", "currency")):
        raise Refused("refused: the recorded answer is for another amount or currency")
    return {"mode": modes.SANDBOX, "recorded": True, "object": obj, "said": SAID}
