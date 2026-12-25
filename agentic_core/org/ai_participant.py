"""AN AI IN A CHANNEL IS A LABELLED DRAFTER THAT READS MATERIAL AND CHANGES NOTHING (W2206, merged round G17 (R09);
P9.6 clauses 1-6; the Owner's ruling MQ12 of 4 Dec 2026: model calls through the gateway only).

Served by agentic_core/api/comms.py (/api/v1/org/{vsb_id}/channels/{channel_id}/ai...), behind the channels' own gate
(sign-in off 423, a child's account 403, a caller who is not a member now answered as for an id that names nothing, the
hold H44), and then the channel's own readers: everything here is the channel's, read by whoever reads it now.

    role    a member adds an AI ROLE (a role key, seam 7: ROLE_KEYS) to a channel; the channel shows it as AI, never as a
            person, and it is never one of the entity's members (agentic_core/org/membership.py reads seats only, and
            this store is not a seat); any member who reads the channel removes it in one act. Kept as a record:
            {role_id, channel_id, role_key, added_by, added_at, removed_by, removed_at} (never deleted).
    ask     a reader names the messages of THAT channel the AI is to read (at most ASK_CAP; another channel's, a removed
            one or an id that names nothing is refused) and a task; the messages are handed as MATERIAL in one
            delimited block with a context manifest (agentic_core/org/envelope.py ask: the one rule's screen refuses a
            classified payload before any call; the gateway only; kept on the platform). The AI holds no tool.
    draft   what comes back is a DRAFT for the person who asked, alone: labelled AI_LABEL, with the ids it read and the
            call envelope (seam 6); never posted by the AI.
    send    the person who asked SENDS the draft into the channel by their own act: one message whose author is the AI
            (author_kind "ai", never a person), labelled AI_LABEL, carrying the ids it read, and "sent by" the person.
            A draft is sent once; a person may discard it instead.
WHAT IT NEVER DOES (clause 5): it writes no consent, seat state, approval, decision, acknowledgement or membership.
Nothing in this module calls a writer of those: its only writes are its own store (roles and drafts) and, at a
person's send, one message through agentic_core/org/comms.py post_ai_draft. The AI is never a reader of the channel
(readers() is unchanged), so it is never in members(vsb_id).

THE STORE: org/{vsb_id}/ai_roles.json (_path), read whole and written whole under its lock; its retention entry is
docs/RETENTION_REGISTER.json's, and the erasure (the hook table's row "org_g17", agentic_core/org/__init__.py
erase_hook) takes the person's account id out and blanks the drafts they asked for. No log line carries a message's or
a draft's words.
"""
from __future__ import annotations

import logging
import pathlib
import re
import time
import uuid
from typing import Any, Dict, List

_log = logging.getLogger("agentic_core.org.ai_participant")

ROLE_KEYS = {"drafter": "drafts a reply from the messages it is asked about; changes nothing"}
AI_LABEL = "AI-generated: not a person; not checked by a person"
ROLE_LABEL = "AI: {role} (a platform resource; not a person)"
ASK_CAP = 20
TASK_CAP = 400
DRAFTS_CAP = 500
NO_ROLE = "No AI role is in this channel: a member adds one first. Nothing was sent."
ALREADY = "This channel already has an AI role of that key. Nothing was written."
NOT_THIS_CHANNEL = ("Message {mid} is not a message of this channel that can be read (another channel's, a removed one, "
                    "or an id that names nothing): the AI reads only the messages of this channel it is asked about. "
                    "Nothing was sent.")
AI_NEVER_SENDS = ("An AI never sends a draft: a person sends it into the channel by their own act. Nothing was "
                  "written.")
SENT_ALREADY = "This draft was sent already; a draft is sent once. Nothing was written."
DISCARDED = "This draft was discarded, so it is not sent. Nothing was written."
NO_ROLE_SEND = ("No AI role is in this channel now (it was removed), so an AI's draft is not sent into it. Nothing was "
                "written.")
