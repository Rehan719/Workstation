"""G146 (FU-3265; P18.14) - THE OWNER CONFIRMS OR CORRECTS A REGULATORY ROW'S FOUR DRAFTED FIELDS, AT THEIR OWN SESSION.

G137b drafted each row's intended purpose, customer group, data classes and decision owner in
docs/REGULATORY_APPLICABILITY.json (the Owner's ruling of 2026-12-25) and gave one way to confirm them,
agentic_core/holds.py confirm_field. This is what calls it, behind two routes of Change Control and a panel on its page:

  view(user)     every row's four fields as drafted, each one's digest, and what the Owner has confirmed of it;
  confirm(...)   one field of one row, confirmed as shown or corrected in the Owner's own words, appended to STORE.

WHO: the Owner alone, signed in to their own account at their own session (holds.field_confirmation_refusal, then
ops/immune_approvals.owner_refusal). A model, a loop principal or a request acting as one, a machine name, a service
identity, an issued key, a made-up person of the local preview and another administrator are each refused. With sign-in
off nobody can be told from anybody else on the machine, so the route refuses everyone and says so (the immune day list's
rule, FU-2942); the Owner's list (docs/OWNER_CONFIRM_REGULATORY_FIELDS.md) stays the other way.

WHAT IT IS NOT: a confirmation is the Owner's statement of the product's intended use. It answers no regulatory row,
releases nothing, and changes no answer of the release gate, which reads the tracked register and none of these fields
today. The tracked register is not written by the running platform: a confirmed field is carried into it by a records
round from this store's dated record (kind, digest, day), which touch_census --check asks of it (FU-3107).
"""
from __future__ import annotations

import hashlib
import json
import time
from typing import Any, Dict, List, Optional

STORE = "regulatory_field_confirmations.json"
RECORD_KIND = "the Owner's confirmation of a regulatory row's field, at their own session"
TEXT_MOST = 600
SAID = ("Each field was drafted by AI and stands as a draft until the Owner confirms it or corrects it here. A "
        "confirmation is the Owner's statement of intended use, not legal advice: it answers no regulatory row, releases "
        "nothing and changes no answer of the release gate.")
SIGN_IN_OFF = ("refused: with sign-in off no session is the Owner's own, so nothing was confirmed. Sign in as the Owner, "
               "or use the list docs/OWNER_CONFIRM_REGULATORY_FIELDS.md.")
CHANGED = ("refused: the field is not as it was shown (its draft changed, or it was confirmed again since), so nothing was "
           "confirmed; read it again")
KEPT = ("Kept in the platform's store with its dated record. The tracked register carries it after the next records "
        "round; until then it reads as drafted there.")


class Refused(ValueError):
    """Nothing was confirmed, and why. status: the route's answer."""

    def __init__(self, said: str, status: int = 422):
        super().__init__(said)
        self.said, self.status = said, status


def store_path():
    from agentic_core.config import data_path
    return data_path(STORE)


def _canon(x: Any) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


def draft_digest(row_id: str, row: Dict[str, Any], field: str) -> str:
    """The digest of one drafted field with every word shown beside it: the row's activity and jurisdiction, the value,
    its status and its source (G146 review 1: it held the value and the status alone)."""
    f = row.get(field) if isinstance(row.get(field), dict) else {}
    return _canon({"row": row_id, "jurisdiction": row.get("jurisdiction"), "activity": row.get("activity"), "field": field,
                   "value": f.get("value"), "status": str(f.get("status")), "source": f.get("source")})


def shown_digest(row_id: str, row: Dict[str, Any], field: str, records: List[Dict[str, Any]]) -> str:
    """What the Owner's act names: the draft as it is shown and what is confirmed of it now, so that neither a changed
    draft nor an act sent a second time (an old one would undo a later correction) confirms anything."""
    mine = [r["owner_record"]["digest"] for r in records if (r["row"], r["field"]) == (row_id, field)]
    return _canon({"draft": draft_digest(row_id, row, field), "acts": len(mine), "last": mine[-1] if mine else None})


def refusal(user: Any) -> Optional[str]:
    """None only for the Owner at their own signed-in session; else the fixed sentence. Anything unknown refuses."""
    try:
        from agentic_core import holds
        from agentic_core.auth.core import auth_enabled
        from agentic_core.ops.immune_approvals import owner_refusal
        if not auth_enabled():
            return SIGN_IN_OFF
        return holds.field_confirmation_refusal(user) or (holds.FIELD_NOT_OWNER if owner_refusal(user) else None)
    except Exception:                       # noqa: BLE001 - who is asking could not be read: nobody is the Owner
        return "refused: who is asking could not be read, so nothing was confirmed"


def _records(path) -> List[Dict[str, Any]]:
    """The store read whole, or StoreUnavailable: a record that is not this module's makes the store unread."""
    from agentic_core import holds
    from agentic_core.config import StoreUnavailable, read_json_strict
    rows = read_json_strict(path, list, expect=list)
    for r in rows:
        rec = r.get("owner_record") if isinstance(r, dict) else None
        body = {k: v for k, v in r.items() if k not in ("owner_record", "at")} if isinstance(r, dict) else {}
        if (set(body) != {"row", "field", "value", "status", "source", "shown"} or body["field"] not in holds.PURPOSE_FIELDS
                or body["status"] != holds.FIELD_CONFIRMED or not isinstance(rec, dict)
                or set(rec) != {"kind", "digest", "on"} or rec["kind"] != RECORD_KIND
                or rec["digest"] != _canon({**body, "on": rec["on"]})):
            raise StoreUnavailable(path, "it holds a record this platform did not write whole")
    return rows


