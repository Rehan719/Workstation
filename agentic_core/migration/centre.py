"""W3121 (BM-20, P16.23; merged round G41) - THE COMMAND CENTRE'S COMPUTED STATE: one mandate as the one Centre page's
Migration tab reads it.

status(mandate_id, user) answers, for the mandate's representative (or an administrator a current grant lets in, as
crosswalk.reach decides; anyone else meets the unknown id's 404):
  * the entry choice: a NEW business or an ESTABLISHED one (the mandate's own entity_target);
  * the ten guided steps (identity, connect, discover, understand, plan, rehearse, migrate, verify, activate, evolve),
    each a THREE-VALUED fact computed now from the mandate's own records with its basis: met, not met, or not run;
  * the panels: the mandate and its versions, the approvals waiting, the sources with their inspection and limits, the
    ledger by disposition, the crosswalk's exceptions, the authority register, the equivalence matrix (its fixed
    function order) and the five levels, each verified true, verified false or not assessed, with its basis;
  * the fixed sentence, the operator sentence and, for a restricted customer business, the restricted sentence.

NO PERCENTAGE, PROGRESS BAR OR SINGLE SCORE: no figure here is a ratio, and nothing sums the steps or the levels into
one (no_percentage() is the page test's check, and the route's). Every text is built from the fixed vocabulary below
plus ids, counts and dates (vocabulary_problems() checks a whole answer); an IMPORTED IDENTIFIER (a file name as stated,
a sheet or object name, a source's own label, a column header) is never a text: it is quoted and fenced as untrusted
material ({"untrusted": "\\"...\\""}) and the page draws it inside its fence.

mine(user) lists the mandates the caller represents (ids, entry choice, state): the page's entry.

Reads only. Nothing here writes a record, decides, approves, sets a switch, sends anything or reaches a model."""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

API = "centre/1"
STEPS = ("identity", "connect", "discover", "understand", "plan", "rehearse", "migrate", "verify", "activate",
         "evolve")
LEVELS = ("digital transfer", "semantic assimilation", "organisational reconstruction",
          "operational transplantation", "autonomous evolution")
#  the three values of a step, and of a level
STEP_WORDS = {True: "met", False: "not met", None: "not run"}
LEVEL_WORDS = {True: "verified true", False: "verified false", None: "not assessed"}
ENTRY = {"new": "new business", "existing": "established business"}
RESTRICTED = ("restricted: a customer's business; the platform's administrators reach it only under a current grant, "
              "logged to the customer")
FENCE_MOST = 120

