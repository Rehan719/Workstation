"""
IDBO Reconfiguration Engine — runtime adaptation of the organism's behaviour.

The config store drives LIVE behaviour for exactly four wired levers (rate limiting, metabolic
throttle, immune quarantine, evolution auto-apply); every other key is stored-only, and the API
says which is which instead of presenting a settings file as a control panel.

W438 honesty + governance pass:
  · Writes go through store_lock + atomic_write_json (heartbeat and the CCA's immune reconfigurator
    race API handlers on this store — the bare write_text here was the documented corruption class).
  · _load_config/reset deep-copy the defaults: the old shallow dict() aliased the nested sections,
    so an update MUTATED the module-level default template and "reset to defaults" restored the
    mutated values while labelling them defaults (proven before the fix).
  · Values are type-coerced against the default schema: the old value:Any stored the AI-suggest
    string 'false' for immune_quarantine, and bool('false') is True — applying the suggestion to
    DISABLE quarantine ENGAGED it.
  · The four live levers are GOVERNED: direct POSTs are refused with a pointer to the Change
    Control Agency, which owns organism changes (submit → review → implement applies it here).
  · Every applied change is UEG-logged and the history records the REAL prior value (reset used to
    fabricate old_value: "custom").

W752 - every writer reads the settings and the history WHOLE. A store that does not exist is new and is created; one
that exists and cannot be read whole is kept byte for byte and the write is refused with the reason (a route answers
503, never 500). The tolerant readers stay for the consumers, which must not go down, and say when a store could not
be read. A value the strict read would refuse (a non-finite number) is never written.

  GET  /api/v1/organism/config             — current configuration + per-key wiring truth
  POST /api/v1/organism/config/update      — apply a change (governed keys → 409 → CCA)
  GET  /api/v1/organism/config/history     — change history
  POST /api/v1/organism/config/reset       — governed (409 → CCA)
  POST /api/v1/organism/config/ai-suggest  — AI suggests changes (with provenance)
  POST /api/v1/organism/config/repair      — admin: repair an unreadable settings/history store (W761)
"""
from __future__ import annotations

import copy
import json
import re
import time
import uuid
from pathlib import Path
from agentic_core.config import data_path, atomic_write_json, store_lock, StoreUnavailable, read_json_strict
from agentic_core.config import settings as _settings891     # W891 - GATEWAY_RPM, read once
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from agentic_core.auth.core import auth_enabled, get_current_user, request_owner_id, require_admin
from pydantic import BaseModel

from agentic_core.ai.gateway import gateway
from agentic_core.api._ai_provenance import (reply_evidence as _reply_evidence)   # W727

router = APIRouter(prefix="/api/v1/organism", tags=["idbo-organism"])

_CONFIG_STORE = data_path("organism_config.json")
_CONFIG_HISTORY = data_path("organism_config_history.json")

_DEFAULT_CONFIG: dict[str, Any] = {
    "version": "1.0.0",
    "gateway": {
        #  W891 (FU-1141) - the lever starts from GATEWAY_RPM. It was a typed 20, which the gateway's first re-read
        #  put in place of whatever the deployment set
        "rpm_limit": _settings891.gateway_rpm,
        "preferred_provider": "auto",   # auto | claude | openai | ollama
        "max_tokens": 4096,
        "temperature_bias": "neutral",  # creative | neutral | precise
    },
    "domains": {
        "religion": {"enabled": True, "priority": "high"},
        "science":  {"enabled": True, "priority": "high"},
        "education":{"enabled": True, "priority": "high"},
        "law":      {"enabled": True, "priority": "high"},
        "care":     {"enabled": True, "priority": "high"},
        "career":   {"enabled": True, "priority": "high"},
    },
    "features": {
        "immune_system":      True,
        "self_healing":       True,
        "nervous_system":     True,
        "genome_encoding":    True,
        "evolution_engine":   True,
        "digital_twin":       True,
        "swarm_orchestration":True,
        "synthesis_studio":   True,
        "capital_fund":       True,
    },
    "organism": {
        "circadian_adaptation": True,    # stored-only (no consumer reads it)
        "metabolic_throttle":   False,   # throttle when resource flow < 20%
        "immune_quarantine":    False,   # containment: no half-open probes while set
        "evolution_auto_apply": False,   # auto-apply approved evolution proposals
    },
    #  W687 (OWNER RULING 2026-10-12) - the Quran platform's SHARED display weights: ease, interval, quality,
    #  one value because the three must sum to one. It has a reader (below), so it is governed: it changes only
    #  through a change record.
    "qep_recommendation": {
        "weights": "0.4,0.35,0.25",
    },
    "last_updated": None,
    "updated_by": "system",
}

