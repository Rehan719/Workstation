"""THE FLAG-ONLY ASSIST (G48: X11, with W1902; P6.2 clause 2). Not a route module: a kind's own writer (G51's board
posts) calls consider() when an adult's words are posted. It ONLY FLAGS: it adds a case to a NAMED moderator's queue
through moderation.open_flag, its one door, and never hides, removes, takes down or decides anything. A person decides
every case (religious_domain/moderation.py).

THE RULES.
1. LOCAL MODEL ONLY. The call goes to the platform's own local model through the gateway (ai/gateway.py), inside
   data_class.by_rule(["religion"]), which keeps it on the platform whatever any switch says, and only when the in-house
   model is reachable (gateway.in_house_reachable). An answer served by the deterministic floor, an outside provider or
   a refusal is discarded: nothing is flagged from it.
2. NEVER A CHILD. A child's account's words, child mode's tell-someone report and any kind a child writes in are never
   given to a model: consider() returns before anything is composed. A child's report goes to a person only.
3. HELD (hold H59): it runs only for words of an account the hold opens for (the Owner's review accounts) until the
   Owner's dated release of H59.
4. WHAT IT KEEPS: nothing of the words. The call keeps no text and enters no recall pool; the case holds the kind, the
   thing's reference, one of moderation.REASONS and the census row's id. The model's own text is never shown.
5. THE CENSUS (MODEL_CALLS): every model call on the moderation path is a row here, and a guard reads the tree for any
   other: moderation.py calls none; this module calls the gateway once, in consider().
"""
from __future__ import annotations

import re
from typing import Any, Dict, Optional

HOLD_ID = "H59"
AGENT = "moderation_assist"
TEXT_CAP = 2000
FLOOR_OR_REFUSAL = ("native", "constitutional_policy_gate", "", None)
MODEL_CALLS = (
    {"id": "MA-1", "file": "agentic_core/religious_domain/moderation_assist.py", "function": "consider",
     "model": "the platform's own local model (gateway, kept on the platform by data_class.by_rule)",
     "reads": "one adult's posted words of a registered kind (never a child's)",
     "does": "adds a case to a named moderator's queue (moderation.open_flag)",
     "never": ("hides", "removes", "takes down", "decides")},
)
PROMPT = ("You help a human moderator. Read the post below. If it may break the platform's rules, answer exactly "
          "'FLAG: ' and one of these words: {reasons}. Otherwise answer exactly 'NONE'. You decide nothing: a person "
          "reads every flag.\n\nPost:\n{text}")
_ANSWER = re.compile(r"^\s*(?:FLAG:\s*([a-z_]+)|NONE)\s*$")

HELD = "held (hold H59): the flag-only assist reads only words of the Owner's review accounts until the Owner's release"
CHILD_NEVER = "never: a child's words are never given to a model; a child's report goes to a person only"
NO_LOCAL = "not run: the platform's own local model is not reachable, and no other model is asked"


def _released() -> bool:
    from agentic_core import holds
    try:
        return holds.released(HOLD_ID)
    except Exception:                       # noqa: BLE001 - a register not read whole releases nothing
        return False


def _never_a_child(kind: str, author: Any) -> bool:
    from agentic_core.auth import core as _core
    from agentic_core.religious_domain import moderation as _mo
    return kind == _mo.CHILD_KIND or not isinstance(author, dict) or _core.is_child_account(author)


def opens(author: Any) -> bool:
    from agentic_core import holds
    return isinstance(author, dict) and (_released() or holds.is_open("H59", author))


def read_answer(output: Any) -> Optional[str]:
    """The reason the model's answer names, when it is exactly 'FLAG: <one of REASONS>'; anything else is no flag."""
    from agentic_core.religious_domain import moderation as _mo
    m = _ANSWER.match(str(output or ""))
    if not m or not m.group(1) or m.group(1) not in _mo.REASONS:
        return None
    return m.group(1)


async def consider(kind: str, ref: str, text: str, author: Any) -> Dict[str, Any]:
    """Ask the local model whether an adult's words may break the rules; on a flag, add a case to a named moderator's
    queue. Returns what was done, in words: never a hiding, removal or decision."""
    from agentic_core.religious_domain import moderation as _mo
    if _never_a_child(kind, author):
        return {"flagged": False, "case": None, "said": CHILD_NEVER}
    if kind not in _mo.KINDS:
        return {"flagged": False, "case": None, "said": "not run: not a kind the moderators read"}
    if not opens(author):
        return {"flagged": False, "case": None, "said": HELD}
    from agentic_core.ai import data_class as _dc
    from agentic_core.ai.gateway import gateway, in_house_reachable
    if not in_house_reachable():
        return {"flagged": False, "case": None, "said": NO_LOCAL}
    words = str(text or "")[:TEXT_CAP]
    prompt = PROMPT.format(reasons=", ".join(_mo.REASONS), text=words)
    with _dc.by_rule(["religion"], words):
        meta = await gateway.query_meta(prompt, agent=AGENT, augment=False, user_text=words, keep_text=False,
                                        recall=False)
    if meta.get("is_external") is not False or meta.get("served_by") in FLOOR_OR_REFUSAL:
        return {"flagged": False, "case": None, "said": "not flagged: the answer was not the local model's"}
    reason = read_answer(meta.get("output"))
    if reason is None:
        return {"flagged": False, "case": None, "said": "not flagged"}
    case = _mo.open_flag(kind, ref, reason, MODEL_CALLS[0]["id"])
    return {"flagged": case is not None, "case": case["id"] if case else None, "assigned_to": (case or {}).get(
        "assigned_to"), "said": "flagged into a named moderator's queue for a person's decision; nothing was hidden, "
                                "removed or decided"}