#  THE FIXED VOCABULARY: every basis is one of these, with {n} a count and {id} an id or a fixed word
BASIS = {
    "identity_met": "the mandate's version {n} is current",
    "identity_revoked": "the mandate is revoked",
    "connect_met": "{n} upload(s) landed in the mandate's zones",
    "connect_none": "no upload has landed",
    "discover_met": "{n} object(s) inspected",
    "discover_not": "{n} upload(s) landed and no object was inspected",
    "discover_none": "nothing to inspect: no upload has landed",
    "understand_met": "{n} crosswalk entry(ies) and no open exception",
    "understand_not": "{n} crosswalk exception(s) open, each waiting for a person",
    "understand_none": "no crosswalk entry and no exception",
    "plan_met": "the blueprint's current version has a person's approval in force",
    "plan_not": "the blueprint's current version has no approval in force",
    "plan_none": "no blueprint has been proposed",
    "rehearse_met": "the migration's state is {id}",
    "rehearse_none": "the migration's state is {id}: nothing rehearsed",
    "migrate_met": "{n} step(s) done and none failed",
    "migrate_not": "{n} step(s) failed or blocked",
    "migrate_none": "no step has run",
    "verify_met": "{n} ledger(s), each reconciled to its source set, none with a failed or unresolved record",
    "verify_not": "{n} record(s) failed or unresolved in the ledgers",
    "verify_none": "no ledger has been made",
    "activate_met": "{n} function(s) authorised or beyond in the authority register",
    "activate_not": "{n} function(s) planned and none authorised",
    "activate_none": "no function is planned in the authority register",
    "evolve_none": "not run: evolution is the cascade's, and every consequential act waits for a person",
    "transfer_true": "{n} ledger(s) reconcile and hold every staged record, each with one disposition",
    "transfer_loose": "{n} staged record(s) in no ledger",
    "transfer_false": "{n} record(s) failed or unresolved in the ledgers",
    "transfer_none": "no ledger has been made",
    "semantic_true": "{n} crosswalk entry(ies) and no open exception",
    "semantic_false": "{n} crosswalk exception(s) open",
    "semantic_none": "no crosswalk entry",
    "organisation_true": "all {n} record(s) assimilated confirmed by their source or by a person",
    "organisation_some": "{n} of the {id} record(s) assimilated confirmed by their source or by a person; the "
                         "others are derived by the declared rule, which is not verified",
    "organisation_false": "{n} record(s) assimilated and none verified",
    "organisation_none": "nothing assimilated",
    "operation_true": "{n} function(s) transferred or beyond",
    "operation_false": "{n} function(s) planned and none transferred",
    "operation_none": "no function planned",
    "evolution_none": "not assessed: verified true only in the sense that the cascade runs and every consequential "
                      "act is held for a person, which this page does not measure",
    "approval_blueprint": "the blueprint's current version waits for a person's approval",
    "approval_step": "step {id} is blocked, waiting for a person's approval",
    #  G87 (FU-2973): a Change Control migration approval bound to this mandate and not yet decided
    "approval_change": "change {id} of kind {id} waits in Change Control for a person's decision",
    "approval_change_rep": "change {id} of kind {id} waits in Change Control: a MEDIUM step the representative "
                           "decides, the payload's digest typed back",
    #  G164 (FU-3454; the Owner's ruling of 26 Dec 2026, "Both must agree")
    "approval_change_both": "change {id} of kind {id} waits for you: both must agree, so say yes here with its digest "
                            "typed back, and then the Board, another person, confirms it",
    #  G180 (FU-3497): what putting a sensitive record right would do, to a reader of this mandate only
    "right_filer": "change {id} of kind {id} waits: you filed it, so another person says yes or no to it",
    "right_join": "it joins the source record shown here to the existing record {id}, which settles exception {id}",
    #  G180 review 2: what cannot be taken back, what a no does, and what is ready once both agreed
    "right_join_final": "once it is joined it cannot be undone here: the source record and the existing one stay one record",
    "right_reseal_final": "a seal once made is not taken off; no other field changes",
    "right_step_final": "what the step changes is said in the plan; the earlier version of each record is kept",
    "right_no": "if either of you says no nothing changes, this request ends, and a new one can be asked for",
    "right_until": "you can take your yes back on this page until it is carried out; unused, it lapses at {id}",
    #  G194 (FU-3581): a switch-over or a going live that both agreed to, still to be carried out
    "approval_change_ready": "change {id} of kind {id}: both agreed, you for the customer and the Board; it is not carried "
                             "out yet, and it lapses at {id}",
    "approval_change_agreed": "change {id} of kind {id}: both agreed, you for the customer and the Board; nothing is done "
                              "until you carry it out, before {id}",
    "right_reseal": "it seals {n} crosswalk entry(ies) made before seals were kept, and changes no other field",
    "right_step": "it runs step {id} of the plan",
    #  review 1 of G180: who asks for a person's record to be joined here, on this platform as it stands now
    "join_ask": "only one administrator can confirm for the Board here, so you ask for the join of a person's record "
                "yourself and say yes to it, and that administrator, another person, confirms it",
    "join_other": "joining a person's record: an administrator files it (tell them the exception's id and the existing "
                  "record's id), you say yes to it here, and another administrator confirms it for the Board",
    "join_nobody": "a person's record cannot be joined now: nobody but you is an administrator, and one person never "
                   "stands for both sides. What you can do: name a second administrator, another person, or have another "
                   "person made this mandate's representative; until then leave it open, or decide it as a new id",
    "join_unread": "who could confirm a person's record joined here could not be read, so nothing is asked for now",
    "right_none": "what it names is not open here now, so there is nothing to say yes to",
    "approval_change_half": "change {id} of kind {id}: you said yes; it waits for the Board, another person, to confirm "
                            "it, and nothing is done until then",
    "approval_change_board": "change {id} of kind {id} waits in Change Control: a HIGH step a person approves and "
                             "the Board ratifies",
    "approvals_unread": "Change Control's pending approvals could not be read whole, so they are not shown",
    "ledger_basis": "the sum over {n} ledger(s), by identity",
    "matrix_basis": "the fixed table of business functions, in its own order; never ordered by a measure",
    "sources_basis": "each upload's verdict and its objects' inspection; an object not inspected is never empty",
    #  G99 (FU-3044): a paused source, in the sources' own sentences (counts only), and who sees it
    "paused_basis": "a source paused for a person: nothing is read from it until the representative resumes it, and its "
                    "checkpoint is kept",
    "paused_not_theirs": "a paused source is shown to the mandate's representative only",
    "paused_drift": "the schema drifted ({n} field(s) added, {n} removed, {n} changed kind) and waits for a person",
    "paused_back": "the cursor went backwards (the newest value is below the checkpoint)",
    "paused_empty": "the cursor field holds no value now, after a checkpoint",
    "paused_empty_column": "the cursor column holds no value now, after a checkpoint",
    "paused_fell": "the object's records fell from {n} to {n}",
    "paused_fell_table": "the table's rows fell from {n} to {n}",
    "paused_other": "paused for a person",
    #  G99 (FU-3041): records held because their file's charset was guessed
    "charset_waiting": "{n} record(s) read under a guessed charset wait for a person to state it",
    "exceptions_basis": "the crosswalk's open exceptions and the staging zones' exceptions, each for a person",
    "register_empty": "no object type is in the register, so no function can be planned yet",
    "authority_basis": "a person moves authority; no machine cuts over, and the source is never decommissioned",
    "unreadable": "{id} could not be read whole, so it is not shown",
}
#  the words a value may be (beyond the vocabulary's sentences): states and dispositions of the modules this reads
WORDS = frozenset(
    list(STEPS) + list(LEVELS) + list(STEP_WORDS.values()) + list(LEVEL_WORDS.values()) + list(ENTRY.values())
    + list(ENTRY) + ["current", "revoked", "open", "decided", "in force", "voided", "none in force", "undecided",
                     "decided", "proposed", "planned", "queued", "running", "done", "failed", "blocked",
                     "stopped_by_authority", "draft", "rehearsing", "verifying", "accepted", "superseded",
                     "passed", "refused", "held", "quarantine", "raw", "normalised", "validated", "imported",
                     "inspected", "not inspected", "source", "workstation", "federated", "forward", "revert",
                     "rest", "sftp", "sql_server", "sqlite",
                     "blueprint", "step", "staging", "crosswalk", "change", "medium", "high", "half", "agreed"])
