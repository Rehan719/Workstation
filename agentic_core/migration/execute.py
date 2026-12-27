"""EXECUTION UNDER AUTHORITY (W3103, merged round G08 BM-02; P16.3): AI PROPOSES, A PERSON APPROVES.

THE GRAPH. plan(mandate_id, steps, by=) keeps a mandate's steps: {step_id, autonomy, op, dataset, after: [...], kind,
digest, approval_id}. A cycle is refused when the graph is made. A step runs only when every predecessor is "done"; a
predecessor "failed" or "stopped_by_authority" BLOCKS it (it is never skipped). States are kept apart: the migration's
(draft -> planned -> rehearsing -> running -> verifying -> accepted | superseded), and each step's (planned, queued,
running, done, failed, blocked, stopped_by_authority).

AUTONOMY A0-A2 ONLY (OD-B1, a standing rule; BMAF's A3-A5 are not built and refused by name):
  A0 observe   reads, writes nothing;
  A1 propose   writes a proposal record only (status "proposed": nothing applied);
  A2 execute   runs only on a PERSON'S APPROVAL of exactly this step: a Change Control record of the step's kind (W2111
               item 9: migration.activate, migration.cutover, migration.remediate_sensitive HIGH; migration.exclude,
               migration.release MEDIUM), decided by a verified person's own explicit decision (never a model's marker,
               a rule, the biobus, a loop principal or an MCP client: ops/approvals.persons_decision), bound to the
               digest of {action, [mandate_id], {step_id, digest, version}, environment}, so a one-byte change in the
               batch or blueprint digest is refused; a HIGH kind also needs the Board's ratification by another person.

AT EXECUTION, NOT AT ENQUEUE (run_step, the job kind migration.step's runner): the mandate is read again
(mandate.check: revoked, expired or a newer version -> the step is "stopped_by_authority", not failed, and every queued
successor with it), the approval is read again (approvals.authorise), and THE APPROVER'S STANDING is read again: still
the mandate's current representative (by account id; with sign-in off, the one person), and for a HIGH kind the
ratifier still a Board person. A standing that has gone stops the step. Attempts are capped (MAX_ATTEMPTS, 3): then
"failed" with the reason; never an endless retry.

AT-LEAST-ONCE MADE SAFE (critique S5): every write a step makes is an UPSERT keyed by the crosswalk: the record's
Workstation id is derived from (mandate, source_ref), the record is written under that id, and the crosswalk entry is
appended after; a kill between the two leaves the record to be written again under the SAME id. A kill mid-batch and a
rerun leave zero duplicates. No exactly-once claim is made.

METERING (the O01 rider): a step records what it actually used (rows, bytes, CPU seconds) beside the blueprint's
estimate; no price is computed (OD-B8).

NO RECORD VALUE REACHES A MODEL: this module imports neither the gateway nor the orchestrator (a static guard reads
every module under agentic_core/migration/), and the gateway refuses a payload carrying the customer_import class at run
time. The destination writers here are the mandate's own staging store (BM-05 and BM-11 add the organisation's).
G16 (BM-05, BM-06): a step writes only a record in the validated zone (staging.require_validated), into the zone after
it, and its crosswalk entry is crosswalk.py's (append only, chained)."""
from __future__ import annotations

import contextlib
import datetime
import hashlib
import json
import re
import time
from typing import Any, Callable, Dict, List, Optional

from agentic_core.migration import mandate as M

AUTONOMY = ("A0", "A1", "A2")
REFUSED_AUTONOMY = ("A3", "A4", "A5")
KINDS = ("migration.activate", "migration.cutover", "migration.remediate_sensitive", "migration.exclude",
         "migration.release")
HIGH_KINDS = ("migration.activate", "migration.cutover", "migration.remediate_sensitive")
#  OWNER RULING 2026-12-26 (in chat; G164, FU-3454), asked who approves the final switch-over and going live of a
#  customer's business: "Both must agree". The mandate's own representative says yes at their own signed-in session
#  (api/change_control.representative_decision, or their own decision there when they are an administrator) AND the Board
#  confirms it, another person (ops/approvals.authorise refuses one person as both). Neither alone; an administrator
#  who is not the representative never stands for the customer; no key, model or machine counts; with sign-in off there
#  is one person only, so nothing is agreed.
#  THE COORDINATOR'S DECISION 2026-12-26 (G180, FU-3497), under the Owner's standing ruling to go with the
#  recommendation, and told to the Owner the same day; these are not the Owner's words: putting right a customer's
#  identity, finance, legal, staff or regulated record (migration.remediate_sensitive) needs both too, never one alone,
#  and whoever FILED it decides neither side (FILED_APART), however many administrators there are.
#  REVIEW 1 OF G180 (the coordinator's own instruction of the same day, not the Owner's words): that rule needs two
#  administrators beside the representative, and a platform with one could never put such a record right. So where exactly
#  ONE person can confirm for the Board, and only there, the representative may ask for it themselves and say yes for their
#  OWN side (alone_on_the_board); that one administrator, another person, confirms. Two people always; the Board's side is
#  never the filer's; with nobody but the representative on the Board it is a dead end, and the page and the API say so.
AGREED_KINDS = ("migration.activate", "migration.cutover", "migration.remediate_sensitive")
FILED_APART = ("migration.remediate_sensitive",)
FILED_APART_SAID = ("putting right an identity, finance, legal, staff or regulated record is decided by neither side's filer: "
                    "one person files it, the customer's own representative says yes, and the Board, another person, "
                    "confirms it")