def _rows() -> Dict[str, Dict[str, Any]]:
    from agentic_core import holds
    return holds.matrix_rows()


def view(user: Any) -> Dict[str, Any]:
    from agentic_core import holds
    records = _records(store_path())
    held = {(r["row"], r["field"]): r for r in records}          # the newest of each: appended in order
    out = []
    for rid, row in _rows().items():
        fields = {}
        for k in holds.PURPOSE_FIELDS:
            f = row.get(k) if isinstance(row.get(k), dict) else {}
            mine = held.get((rid, k))
            digest = draft_digest(rid, row, k)
            fields[k] = {"value": f.get("value"), "status": f.get("status"), "source": f.get("source"),
                         "shown": shown_digest(rid, row, k, records),
                         "confirmed": None if mine is None else {
                             "value": mine["value"], "source": mine["source"], "on": mine["owner_record"]["on"],
                             "digest": mine["owner_record"]["digest"], "of_this_draft": mine["shown"] == digest}}
        out.append({"id": rid, "jurisdiction": row.get("jurisdiction"), "activity": row.get("activity"),
                    "fields": fields})
    left = sum(1 for r in out for f in r["fields"].values() if not (f["confirmed"] or {}).get("of_this_draft"))
    return {"rows": out, "fields": len(out) * len(holds.PURPOSE_FIELDS), "not_confirmed": left,
            "may_confirm": refusal(user) is None, "refusal": refusal(user), "said": SAID}


def _corrected(field: str, value: Any, drafted: Any) -> Any:
    """The Owner's correction, or Refused: data classes are the census's words; any other field is a short text that
    carries no person's data and claims no compliance."""
    if field == "data_classes":
        words = {c for r in _rows().values() for c in ((r.get("data_classes") or {}).get("value") or [])}
        if not (isinstance(value, list) and value and all(isinstance(v, str) for v in value) and len(set(value)) == len(value)):
            raise Refused("the data classes are a list of one or more of the census's words, each once; nothing was confirmed")
        odd = sorted(set(value) - words)
        if odd:
            raise Refused(f"{len(odd)} data class(es) are not the census's words ({', '.join(sorted(words))}); nothing "
                          "was confirmed")
        return list(value)
    text = " ".join(value.split()) if isinstance(value, str) else ""
    if not text or len(text) > TEXT_MOST:
        raise Refused(f"the corrected words are a text of 1 to {TEXT_MOST} characters; nothing was confirmed")
    from agentic_core.api.v200.contribute import person_name_shapes, personal_shapes
    from agentic_core.ivva import outside_review as OR
    if OR.CLAIMS.search(text):
        raise Refused("the words claim compliance or that an obligation does not apply: that is a professional's answer, "
                      "never this field; nothing was confirmed")
    try:
        names = OR.named_in(text, OR.register_text())
    except OR.NotRead:
        raise Refused("the words could not be screened for a person's name; nothing was confirmed", 503) from None
    if personal_shapes(text) or person_name_shapes(text) or names:
        raise Refused("the words read as holding a person's or a firm's name or contact detail: write a role; nothing "
                      "was confirmed")
    return text


def confirm(user: Any, row_id: str, field: str, shown: str, value: Any = None) -> Dict[str, Any]:
    """The Owner's one act on one field: confirmed as shown (value None) or corrected. Appended, never edited."""
    from agentic_core import holds
    from agentic_core.config import atomic_write_json, store_lock
    why = refusal(user)
    if why:
        raise Refused(why, 403)
    row = _rows().get(row_id)
    if row is None or field not in holds.PURPOSE_FIELDS:
        raise Refused("no such row or field; nothing was confirmed", 404)
    f = row.get(field) if isinstance(row.get(field), dict) else {}
    if shown != shown_digest(row_id, row, field, _records(store_path())):
        raise Refused(CHANGED, 409)
    if value is not None:
        value = _corrected(field, value, f.get("value"))
    on = time.strftime("%Y-%m-%d", time.gmtime())
    body = {"row": row_id, "field": field, "value": f.get("value") if value is None else value,
            "status": holds.FIELD_CONFIRMED,
            "source": f.get("source") if value is None else "the Owner's correction",
            "shown": draft_digest(row_id, row, field)}
    record = {"kind": RECORD_KIND, "digest": _canon({**body, "on": on}), "on": on}
    try:
        done = holds.confirm_field(user, row, field, record, value=value)       # the one gate, asked again at the act
    except PermissionError as e:
        raise Refused(str(e), 403) from None
    except ValueError as e:
        raise Refused(f"{e}; nothing was confirmed") from None
    p = store_path()
    with store_lock(p):
        rows = _records(p)
        if shown != shown_digest(row_id, row, field, rows):       # again under the lock: another act came first
            raise Refused(CHANGED, 409)
        rows.append({**body, "owner_record": done["owner_record"], "at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                                                         time.gmtime())})
        atomic_write_json(p, rows)
    return {"row": row_id, "field": field, "value": done["value"], "status": done["status"], "source": done["source"],
            "owner_record": done["owner_record"], "said": KEPT}