# THE TRUTH about which keys anything actually reads back — verified by grep, kept accurate on
# pain of the W318 rule (a lever may claim 'implemented' only when a real consumer is wired).
_CONSUMERS: dict[tuple[str, str], str] = {
    ("gateway", "rpm_limit"): "ai.gateway rate limiter (re-synced ~30s via _sync_reconfig)",
    ("organism", "metabolic_throttle"): "organism.heartbeat — evolve tick suppressed at low ATP (W310)",
    ("organism", "immune_quarantine"): "self_healing — OPEN circuits contained, no half-open probes (W318)",
    ("organism", "evolution_auto_apply"): "organism.heartbeat — post-approval auto-apply (W310/W346)",
    ("qep_recommendation", "weights"): "qep_intelligence — the explanation's display weights and the audit's sum check (W687)",
}

# Wired live levers are GOVERNED: they change runtime behaviour, so they route through the CCA
# (arms-length governance for organism changes) — never a raw UI write.
_GOVERNED_KEYS = frozenset(_CONSUMERS.keys())

_CCA_POINTER = ("this key changes LIVE organism behaviour and is governed by the Change Control "
                "Agency — submit it via POST /api/v1/cca/submit with a config_change payload "
                "(review → approve → implement applies it here, audited)")


def wiring_for(section: str, key: str) -> dict[str, Any]:
    consumer = _CONSUMERS.get((section, key))
    out = {"wired": consumer is not None,
           "consumer": consumer or "stored-only — nothing reads this key back",
           "governed": (section, key) in _GOVERNED_KEYS}
    #  W667 (ledger v16 R6.2) - "wired" says a reader exists, not that it can act. The throttle's reader acts
    #  only at low ATP; where ATP cannot fall, that is said beside the chip. Present only when it is false.
    if (section, key) == ("organism", "metabolic_throttle"):
        try:
            from agentic_core.organism.biobus import atp_depletion_state
            if not atp_depletion_state().get("can_deplete"):
                out["consumer_can_act"] = False
                out["consumer_can_act_basis"] = ("its consumer acts only at low ATP, and ATP cannot fall on "
                                                 "this deployment, so setting it changes nothing")
        except Exception:                           # noqa: BLE001 - not known, so not stated
            pass
    return out


def _merge_with_defaults(saved: dict) -> dict:
    # Merge with a DEEP copy of defaults (aliasing the default sections let updates mutate
    # the module-level template — the reset bug)
    merged = copy.deepcopy(_DEFAULT_CONFIG)
    for k, v in saved.items():
        if isinstance(v, dict) and k in merged and isinstance(merged[k], dict):
            merged[k] = {**merged[k], **v}
        else:
            merged[k] = v
    return merged


def _load_config() -> dict:
    """FOR READING ONLY. Every consumer of a lever reads through this and must not go down, so a store that cannot
    be read is answered as the defaults. NO WRITER MAY USE IT AS ITS BASE (W752): written back, those defaults
    replaced every saved setting. Writers use `_config_for_write` inside the store's lock."""
    if _CONFIG_STORE.exists():
        try:
            return _merge_with_defaults(json.loads(_CONFIG_STORE.read_text()))
        except Exception:
            pass
    return copy.deepcopy(_DEFAULT_CONFIG)


def _config_for_write() -> dict:
    """W752 - the settings WHOLE, for a writer. A store that does not exist is new (the defaults); one that exists
    and cannot be read whole raises StoreUnavailable, and the caller writes nothing."""
    return _merge_with_defaults(read_json_strict(_CONFIG_STORE, dict, expect=dict))


