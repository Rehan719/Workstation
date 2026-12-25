"""COST PER ENTITY IN UNITS, AND FAIR USE IN UNITS (G127 with G129 merged in; P5.2 part; FU-3228..FU-3231).

THE UNITS. What an entity costs the platform is measured in units, never pounds: model work's tokens and calls by
provider class (the native floor, the local model, an outside provider), read from the one model-work tally
(agentic_core/economy/usage.py, the store model_usage_tally.json); the jobs on the one queue whose payload names the
entity (agentic_core/organism/jobs.py); and the bytes of the entity's records in the data root. cost_of() reads them for
a UTC month. A store that cannot be read whole is NOT READ, never 0.

NO POUND WITHOUT A DATED SOURCE. The Owner's ruling: no outside model's pound figure; a cost only from a dated source
price or a real measurement. A pound is shown beside a unit only when a PERSON has recorded a price for that unit in
docs/UNIT_PRICES.json with its source and the date it was read (price_problems()); a price row without them is refused
and gives no pound. The file holds no price today, so every cost here is in units alone.

FAIR USE IN UNITS. ALLOWANCE is an entity's included outside-model work in a UTC month, in calls and tokens. Its figures
are UNRULED (ALLOWANCE_IS): set by the build for the Owner to rule (FU-3231). Past it - or with the tally unread - the
entity's own work FALLS BACK TO THE NATIVE FLOOR: the gateway keeps the call on the platform (usage.ceiling, read only
with the Owner's outside-model switch on, and only for terms that carry an allowance, as ruled for M34's ceiling), the
platform's own model serves it, and the answer says why. It NEVER BILLS (nothing is charged, invoiced or owed for work
past the allowance: there is no overage) and NEVER BLOCKS a person's own work outright: the work is done on the floor,
with the sentence. Nothing here sets a switch, charges, pays or posts anything.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import pathlib
import re
from decimal import Decimal
from typing import Any, Dict, List, Optional

from agentic_core.economy import usage as U

ROOT = pathlib.Path(__file__).resolve().parents[2]
PRICES = ROOT / "docs" / "UNIT_PRICES.json"
PRICES_SCHEMA = "workstation.unit_prices/1"

#  the tally's cell classes, read as provider classes: "floor" and "local" are the platform's own; any other cell is an
#  outside provider's (the catalogue's model class it was priced at, or "unpriced")
FLOOR, LOCAL, OUTSIDE = "native floor", "local model", "outside provider"
PROVIDER_CLASSES = (FLOOR, LOCAL, OUTSIDE)


def provider_class(cell_class: Any) -> str:
    return {"floor": FLOOR, "local": LOCAL}.get(str(cell_class), OUTSIDE)


UNITS = ("model_tokens", "model_calls", "outside_model_calls", "outside_model_tokens", "jobs", "storage_bytes")

#  FAIR USE: an entity's included outside-model work in one UTC month. UNRULED (FU-3231): the Owner rules the figures
ALLOWANCE: Dict[str, int] = {"outside_model_calls": 100, "outside_model_tokens": 250000}
ALLOWANCE_IS = ("UNRULED: figures set by the build for the Owner to rule (FU-3231); units of work, not a price, and "
                "never billed")
FALLS_BACK_TO = FLOOR
FALLBACK_SAID = ("this entity's included outside-model work for {month} (UTC) is used ({over}); its own work is not "
                 "stopped: it runs on the platform's own model (the native floor) until the month ends. Nothing is "
                 "charged and nothing is owed for it")
UNREAD_SAID = ("this entity's tally of model work for {month} (UTC) could not be read, so its fair use is not known to "
               "have room; its own work runs on the platform's own model (the native floor). Nothing is charged")
NO_POUND = ("no pound figure: a cost is shown in units; a pound appears beside a unit only where a person recorded a "
            "dated source price for it in docs/UNIT_PRICES.json")
BILLED = "nothing: there is no overage and no bill; past the allowance the work falls back to the native floor"


# ── the units ────────────────────────────────────────────────────────────────────────────────────────────────────
def tally_units(vsb_id: str, month: str) -> Dict[str, Any]:
    """Tokens and calls by provider class for the entity's month, from the one tally. Raises usage.TallyUnread."""
    doc = U._read()
    by = {c: {"calls": 0, "tokens": 0} for c in PROVIDER_CLASSES}
    uncounted = 0
    for o in doc["owners"].values():
        for cls, c in ((o.get(str(vsb_id)) or {}).get(month) or {}).items():
            b = by[provider_class(cls)]
            b["calls"] += c["calls"]
            b["tokens"] += c["tokens"]
            uncounted += c["uncounted"]
    return {"model_calls_by_provider_class": by,
            "model_calls": sum(b["calls"] for b in by.values()),
            "model_tokens": sum(b["tokens"] for b in by.values()),
            "outside_model_calls": by[OUTSIDE]["calls"], "outside_model_tokens": by[OUTSIDE]["tokens"],
            "outside_calls_uncounted": uncounted}


