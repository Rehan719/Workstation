"""THE FINANCIAL PROFILE OF AN ENTITY (W1803, P5.9 clause 1; OWNER RULING 2026-10-12).

One record for each entity whose every field reads "declared by the Owner, not verified" with the date it was
declared, or "not declared": its legal form, jurisdiction, accounting period and registrations. Beside them, the
entity's status - registered or simulated - is READ FROM THE ROSTER when the profile is read, never stored here; a
roster that cannot be read is said as "not known", with the reason. The economic form that binds the waterfall (the
entity's template) is shown as what it is, a template, and never as a legal registration.

WHAT IS NEVER HELD: a bank detail, a password or a tax reference. A field named as one is refused (422) naming the
field, and so is any field this allow-list does not name. A real-currency figure is held only as a declared note,
as typed: nothing here sums, converts or computes an amount.

The record lives under the data root (entity_profiles/<id>.json), is read strictly (an unreadable record is never
read as an empty one) and is written whole under its lock. Nothing here is called verified or compliant.
"""
from __future__ import annotations

import re
import time
from typing import Any, Dict, Optional

from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict, store_lock

FIELDS = ("legal_form", "jurisdiction", "accounting_period", "registrations")
NOTE_FIELD = "declared_note"          # free text as typed (a real-currency figure goes here, never summed)
FIELD_LIMIT = 300                     # characters of one declared value
DECLARED = "declared by the Owner, not verified"
NOT_DECLARED = "not declared"
NOT_HELD = "No bank detail, password or tax reference is held here, and none is accepted."
FORM_SAID = "the economic form that binds the waterfall (a template, not a legal registration)"
#  what a field's NAME may not be: each a bank detail, a password or a tax reference
_REFUSED = re.compile(r"bank|account_?(no|num)|sort_?code|iban|swift|bic\b|routing|card|password|passcode|secret|"
                      r"tax|utr|vat|national_?insurance|\bni_|nino|ssn", re.I)
_ID = re.compile(r"^[A-Za-z0-9_.-]{1,96}$")


class ProfileRefused(ValueError):
    """A profile write refused, with the field it names; nothing was written."""

    def __init__(self, field: Optional[str], why: str):
        super().__init__(why)
        self.field = field


def _path(vsb_id: str):
    if not _ID.fullmatch(str(vsb_id or "")) or str(vsb_id) in (".", ".."):
        raise ProfileRefused(None, f"'{str(vsb_id)[:40]}' is not an entity id a profile can be kept under.")
    return data_path("entity_profiles", f"{vsb_id}.json")


def _read(vsb_id: str) -> Dict[str, Any]:
    """The stored record, strictly: {} when none was written, StoreUnavailable when it cannot be read whole."""
    rec = read_json_strict(_path(vsb_id), {}, expect=dict)
    return rec if isinstance(rec, dict) else {}


def status_of(vsb_id: str) -> Dict[str, Any]:
    """Registered or simulated, read from the roster now; "not known", with the reason, when it cannot be read."""
    try:
        from agentic_core.economy.living_vsbs import is_registered
        on = is_registered(vsb_id)
    except Exception as e:                       # noqa: BLE001 - said, never read as either answer
        return {"status": "not known",
                "basis": (f"the roster of living entities could not be read ({type(e).__name__}), so whether this "
                          f"entity is registered or simulated is not known")}
    return ({"status": "registered", "basis": "on the roster of living entities, read now"} if on else
            {"status": "simulated", "basis": ("not on the roster of living entities, read now: what its books hold "
                                              "was written by simulation runs, virtual WST only")})


