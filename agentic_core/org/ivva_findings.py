"""AN IVVA FINDING BECOMES AN ASSIGNMENT TO ITS OWNING ROLE, WHICH CANNOT CLOSE IT (G145, P18.4 clause 6; rows FU-3154
(d) and wave 4's draft row 4167).

IVVA finds and registers at arm's length (agentic_core/ivva/): it never closes, and nothing here directs, starts, edits
or answers it. This module is the ORGANISATION'S side. It reads the scope's own IVVA runs (Workstation's from the
agency's record, an entity's from its own IVVA; never another scope's) and files each finding that still stands as an
assignment to the role that OWNS what was checked (OWNING_ROLE), on the one path (agentic_core/org/assignments.py): the
beat files it while the Owner's switch auto_role_duties is on, or the organisation's owner files it by hand; a person
opens the work (no standing order covers a finding); the role drafts a remedy; a named person checks the draft.

THE OWNING ROLE CANNOT CLOSE THE FINDING. Accepting its remedy accepts a DRAFT and leaves the finding as it stands: a
finding stops standing only when a LATER run of the same check by IVVA, on the same slice, no longer finds it (state_of,
computed from IVVA's own runs and written nowhere). closing_refusal() is the one refusal the writers that could close
one ask: the QMS record's (agentic_core/vbs/qms.py: a correction, a re-verification or a disposal in the owning role's
name, or a re-verification IVVA's run has not borne out), the follow-up row's (scripts/followups.py close and drop) and
the assignment's check (its reviewer is never the role that owns the finding).
"""
from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, List, Optional

PLATFORM = "platform"
#  who owns what a check reads: the role whose remit holds it (the one catalogue's seats; never an IVVA seat)
OWNING_ROLE = {
    "assurance_graph": "coe_quality", "followups_register": "bto_programme_office",
    "organisation_coverage": "cascade_coo", "hold_readiness": "coe_compliance", "holds_below_e1": "coe_compliance",
    "outside_review": "coe_legal", "ivva_acceptance": "coe_quality", "slice_inspection": "coe_engineering",
    "capacity": "coe_operations", "entity_units": "coe_finance", "touch_census": "coe_compliance",
    "entity_holds": "coe_engineering", "entity_evidence_integrity": "coe_quality", "entity_may_apply": "coe_compliance",
}
FALLBACK_ROLE = "cascade_ceo"                           # the owning role holds no AI seat here now: the AI CEO's line
STANDS, GONE = "stands", "not found again by IVVA's later run"
SEAT_NAME = re.compile(r"^(?:cascade_[a-z_]+|coe_[a-z_]+|bto(?:_[a-z_]+)?|dir_[a-z_]+|chief)$")
CLOSE_REFUSED = ("Refused: the role that owns an IVVA finding never closes it. It drafts a remedy; IVVA's own later run "
                 "of the same check says whether the finding still stands. Nothing was changed.")
NOT_REVERIFIED = ("Refused: this is an IVVA finding, and no later run of its check by IVVA has found it gone. IVVA "
                  "re-verifies it; figures typed here do not. Nothing was changed.")
OUTPUT = "a draft remedy for the finding: what is changed, where, and how IVVA's next run of the check would read it"
CRITERION = ("names the finding, the remedy and the check that would read it again; claims nothing closed (only IVVA's "
             "later run says the finding no longer stands)")
NOT_FOUND = "No standing IVVA finding of this organisation has that key. Nothing was written."
SHOWN = 20