def jobs_of(vsb_id: str, month: str) -> Any:
    """The jobs on the one queue whose payload names the entity, enqueued in the month; NOT READ when the store is not."""
    try:
        from agentic_core.organism import jobs as J
        n = 0
        for j in J.fold(J.read_rows()).values():
            p = j.get("payload") or {}
            if isinstance(p, dict) and p.get("vsb_id") == vsb_id and str(j.get("enqueued_at") or "")[:7] == month:
                n += 1
        return n
    except Exception:                                   # noqa: BLE001 - not read, never 0
        return U.NOT_READ


STORAGE_WALK = 20000


def storage_bytes(vsb_id: str) -> Any:
    """The bytes of the entity's records in the data root: its record, and every file whose name or a folder of whose
    path is the entity's id (at most STORAGE_WALK files looked at; past that NOT READ, never a part said as the whole)."""
    from agentic_core.config import data_path
    root = pathlib.Path(data_path())
    vid = str(vsb_id)
    if not vid or not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", vid):
        return U.NOT_READ
    total, seen = 0, 0
    try:
        for dirpath, _dirs, files in os.walk(root):
            parts = pathlib.Path(dirpath).relative_to(root).parts
            mine = vid in parts
            for f in files:
                seen += 1
                if seen > STORAGE_WALK:
                    return U.NOT_READ
                if mine or f == vid or pathlib.Path(f).stem == vid:
                    try:
                        total += (pathlib.Path(dirpath) / f).stat().st_size
                    except OSError:
                        pass
    except OSError:
        return U.NOT_READ
    return total


# ── prices: a pound only beside a dated source a person recorded ───────────────────────────────────────────────
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
MACHINE_WORDS = ("ivva", "model", "machine", "agent", "seat", "job", "ai", "assistant", "service", "bot")


def price_problems(row: Any) -> List[str]:
    """Why a price row gives no pound: it names a unit, whole pence per million of it, its source, the date the source
    was read (a real date, not in the future), and the person who recorded it."""
    if not isinstance(row, dict):
        return ["a price row is a record"]
    out = []
    if row.get("unit") not in UNITS:
        out.append(f"a price names one of the units {', '.join(UNITS)}")
    p = row.get("pence_per_million")
    if type(p) is not int or p < 0:
        out.append("a price is whole pence per million of its unit")
    if not str(row.get("source") or "").strip():
        out.append("a price names its source: no pound without a dated source")
    d = str(row.get("read_on") or "")
    try:
        if not _DATE.fullmatch(d) or _dt.date.fromisoformat(d) > _dt.datetime.now(_dt.timezone.utc).date():
            raise ValueError
    except ValueError:
        out.append("a price names the date its source was read (YYYY-MM-DD, not in the future): no pound without a "
                   "dated source")
    who = str(row.get("recorded_by") or "").strip().lower()
    if not who or any(re.search(rf"\b{w}\b", who) for w in MACHINE_WORDS):
        out.append("a price is recorded by a person, never a machine, a model or IVVA")
    return out