_ID = re.compile(r"^(?:[0-9a-f-]{36}|vsb-[0-9a-f]{10}|(?:fl|xw|xe|up|bp|st)-[0-9a-f]{6,32}|[a-z][a-z0-9_.:-]{0,63}"
                 r"|\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z|[0-9a-f]{16,64}|[A-Z][A-Z_]{1,31})\Z")
#  the percentage check: "%" anywhere, or a ratio/progress word as a key or a value
PROGRESS_WORDS = re.compile(r"%|\bpercent|\bprogress\b|\bscore\b|\bcompleteness\b|\bratio\b|\bper ?cent\b", re.I)


def _basis(key: str, n: Any = None, id_: Any = None) -> str:
    return BASIS[key].format(n=n, id=id_)


def fact(value: Optional[bool], basis: str, words: Dict[Any, str] = STEP_WORDS) -> Dict[str, Any]:
    """One three-valued fact: its word, its value (True, False or None) and its basis."""
    return {"state": words[value], "value": value, "basis": basis}


def fenced(text: Any) -> Dict[str, str]:
    """An imported identifier, quoted and fenced as untrusted material: never a text of the page's own."""
    s = "" if text is None else str(text)
    s = "".join(ch if ch.isprintable() else " " for ch in s)[:FENCE_MOST]
    return {"untrusted": json.dumps(s, ensure_ascii=True)}


def _safe(read, label: str, default: Any) -> Any:
    """A store this answer cannot read whole is said, never shown as empty."""
    try:
        return read(), None
    except Exception as e:                                   # noqa: BLE001 - a refusal of reach is raised again
        if getattr(e, "status", None) == 404:
            raise
        return default, _basis("unreadable", id_=label)