WITHHELD_NOT_SENT = "This draft was withheld (it carried Arabic script), so there is nothing to send. Nothing was written."
_ID = re.compile(r"^(ai|ad)-[0-9a-f]{12}$")


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


class NotYours(Refused):
    def __init__(self):
        super().__init__(404, "")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _path(vsb_id: str) -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("org", vsb_id, "ai_roles.json"))


def _new() -> Dict[str, Any]:
    return {"roles": [], "drafts": []}


def _read(vsb_id: str) -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        doc = read_json_strict(_path(vsb_id), _new, expect=dict)
    except StoreUnavailable as e:
        raise Refused(503, f"{e}. Nothing was written.") from None
    if not isinstance(doc.get("roles"), list) or not isinstance(doc.get("drafts"), list):
        raise Refused(503, "ai_roles.json could not be read whole. Nothing was written.")
    return doc


def _write(vsb_id: str, doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    try:
        _path(vsb_id).parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(_path(vsb_id), doc)
    except Exception as e:                              # noqa: BLE001 - said, never silent
        raise Refused(503, f"ai_roles.json could not be written ({type(e).__name__}); nothing was changed.") from None


def _lock(vsb_id: str):
    from agentic_core.config import store_lock
    return store_lock(_path(vsb_id))


def active(vsb_id: str, channel_id: str) -> List[Dict[str, Any]]:
    return [r for r in _read(vsb_id)["roles"] if isinstance(r, dict) and r.get("channel_id") == channel_id
            and not r.get("removed_at")]


def role_shown(r: Dict[str, Any]) -> Dict[str, Any]:
    """An AI role as a reader sees it: AI, never a person; who added it is not shown."""
    return {"role_id": r["role_id"], "kind": "AI", "role_key": r.get("role_key"),
            "label": ROLE_LABEL.format(role=r.get("role_key")), "does": ROLE_KEYS.get(r.get("role_key"), "")}


def add_role(vsb_id: str, channel: Dict[str, Any], me: str, role_key: str) -> Dict[str, Any]:
    if role_key not in ROLE_KEYS:
        raise Refused(422, f"role_key is one of {', '.join(ROLE_KEYS)}; nothing was written")
    if channel.get("archived_at"):
        raise Refused(409, "This channel is archived: it is read-only. Nothing was written.")
    with _lock(vsb_id):
        doc = _read(vsb_id)
        if any(isinstance(r, dict) and r.get("channel_id") == channel["channel_id"] and r.get("role_key") == role_key
               and not r.get("removed_at") for r in doc["roles"]):
            raise Refused(409, ALREADY)
        r = {"role_id": f"ai-{uuid.uuid4().hex[:12]}", "channel_id": channel["channel_id"], "role_key": role_key,
             "added_by": me, "added_at": _now(), "removed_by": None, "removed_at": None}
        doc["roles"].append(r)
        _write(vsb_id, doc)
    _log.info("org ai: role added %s/%s", vsb_id, channel["channel_id"])
    return r


def remove_role(vsb_id: str, channel: Dict[str, Any], me: str, role_id: str) -> Dict[str, Any]:
    """Any reader of the channel removes an AI role in one act (kept as a record, with who and when)."""
    if not isinstance(role_id, str) or not _ID.match(role_id) or not role_id.startswith("ai-"):
        raise NotYours()
    with _lock(vsb_id):
        doc = _read(vsb_id)
        r = next((x for x in doc["roles"] if isinstance(x, dict) and x.get("role_id") == role_id
                  and x.get("channel_id") == channel["channel_id"]), None)
        if r is None:
            raise NotYours()
        if not r.get("removed_at"):
            r.update({"removed_by": me, "removed_at": _now()})
            _write(vsb_id, doc)
    _log.info("org ai: role removed %s/%s", vsb_id, channel["channel_id"])
    return r


def _material(vsb_id: str, channel: Dict[str, Any], message_ids: List[str]) -> List[tuple]:
    """The messages named, each of THIS channel, read now (a removed one, or another channel's, is refused)."""
    from agentic_core.org import comms
    if not message_ids or len(message_ids) > ASK_CAP:
        raise Refused(422, f"name 1 to {ASK_CAP} messages of this channel for the AI to read; nothing was sent")
    out = []
    for mid in message_ids:
        m = comms.message_by_id(vsb_id, channel["channel_id"], mid)     # FU-2816: read from its own segment
        if m is None or m.get("tombstone") or not isinstance(m.get("body"), str):
            raise Refused(422, NOT_THIS_CHANNEL.format(mid=str(mid)[:40]))
        #  review 1 of G38: a message assimilated from a customer business (BM-11) is the customer_import class,
        #  which never reaches a model: it carries the class's marker, so the envelope refuses before any call
        from agentic_core.ai.data_class import CUSTOMER_IMPORT_MARK
        out.append(({"message_id": mid, "seq": m.get("seq")},
                    (CUSTOMER_IMPORT_MARK if m.get("imported") else "") + m["body"]))
    return out


async def ask(vsb_id: str, channel: Dict[str, Any], me: str, here, message_ids: List[str], task: str) -> Dict[str, Any]:
    """A draft for the asker, from the named messages of this channel only (see the module's words)."""
    from agentic_core.org import envelope
    if not active(vsb_id, channel["channel_id"]):
        raise Refused(409, NO_ROLE)
    task = " ".join(str(task or "").split())[:TASK_CAP]
    if not task:
        raise Refused(422, "say what the draft is for (task); nothing was sent")
    #  G99 review 2 (FU-3037; W3446) - an ask for a forecast figure is refused here by the one stated rule, before any model
    from agentic_core.ai import forecast_rule
    if forecast_rule.refusal(task):
        raise Refused(422, forecast_rule.SAID)
    items = _material(vsb_id, channel, list(dict.fromkeys(message_ids)))
    env = envelope.make(scope={"vsb_id": vsb_id, "channel_id": channel["channel_id"]},
                        sender={"kind": "person", "label": here.label(me)}, audience=[here.label(me)],
                        purpose="a draft reply in a channel", task=task,
                        provenance=[ids for ids, _ in items], classification=None, requested_action="draft")
    try:
        got = await envelope.ask(vsb_id=vsb_id, task=task, items=items, label=AI_LABEL, env=env, user_text=task)
    except envelope.Refused as e:
        raise Refused(e.status, e.detail) from None
    d = {"draft_id": f"ad-{uuid.uuid4().hex[:12]}", "channel_id": channel["channel_id"], "asked_by": me,
         "task": task, "text": got["text"], "withheld": got["withheld"], "label": AI_LABEL, "read": got["read"],
         "envelope": got["envelope"], "call": got["call"], "flags": got["flags"], "made_at": _now(),
         "sent_at": None, "sent_message_id": None, "discarded_at": None}
    with _lock(vsb_id):
        doc = _read(vsb_id)
        mine = [x for x in doc["drafts"] if isinstance(x, dict) and x.get("asked_by") == me]
        if len(mine) >= DRAFTS_CAP:
            raise Refused(409, f"a person keeps at most {DRAFTS_CAP} drafts in an entity; nothing was written")
        doc["drafts"].append(d)
        _write(vsb_id, doc)
    _log.info("org ai: draft made %s/%s", vsb_id, channel["channel_id"])
    return d


def draft_shown(d: Dict[str, Any]) -> Dict[str, Any]:
    return {"draft_id": d["draft_id"], "channel_id": d.get("channel_id"), "label": AI_LABEL, "text": d.get("text"),
            "withheld": d.get("withheld"), "read": d.get("read"), "envelope": d.get("envelope"),
            "call": d.get("call"), "material_flags": d.get("flags") or {}, "made_at": d.get("made_at"),
            "sent": bool(d.get("sent_at")), "sent_message_id": d.get("sent_message_id"),
            "discarded": bool(d.get("discarded_at")), "draft": not d.get("sent_at")}


def mine(vsb_id: str, channel_id: str, me: str) -> List[Dict[str, Any]]:
    return [draft_shown(d) for d in _read(vsb_id)["drafts"] if isinstance(d, dict)
            and d.get("channel_id") == channel_id and d.get("asked_by") == me]


def _my_draft(doc: Dict[str, Any], channel_id: str, me: str, draft_id: str) -> Dict[str, Any]:
    if not isinstance(draft_id, str) or not _ID.match(draft_id) or not draft_id.startswith("ad-"):
        raise NotYours()
    d = next((x for x in doc["drafts"] if isinstance(x, dict) and x.get("draft_id") == draft_id
              and x.get("channel_id") == channel_id and x.get("asked_by") == me), None)
    if d is None:
        raise NotYours()
    return d


def send(vsb_id: str, channel: Dict[str, Any], me: str, here, draft_id: str) -> Dict[str, Any]:
    """The person who asked sends their draft into the channel, once: a message authored by the AI, labelled."""
    from agentic_core.org import comms
    with _lock(vsb_id):
        doc = _read(vsb_id)
        d = _my_draft(doc, channel["channel_id"], me, draft_id)
        if d.get("sent_at"):
            raise Refused(409, SENT_ALREADY)
        if d.get("discarded_at"):
            raise Refused(409, DISCARDED)
        if d.get("withheld") or not str(d.get("text") or "").strip():
            raise Refused(409, WITHHELD_NOT_SENT)
        #  review 2 (G17) - removing the AI role is one act (P9.6 clause 1): once no role of the channel is active, a
        #  draft made before the removal is not sent in the AI's name (the roles are read under the same lock)
        if not any(isinstance(r, dict) and r.get("channel_id") == channel["channel_id"] and not r.get("removed_at")
                   for r in doc["roles"]):
            raise Refused(409, NO_ROLE_SEND)
        try:
            m = comms.post_ai_draft(vsb_id, channel, me, here, str(d["text"])[:comms.BODY_CAP], AI_LABEL,
                                    [{"message_id": e.get("message_id"), "seq": e.get("seq")} for e in d.get("read") or []],
                                    d.get("call") or {})
        except comms.Refused as e:
            raise Refused(e.status, e.detail) from None
        d.update({"sent_at": _now(), "sent_message_id": m["message_id"]})
        _write(vsb_id, doc)
    _log.info("org ai: draft sent %s/%s", vsb_id, channel["channel_id"])
    return m


def discard(vsb_id: str, channel: Dict[str, Any], me: str, draft_id: str) -> Dict[str, Any]:
    with _lock(vsb_id):
        doc = _read(vsb_id)
        d = _my_draft(doc, channel["channel_id"], me, draft_id)
        if d.get("sent_at"):
            raise Refused(409, SENT_ALREADY)
        if not d.get("discarded_at"):
            d.update({"discarded_at": _now(), "text": None})
            _write(vsb_id, doc)
    return d


def erase(account_id: str) -> int:
    """The person's account id taken out of every role they added or removed, and the drafts they asked for blanked
    (task and text), the record kept. How many records were changed."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import comms
    if not account_id:
        return 0
    n = 0
    for ent in comms._entities_here():
        path = ent / "ai_roles.json"
        if not path.exists():
            continue
        vid = ent.name
        with _lock(vid):
            try:
                doc = _read(vid)
            except Refused as e:
                raise StoreUnavailable(path, e.detail) from None
            k = 0
            for r in doc["roles"]:
                for key in ("added_by", "removed_by"):
                    if isinstance(r, dict) and r.get(key) == account_id:
                        r[key] = None
                        k += 1
            for d in doc["drafts"]:
                if isinstance(d, dict) and d.get("asked_by") == account_id:
                    d.update({"asked_by": None, "task": None, "text": None, "envelope": None, "erased": True})
                    k += 1
            if k:
                _write(vid, doc)
            n += k
    return n
