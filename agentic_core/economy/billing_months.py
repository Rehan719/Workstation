"""BILLABLE MONTHS - which UTC calendar months an entity's flat operating fee would count, by the Owner's rules.

W1783 (merged round M30, P5.2; the row on billable months, free months and an entity's choice of terms). Pure: it
reads a catalogue version, an entity's establishment instant, its life-cycle history ({from, to, at}, as
living_vsbs.set_lifecycle records it) and its facts; it writes, posts and charges nothing. The unit is the UTC
calendar month, never an anniversary (legal/time_limits.py's last_day() has no answer for a 31st in a month without
one): 23:59:59Z on 31 January and 00:00:00Z on 1 February fall in different months.

The rules (2026-11-27, decision 6 with C8 and C9; the version's terms, which price_catalogue's R7 closes):
- C8: the month of establishment is free and not counted; the next three full UTC months are free; the fourth is the
  first that can be billed. A choice of terms takes effect from the first instant of the next UTC month, and its free
  months count from that month: that month and the next two are free, the fourth the first that can be billed.
- C9: from then, a month is billable if the entity was registered, distributing, not the apex and ACTIVE (operable:
  not dormant, not retired) at ANY moment in it, read from its life-cycle history with times, never guessed; a month
  paused throughout is free.
- A yearly offer's year is twelve billable months: it extends by each month in it that is free for being paused
  throughout.
- Under a version whose operation is none (v1-ruled-2026) no month is billable.
- W1786 (merged round M38; the Owner's question OQ21, built as recommended: once per entity): the free months are given
  once per entity. An entity that was under a version with free months before (made under one, or a choice of one in
  force for a month) gets none when it comes back to one by a later choice (free_given; free_months_given_before);
  otherwise switching terms back and forth would give free months without end.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple

OPERABLE = ("juvenile", "mature", "senescent")
_FMT = "%Y-%m-%dT%H:%M:%SZ"
_CAP = 240                                       # months read at most (twenty years), so no count runs unbounded


class NotKnown(ValueError):
    """A fact a month's count needs could not be read: nothing is counted billable on a guess."""


def instant(at: Any) -> datetime:
    """A UTC instant (YYYY-MM-DDTHH:MM:SSZ, or a datetime); anything else is NotKnown."""
    if isinstance(at, datetime):
        return at.astimezone(timezone.utc) if at.tzinfo else at.replace(tzinfo=timezone.utc)
    try:
        return datetime.strptime(str(at), _FMT).replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        raise NotKnown(f"the instant {str(at)[:40]!r} could not be read as a UTC time") from None


def month_of(at: Any) -> Tuple[int, int]:
    t = instant(at)
    return t.year, t.month


def add(ym: Tuple[int, int], n: int) -> Tuple[int, int]:
    k = ym[0] * 12 + (ym[1] - 1) + n
    return k // 12, k % 12 + 1


def name(ym: Tuple[int, int]) -> str:
    return f"{ym[0]:04d}-{ym[1]:02d}"


def bounds(ym: Tuple[int, int]) -> Tuple[datetime, datetime]:
    """The month's first instant and the next month's first instant (the month is [start, end))."""
    nx = add(ym, 1)
    return (datetime(ym[0], ym[1], 1, tzinfo=timezone.utc), datetime(nx[0], nx[1], 1, tzinfo=timezone.utc))


def spans(established_at: Any, history: Iterable[Dict[str, Any]]) -> List[Tuple[datetime, Optional[datetime], bool]]:
    """The entity's life as [start, end) spans, each operable or not: juvenile (operable) from its establishment, then
    each recorded transition at its time. A transition whose time or state cannot be read is NotKnown."""
    start = instant(established_at)
    moves = []
    for h in history or ():
        if not isinstance(h, dict) or not isinstance(h.get("to"), str):
            raise NotKnown("a life-cycle entry could not be read")
        moves.append((instant(h.get("at")), h["to"]))
    moves.sort(key=lambda m: m[0])
    out: List[Tuple[datetime, Optional[datetime], bool]] = []
    cur_t, cur_ok = start, True
    for t, to in moves:
        if t < start:
            raise NotKnown("a life-cycle entry is dated before the entity was established")
        out.append((cur_t, t, cur_ok))
        cur_t, cur_ok = t, to in OPERABLE
    out.append((cur_t, None, cur_ok))
    return [s for s in out if s[1] is None or s[1] > s[0]]


def active_at_any_moment(ym: Tuple[int, int], life: List[Tuple[datetime, Optional[datetime], bool]]) -> bool:
    """C9: whether the entity was operable at any moment of the month (the whole month read, not its first instant)."""
    a, b = bounds(ym)
    return any(ok and s < b and (e is None or e > a) for s, e, ok in life)


