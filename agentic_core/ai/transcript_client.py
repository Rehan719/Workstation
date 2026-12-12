"""W2011 (P7.11 clause 3; merged round G07, absorbing N06) - THE LOOP'S CLIENTS FOR A REPLAY, by model role. A client is
the callable agentic_core/ai/loop_prompt.py's send() calls with one request and reads {content, tool_calls} from.

  native floor          floor(): the platform's deterministic floor composes no change (it is a frame-filler, not a
                        model), so its answer fails the builder's schema and the case reads "not produced" - never a pass
  recorded transcript   Transcript(...).for_case(id): the answers a model gave once, replayed in order, keyed by the
                        replay case; nothing is sent anywhere. A case with no recorded turn, or past its last one,
                        answers nothing (not produced). Its digest (SHA-256 of its canonical JSON) is kept with every
                        result, so a run is reproduced from its recorded versions
  live                  live(): REFUSED here. A live replay is P7.15's (N08's activation runbook and pre-flight), after
                        the Owner admits it; until then nothing in a replay calls out

A transcript file is {"version": 1, "role": "builder", "cases": {case id: [answer, ...]}}, each answer
{"content": text} or {"tool_calls": [...]}: read whole and strictly (a malformed file is refused, never partly read)."""
from __future__ import annotations

import hashlib
import json
import pathlib
from typing import Any, Callable, Dict, List

ROLES = ("native floor", "recorded transcript", "live")
FLOOR_SAID = ("the native floor composes no change: it fills a frame and writes no code, so this case is not "
              "produced (P7.11: a case the floor cannot do reads 'not produced', never a pass)")
LIVE_REFUSED = ("a live replay is P7.15's: it waits for N08's pre-flight and the Owner's admission; nothing in a replay "
                "calls out before then")


class Refused(ValueError):
    """A client the replay will not use, or a transcript that is not whole."""


def floor(request: Dict[str, Any]) -> Dict[str, Any]:
    """The native floor's answer to a builder's request: no change (fails the schema: not produced)."""
    return {"content": json.dumps({"said": FLOOR_SAID})}


def live(*_a: Any, **_k: Any) -> Dict[str, Any]:
    raise Refused(LIVE_REFUSED)


def canonical(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class Transcript:
    """A recorded transcript, read whole and strictly."""

    def __init__(self, doc: Any):
        if isinstance(doc, (str, pathlib.Path)):
            try:
                doc = json.loads(pathlib.Path(doc).read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                raise Refused(f"the transcript could not be read whole ({e.__class__.__name__})") from None
        if not isinstance(doc, dict) or doc.get("version") != 1 or not isinstance(doc.get("cases"), dict):
            raise Refused("the transcript is not {version: 1, role, cases: {case id: [answer, ...]}}")
        for cid, turns in doc["cases"].items():
            if not isinstance(turns, list) or not all(
                    isinstance(t, dict) and set(t) <= {"content", "tool_calls"} and t for t in turns):
                raise Refused(f"the transcript's case {str(cid)[:40]} is not a list of answers")
        self.doc = doc
        self.digest = hashlib.sha256(canonical(doc)).hexdigest()

    def for_case(self, case_id: str) -> Callable[[Dict[str, Any]], Dict[str, Any]]:
        turns: List[Dict[str, Any]] = list(self.doc["cases"].get(case_id) or [])
        seen = {"n": 0}

        def client(_request: Dict[str, Any]) -> Dict[str, Any]:
            i = seen["n"]
            seen["n"] += 1
            return dict(turns[i]) if i < len(turns) else {"content": ""}
        return client