def _runs(vid: str, runs: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """This scope's own finished check runs, oldest first."""
    from agentic_core.ivva import agency, entity_ivva
    rows = agency.runs() if runs is None else runs
    kind = "check" if vid == PLATFORM else entity_ivva.RUN_KIND
    return [r for r in rows if r.get("kind") == kind and r.get("state") == "ran"
            and (r.get("scope") == vid if vid != PLATFORM else not isinstance(r.get("scope"), str))]


def _key(check: str, title: str) -> str:
    return hashlib.sha256(f"{check}\n{title}".encode("utf-8")).hexdigest()[:16]


def _of(run: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = []
    for f in run.get("findings") or []:
        title = " ".join(str(f.get("title") if isinstance(f, dict) else f).split())[:200]
        if title:
            d = f if isinstance(f, dict) else {}
            out.append({"key": d.get("key") or _key(str(run.get("check")), title), "title": title,
                        "row": d.get("row"), "qms": d.get("qms")})
    return out


def findings(vid: str, runs: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """Every finding of this scope's IVVA, each with whether it stands now: it stands until a later run of the same check
    (on the same slice) no longer finds it."""
    seen: Dict[str, Dict[str, Any]] = {}
    for r in _runs(vid, runs):
        same = (r.get("check"), r.get("slice"))
        rv = r.get("reverified") if isinstance(r.get("reverified"), dict) else None
        if rv is not None:                              # a finding's own re-verification answers for that finding only
            k = (r.get("reverify") or {}).get("key")
            if k in seen:
                seen[k].update({"state": GONE, "gone_run": r.get("id")} if str(rv.get("result")).startswith("not found")
                               else {"state": STANDS})
            continue
        here = {f["key"]: f for f in _of(r)}
        #  a run that filed fewer findings than it found, or refused some, says nothing about the ones it left out
        whole = int(r.get("found") or 0) <= len(here) and not r.get("not_filed")
        for k, f in seen.items():
            if f["on"] == same and k not in here and whole:
                f.update(state=GONE, gone_run=r.get("id"))
        for k, f in here.items():
            seen[k] = {**seen.get(k, {}), **f, "on": same, "check": r.get("check"), "state": STANDS,
                       "class": r.get("class"), "run": r.get("id"), "owning_role": OWNING_ROLE.get(str(r.get("check")))}
    return [{k: v for k, v in f.items() if k != "on"} for f in seen.values()]


def state_of(vid: str, key: Any, runs: Optional[List[Dict[str, Any]]] = None) -> Optional[str]:
    return next((f["state"] for f in findings(vid, runs) if f["key"] == key), None)


def owning_seat(finding: Dict[str, Any], kinds) -> Optional[str]:
    """The owning role when an AI holds its seat here now, else the AI CEO's; None when neither does."""
    return next((s for s in (finding.get("owning_role"), FALLBACK_ROLE) if s and kinds.get(s) == "ai"), None)


def _filed(rows: List[Dict[str, Any]], f: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The live assignment of this finding: one still open or delivered, or accepted since IVVA last found it."""
    for a in reversed(rows):
        x = a.get("from_ivva") if isinstance(a.get("from_ivva"), dict) else {}
        if x.get("key") == f["key"] and (a.get("state") in ("open", "delivered") or x.get("run") == f["run"]):
            return a
    return None


def shown(vid: str, rows: List[Dict[str, Any]], kinds=None) -> List[Dict[str, Any]]:
    out = []
    for f in findings(vid):
        a = _filed(rows, f)
        out.append({**f, "assignment_id": (a or {}).get("assignment_id"), "assignment_state": (a or {}).get("state"),
                    "to_role": (a or {}).get("responsible_seat") or (owning_seat(f, kinds) if kinds is not None else None),
                    "closes_it": "only IVVA's later run of the check"})
    return sorted(out, key=lambda f: f["state"] != STANDS)[:SHOWN]


def _spec(f: Dict[str, Any], seat: str, me: str) -> Dict[str, Any]:
    return {"objective": f"Remedy what IVVA's check {f['check']} found: {f['title']}"[:400], "responsible_seat": seat,
            "expected_output": OUTPUT, "acceptance_criterion": CRITERION, "review_seat": "owner",
            "from_ivva": {"key": f["key"], "check": f["check"], "run": f["run"], "row": f.get("row"),
                          "qms": f.get("qms"), "class": f.get("class"), "owning_role": seat, "filed_by": me}}


def file(vid: str, key: str, me: str, here, user: Any) -> Dict[str, Any]:
    """The organisation's owner files one standing finding by hand as its owning role's assignment. Opens nothing."""
    from agentic_core.org import assignments as A
    from agentic_core.org import standing_order
    if standing_order.person_refusal(user):
        raise A.Refused(403, "Only a person files an IVVA finding as work by hand. Nothing was written.")
    if not me or me != here.owner_id:
        raise A.Refused(403, "Only the organisation's owner, a person, does this. Nothing was written.")
    f = next((x for x in findings(vid) if x["key"] == key and x["state"] == STANDS), None)
    if f is None:
        raise A.Refused(404, NOT_FOUND)
    if _filed(A.read_all(vid), f):
        raise A.Refused(409, "This finding is its owning role's assignment already. Nothing was written.")
    seat = owning_seat(f, A.seat_kinds(vid, here))
    if seat is None:
        raise A.Refused(409, "No AI holds the owning role's seat here now, nor the AI CEO's. Nothing was written.")
    return A.create(vid, me, here, **_spec(f, seat, me))


def unfiled(vid: str, rows: List[Dict[str, Any]], runs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [f for f in findings(vid, runs) if f["state"] == STANDS and not _filed(rows, f)]


def file_by_switch(vid: str, here, rows, kinds, runs, by: str, cap: int = 5) -> int:
    """The beat's: this scope's standing findings not yet anyone's work, filed to their owning roles (at most `cap`)."""
    from agentic_core.org import assignments as A
    n = 0
    for f in unfiled(vid, rows, runs)[:cap]:
        seat = owning_seat(f, kinds)
        if seat and kinds.get("owner") == "person":
            A.create(vid, by, here, kinds=kinds, **_spec(f, seat, by))
            n += 1
    return n


def is_role(name: Any) -> bool:
    """Whether an act is made in the name of a seat of the catalogue (a role), not a person's or a round's."""
    return bool(SEAT_NAME.match(re.sub(r"[\s-]+", "_", str(name or "").strip().lower())))


def closing_refusal(by: Any = None, *, vid: str = PLATFORM, key: Any = None) -> Optional[str]:
    """Why this act may not close an IVVA finding, or None: made in a role's name, or - where the finding's key is
    given - before IVVA's own later run has found it gone."""
    if is_role(by):
        return CLOSE_REFUSED
    if key is not None and state_of(vid, key) != GONE:
        return NOT_REVERIFIED
    return None