ALONE_SAID = ("only one administrator can confirm for the Board here, so the customer's own representative asks for it on the "
              "Command Centre and says yes there, and that administrator, another person, confirms it")
NOBODY_SAID = ("nobody can confirm it for the Board: no administrator other than the customer's own representative holds an "
               "account in standing, and one person never stands for both sides. What can be done: name a second "
               "administrator, another person, or have another person made the customer's representative")
BOARD_UNREAD_SAID = "the accounts could not be read, so who could confirm it for the Board is not known"
BOTH_SAID = ("both must agree: the customer's own representative, at their own sign-in, and the Board, another person; "
             "with sign-in off there is one person only, so nothing is agreed")
MAX_ATTEMPTS = 3
JOB_KIND = "migration.step"
MIGRATION_STATES = ("draft", "planned", "rehearsing", "running", "verifying", "accepted", "superseded")
MOVES = {"draft": ("planned", "superseded"), "planned": ("rehearsing", "running", "superseded"),
         "rehearsing": ("planned", "running", "superseded"), "running": ("verifying", "superseded"),
         "verifying": ("accepted", "running", "superseded"), "accepted": (), "superseded": ()}
STEP_STATES = ("planned", "queued", "running", "done", "failed", "blocked", "stopped_by_authority")
RUNNER = {"username": "migration.step runner", "role": "service"}   # the executor: never an approver


class Refused(ValueError):
    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _path(mandate_id: str):
    return M.zone_path(mandate_id, "execution.json")


def _read(mandate_id: str) -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    p = _path(mandate_id)
    return read_json_strict(p, lambda: {"state": "draft", "steps": {}, "order": [], "jobs": {}, "proposals": [],
                                        "approvals_used": {}}, expect=dict)