def _steps(rec: Dict[str, Any], staging: Dict[str, Any], xw_entries: int, xw_open: int, bp: Dict[str, Any],
           ex: Dict[str, Any], ledgers: List[Dict[str, Any]], auth: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = []
    revoked = rec.get("state") == "revoked"
    out.append(fact(not revoked, _basis("identity_revoked") if revoked
                    else _basis("identity_met", n=len(rec.get("versions") or []))))
    uploads = len(staging.get("items") or [])
    out.append(fact(True, _basis("connect_met", n=uploads)) if uploads else fact(None, _basis("connect_none")))
    inspected = sum(1 for it in staging.get("items") or [] for o in it.get("objects") or [] if o.get("inspected"))
    out.append(fact(True, _basis("discover_met", n=inspected)) if inspected
               else fact(False, _basis("discover_not", n=uploads)) if uploads else fact(None, _basis("discover_none")))
    out.append(fact(False, _basis("understand_not", n=xw_open)) if xw_open
               else fact(True, _basis("understand_met", n=xw_entries)) if xw_entries
               else fact(None, _basis("understand_none")))
    if not bp.get("versions"):
        out.append(fact(None, _basis("plan_none")))
    else:
        live = any(a.get("state") == "in force" for a in bp.get("approvals") or [])
        out.append(fact(live, _basis("plan_met") if live else _basis("plan_not")))
    st = str(ex.get("state") or "draft")
    out.append(fact(True, _basis("rehearse_met", id_=st)) if st in ("rehearsing", "running", "verifying", "accepted")
               else fact(None, _basis("rehearse_none", id_=st)))
    steps = [s for s in (ex.get("steps") or {}).values() if isinstance(s, dict)]
    bad = sum(1 for s in steps if s.get("state") in ("failed", "blocked", "stopped_by_authority"))
    done = sum(1 for s in steps if s.get("state") == "done")
    out.append(fact(False, _basis("migrate_not", n=bad)) if bad
               else fact(True, _basis("migrate_met", n=done)) if done else fact(None, _basis("migrate_none")))
    open_records = sum((lg.get("dispositions") or {}).get(d, {}).get("count", 0) for lg in ledgers
                       for d in ("failed", "unresolved"))
    out.append(fact(False, _basis("verify_not", n=open_records)) if open_records
               else fact(True, _basis("verify_met", n=len(ledgers))) if ledgers else fact(None, _basis("verify_none")))
    fns = auth.get("functions") or []
    moved = sum(1 for f in fns if f.get("state") in ("authorised", "transferred", "stabilised", "accepted"))
    out.append(fact(True, _basis("activate_met", n=moved)) if moved
               else fact(False, _basis("activate_not", n=len(fns))) if fns else fact(None, _basis("activate_none")))
    out.append(fact(None, _basis("evolve_none")))
    return [{"step": name, **f} for name, f in zip(STEPS, out)]


def _levels(ledgers: List[Dict[str, Any]], xw_entries: int, xw_open: int, verified: Optional[int],
            assimilated: int, auth: Dict[str, Any], loose: Optional[int]) -> List[Dict[str, Any]]:
    """Verified true only over what was verified: every staged record in a ledger (loose: those in none; None when that
    could not be read), every assimilated record confirmed (assimilate.VERIFIED_STATES: a derived one is not), and a function that was moved, not one only authorised to move."""
    L = LEVEL_WORDS
    open_records = sum((lg.get("dispositions") or {}).get(d, {}).get("count", 0) for lg in ledgers
                       for d in ("failed", "unresolved"))
    fns = auth.get("functions") or []
    moved = sum(1 for f in fns if f.get("state") in ("transferred", "stabilised", "accepted"))
    out = [
        fact(False, _basis("transfer_false", n=open_records), L) if open_records
        else fact(None, _basis("transfer_none"), L) if not ledgers
        else fact(None, _basis("unreadable", id_="staging"), L) if loose is None
        else fact(False, _basis("transfer_loose", n=loose), L) if loose
        else fact(True, _basis("transfer_true", n=len(ledgers)), L),
        fact(False, _basis("semantic_false", n=xw_open), L) if xw_open
        else fact(True, _basis("semantic_true", n=xw_entries), L) if xw_entries
        else fact(None, _basis("semantic_none"), L),
        fact(True, _basis("organisation_true", n=verified), L) if verified and verified == assimilated
        else fact(False, _basis("organisation_some", n=verified, id_=assimilated), L) if verified
        else fact(False, _basis("organisation_false", n=assimilated), L) if assimilated
        else fact(None, _basis("organisation_none"), L),
        fact(True, _basis("operation_true", n=moved), L) if moved
        else fact(False, _basis("operation_false", n=len(fns)), L) if fns else fact(None, _basis("operation_none"), L),
        fact(None, _basis("evolution_none"), L),
    ]
    return [{"level": name, **f} for name, f in zip(LEVELS, out)]


def status(mandate_id: str, user: Any) -> Dict[str, Any]:
    """The Command Centre's computed state of one mandate (see the module's words). Refused (crosswalk.Refused, 404)
    for anyone the mandate's reach does not admit, exactly as an unknown id."""
    from agentic_core.auth import owner_ids
    from agentic_core.migration import (OPERATOR_SENTENCE, SENTENCE, authority as AU, blueprint as BP,
                                        crosswalk as XW, equivalence as EQ, execute as X, fidelity as FI,
                                        mandate as M, staging as ST)
    rec_raw = XW.reach(mandate_id, user, "read", kind="migration_mandate")
    rec = M.answer(rec_raw)
    unread: List[str] = []

    def read(fn, label, default):
        v, why = _safe(fn, label, default)
        if why:
            unread.append(why)
        return v
    staging = read(lambda: ST.summary(mandate_id), "staging", {"items": [], "zones": {}, "exceptions": 0})
    entries = read(lambda: XW.entries(mandate_id, user), "crosswalk", [])
    excs = read(lambda: XW.exceptions(mandate_id, user), "crosswalk", [])
    xw_open = [x for x in excs if x.get("state") == "open"]
    bp = read(lambda: BP.view(mandate_id), "blueprint", {"versions": 0, "approvals": []})
    ex = read(lambda: X.state(mandate_id), "execution", {"state": "draft", "steps": {}})
    ledgers = read(lambda: FI.ledgers(mandate_id, user), "fidelity", [])
    loose = read(lambda: FI.unaccounted(mandate_id, ledgers), "staging", None) if ledgers else 0
    auth = read(lambda: AU.view(mandate_id, user), "authority", {"objects": [], "functions": [], "cutovers": []})
    matrix = read(lambda: EQ.matrix(mandate_id, user), "equivalence", [])
    try:
        from agentic_core.migration import assimilate as AS
        idx = AS._read(mandate_id)["records"]
        ev = {e.get("ws_id"): e.get("evidence_state") for e in entries if e.get("source") == X.CROSSWALK_SOURCE}
        verified = sum(1 for w in idx if ev.get(w) in AS.VERIFIED_STATES)
        assimilated = len(idx)
    except Exception:                                        # noqa: BLE001 - said, never shown as none
        verified, assimilated = None, 0
        unread.append(_basis("unreadable", id_="assimilation"))
    bp_doc = {"versions": [1] * int(bp.get("versions") or 0), "approvals": bp.get("approvals") or []}

    target = ((rec_raw.get("versions") or [{}])[-1].get("doc") or {}).get("entity_target") or {}
    kind = target.get("kind") if target.get("kind") in ENTRY else "new"
    ent = M.entity_of(rec_raw)
    restricted = bool(ent and owner_ids.customer_entity_of(ent)) or kind == "existing"
    waiting = []
    if bp.get("versions") and not any(a.get("state") == "in force" for a in bp.get("approvals") or []):
        waiting.append({"kind": "blueprint", "basis": _basis("approval_blueprint")})
    for sid, s in sorted((ex.get("steps") or {}).items()):
        if isinstance(s, dict) and s.get("state") == "blocked":
            waiting.append({"kind": "step", "id": sid, "basis": _basis("approval_step", id_=sid)})
    waiting.extend(read(lambda: pending(mandate_id, user), "change_control", []))
    by_disp: Dict[str, int] = {d: 0 for d in FI.DISPOSITIONS}
    for lg in ledgers:
        for d in FI.DISPOSITIONS:
            by_disp[d] += int(((lg.get("dispositions") or {}).get(d) or {}).get("count") or 0)
    sources = []
    charset_held = read(lambda: ST.charset_waiting(mandate_id), "staging", {})
    for it in staging.get("items") or []:
        sources.append({"item_id": it.get("item_id"), "name": fenced(it.get("name_as_stated")),
                        "zone": it.get("zone"), "verdict": it.get("verdict"), "size": it.get("size"),
                        "objects": [{"object": fenced(o.get("object")),
                                     "inspected": "inspected" if o.get("inspected") else "not inspected",
                                     "records": o.get("records")} for o in it.get("objects") or []]})
        n = charset_held.get(str(it.get("item_id")))
        if n:                                                # G99 (FU-3041)
            sources[-1]["charset"] = {"waiting": n, "basis": _basis("charset_waiting", n=n)}
    paused = _paused(mandate_id, read) if M.is_representative(user, rec_raw) else None       # G99 (FU-3044)
    exceptions = [{"exception_id": x.get("exception_id"), "object_type": x.get("object_type"),
                   "source": fenced(x.get("source")), "source_id": fenced(x.get("source_id")),
                   #  both reviews of G180: the ids too (ids only); a join is asked for by one of them, and no page told
                   #  anyone what they are; and whether both must agree to it
                   "candidates": len(x.get("candidates") or []), "candidate_ids": list(x.get("candidates") or []),
                   "needs_both": x.get("object_type") in XW.PEOPLE, "state": x.get("state")} for x in xw_open]
    out = {
        "api": API, "mandate_id": mandate_id,
        "entry": {"kind": kind, "word": ENTRY[kind]},
        "mandate": {"state": rec["state"], "versions": [{"version": v["version"], "made_at": v["made_at"],
                                                         "digest": v["digest"]} for v in rec["versions"]],
                    "entity": ent},
        "restricted": RESTRICTED if restricted else None,
        "steps": _steps(rec, staging, len(entries), len(xw_open), bp_doc, ex, ledgers, auth),
        "approvals_waiting": waiting,
        "sources": {"items": sources, "zones": staging.get("zones") or {}, "basis": _basis("sources_basis"),
                    "paused": paused or [], "paused_basis": _basis("paused_not_theirs" if paused is None
                                                                   else "paused_basis")},
        "ledger": {"by_disposition": by_disp, "ledgers": len(ledgers), "basis": _basis("ledger_basis", n=len(ledgers))},
        "exceptions": {"crosswalk": exceptions, "staging": int(staging.get("exceptions") or 0),
                       "basis": _basis("exceptions_basis"),
                       **({"join": _join(user)} if M.is_representative(user, rec_raw) else {})},
        #  a function's and an object type's names are the representative's own words: fenced, never a text here
        "authority": {"objects": [{"object_type": fenced(o.get("object_type")), "fence": o.get("fence"),       # G180
                                   "system_of_record": o.get("system_of_record")} for o in auth.get("objects") or []],
                      "functions": [{"function": fenced(f.get("function")), "state": f.get("state"),
                                     "object_types": [fenced(o) for o in f.get("object_types") or []]}
                                    for f in auth.get("functions") or []],
                      "cutovers": [{"function": fenced(c.get("function")), "direction": c.get("direction"),
                                    "at": c.get("at")} for c in auth.get("cutovers") or []],
                      "basis": _basis("authority_basis"),
                      **({} if auth.get("objects") else {"empty": _basis("register_empty")})},
        "equivalence": {"rows": [{"function": r.get("function"), "status": r.get("status"),
                                  "disposition": r.get("disposition"), "proposals": r.get("proposals")}
                                 for r in matrix],
                        "basis": _basis("matrix_basis")},
        "levels": _levels(ledgers, len(entries), len(xw_open), verified, assimilated, auth, loose),
        "unread": unread,
        "sentence": SENTENCE, "operator_sentence": OPERATOR_SENTENCE,
    }
    return out


def _template(t: str) -> "re.Pattern[str]":
    return re.compile("^" + re.escape(t).replace(r"\{n\}", r"(?:\d+|None)")
                      .replace(r"\{id\}", r"[A-Za-z0-9_.:-]+") + r"\Z")


def _paused(mandate_id: str, read) -> List[Dict[str, Any]]:
    """G99 (FU-3044): each source paused for a person: its id, its kind, its names fenced, why in the sources' own
    sentence (counts only; any other text is said only as paused) and since when."""
    from agentic_core.migration.sources import remote as RS
    whys = [_template(BASIS[k]) for k in ("paused_drift", "paused_back", "paused_empty", "paused_empty_column",
                                          "paused_fell", "paused_fell_table")]
    return [{"paused_id": r["paused_id"], "kind": r["kind"], "source": fenced(r["source"]),
             "object": fenced(r["object"]), "since": r["since"],
             "basis": r["why"] if any(t.match(r["why"]) for t in whys) else _basis("paused_other")}
            for r in read(lambda: RS.paused(mandate_id), "sources", [])]


def _join(user: Any) -> Dict[str, Any]:
    """Review 1 of G180: whether this representative asks for a person's record to be joined here themselves, and the way
    that is open, or that there is none (execute.board_besides). A sentence, never a count or a name."""
    from agentic_core.auth import owner_ids
    from agentic_core.migration import execute as X
    board = X.board_besides(owner_ids.account_id_of(user) if isinstance(user, dict) else None)
    key = "join_unread" if board is None else {0: "join_nobody", 1: "join_ask"}.get(len(board), "join_other")
    #  ids: whether the way is to give the three ids to an administrator, who files it (the page shows them only then)
    return {"ask": key == "join_ask", "ids": key == "join_other", "basis": BASIS[key]}


def _put_right(mandate_id: str, args: Any, user: Any) -> Dict[str, Any]:
    """G180 (FU-3497): what one waiting migration.remediate_sensitive would do, in this page's sentences; a source's own
    names fenced as the exception's row shows them, and only the reader crosswalk.reach admits gets any of it."""
    from agentic_core.migration import crosswalk as XW
    try:
        r = XW.to_put_right(mandate_id, args, user)
    except Exception as e:                              # noqa: BLE001 - review 1: said, never a failure of the whole list
        if getattr(e, "status", None) == 404:
            raise
        return {"open": False, "basis": _basis("unreadable", id_="crosswalk")}
    if r is None:
        return {"open": False, "basis": _basis("right_none")}
    no = _basis("right_no")
    if "join" in r:
        x = r["join"]
        return {"open": True, "exception_id": x.get("exception_id"), "ws_id": r["ws_id"],
                "object_type": x.get("object_type"), "source": fenced(x.get("source")),
                "source_id": fenced(x.get("source_id")), "no": no, "final": _basis("right_join_final"),
                #  G180 review 2: the records of this mandate that are the existing one now, their names fenced
                "existing": [{"source": fenced(e.get("source")), "source_id": fenced(e.get("source_id"))}
                             for e in r["existing"]],
                "basis": BASIS["right_join"].replace("{id}", r["ws_id"], 1).replace("{id}", str(x.get("exception_id")), 1)}
    if "reseal" in r:
        return {"open": True, "no": no, "final": _basis("right_reseal_final"), "basis": _basis("right_reseal", n=r["reseal"])}
    return {"open": True, "no": no, "final": _basis("right_step_final"), "basis": _basis("right_step", id_=r["step"])}


def pending(mandate_id: str, user: Any = None) -> List[Dict[str, Any]]:
    """G87 (FU-2973): each Change Control migration approval bound to this mandate and not yet decided (read through
    Change Control's own listing), with its id, its kind, its tier word, its payload's digest and its basis. G180: for a
    record put right, with what it would do (user, a reader of this mandate); whoever filed one is offered no yes."""
    from agentic_core.api import change_control as CC
    from agentic_core.auth import owner_ids
    from agentic_core.migration import execute as X
    out = []
    me = owner_ids.account_id_of(user) if isinstance(user, dict) else None

    def _back(r: Dict[str, Any]) -> Dict[str, Any]:          # G194 (FU-3581): the yes is this reader's own to take back
        return {"payload_sha256": r["payload_sha256"], "take_back": True} if me and r["yes_by"] == me else {}
    for r in CC.migration_pending(mandate_id):
        if r["kind"] in X.FILED_APART:
            uid = owner_ids.account_id_of(user) if isinstance(user, dict) else None
            #  review 1: the representative's own request is theirs to say yes to where one person alone could confirm it
            theirs = uid is not None and r["filed_by"] == uid and not X.representative_may_ask(mandate_id, uid)
            out.append({"kind": "change", "id": r["cca_id"], "action": r["kind"], "tier": r["tier"],
                        "payload_sha256": r["payload_sha256"], "yours": not theirs, "asked_by_you": uid is not None and r["filed_by"] == uid,
                        **({"what": _put_right(mandate_id, r["args"], user)} if user is not None else {}),
                        **({"until": _basis("right_until", id_=r["expires_at"])} if r["expires_at"] else {}),
                        "basis": BASIS["right_filer" if theirs else "approval_change_both"].replace(
                            "{id}", r["cca_id"], 1).replace("{id}", r["kind"], 1)})
            continue
        key = "approval_change_both" if r["kind"] in X.AGREED_KINDS else "approval_change_rep" if r["tier"] == "medium" else "approval_change_board" if r["tier"] == "high" \
            else "approval_change"
        out.append({"kind": "change", "id": r["cca_id"], "action": r["kind"], "tier": r["tier"],
                    "payload_sha256": r["payload_sha256"],
                    "yours": r["tier"] == "medium" or r["kind"] in X.AGREED_KINDS,      # theirs to decide, here
                    "basis": BASIS[key].replace("{id}", r["cca_id"], 1).replace("{id}", r["kind"], 1)})
    for r in CC.migration_pending(mandate_id, half_agreed=True):
        out.append({"kind": "half", "id": r["cca_id"], "action": r["kind"], "tier": r["tier"], "yours": False, **_back(r),
                    **({"what": _put_right(mandate_id, r["args"], user)} if r["kind"] in X.FILED_APART and user is not None else {}),
                    "basis": BASIS["approval_change_half"].replace("{id}", r["cca_id"], 1).replace("{id}", r["kind"], 1)})
    #  G180 review 2: a record put right that both agreed to and that is still open to be carried out: until now it left
    #  this list the moment the Board confirmed it, and only its id, noted down by hand, led back to it
    for r in CC.migration_pending(mandate_id, agreed=True) if user is not None else []:
        what = _put_right(mandate_id, r["args"], user) if r["kind"] in X.FILED_APART else {}
        if what.get("ws_id"):                                # a join: the one such act this page carries out
            out.append({"kind": "agreed", "id": r["cca_id"], "action": r["kind"], "tier": r["tier"], "yours": False,
                        **_back(r), "what": what, "basis": BASIS["approval_change_agreed"].replace("{id}", r["cca_id"], 1).replace(
                            "{id}", r["kind"], 1).replace("{id}", str(r["expires_at"]), 1)})
        elif r["used"] or r["kind"] in X.FILED_APART and not what.get("open"):    # carried out, whatever was cut off after it
            continue
        elif r["kind"] in X.AGREED_KINDS:                    # G194: anything else both agreed to, so that the yes can be taken back
            out.append({"kind": "agreed", "id": r["cca_id"], "action": r["kind"], "tier": r["tier"], "yours": False,
                        **_back(r), "basis": BASIS["approval_change_ready"].replace("{id}", r["cca_id"], 1).replace(
                            "{id}", r["kind"], 1).replace("{id}", str(r["expires_at"]), 1)})
    return out


def mine(user: Any) -> Dict[str, Any]:
    """The mandates the caller represents now: id, entry choice and state (the page's entry). Ids and words only."""
    from agentic_core.migration import OPERATOR_SENTENCE, SENTENCE, mandate as M
    folder = M.root() / "mandates"
    rows = []
    for p in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        if not M.valid_id(p.stem):
            continue
        try:
            rec = M.current(p.stem)
        except Exception:                                    # noqa: BLE001 - a rewritten record is not listed
            continue
        if rec is None or not M.is_representative(user, rec):
            continue
        target = ((rec.get("versions") or [{}])[-1].get("doc") or {}).get("entity_target") or {}
        kind = target.get("kind") if target.get("kind") in ENTRY else "new"
        rows.append({"mandate_id": p.stem, "entry": {"kind": kind, "word": ENTRY[kind]},
                     "state": M.answer(rec)["state"], "versions": len(rec.get("versions") or [])})
    return {"api": API, "mandates": rows, "entries": [{"kind": k, "word": w} for k, w in ENTRY.items()],
            "sentence": SENTENCE, "operator_sentence": OPERATOR_SENTENCE}


# ── the checks the page test and the route guard drive ────────────────────────────────────────────────────────────
def _leaves(obj: Any, path: str = "", fenced_: bool = False):
    if isinstance(obj, dict):
        is_fence = set(obj) == {"untrusted"}
        for k, v in obj.items():
            yield path + "/" + str(k), str(k), "key", fenced_
            yield from _leaves(v, path + "/" + str(k), fenced_ or is_fence)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _leaves(v, f"{path}/{i}", fenced_)
    elif isinstance(obj, str):
        yield path, obj, "value", fenced_


def no_percentage(answer: Any) -> List[str]:
    """Where an answer carries a percentage, a progress word or a score (outside a fenced imported identifier)."""
    return [p for p, s, _kind, f in _leaves(answer) if not f and PROGRESS_WORDS.search(s)]


def vocabulary_problems(answer: Any) -> List[str]:
    """Where an answer carries a text that is neither a fixed sentence of this module or its package, a fixed word,
    an id, a date nor a fenced imported identifier."""
    from agentic_core.migration import OPERATOR_SENTENCE, SENTENCE, equivalence as EQ
    sentences = {SENTENCE, OPERATOR_SENTENCE, RESTRICTED, API}
    #  the fixed table of business functions (the equivalence matrix's and the authority register's names)
    sentences |= {f for f, _w in EQ.BUSINESS_FUNCTIONS} | set(EQ.DISPOSITIONS)
    templates = [_template(t) for t in BASIS.values()]
    out = []
    for p, s, kind, f in _leaves(answer):
        if f or kind == "key":
            continue
        if p.endswith("/untrusted"):
            continue
        if s in sentences or s in WORDS or _ID.match(s) or any(t.match(s) for t in templates):
            continue
        out.append(p)
    return out