def _save_config(config: dict) -> None:
    atomic_write_json(_CONFIG_STORE, config)


def _load_history() -> list[dict]:
    """FOR READING ONLY: a history that cannot be read is answered as empty here. NO WRITER MAY USE IT (W752) - the
    appender wrote that empty list back with one entry, erasing the record of every governed change."""
    if _CONFIG_HISTORY.exists():
        try:
            return json.loads(_CONFIG_HISTORY.read_text())[-100:]
        except Exception:
            pass
    return []


def _history_for_write() -> list[dict]:
    """W752 - the history WHOLE, for a writer: a history that does not exist is empty; one that exists and cannot be
    read whole raises StoreUnavailable."""
    return read_json_strict(_CONFIG_HISTORY, list, expect=list)


def _store_problem(path, expect) -> str | None:
    """W752 - why a store that EXISTS cannot be read whole, or None (read whole, or absent: a missing store is new,
    not unreadable). For the readers, so what they show is never passed off as the saved state."""
    try:
        read_json_strict(path, None, expect=expect)
        return None
    except StoreUnavailable as exc:
        return exc.problem


def repair_store(which: str) -> dict:
    """W761 (FU-1137) - the way back for a settings or history store the strict read refuses, as the VSB ledger has
    (W472). The bytes are QUARANTINED first (a copy beside the store, never deleted); then only what can be recovered
    without inventing a value is: a byte-order mark stripped, the valid JSON prefix kept when the tail is garbage or a
    truncation, and (history only) entries that are not change records dropped and COUNTED. The result must pass the
    strict read before it is written, and what was lost is said in the answer and on the constitutional ledger."""
    import codecs
    import shutil
    if which not in ("settings", "history"):
        raise ValueError("store must be 'settings' or 'history'")
    path, expect = (_CONFIG_STORE, dict) if which == "settings" else (_CONFIG_HISTORY, list)
    with store_lock(path):
        problem = _store_problem(path, expect)
        if problem is None:
            return {"store": which, "repaired": False,
                    "reason": "the store reads whole, or does not exist yet - nothing to repair"}
        raw = path.read_bytes()
        ts = time.strftime("%Y-%m-%dT%H-%M-%SZ", time.gmtime())
        quarantine = path.with_name(f"{path.stem}.quarantine-{ts}-{uuid.uuid4().hex[:6]}.json")
        shutil.copyfile(path, quarantine)
        lost: list[str] = []
        if raw.startswith(codecs.BOM_UTF8):
            raw = raw[len(codecs.BOM_UTF8):]
            lost.append("a byte-order mark (removed)")
        try:
            text = raw.decode("utf-8").lstrip()
        except UnicodeDecodeError as e:
            raise StoreUnavailable(path, f"not UTF-8 (byte {e.start}); quarantined as {quarantine.name}, "
                                         f"nothing recovered") from e
        try:
            data, end = json.JSONDecoder().raw_decode(text)
        except ValueError as e:
            raise StoreUnavailable(path, f"no valid JSON prefix; quarantined as {quarantine.name}, "
                                         f"nothing recovered") from e
        tail = len(text.rstrip()) - end
        if tail > 0:
            lost.append(f"{tail} trailing byte(s) after the valid JSON (a truncation or garbage)")
        if not isinstance(data, expect):
            raise StoreUnavailable(path, f"the valid JSON is a {type(data).__name__}, not a {expect.__name__}; "
                                         f"quarantined as {quarantine.name}, nothing written")
        if which == "history":
            kept = [c for c in data if isinstance(c, dict)]
            if len(kept) != len(data):
                lost.append(f"{len(data) - len(kept)} history entr(ies) that were not change records (dropped)")
            data = kept
        atomic_write_json(path, data)
        if _store_problem(path, expect) is not None:        # never reached for a dict/list; said if it is
            raise StoreUnavailable(path, f"the recovered store still does not read whole; quarantined as "
                                         f"{quarantine.name}")
    record = {"store": which, "repaired": True, "was": problem, "quarantine": quarantine.name,
              "lost": lost or ["nothing - the bytes held a whole store once read past the damage"]}
    _ueg_log({"type": "organism.config_store_repaired", **record})
    return record