def _write(mandate_id: str, doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    p = _path(mandate_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, doc)


def _lock(mandate_id: str):
    from agentic_core.config import store_lock
    return store_lock(_path(mandate_id))


# ── the graph ─────────────────────────────────────────────────────────────────────────────────────────────────────

def _acyclic(steps: Dict[str, Dict[str, Any]]) -> List[str]:
    """A topological order, or Refused naming a cycle."""
    seen: Dict[str, int] = {}
    order: List[str] = []

    def visit(s: str, trail: List[str]) -> None:
        if seen.get(s) == 2:
            return
        if seen.get(s) == 1:
            raise Refused(f"the step graph has a cycle through {' -> '.join(trail + [s])[:200]}")
        seen[s] = 1
        for p in steps[s]["after"]:
            visit(p, trail + [s])
        seen[s] = 2
        order.append(s)
    for s in sorted(steps):
        visit(s, [])
    return order


def _own(mandate_id: str, by: Any) -> Dict[str, Any]:
    rec = M.current(mandate_id)
    if rec is None or not M.is_representative(by, rec):
        raise Refused("no such mandate", 404)
    return rec


def plan(mandate_id: str, steps: Any, *, by: Any) -> Dict[str, Any]:
    """The mandate's step graph, made by its representative. Refused: a cycle, an unknown predecessor, an autonomy
    level above A2, an A2 step without a registered kind and digest."""
    rec = _own(mandate_id, by)
    try:
        M.refuse_if_exited(M.entity_of(rec))                # review 1 of G37: no new work for an exited business
    except M.Exited as e:
        raise Refused(str(e), 409) from None
    if not isinstance(steps, list) or not steps:
        raise Refused("a plan lists its steps")
    out: Dict[str, Dict[str, Any]] = {}
    for s in steps:
        if not isinstance(s, dict) or not isinstance(s.get("step_id"), str) or not s["step_id"]:
            raise Refused("each step names its step_id")
        a = s.get("autonomy")
        if a in REFUSED_AUTONOMY:
            raise Refused(f"autonomy {a} is not built: AI proposes and a person approves (A0-A2 only)")
        if a not in AUTONOMY:
            raise Refused("autonomy is A0, A1 or A2")
        if a == "A2" and (s.get("kind") not in KINDS or not isinstance(s.get("digest"), str) or not s.get("digest")):
            raise Refused(f"an A2 step names its kind (one of {', '.join(KINDS)}) and the digest it is bound to")
        out[s["step_id"]] = {"step_id": s["step_id"], "autonomy": a, "op": s.get("op") or "import",
                             "dataset": s.get("dataset"), "after": list(s.get("after") or []), "kind": s.get("kind"),
                             "digest": s.get("digest"), "approval_id": s.get("approval_id"), "state": "planned",
                             "attempts": 0, "version": rec["versions"][-1]["version"], "reason": None,
                             "estimate": s.get("estimate"), "actual": None, "records": s.get("records")}
    for s in out.values():
        for p in s["after"]:
            if p not in out:
                raise Refused(f"step {s['step_id']} waits on an unknown step")
    order = _acyclic(out)
    def again() -> None:                                # G193 (FU-3580) - the same version still, its business not exited
        now = _own(mandate_id, by)
        if now["versions"][-1]["version"] != rec["versions"][-1]["version"] or M.lapsed(now) not in (None, M.lapsed(rec)):
            raise Refused("the mandate changed while this plan was made; nothing was written", 409)
    with M.acting(mandate_id, Refused, again, by), _lock(mandate_id):
        doc = _read(mandate_id)
        doc["steps"], doc["order"] = out, order
        doc["state"] = "planned"
        _write(mandate_id, doc)
    return doc


def move(mandate_id: str, to: str, *, by: Any) -> Dict[str, Any]:
    """The migration's own state, moved only along MOVES, by its representative."""
    with M.acting(mandate_id, Refused, lambda: _own(mandate_id, by), by), _lock(mandate_id):
        doc = _read(mandate_id)
        if to not in MOVES.get(doc["state"], ()):
            raise Refused(f"the migration moves from {doc['state']} to one of {', '.join(MOVES[doc['state']]) or 'none'}")
        doc["state"] = to
        _write(mandate_id, doc)
    return doc


def enqueue(mandate_id: str, step_id: str) -> Dict[str, Any]:
    """The step queued as a job of kind migration.step. NOTHING is decided here: authority is read when it runs."""
    from agentic_core.organism import jobs
    with _lock(mandate_id):
        doc = _read(mandate_id)
        st = doc["steps"].get(step_id)
        if st is None:
            raise Refused("no such step", 404)
        job = jobs.enqueue(JOB_KIND)
        doc["jobs"][job["id"]] = {"mandate_id": mandate_id, "step_id": step_id, "version": st["version"],
                                   "digest": st["digest"]}
        if st["state"] == "planned":
            st["state"] = "queued"
        _write(mandate_id, doc)
    _index_job(job["id"], mandate_id)
    return job


def _index_path():
    return M.root() / "step_jobs.json"


def _index_job(job_id: str, mandate_id: str) -> None:
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    p = _index_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        d = read_json_strict(p, dict, expect=dict)
        d[job_id] = mandate_id
        atomic_write_json(p, d)


# ── the approval and the approver's standing, read at execution ──────────────────────────────────────────────────

def execution_args(mandate_id: str, st: Dict[str, Any]) -> Dict[str, Any]:
    return {"step_id": st["step_id"], "digest": st["digest"], "version": st["version"]}


@contextlib.contextmanager
def held(mandate_id: str):
    """Review 1 of G180 - the locks a permission ends under, held together: the mandate's own (its revocation, and a new
    representative) and the accounts' (a suspension, a revoked access, a seat on the Board taken away). Whoever writes on
    another person's yes reads it again and writes INSIDE this, so neither can end between the last check and the write.
    Taken before the act's own lock, always; nothing long (a snapshot, an upload's files) runs inside it."""
    from agentic_core.auth import core as _core
    from agentic_core.config import store_lock
    with store_lock(M._file(mandate_id)), store_lock(_core._USER_STORE):
        yield


def _on_the_board(acct: Any) -> bool:
    """Whether this account may confirm for the Board now: a person's, an administrator's, in standing."""
    from agentic_core.auth import core as _core, loop_principals
    return (isinstance(acct, dict) and acct.get("role") == "admin" and not loop_principals.is_loop_principal(acct)
            and not acct.get("revoked_at") and not _core.is_suspended(acct) and not _core.access_revoked(acct))


def board_besides(representative_id: Any) -> Optional[set]:
    """Review 1 of G180 - the account ids of everyone who could confirm for the Board now, other than the customer's
    representative (an AI tester's account is nobody); None where the accounts cannot be read."""
    from agentic_core.auth import core as _core, owner_ids, testers
    try:
        return {k for n, u in (_core._load_users_strict() or {}).items() if _on_the_board(u) and testers.counts_as_decision(u)
                for k in (owner_ids.key_of(u, n),) if k and k != representative_id}
    except Exception:                                   # noqa: BLE001 - not known is said, never guessed
        return None


def alone_on_the_board(representative_id: Any) -> bool:
    """Whether exactly one person could confirm for the Board: only then may the representative file a FILED_APART act and
    say yes for their own side of it, since nobody else could file it and leave somebody to confirm."""
    return bool(representative_id) and len(board_besides(representative_id) or ()) == 1


def filed_apart_said(representative_id: Any) -> str:
    """Who does what for a FILED_APART act on this platform as it stands now, in plain words."""
    board = board_besides(representative_id)
    return BOARD_UNREAD_SAID if board is None else (NOBODY_SAID, ALONE_SAID)[len(board)] if len(board) < 2 else FILED_APART_SAID


def representative_id(mandate_id: Any) -> Optional[str]:
    """The mandate's current representative's account id, or None."""
    try:
        rec = M.current(mandate_id)
    except Exception:                                   # noqa: BLE001 - a mandate not read has no representative here
        rec = None
    return (((rec or {}).get("versions") or [{}])[-1].get("representative") or {}).get("account_id")


def representative_may_ask(mandate_id: Any, account_id: Any) -> bool:
    """Whether this account is the mandate's current representative and may both ask for a FILED_APART act and say yes to
    it for their own side now (alone_on_the_board)."""
    return bool(account_id) and account_id == representative_id(mandate_id) and alone_on_the_board(account_id)


def cannot_be_agreed(kind: Any, targets: Any, filer_id: Any) -> Optional[str]:
    """Review 1 of G180 - why this person's filing of a FILED_APART act could never be agreed, said before it is filed; or
    None. Filing decides nothing: this only keeps a request nobody could decide out of both queues."""
    from agentic_core.auth.core import auth_enabled
    if kind not in FILED_APART or not auth_enabled() or not filer_id:
        return None
    rep = representative_id(targets[0]) if isinstance(targets, list) and targets else None
    board = board_besides(rep)
    ok = board is not None and (len(board) == 1 if filer_id == rep else bool(board - {filer_id}))
    return None if ok else filed_apart_said(rep)


def _standing(rec: Dict[str, Any], approver: Dict[str, Any], ratifier: Optional[Dict[str, Any]],
              kind: Optional[str] = None) -> Optional[str]:
    """Why the approver (or the ratifier) no longer has standing, or None; for an AGREED_KINDS act, also why the two
    have not both agreed (the Owner's ruling above)."""
    from agentic_core.auth import owner_ids
    from agentic_core.auth.core import auth_enabled
    from agentic_core.auth import core as _core
    rep = (rec["versions"][-1].get("representative") or {})
    if kind in AGREED_KINDS and (not auth_enabled() or ratifier is None
                                 or ratifier.get("user_id") == approver.get("user_id")):
        return BOTH_SAID
    if kind in AGREED_KINDS and M.lapsed(rec):          # review 1 of G164 - no one speaks for the customer under it now
        return f"{M.lapsed(rec)}, so the customer's yes no longer stands"
    if kind in AGREED_KINDS and M.put_back(rec.get("mandate_id")):     # G180 review 2 - nor under an older copy put back
        return M.PUT_BACK
    if kind in AGREED_KINDS:                            # review 1 of G164 - nor is an AI tester's account either of them
        from agentic_core.auth import testers
        for who in (approver, ratifier):
            if not testers.counts_as_decision(owner_ids.account_by_id(who.get("user_id"))):
                return testers.NOT_A_DECISION
    if auth_enabled():
        if not approver.get("user_id") or approver.get("user_id") != rep.get("account_id"):
            return "the person who approved this step is no longer the mandate's representative"
        acct = owner_ids.account_by_id(approver.get("user_id"))
        if not isinstance(acct, dict) or acct.get("revoked_at") or _core.is_suspended(acct) \
                or _core.access_revoked(acct):
            return "the person who approved this step no longer holds an account in standing"
    if ratifier is not None:
        acct = owner_ids.account_by_id(ratifier.get("user_id")) if auth_enabled() else {"role": "admin"}
        if not _on_the_board(acct):
            return "the Board person who ratified this step is no longer on the Board"
    return None


def _still(mandate_id: str, st: Dict[str, Any], agreed: Dict[str, Any]) -> Optional[str]:
    """Review 1 of G180 - why a running step may write no further record: its mandate, or one of the people whose yes
    authority() read when it began, ended since."""
    chk = M.check(mandate_id, st["op"], st.get("dataset"), version=st["version"])
    if not chk["allowed"]:
        return chk["why"]
    return _standing(M.current(mandate_id), agreed["approver"], agreed.get("ratifier"), st["kind"]) if agreed else None


def authority(mandate_id: str, st: Dict[str, Any], doc: Dict[str, Any], agreed: Optional[Dict[str, Any]] = None
              ) -> Optional[str]:
    """Every check of authority, read NOW: the mandate, and for an A2 step its approval and the approver's standing.
    None when the step may run (`agreed` then holds who said yes, for _still); else why it is stopped by authority."""
    chk = M.check(mandate_id, st["op"], st.get("dataset"), version=st["version"])
    if not chk["allowed"]:
        return chk["why"]
    if st["autonomy"] != "A2":
        return None
    from agentic_core.ops import approvals as A
    aid = st.get("approval_id")
    used = doc.get("approvals_used", {}).get(aid) if isinstance(aid, str) else None
    if used is not None and used != st["step_id"]:
        return "this approval was used for another step; an approval is one step's"
    args = execution_args(mandate_id, st)
    env = A.machine_environment()[0]
    ex = {"action_id": st["kind"], "targets": [mandate_id], "args": args, "approval_id": aid,
          "digest": A.execution_digest(st["kind"], [mandate_id], args, env), "executor": dict(RUNNER)}
    try:
        ok = A.authorise(ex)
    except A.Refused as r:
        return f"the approval does not hold ({r.code}): {r.reason}"[:300]
    if st["kind"] in HIGH_KINDS and ok.get("ratifier") is None:
        return "a HIGH migration step needs the Board's ratification of a person's approval"
    if agreed is not None:
        agreed.update(approver=ok["approver"], ratifier=ok.get("ratifier"))
    rec = M.current(mandate_id)
    return _standing(rec, ok["approver"], ok.get("ratifier"), st["kind"])


# ── the writes (upserts keyed by the crosswalk) ──────────────────────────────────────────────────────────────────

def ws_id(mandate_id: str, source_ref: str) -> str:
    return "ws-" + hashlib.sha256(f"{mandate_id}|{source_ref}".encode("utf-8")).hexdigest()[:20]


def _written_path(mandate_id: str):
    #  G16 (BM-05): the destination is the zone after validated (staging.AFTER_VALIDATED), the stand-in for the
    #  restricted entity BM-10 and BM-11 build; G08 wrote normalised/records.json, which is now the normalised zone
    from agentic_core.migration import staging
    return staging._zone_store(mandate_id, staging.AFTER_VALIDATED)


CROSSWALK_SOURCE = "staged"
CROSSWALK_TYPE = "record"


def upsert(mandate_id: str, source_ref: str, values: Dict[str, Any]) -> str:
    """Write one VALIDATED record under the id the crosswalk gives it (made from the mandate and the source reference,
    so a rerun writes the same id), then append the crosswalk entry if it is not there. Returns the id.

    G16 (BM-05, BM-06): a record that is not in the validated zone is refused (a record never skips a zone), and so is
    one holding a password, a hash or a token; the crosswalk entry is crosswalk.py's own (append only, chained)."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    from agentic_core.migration import crosswalk as XW, staging
    held = staging.require_validated(mandate_id, source_ref)
    why = XW.secret_refusal(values)
    if why:
        raise Refused(why)
    if values != held.get("values"):                    # review 2 of G16: other values would skip validation
        raise Refused("a step writes a record as it was validated; values that differ from the validated record "
                      "skipped the validated zone")
    wid = ws_id(mandate_id, source_ref)
    p = _written_path(mandate_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        d = read_json_strict(p, dict, expect=dict)
        d[wid] = {"source_ref": source_ref, "values": values}
        atomic_write_json(p, d)
    XW.record(mandate_id, CROSSWALK_SOURCE, CROSSWALK_TYPE, source_ref, wid, "derived from (mandate, source_ref)")
    staging.mark_imported(mandate_id, source_ref, {"rule": "imported by a step", "ws_id": wid})
    return wid


def written(mandate_id: str) -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    return read_json_strict(_written_path(mandate_id), dict, expect=dict)


#  a failed step's reason ends in the exception's own words (run_step): "<Type>: words", which may quote a value
_FAILED = (re.compile(r"^([A-Za-z_][\w.]*): .*", re.S), re.compile(r"(attempts capped at \d+: [\w.]+): .*", re.S))


def without_words(reason: Any) -> Any:
    """A step's reason with a failure's own words taken out, its kind kept."""
    for rx in _FAILED if isinstance(reason, str) else ():
        reason = rx.sub(r"\1", reason)
    return reason


def erase_steps(mandate_id: str, refs: Optional[List[str]], who: Dict[str, Any], reason: str) -> int:
    """G159: a data subject's erasure (staging.erase_hook calls it; refs None is the whole mandate) in the step graph: the
    values a step was given for them become a tombstone, and no failure's own words are kept. The graph stays."""
    from agentic_core.migration import staging as ST
    if not _path(mandate_id).is_file():
        return 0
    n = 0
    with _lock(mandate_id):
        doc = _read(mandate_id)
        for s in doc["steps"].values():
            rows = s.get("records")
            for i, r in enumerate(rows if isinstance(rows, list) else []):
                if isinstance(r, dict) and not r.get("erased") and (refs is None or r.get("source_ref") in refs):
                    rows[i] = {"source_ref": r.get("source_ref"), "erased": True, "tombstone": ST.tombstone(who, reason)}
                    n += 1
            if without_words(s.get("reason")) != s.get("reason"):
                s["reason"] = without_words(s["reason"])
                n += 1
        if n:
            _write(mandate_id, doc)
    return n


def crosswalk(mandate_id: str) -> List[Dict[str, Any]]:
    from agentic_core.migration import crosswalk as XW
    return [e for e in XW.entries(mandate_id, checked=True) if e.get("source") == CROSSWALK_SOURCE]


# ── running a step ────────────────────────────────────────────────────────────────────────────────────────────────

def _stop_successors(doc: Dict[str, Any], step_id: str, state: str, why: str) -> None:
    for s in doc["steps"].values():
        if step_id in s["after"] and s["state"] in ("planned", "queued"):
            s["state"], s["reason"] = state, f"a predecessor ({step_id}) is {doc['steps'][step_id]['state']}: {why}"
            _stop_successors(doc, s["step_id"], state, why)


def run_step(mandate_id: str, step_id: str, *, write: Optional[Callable[[str, Dict[str, Any]], Any]] = None,
             crash_after: Optional[int] = None) -> Dict[str, Any]:
    """Run one step now. Authority is read here (never at enqueue). `crash_after` stops the batch after that many
    writes, as a kill would (the test's stand-in for a killed process)."""
    if not M.valid_id(mandate_id):
        raise Refused("no such mandate", 404)
    agreed: Dict[str, Any] = {}
    with held(mandate_id), _lock(mandate_id):
        doc = _read(mandate_id)
        st = doc["steps"].get(step_id)
        if st is None:
            raise Refused("no such step", 404)
        if st["state"] in ("done", "failed", "stopped_by_authority", "blocked"):
            return dict(st)
        for p in st["after"]:
            ps = doc["steps"][p]["state"]
            if ps in ("failed", "stopped_by_authority", "blocked"):
                st["state"], st["reason"] = "blocked", f"its predecessor {p} is {ps}; it is never skipped"
                _write(mandate_id, doc)
                return dict(st)
            if ps != "done":
                return {**st, "waiting_on": p}
        if st["attempts"] >= MAX_ATTEMPTS:
            st["state"], st["reason"] = "failed", f"attempts capped at {MAX_ATTEMPTS}"
            _stop_successors(doc, step_id, "blocked", st["reason"])
            _write(mandate_id, doc)
            return dict(st)
        why = authority(mandate_id, st, doc, agreed)
        if why:
            st["state"], st["reason"] = "stopped_by_authority", why
            _stop_successors(doc, step_id, "stopped_by_authority", why)
            _write(mandate_id, doc)
            return dict(st)
        st["attempts"] += 1
        st["state"] = "running"
        if st["autonomy"] == "A2" and st.get("approval_id"):
            doc.setdefault("approvals_used", {})[st["approval_id"]] = step_id
        _write(mandate_id, doc)
    t0 = time.process_time()
    rows = nbytes = 0
    outcome, reason = "done", None
    try:
        if st["autonomy"] == "A0":
            pass
        elif st["autonomy"] == "A1":
            with _lock(mandate_id):
                doc = _read(mandate_id)
                doc["proposals"].append({"step_id": step_id, "status": "proposed", "at": _now(),
                                         "said": "a proposal: nothing is applied until a person approves it"})
                _write(mandate_id, doc)
        else:
            for i, r in enumerate(st.get("records") or []):
                if crash_after is not None and i >= crash_after:
                    raise KeyboardInterrupt("the process was killed mid-batch")
                with held(mandate_id):                  # review 1 of G180 - read again for EACH record, where it is written
                    why = _still(mandate_id, st, agreed)
                    if why:
                        outcome, reason = "stopped", why
                        break
                    (write or (lambda ref, vals: upsert(mandate_id, ref, vals)))(r["source_ref"], r.get("values") or {})
                rows += 1
                nbytes += len(json.dumps(r.get("values") or {}, sort_keys=True))
    except KeyboardInterrupt:
        outcome, reason = "killed", "killed mid-batch; the rerun upserts by the crosswalk"
    except Exception as e:                              # noqa: BLE001 - a failed write is the step's failure
        outcome, reason = "error", f"{type(e).__name__}: {str(e)[:160]}"
    t1 = time.process_time()
    with _lock(mandate_id):
        doc = _read(mandate_id)
        st = doc["steps"][step_id]
        st["actual"] = {"rows": rows, "bytes": nbytes, "cpu_seconds": round(max(0.0, t1 - t0), 4),
                        "basis": "measured by this process for this attempt; no price is computed (OD-B8)"}
        if outcome == "done":
            st["state"], st["reason"] = "done", None
        elif outcome == "stopped":                      # what was written before it ended stays, counted in "actual"
            st["state"], st["reason"] = "stopped_by_authority", reason
            _stop_successors(doc, step_id, "stopped_by_authority", reason)
        elif st["attempts"] >= MAX_ATTEMPTS:
            st["state"], st["reason"] = "failed", f"attempts capped at {MAX_ATTEMPTS}: {reason}"
            _stop_successors(doc, step_id, "blocked", st["reason"])
        else:
            st["state"], st["reason"] = "queued", reason
        _write(mandate_id, doc)
        return dict(st)


async def run_job(job: Dict[str, Any], check: Any) -> str:
    """The job kind migration.step's runner (organism/jobs.py RUNNERS): the step this job was queued for, run now."""
    from agentic_core.config import read_json_strict
    mid = read_json_strict(_index_path(), dict, expect=dict).get(job.get("id"))
    if not M.valid_id(mid):
        raise RuntimeError("this job names no mandate's step")
    ref = _read(mid)["jobs"].get(job["id"]) or {}
    check()
    out = run_step(mid, ref.get("step_id"))
    return f"migration.step {out.get('state')}"[:60]


def state(mandate_id: str) -> Dict[str, Any]:
    return _read(mandate_id)


# ── merged round G60 (FU-2814; P16.25): A RESTRICTED CUSTOMER BUSINESS'S ACTIVATION, A PERSON'S HIGH ACT ─────────────
#  Established Business Genesis (BM-10, G38) bears a customer business restricted: no outward act and no cascade action
#  (api/vsb.py RESTRICTED_SAID). activate() is the ONE act that lifts it, and only when, read now and in this order:
#    1. the caller is the mandate's current representative (anyone else meets the unknown id) and a person (a
#       machine, the biobus, a loop principal or an MCP client is refused);
#    2. the mandate is current and names "import" (a revoked, expired or exited mandate is refused);
#    3. the Owner's customer-import release (P16.26) is recorded (mandate.real_import_refusal): before it, refused;
#    4. a person's approval of the blueprint's CURRENT digest is in force (a change voids it: a stale approval is
#       refused);
#    5. the entity was made restricted under this very mandate and is restricted now;
#    6. a person's exact approval of migration.activate (HIGH), bound to {vsb_id, blueprint_digest}, RATIFIED by the
#       Board (another person), its approver still the representative and its ratifier still on the Board: both must
#       agree (AGREED_KINDS above; the representative may be an ordinary account)
#       (ops/approvals.authorise, then claim_exact: single use).
#  It then APPENDS the activation to the entity's record (activations, and established.activated) and so to its one
#  profile (migration_profile gains the activation on this write: assurance/entity.py), lifts restricted, and restores
#  an existing business's status from status_before_restriction (a business born restricted takes ACTIVE_STATUS).
#  Nothing is deleted; the restricted record's history stays in the profile's earlier entries.
ACTIVATE_KIND = "migration.activate"
ACTIVE_STATUS = "active: a customer business, activated by a person"


def activation_args(vsb_id: str, blueprint_digest: str) -> Dict[str, Any]:
    return {"vsb_id": vsb_id, "blueprint_digest": blueprint_digest}


def activation_request(mandate_id: str, vsb_id: Any) -> Dict[str, Any]:
    """G164 (FU-3454) - the arguments an activation's approval is asked for: a restricted business of this mandate and its
    blueprint's current digest, itself approved. Refused where the act could not follow (activate reads it all again)."""
    from agentic_core.api import vsb as _V
    from agentic_core.migration import blueprint as BP
    ent = _V._load_vsb(vsb_id) if isinstance(vsb_id, str) and len(vsb_id) <= 40 else None
    est = ent.get("established") if isinstance(ent, dict) else None
    if not isinstance(est, dict) or est.get("mandate_id") != mandate_id:
        raise Refused("No such business under this mandate.", 404)
    if ent.get("restricted") is not True:
        raise Refused("the business is not restricted: it is activated once", 409)
    ok_bp, bp = BP.approved(mandate_id), BP.current(mandate_id)
    if ok_bp is None or bp is None or ok_bp.get("digest") != bp["digest"]:
        raise Refused("no person's approval of the blueprint's current digest is in force, so no activation is asked", 409)
    return activation_args(vsb_id, bp["digest"])


def activate(mandate_id: Any, vsb_id: Any, approval_id: Any, *, by: Any) -> Dict[str, Any]:
    """Lift a restricted customer business's restriction (see above). Refused raises with its status; nothing is
    written on a refusal."""
    from agentic_core.api import vsb as _V
    from agentic_core.migration import blueprint as BP
    from agentic_core.migration.spec import person_refusal
    from agentic_core.ops import approvals as A
    rec = M.current(mandate_id) if M.valid_id(mandate_id) else None
    if rec is None or not M.is_representative(by, rec):
        raise Refused("no such mandate", 404)
    why = person_refusal(by)
    if why:
        raise Refused(why, 403)
    chk = M.check(mandate_id, "import")
    if not chk["allowed"]:
        raise Refused(f"the mandate does not allow this now: {chk['why']}", 409)
    why = M.real_import_refusal()
    if why:
        raise Refused("a customer business is activated only after the Owner's customer-import release (P16.26): "
                      + why, 409)
    ok_bp, bp = BP.approved(mandate_id), BP.current(mandate_id)
    if ok_bp is None or bp is None or ok_bp.get("digest") != bp["digest"]:
        raise Refused("no person's approval of the blueprint's current digest is in force (a change voids every "
                      "approval): nothing is activated", 409)
    ent = _V._load_vsb(vsb_id) if isinstance(vsb_id, str) and len(vsb_id) <= 40 else None
    est = ent.get("established") if isinstance(ent, dict) else None
    if not isinstance(est, dict) or est.get("mandate_id") != mandate_id:
        raise Refused("no such entity under this mandate", 404)
    if ent.get("restricted") is not True:
        raise Refused("the business is not restricted: it is activated once", 409)
    args = activation_args(vsb_id, bp["digest"])
    env = A.machine_environment()[0]
    ex = {"action_id": ACTIVATE_KIND, "targets": [mandate_id], "args": args, "approval_id": approval_id,
          "digest": A.execution_digest(ACTIVATE_KIND, [mandate_id], args, env), "executor": dict(RUNNER)}
    try:
        ok = A.authorise(ex)
    except A.Refused as r:
        raise Refused(f"the activation's approval does not hold ({r.code}): {r.reason}"[:300], 403) from None
    if ok.get("ratifier") is None:
        raise Refused("an activation is HIGH: a person's approval needs the Board's ratification by another person",
                      403)
    why = _standing(rec, ok["approver"], ok.get("ratifier"), ACTIVATE_KIND)
    if why:
        raise Refused(why, 403)
    try:
        ok = A.claim_exact(ex)
    except A.Refused as r:
        raise Refused(f"the activation's approval does not hold ({r.code}): {r.reason}"[:300], 403) from None
    act = {"at": _now(), "kind": ACTIVATE_KIND, "approval_id": approval_id,
           "approver": (ok.get("approver") or {}).get("user_id"),
           "ratified_by": (ok.get("ratifier") or {}).get("user_id"),
           "blueprint_digest": bp["digest"], "mandate_id": mandate_id}
    #  G164 review 2 - both who agreed, and the mandate, read again just before the write (they may go while this was made)
    with held(mandate_id):                              # review 1 of G180 - and neither can end before it is written
        why = _standing(M.current(mandate_id), ok["approver"], ok.get("ratifier"), ACTIVATE_KIND)
        if why:
            raise Refused(why, 403)
        ent = _V._load_vsb(vsb_id)
        if not isinstance(ent, dict) or ent.get("restricted") is not True:
            raise Refused("the business is not restricted: it is activated once", 409)
        ent.setdefault("activations", []).append(dict(act))
        ent["established"] = {**ent["established"], "restricted": False, "activated": dict(act)}
        ent["restricted"] = False
        if "status_before_restriction" in ent:
            ent["status"] = ent["status_before_restriction"]
            ent["status_restored_at"] = act["at"]
        else:
            ent["status"] = ACTIVE_STATUS
        _V._save_vsb(ent)
    return {"api": "migration-activate/1", "mandate_id": mandate_id, "vsb_id": vsb_id, "restricted": False,
            "status": ent["status"], "activation": act}