def _terms(version: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    op = (version or {}).get("operation") or {}
    return op if op.get("mode") == "flat_per_entity" else None


def months(version: Dict[str, Any], *, established_at: Any, history: Iterable[Dict[str, Any]] = (),
           through: Any, registered: bool = True, distributing: bool = True, apex: bool = False,
           anchor: str = "establishment", from_at: Any = None, free_given: bool = False) -> List[Dict[str, Any]]:
    """Each UTC month from the anchor's month to `through`'s, with free, billable and why. `anchor` "establishment"
    counts from established_at (C8); "choice" counts from `from_at`, the first instant a choice is in force.
    `free_given` (W1786, OQ21): a choice by an entity whose free months were given once already has none."""
    op = _terms(version)
    life = spans(established_at, history)
    first = month_of(from_at if anchor == "choice" else established_at)
    last = month_of(through)
    if anchor not in ("establishment", "choice"):
        raise NotKnown(f"no anchor {anchor!r}: the months count from the establishment or from a choice")
    full = op["free_months"]["following_full_months"] if op is not None else 0
    #  the month of establishment is free and not counted, then `full` free months; a choice's own month is the first
    #  of its `full` free months (it begins at the month's first instant)
    free_run = full if anchor == "choice" else 1 + full
    if free_given and anchor == "choice":
        free_run = 0                             # W1786 (OQ21): the free months are given once per entity
    out = []
    ym, k = first, 0
    while ym <= last and k < _CAP:
        row: Dict[str, Any] = {"month": name(ym), "free": False, "billable": False}
        if op is None:
            row["why"] = (f"the terms ({(version or {}).get('id')}) take no operating fee (operation "
                          f"{((version or {}).get('operation') or {}).get('mode')}), so no month is billable")
        elif k < free_run:
            row["free"] = True
            row["why"] = ("the month of establishment: free, and not counted (C8)" if anchor == "establishment" and k == 0
                          else f"free month {k if anchor == 'establishment' else k + 1} of {full} (C8"
                               + ("" if anchor == "establishment" else ", counted from the month the choice is in force")
                               + ")")
        elif not registered:
            row["why"] = "not a registered entity: unregistered is exempt"
        elif not distributing:
            row["why"] = "a non-distributing entity is exempt"
        elif apex:
            row["why"] = "the apex is exempt"
        elif not active_at_any_moment(ym, life):
            row["free"] = True
            row["why"] = "paused (dormant or retired) throughout the month: free (C9)"
        else:
            row["billable"] = True
            row["why"] = ("active at a moment in the month (C9), after the free months (C8): billable"
                          if not (free_given and anchor == "choice" and k < full) else
                          "active at a moment in the month (C9): billable; its free months (C8) were given once "
                          "already, when it was first under terms with free months (once per entity: OQ21)")
        out.append(row)
        ym, k = add(ym, 1), k + 1
    return out


def year_of(version: Dict[str, Any], *, start_at: Any, established_at: Any,
            history: Iterable[Dict[str, Any]] = ()) -> Dict[str, Any]:
    """A yearly offer's year from `start_at`'s month: twelve billable months, extended by each month in it paused
    throughout. Returns {start, end, calendar_months, months, extended_by}; end None when twelve are never reached in
    the months read (a retired entity's year does not complete)."""
    if _terms(version) is None:
        raise NotKnown(f"the terms ({(version or {}).get('id')}) have no yearly offer")
    life = spans(established_at, history)
    ym, counted, seen, paused = month_of(start_at), 0, [], 0
    while counted < 12 and len(seen) < _CAP:
        on = active_at_any_moment(ym, life)
        seen.append({"month": name(ym), "counted": on})
        counted += 1 if on else 0
        paused += 0 if on else 1
        ym = add(ym, 1)
    return {"start": seen[0]["month"], "end": seen[-1]["month"] if counted == 12 else None,
            "calendar_months": len(seen) if counted == 12 else None, "extended_by": paused, "months": seen}


def free_months_given_before(born_version: Optional[str], choices: Iterable[Dict[str, Any]], from_at: Any,
                             has_free_months) -> bool:
    """W1786 (OQ21: once per entity) - whether an entity was under a version with free months before the choice in force
    from `from_at`: made under one (`born_version`), or an earlier recorded choice of one that came into force (the
    latest choice recorded for a month is the one in force from it; a choice overtaken before its month began never
    was). `has_free_months(version id)` says whether a version gives free months. Pure: nothing is read or written."""
    if born_version and has_free_months(born_version):
        return True
    start = instant(from_at)
    in_force: Dict[str, Dict[str, Any]] = {}
    for c in sorted((c for c in choices or () if isinstance(c, dict)),
                    key=lambda c: (str(c.get("effective_from")), str(c.get("at")))):
        in_force[str(c.get("effective_from"))] = c
    return any(instant(month) < start and has_free_months(str(c.get("version"))) for month, c in in_force.items())