def form_of(vsb_id: str) -> Dict[str, Any]:
    """The template that binds the waterfall, where the platform records one, said as a template."""
    from agentic_core.economy.entities import NO_COMPANY_FORMED
    entity_type, where = None, None
    try:
        from agentic_core.economy.living_vsbs import _load as _roster
        rec = _roster().get(vsb_id) or {}
        if rec.get("entity_type"):
            entity_type, where = str(rec["entity_type"]), "the roster of living entities"
    except Exception:                            # noqa: BLE001 - the entity's own record is read next
        pass
    if entity_type is None:
        try:
            from agentic_core.api.vsb import _load_vsb
            v = _load_vsb(vsb_id) or {}
            stored = v.get("entity_type") or (v.get("economy") or {}).get("entity_type")
            if stored:
                entity_type, where = str(stored), "the entity's own record"
        except Exception:                        # noqa: BLE001 - said as not recorded
            pass
    return {"entity_type": entity_type, "said": FORM_SAID, "read_from": where,
            **({} if entity_type else {"not_recorded": "no template is recorded for this entity"}),
            "no_company_formed": NO_COMPANY_FORMED}


def profile(vsb_id: str) -> Dict[str, Any]:
    """The profile as a reader sees it: each field declared (with its date) or not declared, the status from the
    roster, and the form as a template. Raises StoreUnavailable when the record cannot be read whole."""
    rec = _read(vsb_id)
    held = rec.get("fields") if isinstance(rec.get("fields"), dict) else {}
    fields = {}
    for name in FIELDS + (NOTE_FIELD,):
        f = held.get(name)
        if isinstance(f, dict) and str(f.get("value") or "").strip():
            fields[name] = {"value": f["value"], "said": DECLARED, "declared_at": f.get("declared_at"),
                            "declared_by": f.get("declared_by")}
        else:
            fields[name] = {"value": None, "said": NOT_DECLARED}
    return {"vsb_id": vsb_id, "fields": fields, "status": status_of(vsb_id), "economic_form": form_of(vsb_id),
            "not_held": NOT_HELD,
            "basis": ("Each field is what the Owner declared, kept as declared and checked by nobody; a field never "
                      "declared reads 'not declared'. The status is read from the roster when this is read. Virtual "
                      "WST only: nothing here is summed or converted, and no field is said to be checked by anyone."),
            "virtual_only": True}


def declare(vsb_id: str, given: Any, who: str) -> Dict[str, Any]:
    """Declare some fields (a value) or take a declaration back (null), written whole under the record's lock. A
    field this list does not name, or one named as a bank detail, a password or a tax reference, is refused naming
    it, and nothing is written."""
    if not isinstance(given, dict) or not given:
        raise ProfileRefused(None, ("A profile is declared as fields by name ("
                                    + ", ".join(FIELDS + (NOTE_FIELD,)) + "), each a value or null. Nothing was "
                                                                         "written."))
    for k in given:
        if _REFUSED.search(str(k)):
            raise ProfileRefused(str(k), (f"'{str(k)[:60]}' would be a bank detail, a password or a tax reference, and "
                                          f"none is held here. Nothing was written."))
        if k not in FIELDS + (NOTE_FIELD,):
            raise ProfileRefused(str(k), (f"'{str(k)[:60]}' is not a field of a financial profile; the fields are "
                                          + ", ".join(FIELDS + (NOTE_FIELD,)) + ". Nothing was written."))
        v = given[k]
        if v is not None and (not isinstance(v, str) or not v.strip()):
            raise ProfileRefused(str(k), f"'{k}' is declared as text (or null to take it back). Nothing was written.")
        if isinstance(v, str) and len(v) > FIELD_LIMIT:
            raise ProfileRefused(str(k), (f"'{k}' is at most {FIELD_LIMIT} characters ({len(v)} were sent). Nothing "
                                          f"was written."))
    path = _path(vsb_id)
    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with store_lock(path):
        rec = _read(vsb_id)
        fields = dict(rec.get("fields") or {}) if isinstance(rec.get("fields"), dict) else {}
        for k, v in given.items():
            if v is None:
                fields.pop(k, None)
            else:
                fields[k] = {"value": " ".join(v.split()), "declared_at": at, "declared_by": who}
        atomic_write_json(path, {"vsb_id": vsb_id, "fields": fields, "updated_at": at})
    return profile(vsb_id)


__all__ = ["FIELDS", "NOTE_FIELD", "DECLARED", "NOT_DECLARED", "NOT_HELD", "FORM_SAID", "ProfileRefused",
           "StoreUnavailable", "profile", "declare", "status_of", "form_of"]