def read_prices(path: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """docs/UNIT_PRICES.json: {prices: [rows that pass], refused: [(row index, why)], said}; unreadable, none."""
    p = path or PRICES
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
        rows = doc.get("prices") if isinstance(doc, dict) and doc.get("schema") == PRICES_SCHEMA else None
        if not isinstance(rows, list):
            raise ValueError("not the prices' shape")
    except (OSError, ValueError) as e:
        return {"prices": [], "refused": [], "said": f"the unit prices could not be read ({str(e)[:80]}): no pound"}
    ok, refused = [], []
    for i, r in enumerate(rows):
        why = price_problems(r)
        (refused.append({"row": i, "why": why}) if why else ok.append(r))
    return {"prices": ok, "refused": refused, "said": None if ok else NO_POUND}


def priced(units: Dict[str, Any], prices: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Pounds beside the units that have a dated source price a person recorded, each with that source and date; every
    other unit has none. Decimal, never float."""
    pr = prices if prices is not None else read_prices()
    beside, total = [], Decimal(0)
    for r in pr["prices"]:
        if price_problems(r):                           # read again: a row is never priced on another's word
            continue
        n = units.get(r["unit"])
        if type(n) is not int:
            continue
        pounds = (Decimal(n) * Decimal(r["pence_per_million"]) / Decimal(1000000) / Decimal(100)).quantize(
            Decimal("0.01"))
        total += pounds
        beside.append({"unit": r["unit"], "of": n, "pounds": str(pounds), "source": r["source"],
                       "read_on": r["read_on"], "recorded_by": "a person"})
    return {"pounds": [b for b in beside], "pounds_total": str(total) if beside else None,
            "said": NO_POUND if not beside else "pounds only beside units with a dated source price a person "
                                                "recorded; every other unit is in units alone",
            "refused_prices": pr["refused"]}


# ── an entity's cost, and its fair use ─────────────────────────────────────────────────────────────────────────
def cost_of(vsb_id: str, month: Optional[str] = None, storage: bool = True) -> Dict[str, Any]:
    """The entity's cost to the platform for a UTC month, in units, and pounds only where priced()."""
    m = month or U.month_of()
    out: Dict[str, Any] = {"vsb_id": vsb_id, "month": m, "in": "units (tokens, calls, jobs, bytes); never pounds "
                                                             "without a dated source"}
    try:
        out["model_work"] = tally_units(vsb_id, m)
    except U.TallyUnread as e:
        out["model_work"] = U.NOT_READ
        out["model_work_said"] = f"the tally could not be read ({str(e)[:120]}); not read as 0"
    out["jobs"] = jobs_of(vsb_id, m)
    out["storage_bytes"] = storage_bytes(vsb_id) if storage else U.NOT_READ
    flat = dict(out["model_work"]) if isinstance(out["model_work"], dict) else {}
    flat.update(jobs=out["jobs"], storage_bytes=out["storage_bytes"])
    out["money"] = priced(flat)
    return out


def _terms_allowance(vsb_id: str) -> Optional[bool]:
    """Whether the entity's terms carry an allowance (v2's): True, False (v1: measured, never routed), None unread."""
    from agentic_core.economy import price_catalogue as _pc
    try:
        return _pc.allowance(_pc.version(_pc.terms_of(vsb_id)["version"])) is not None
    except (_pc.CatalogueRefused, KeyError):
        return None


def over(used: Dict[str, Any]) -> List[str]:
    return [k for k, lim in ALLOWANCE.items() if type(used.get(k)) is int and used[k] >= lim]


def fair_use(vsb_id: str, month: Optional[str] = None) -> Dict[str, Any]:
    """The entity's fair use in units for the month: its allowance, what it used, whether it falls back to the native
    floor and why. Never billed; never a block."""
    m = month or U.month_of()
    out: Dict[str, Any] = {"vsb_id": vsb_id, "month": m, "allowance": dict(ALLOWANCE), "allowance_is": ALLOWANCE_IS,
                           "billed": BILLED, "blocked": False}
    applies = _terms_allowance(vsb_id)
    try:
        t = tally_units(vsb_id, m)
        used = {k: t[k] for k in ALLOWANCE}
    except U.TallyUnread:
        used = None
    out["used"] = used if used is not None else U.NOT_READ
    if applies is False:
        out.update(applies=False, falls_back=False, falls_back_to=None,
                   says="these terms carry no allowance: the month's work is measured in units and nothing is routed "
                        "by it; nothing is charged")
        return out
    if used is None:
        out.update(applies=True, falls_back=True, falls_back_to=FALLS_BACK_TO, says=UNREAD_SAID.format(month=m))
        return out
    past = over(used)
    out.update(applies=applies is not False, over=past, falls_back=bool(past),
               falls_back_to=FALLS_BACK_TO if past else None,
               says=(FALLBACK_SAID.format(month=m, over=", ".join(f"{k} {used[k]} of {ALLOWANCE[k]}" for k in past))
                     if past else f"within the included outside-model work for {m} (UTC); nothing is charged"))
    return out


def units_ceiling(vsb_id: str, month: str) -> Optional[Dict[str, Any]]:
    """For usage.ceiling (terms with an allowance): the entity past its allowance in units, or None. A tally that
    cannot be read is left to the ceiling's own unread rule."""
    try:
        t = tally_units(vsb_id, month)
    except U.TallyUnread:
        return None
    used = {k: t[k] for k in ALLOWANCE}
    past = over(used)
    if not past:
        return None
    return {"vsb_id": vsb_id, "month": month, "kept": True, "falls_back_to": FALLS_BACK_TO, "billed": BILLED,
            "why": FALLBACK_SAID.format(month=month, over=", ".join(f"{k} {used[k]} of {ALLOWANCE[k]}" for k in past)),
            "used_units": used, "allowance_units": dict(ALLOWANCE)}