def _append_history(change: dict) -> None:
    with store_lock(_CONFIG_HISTORY):
        history = _history_for_write()             # W752 - whole, or refused; never [] for a store that failed to read
        history.append(change)
        atomic_write_json(_CONFIG_HISTORY, history[-100:])


def _record_in_history(change: dict) -> dict:
    """W752 - append an APPLIED change to the history, or say it was not recorded. The settings were already written
    when this runs (the history was read whole just before), so a refusal here must not read as the change failing."""
    try:
        _append_history(change)
        change["history_recorded"] = True
    except StoreUnavailable as exc:
        change["history_recorded"] = False
        change["history_basis"] = (f"the change WAS applied; the history could not be read whole ({exc.problem}), "
                                   f"so it was not recorded there, and the history was kept as it is")
    return change


def _ueg_log(event: dict) -> None:
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log(event)
    except Exception:
        pass


def coerce_value(section: str, key: str, value: Any) -> Any:
    """Coerce a proposed value to the type the default schema holds at (section, key).

    Raises ValueError with a plain reason when the value cannot honestly become that type —
    bool('false') is True in Python, and that exact coercion gap ENGAGED quarantine from a
    suggestion meant to disable it."""
    template = _DEFAULT_CONFIG.get(section, {})
    if key not in template:
        return value   # unknown key — stored as-is, disclosed as stored-only by wiring_for
    want = template[key]
    if isinstance(want, bool):
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.strip().lower() in ("true", "false"):
            return value.strip().lower() == "true"
        raise ValueError(f"{section}.{key} is a boolean — got {value!r} "
                         f"(only true/false accepted; note bool('false') is True in Python)")
    if isinstance(want, int) and not isinstance(want, bool):
        try:
            return int(value)
        except (TypeError, ValueError):
            raise ValueError(f"{section}.{key} is an integer — got {value!r}")
    if isinstance(want, float):
        try:
            return float(value)
        except (TypeError, ValueError):
            raise ValueError(f"{section}.{key} is a number — got {value!r}")
    return value


def apply_config_change(section: str, key: str, value: Any, reason: str = "",
                        updated_by: str = "system") -> dict:
    """The single write path for a config change — used by the CCA's implement/immune arms and by
    the (ungoverned-keys-only) direct route. Coerces, applies under lock, UEG-logs, records the
    real prior value, and reports the key's wiring truth."""
    if section not in _DEFAULT_CONFIG or not isinstance(_DEFAULT_CONFIG.get(section), dict):
        raise ValueError(f"Unknown config section: {section}")
    coerced = coerce_value(section, key, value)
    #  W752 - the store is read STRICTLY now, and a strict read refuses a non-finite number (NaN, Infinity). JSON
    #  carries one into a stored-only key, and once written it would refuse every later change, so it is refused
    #  here, before anything is written.
    try:
        json.dumps(coerced, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{section}.{key}: {value!r} cannot be stored so that it reads back whole ({exc}); "
                         f"nothing was written") from None

    with store_lock(_CONFIG_STORE):
        #  W752 (the class W728 fixed for compositions) - read WHOLE or refused. A store that failed to read was
        #  answered as the defaults and written back with this one change, losing every other setting. The history
        #  must be readable too: a change that could not be recorded is not made.
        config = _config_for_write()
        _history_for_write()
        section_data = config[section]
        old_value = section_data.get(key)
        section_data[key] = coerced
        config[section] = section_data
        config["last_updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        config["updated_by"] = updated_by
        _save_config(config)

    # W438 refuter catch: the self-healing quarantine cache is TTL-based (2s) — push the lever
    # value the moment it changes so containment engages immediately, not after a stale window
    if (section, key) == ("organism", "immune_quarantine"):
        try:
            from agentic_core.organism.self_healing import self_healer
            self_healer.set_quarantine(bool(coerced))
        except Exception:
            pass

    #  W733 (FU-905) - READ BACK. The record's value was the value GIVEN; nothing read the store afterwards. Read
    #  it back through the same reader every consumer uses, and say whether it held. Added beside new_value,
    #  which keeps its meaning (a field's meaning belongs to its readers).
    try:
        _read_back = _load_config().get(section, {}).get(key)
        _read_ok = _read_back == coerced
        _read_basis = ("read back from the settings store after the write: it holds the value given" if _read_ok
                       else f"READ BACK DIFFERS: the store holds {_read_back!r} after the write, not {coerced!r}")
    except Exception as _exc:                    # noqa: BLE001 - said, never guessed
        _read_back, _read_ok = None, None
        _read_basis = f"NOT READ BACK: the store could not be read after the write ({_exc.__class__.__name__})"

    change = {
        "change_id": uuid.uuid4().hex[:8],
        "section": section,
        "key": key,
        "old_value": old_value,
        "new_value": coerced,
        "applied_read_back": _read_back,
        "read_back_matches": _read_ok,
        "read_back_basis": _read_basis,
        "reason": reason,
        "updated_by": updated_by,
        "applied_at": config["last_updated"],
        **wiring_for(section, key),
    }
    _record_in_history(change)
    _ueg_log({"type": "organism.config_update", **{k: change[k] for k in
              ("section", "key", "old_value", "new_value", "reason", "updated_by")}})
    return change


def apply_config_reset(reason: str = "", updated_by: str = "system") -> dict:
    """Reset to TRUE defaults (deep copy), recording the real prior config in history."""
    with store_lock(_CONFIG_STORE):
        #  W752 - the prior is read WHOLE or the reset is refused: over a store that failed to read, the defaults
        #  were recorded as the prior and the saved settings were replaced. The history must be readable too.
        prior = _config_for_write()
        _history_for_write()
        defaults = copy.deepcopy(_DEFAULT_CONFIG)
        defaults["last_updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        defaults["updated_by"] = updated_by
        _save_config(defaults)
    change = {
        "change_id": uuid.uuid4().hex[:8],
        "section": "all",
        "key": "reset",
        #  W752 - every section the reset returns to its defaults, computed from the schema: the four typed here
        #  left out the Quran platform's shared weights (W687), which the reset also changes, so they had no prior
        "old_value": {k: prior.get(k) for k in _DEFAULT_CONFIG if isinstance(_DEFAULT_CONFIG[k], dict)},
        "new_value": "defaults",
        "reason": reason or "Reset to defaults",
        "updated_by": updated_by,
        "applied_at": defaults["last_updated"],
    }
    _record_in_history(change)
    _ueg_log({"type": "organism.config_reset", "reason": reason, "updated_by": updated_by})
    return {"status": "reset", "config": defaults, "change": change}


#  G186 review 2 - WHO READS WHO CHANGED A SETTING. The change history gave every signed-in person each change's reason, a
#  person's own words, and the name of who made it; the settings gave the last one's name. An administrator reads all of
#  it, as everyone does with sign-in off; anyone else reads which setting changed, when, and to what.
_PLAIN_WORDS = frozenset({"auto", "claude", "openai", "ollama", "creative", "neutral", "precise", "high", "medium", "low"})
_LISTED = ("change_id", "section", "key", "applied_at", "wired", "consumer", "governed")
HISTORY_SAID = ("Who made each change, and the reason they gave, are shown to an administrator only. A setting's name or value "
                "that someone typed in their own words is not shown here.")
TYPED_NAME, TYPED_VALUE = "a setting named by a person", "a value not shown here"


def _is_plain(value: Any, template: Any) -> bool:
    """Whether a value of one of the platform's own settings is a yes or no, a number, or a word the platform lists; any
    other text is somebody's typing."""
    if isinstance(value, dict):
        return isinstance(template, dict) and all(k in template and _is_plain(v, template[k]) for k, v in value.items())
    if isinstance(value, str):
        return value in _PLAIN_WORDS or value == template or bool(re.fullmatch(r"[0-9]+(\.[0-9]+)?(,[0-9]+(\.[0-9]+)?)*", value))
    return value is None or isinstance(value, (bool, int, float))


#  G186 - WHO CHANGES A SETTING: an administrator, whatever the setting and whichever door (POST /config/update here, and
#  Change Control's implement step). Nothing reads most of these yet; one that is read later must not be anybody's.
CHANGE_RULE = ("Only an administrator changes a setting. Anyone may propose a change to a governed one; an administrator "
               "decides and applies it.")
OFF_RULE = " Sign-in is off, so whoever uses this platform counts as an administrator."


def _config_read_by(cfg: dict, whole: bool) -> dict:
    """The settings as their reader is shown them: whole for an administrator and with sign-in off; for anyone else with no
    name of who changed them last, and with a setting's name or value that a person typed taken out."""
    if whole:
        return cfg
    out: dict = {}
    for section, held in cfg.items():
        template = _DEFAULT_CONFIG.get(section)
        if section == "updated_by" or section not in _DEFAULT_CONFIG:
            continue
        if not isinstance(template, dict):
            out[section] = held
        elif isinstance(held, dict):
            out[section] = {k: v if _is_plain(v, template[k]) else TYPED_VALUE for k, v in held.items() if k in template}
            if any(k not in template for k in held):
                out[section][TYPED_NAME] = TYPED_VALUE
    return out


def _without_who(change: dict) -> dict:
    """One change as anyone who is no administrator reads it."""
    out = {k: change[k] for k in _LISTED if k in change}
    if (change.get("section"), change.get("key")) == ("all", "reset"):
        return {**out, "new_value": "defaults"}
    template = _DEFAULT_CONFIG.get(change.get("section"))
    if not isinstance(template, dict) or change.get("key") not in template:
        return {**out, "key": TYPED_NAME, "new_value": TYPED_VALUE}
    plain = _is_plain(change.get("new_value"), template[change["key"]])
    return {**out, "new_value": change.get("new_value") if plain else TYPED_VALUE}


@router.get("/config")
async def get_config(user: dict | None = Depends(get_current_user)):
    """Current organism configuration, with the wiring truth per key: which keys anything actually
    reads back (and what), which are stored-only, and which are CCA-governed live levers."""
    cfg = _load_config()
    from agentic_core.ai.words_owner import platform_records_open
    whole = platform_records_open(user)
    cfg = _config_read_by(cfg, whole)
    _unread = _store_problem(_CONFIG_STORE, dict)          # W752 - said, never shown as the saved settings
    key_wiring = []
    #  W757 (FU-1139) - every typed section of the schema, not four named ones: the Quran platform's governed
    #  weights (qep_recommendation) were governed and listed nowhere in the per-key wiring
    for section in [s for s, v in _DEFAULT_CONFIG.items() if isinstance(v, dict)]:
        for key in (cfg.get(section) or {}):
            key_wiring.append({"section": section, "key": key, **wiring_for(section, key)})
    return {"config": cfg,
            "key_wiring": key_wiring,
            "governed_keys": sorted(f"{s}.{k}" for s, k in _GOVERNED_KEYS),
            "may_change": whole, "change_rule": CHANGE_RULE + ("" if auth_enabled() else OFF_RULE),
            "store_unreadable": (None if _unread is None else
                                 f"the saved settings could not be read whole ({_unread}), so what is shown may not "
                                 f"be what was saved, and no change can be saved until the store is repaired "
                                 f"(an admin: POST /api/v1/organism/config/repair?store=settings)"),
            "note": ("only the wired keys change live behaviour; stored-only keys persist but "
                     "nothing consults them — displayed so a settings panel cannot pass a dead "
                     "switch off as a control")}


@router.get("/config/history")
async def config_history(user: dict | None = Depends(get_current_user)):
    """The settings' change history: whole for an administrator (and with sign-in off); for anyone else which setting
    changed, when and to what, with one line saying what is left out (G186)."""
    history = _load_history()
    #  W752 - an unreadable history is not an empty one. The page already says the read failed ("this is not 'no
    #  changes'") for a null history; it was handed [] and said no changes were recorded.
    _unread = _store_problem(_CONFIG_HISTORY, list)
    if _unread is not None:
        return {"history": None, "total": None, "capacity": 100,
                "store_unreadable": (f"the change history could not be read whole ({_unread}), so it is not shown; "
                                     f"it is kept as it is, and no change can be saved until it is repaired "
                                                     f"(an admin: POST /api/v1/organism/config/repair?store=history)"),
                "note": "history is capped at the last 100 changes"}
    from agentic_core.ai.words_owner import platform_records_open
    whole = platform_records_open(user)
    if not whole:
        history = [_without_who(c) for c in history if isinstance(c, dict)]
    return {"history": list(reversed(history)), "total": len(history), "store_unreadable": None,
            **({} if whole else {"left_out": HISTORY_SAID}),
            "capacity": 100, "note": "history is capped at the last 100 changes"}


class ConfigUpdateRequest(BaseModel):
    section: str          # gateway | domains | features | organism
    key: str
    value: Any
    reason: str = ""


@router.post("/config/update")
async def update_config(req: ConfigUpdateRequest,
                        user: dict | None = Depends(get_current_user)):
    """Apply a configuration change — UNGOVERNED keys only, and by an administrator only (G186).

    The four wired live levers (rpm_limit, metabolic_throttle, immune_quarantine,
    evolution_auto_apply) are refused here and routed through the Change Control Agency: they
    change live organism behaviour, and a raw settings write was the governance bypass."""
    if (req.section, req.key) in _GOVERNED_KEYS:
        raise HTTPException(status_code=409, detail={
            "refused": f"{req.section}.{req.key}", "why": _CCA_POINTER,
            "submit_via": "POST /api/v1/cca/submit",
            "example": {"title": f"Set {req.section}.{req.key}", "change_type": "config_major",
                        "description": req.reason or "organism lever change",
                        "config_change": {"section": req.section, "key": req.key, "value": req.value}}})
    await require_admin(user)                    # G186 - every other key too: nothing is written for anyone else
    # W444 — updated_by was hardcoded "owner-ui-direct": an authorship claim nothing verified
    # (any anonymous caller's change carried the Owner's name in the audit trail).
    from agentic_core.auth.core import request_owner_id
    _by = request_owner_id(user, "owner-ui-direct")
    try:
        change = apply_config_change(req.section, req.key, req.value,
                                     reason=req.reason, updated_by=_by)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except StoreUnavailable as e:                 # W752 - a refusal the caller receives, never a 500
        raise HTTPException(status_code=503, detail=(f"The setting was not changed: {e}. The store is left exactly "
                                                     f"as it is."))
    return {"status": "applied", "change": change,
            **({"note": "this key is stored-only — nothing reads it back, so the write changes "
                        "no live behaviour"} if not change["wired"] else {})}


@router.post("/config/reset")
async def reset_config():
    """GOVERNED — a reset flips every wired live lever back to defaults at once; that is an
    organism change and belongs to the CCA."""
    raise HTTPException(status_code=409, detail={
        "refused": "config reset", "why": _CCA_POINTER,
        "submit_via": "POST /api/v1/cca/submit",
        "example": {"title": "Reset organism config to defaults", "change_type": "config_major",
                    "description": "reset all organism configuration to defaults",
                    "config_change": {"reset": True}}})


@router.post("/config/repair")
async def repair_config_store(store: str = "settings", user: dict = Depends(require_admin)):
    """W761 (FU-1137) - ADMIN ONLY. Repair the settings ('settings') or change-history ('history') store the strict
    read refuses: quarantined beside the store, what is recoverable written back, what was lost said. 409 when
    nothing recoverable remains; the store is then kept as it is."""
    try:
        return repair_store(store)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except StoreUnavailable as e:
        raise HTTPException(status_code=409, detail=f"Nothing was repaired: {e}")


class AISuggestRequest(BaseModel):
    context: str = ""


@router.post("/config/ai-suggest")
async def ai_suggest_config(req: AISuggestRequest, user: dict | None = Depends(get_current_user)):
    """AI analyses REAL gathered system state and suggests configuration changes — with the serving
    provenance disclosed, each suggestion validated against the schema, and its wiring truth
    attached (a suggestion for a stored-only key is labelled as changing nothing)."""
    #  W1975 (F05) - the reserved screen at this door, on the person's words, before anything is composed
    from agentic_core.legal import specialist as _sp1975
    _sp1975.refuse_at_door("these suggestions", "platform", ("the context", req.context))
    from agentic_core.ai.words_owner import platform_records_open
    config = _config_read_by(_load_config(), platform_records_open(user))      # G186 - nobody else's typing in the prompt

    # Gather system state — real readings, best-effort
    state_context = ""
    try:
        from agentic_core.organism.immune import immune
        imm = immune.status()
        state_context += f"Immune health: {imm['health']} ({imm['threat_level']}), errors: {imm['errors_in_window']}\n"
        state_context += f"({imm.get('observed_basis') or 'calls observed: not reported'})\n"      # W658
    except Exception:
        pass

    try:
        from agentic_core.organism.self_healing import self_healer
        sh = self_healer.status()
        state_context += f"Open circuits: {sh['open_circuits']}, overall health: {sh['overall_health']}\n"
    except Exception:
        pass

    try:
        #  W746 - the one host observation, in words that say WHICH machine and over what window
        from agentic_core.organism.host_observation import prompt_line as _host_line
        state_context += _host_line() + "\n"
    except Exception:
        pass

    if req.context:
        state_context += f"User context: {req.context}\n"

    prompt = (
        f"You are the IDBO Reconfiguration Engine. Analyse the system state and suggest "
        f"configuration changes to optimise performance, reliability, and capability.\n\n"
        f"Current system state:\n{state_context}\n"
        f"Current configuration summary:\n"
        f"  RPM limit: {config['gateway']['rpm_limit']}\n"
        f"  Preferred provider: {config['gateway']['preferred_provider']}\n"
        f"  Immune quarantine: {config['organism']['immune_quarantine']}\n"
        f"  Metabolic throttle: {config['organism']['metabolic_throttle']}\n\n"
        "Suggest up to 3 configuration changes. For each, format as:\n"
        "CHANGE | section | key | suggested_value | rationale\n\n"
        "Valid sections: gateway, domains, features, organism\n"
        "Output ONLY the CHANGE lines. No other text."
    )

    #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the platform's state and the person's context
    from agentic_core.ai import data_class as _dc1754
    with _dc1754.by_rule(["platform operations"], prompt):
        meta = await gateway.query_meta(prompt, agent="reconfiguration_engine", augment=False, user_text=(req.context or None),
                                        owner_id=request_owner_id(user if isinstance(user, dict) else None))
    raw = meta.get("output") or ""

    suggestions = []
    for line in raw.splitlines():
        line = line.strip()
        if not line.upper().startswith("CHANGE"):
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) >= 5:
            section, key, value = parts[1], parts[2], parts[3]
            # W438 refuter catch: coerce_value passes unknown sections through, so a suggestion
            # naming a section that does not exist was reported valid:true although every apply
            # path refuses it — validate section membership here too
            if section not in _DEFAULT_CONFIG or not isinstance(_DEFAULT_CONFIG.get(section), dict):
                coerced, valid, invalid_reason = None, False, f"unknown config section: {section}"
            else:
                try:
                    coerced = coerce_value(section, key, value)
                    valid, invalid_reason = True, None
                except ValueError as e:
                    coerced, valid, invalid_reason = None, False, str(e)
            suggestions.append({
                "section": section, "key": key,
                "suggested_value": value, "coerced_value": coerced,
                "valid": valid, **({"invalid_reason": invalid_reason} if invalid_reason else {}),
                "rationale": parts[4],
                **wiring_for(section, key),
            })

    return {**_reply_evidence(meta.get('served_by', 'native')), 
        "suggestions": suggestions,
        "system_context": state_context,
        "served_by": meta.get("served_by", "native"),
        "is_external": bool(meta.get("is_external")),
        "note": ("suggestions are ADVISORY — applying a governed key goes through the CCA; the "
                 "wired/consumer fields say whether a suggestion would change live behaviour at all"),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
