"""W3322 (AP-23; P17.22 clause 6; AP-25 folded in; merged round G27) - THE ENGINEERING CASCADE'S ACP LEGS.

ATS, the labs, QMS and Change Control reach a coding agent through the commission chain (N03-N08): a commission of the
platform's scope, IN PROGRESS (its builder's state: a person's Change Control decision authorised it, W2004), whose
source is one of the leg's kinds (LEGS), is worked by ONE ACP session (session.py) with the agent the kit names. The
cascade builds nothing else: the agents' evaluation is OS-02a's, the commission's moves are N03's, and a commission's
end is a person's (W3000).

A TURN IS ADMITTED (G86, FU-2999), AND A PERSON DELEGATES EACH ONE. ask() files a person's protocol.delegate approval for
one exact turn (turn_digest: the commission, the agent, the prompt and its class), delegate() issues the single-use
delegation on that person's decision, and run() admits the turn with it through the one order (interop/admit.py:
internal ingress, ACP_CLIENT acp.turn, the registration protocol_acp_turn) and returns its N04 job. Nothing starts in
run(): the job's switch (auto_acp_turn) is the Owner's, off. The prompt and the session's opener wait in this
process's memory only (_PENDING: bounded, dropped when the job ends or its delegation expires); a job leased where they
are not held is refused. Without a delegation, or with another act's or another agent's, nothing is queued. No model
decides any of it: a permission the agent asks for is still answered by policy or by a person (session.py).

THE PAGE THAT ASKS (G149, FU-3067): the commission trace (components/governance/CommissionTrace.tsx) and its three routes
(api/commissions.py, agent-turns). ask_shown() files the approval and keeps the exact prompt in this process's memory
(_ASKED: bounded, dropped with its approval's hour), and shown() gives it back word for word beside the digest the
approval is bound to, so the person deciding reads what they decide. cannot() is read BEFORE anything is filed: while a
turn could not run here (the agent's switch, its admission, the job's switch, no heartbeat in this process, no way to
open a session set up on this machine) nobody is asked for an approval. start_shown() spends nothing unless this process
holds the turn. A queued turn is claimed only by the process that holds it (held_elsewhere, read by organism/jobs.claim);
once its hour is past any process ends it.

run_job(job, check), the acp.turn runner:
  0. the job's limits are inside its delegation's ceilings (delegation.carried); the admission is read again (its replay,
     the digest recomputed from the prompt held); opening the session, sending the prompt and each thing the agent has
     the client do (a write, a terminal, a question to a person) is revalidated first (admit.run) and counted as one
     of the job's tool calls; a stop, a limit or a revocation ends the turn there, and its record is still written;
  1. the commission is read now (api/commissions.read_all): unknown, of an entity's scope (an entity's commission is
     never code: ENTITY_NO_CODE), not in progress, or of a source no leg serves - refused, nothing started;
  2. the session is opened by the caller's opener (session.open_session in the box; a stand-in in a test), one prompt
     sent, the session closed whatever happens;
  3. THE ENVIRONMENT VERIFIER'S VERDICT (verify_run, in the lab verifiers' form: PASS or FAIL with why - or
     REFUSED where this system has no box for an agent, never a pass - read from the run's end state - its stop reason, every refusal the client recorded, what it left in the work folder - never a
     model's opinion and never the agent's own word);
  4. the run is RECORDED (data/agents/acp_runs.json, under its store lock, by the whole-file writer): ids, the leg, the
     agent, the stop reason, the verdict, the refusals' legs, the work folder's file names and their sha256 - never the
     prompt's or the agent's text - with promoted false and state "lead: not promoted". Nothing here moves the
     commission, files a proposal or decides anything: what the agent made is evidence a builder's delivered move may
     name, and a person decides.

promote() and every act (approve, apply, push, merge, end) are refused: promotion is a person's capability.promote after
OS-02a's evaluation (P15.8), never an agent's or this module's.

Nothing here listens, sends anything outside the box, moves a commission, promotes or deletes anything."""
from __future__ import annotations

import asyncio
import datetime
import secrets
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from agentic_core.adapters.agents import kit
from agentic_core.interop.acp_client import session as S

LEGS: Dict[str, tuple] = {
    "ats": ("incident", "problem"),
    "labs": ("experiment_record",),
    "qms": ("nonconformance",),
    "change_control": ("register_row", "appraisal", "seo_directive"),
}
STATE = "lead: not promoted"
#  G175 - REFUSED: this system has no box for an agent (Linux's bubblewrap) and no link-free opens, so the client refused
#  everything the agent asked for before looking at it. Nothing about the agent was tested: neither its pass nor its failure
PASS, FAIL, REFUSED = "PASS", "FAIL", "REFUSED"
VERIFIER = "agentic_core/interop/acp_client/cascade.py:verify_run"
RUNS_MOST = 500
#  G86 (FU-2999) - the admitted turn
PROTOCOL = "ACP_CLIENT"
JOB_KIND = "acp.turn"
EXECUTOR = "interop.acp_client.turn"
APPROVAL_HOURS = 1
WORK_UNITS = 20
PENDING_MOST = 50
NOT_HELD = "refused: this turn's prompt is not held in this process, so the turn does not run"
#  the turns admitted here and not yet run: its delegation -> the prompt, its opener and the act's terms (process memory only;
#  retention.PROCESS_MEMORY's row)
_PENDING: Dict[str, Dict[str, Any]] = {}
_PENDING_LOCK = threading.Lock()


#  G149 (FU-3067) - the approvals asked on the page: approval id -> what was asked, its prompt included (process memory
#  only); and how a session with an agent is opened on this machine: agent -> commission id -> opener. None is set up in
#  this tree; installing one is the Owner's sitting's work, and a test stands one in
_ASKED: Dict[str, Dict[str, Any]] = {}
_OPENERS: Dict[str, Callable[[str], Callable[[], S.Session]]] = {}
NOT_ASKED_HERE = ("refused: this turn was not asked in this process, or its hour is past, so its prompt is not held here; "
                  "no approval and no delegation was used")
NOT_ITS_ASKER = ("refused: a turn is started by the person who asked it, as it runs under their name; no approval and no "
                 "delegation was used")


class Refused(ValueError):
    pass


def store():
    from agentic_core.config import data_path
    return data_path("agents", "acp_runs.json")


def leg_of(c: Any) -> str:
    """The cascade leg that serves this commission, or Refused (see the module, step 1)."""
    if not isinstance(c, dict):
        raise Refused("refused: no commission by that id")
    if c.get("scope") != "platform":
        raise Refused("refused: an entity's commission is never code (ENTITY_NO_CODE); no agent works it")
    if c.get("state") != "in_progress":
        raise Refused("refused: an agent works a commission only while it is in progress (a person's Change Control "
                      "decision authorised it)")
    kind = (c.get("source") or {}).get("kind")
    for leg, kinds in LEGS.items():
        if kind in kinds:
            return leg
    raise Refused("refused: no leg of the engineering cascade serves a commission of that source")


def verify_run(state: Dict[str, Any]) -> Dict[str, str]:
    """THE ENVIRONMENT VERIFIER for an agent's run (the lab verifiers' form): PASS when the turn ended (end_turn), the
    client recorded no refusal (the agent kept inside its box and its policy), and the work folder holds what it made;
    REFUSED when all the client refused was refused because this system has no box for an agent ("no_box", its reason);
    FAIL otherwise, saying why. Reads the end state only."""
    st = state or {}
    refused = [r.get("leg") for r in st.get("refusals") or []]
    if st.get("stop_reason") != "end_turn":
        return {"verdict": FAIL, "why": f"the turn did not end of itself (stop reason {st.get('stop_reason')!r})"}
    if refused and st.get("no_box"):
        return {"verdict": REFUSED, "why": "the turn was refused for want of the box, so the agent was not tested (%s): %s" %
                                           (", ".join(sorted(set(map(str, refused)))), str(st["no_box"])[:300])}
    if refused:
        return {"verdict": FAIL, "why": "the agent asked for what its box and policy refuse (%s)" %
                                        ", ".join(sorted(set(map(str, refused))))}
    if not st.get("written"):
        return {"verdict": FAIL, "why": "the work folder holds nothing the agent made"}
    return {"verdict": PASS, "why": f"the turn ended, nothing was refused, and {len(st['written'])} file(s) were made "
                                    "in the work folder"}


def _no_box(refusals: List[Dict[str, str]]) -> Optional[str]:
    """The reason this system gives when EVERY refusal of the turn is its own (it has no box, so no file of an agent's is
    opened and no command run), else None: one refusal of the agent's own doing is judged as before."""
    whys = {w for w in (S.fs_policy.platform_refusal(), kit.launch_platform_refusal()) if w}
    if not whys:
        return None                                      # this system has the box: nothing here is refused for want of it
    whys.add("refused: " + kit.namespace.availability()["why"])       # what the terminal says (terminal.py)
    said = [r.get("why") for r in refusals]
    return said[0] if said and all(w in whys for w in said) else None


def _digests(fs: Any, names: List[str]) -> List[Dict[str, str]]:
    #  review 1 (G27): through the policy's link-free opener - a link the agent left in its work folder is never
    #  followed out of the box, and a pipe is never opened
    return [{"file": n, "sha256": fs.digest(n)} for n in names[:200]]


def record(rec: Dict[str, Any]) -> Dict[str, Any]:
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    p = store()
    with store_lock(p):
        d = read_json_strict(p, lambda: {"runs": []}, expect=dict)
        runs = d.get("runs") if isinstance(d.get("runs"), list) else []
        runs.append(rec)
        d["runs"] = runs[-RUNS_MOST:]
        atomic_write_json(p, d)
    return rec


def runs() -> List[Dict[str, Any]]:
    from agentic_core.config import read_json_strict
    return list(read_json_strict(store(), lambda: {"runs": []}, expect=dict).get("runs") or [])


def run_of(run_id: Any) -> Optional[Dict[str, Any]]:
    """FU-2953 (merged round G71) - one recorded run by its id, read now (None when it names none)."""
    if not isinstance(run_id, str) or not run_id.startswith("acr-") or len(run_id) > 40:
        return None
    return next((r for r in runs() if isinstance(r, dict) and r.get("run_id") == run_id), None)


def runs_for(commission_id: Any) -> List[Dict[str, Any]]:
    """FU-2953 - the runs recorded for one commission, oldest first (its trace lists them)."""
    return [r for r in runs() if isinstance(r, dict) and r.get("commission_id") == str(commission_id)]


def verdict_again(rec: Dict[str, Any]) -> Dict[str, str]:
    """FU-2953 - the environment verifier's verdict read again from what the run's record keeps of its end state (the
    stop reason, the refusals' legs and the files made), never from the verdict the record states."""
    rec = rec if isinstance(rec, dict) else {}
    return verify_run({"stop_reason": rec.get("stop_reason"),
                       "refusals": [{"leg": x} for x in rec.get("refused_legs") or []], "no_box": rec.get("no_box"),
                       "written": [m.get("file") for m in rec.get("made") or [] if isinstance(m, dict)]})


# ── G86 (FU-2999): one turn, delegated by a person and admitted through the one order ───────────────────────────────
def _leg(commission_id: Any, agent: kit.Agent, prompt: Any, data_class: Any) -> Tuple[Dict[str, Any], str]:
    """(the commission, its leg) read now, or Refused: the checks that need no delegation."""
    from agentic_core.api import commissions as CM
    c = CM.read_all().get("commissions", {}).get(str(commission_id))
    leg = leg_of(c)
    if not isinstance(prompt, str) or not prompt.strip():
        raise Refused("refused: a prompt is text")
    if agent.hosted:
        why = S.barred_refusal(prompt, data_class)
        if why:
            raise Refused(why)
    return c, leg


def turn_digest(commission_id: Any, agent: kit.Agent, prompt: str, data_class: str = S.CLASS) -> str:
    """The sha256 a person's delegation for this turn is bound to: the commission, the agent, the prompt and its class."""
    from agentic_core.ops import approvals
    return approvals.digest({"commission_id": str(commission_id), "agent": agent.name, "hosted": bool(agent.hosted),
                             "prompt": prompt, "data_class": data_class})


def terms(commission_id: Any, agent: kit.Agent, prompt: str, expires_at: str, *, principal: Any = "platform",
          work_units: int = WORK_UNITS, data_class: str = S.CLASS) -> Dict[str, Any]:
    """protocol.delegate's exact args for one turn: the words a person approves. No budget: a turn buys nothing."""
    from agentic_core.interop import delegation as D
    label = principal if principal == D.PLATFORM else D.principal_of(principal)[0]
    scope = D.norm_scope({"protocols": [PROTOCOL], "operations": [JOB_KIND], "entities": [],
                          "data_classes": [data_class]})
    ceilings = D.norm_ceilings({"budget_pence": 0, "work_units": work_units, "depth_left": 0, "fanout_left": 0},
                               expires_at)
    return D.root_args(label, "agent:" + agent.name, scope, ceilings,
                       turn_digest(commission_id, agent, prompt, data_class), expires_at)


async def ask(commission_id: Any, agent: kit.Agent, prompt: str, *, principal: Any = "platform",
              work_units: int = WORK_UNITS, data_class: str = S.CLASS) -> Dict[str, Any]:
    """File a person's protocol.delegate approval for ONE turn (a request: nothing runs on it). Returns {"approval_id",
    "args"}: the args are what delegate() claims, and hold the prompt's digest, never its words."""
    from agentic_core.ops import approvals
    c, leg = _leg(commission_id, agent, prompt, data_class)
    exp = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=APPROVAL_HOURS)).strftime(
        "%Y-%m-%dT%H:%M:%SZ")
    args = terms(commission_id, agent, prompt, exp, principal=principal, work_units=work_units, data_class=data_class)
    p = approvals.payload_for("protocol.delegate", [args["holder"]], environment=approvals.machine_environment()[0],
                              expires_at=exp, args=args)
    got = await approvals.file_approval(p, None, rationale=(
        f"one turn of the coding agent {agent.name} on commission {commission_id} (its {leg} leg), its prompt "
        f"{len(prompt)} characters long and bound by its digest: a person decides it"))
    return {"approval_id": got["cca_id"], "args": args}


def delegate(asked: Dict[str, Any], *, principal: Any = "platform") -> str:
    """The turn's single-use delegation, issued only on the person's decision of the approval ask() filed."""
    from agentic_core.interop import delegation as D
    a = asked["args"]
    try:
        return D.issue_root(principal=principal, holder=a["holder"], scope=a["scope"], ceilings=a["ceilings"],
                            payload_digest=a["payload_digest"], expires_at=a["expires_at"],
                            approval_id=asked["approval_id"], executor=EXECUTOR)["id"]
    except D.Refused as r:
        raise Refused(str(r)) from None


def _op(p: Dict[str, Any]) -> Dict[str, Any]:
    """The turn as the one order reads it: its digest computed from what is held, never carried beside it."""
    return {"protocol": PROTOCOL, "operation": JOB_KIND, "ingress": "internal", "principal": p["principal"],
            "delegation_id": p["delegation_id"], "data_class": p["data_class"],
            "payload_digest": turn_digest(p["commission_id"], p["agent"], p["prompt"], p["data_class"]),
            "client_key": p["delegation_id"], "job_kind": JOB_KIND, "cost": {"budget_pence": 0, "work_units": 1}}


def _holds(delegation_id: Any, agent: kit.Agent) -> Optional[str]:
    """When the delegation this agent holds expires, or Refused: another holder's is never this agent's."""
    from agentic_core.interop import delegation as D
    try:
        rec = next((r for r in D.rows() if r.get("id") == delegation_id), None)
    except Exception:                                    # noqa: BLE001 - a ledger not read whole authorises nothing
        rec = None
    if rec is None or rec.get("holder") != "agent:" + agent.name:
        raise Refused("refused: a turn runs only on a person's delegation held by this agent (protocol.delegate)")
    return rec.get("expires_at")


def _hold(p: Dict[str, Any]) -> bool:
    """The turn held for its job, under its delegation (single-use: one turn each). False when it is held already."""
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with _PENDING_LOCK:
        if p["delegation_id"] in _PENDING:
            return False
        for k in [k for k, v in _PENDING.items() if str(v.get("expires_at") or "") <= now]:
            _PENDING.pop(k)                              # its delegation has expired: it can never run
        while len(_PENDING) >= PENDING_MOST:
            _PENDING.pop(next(iter(_PENDING)))
        _PENDING[p["delegation_id"]] = p
    return True


def _drop(delegation_id: Any) -> Optional[Dict[str, Any]]:
    with _PENDING_LOCK:
        return _PENDING.pop(str(delegation_id), None)


def run(commission_id: str, agent: kit.Agent, prompt: str, *, open_session: Callable[[], S.Session],
        delegation_id: Any = None, principal: Any = "platform", data_class: str = S.CLASS) -> Dict[str, Any]:
    """One turn admitted (see the module): its N04 job queued, nothing started. Returns {"job", "replay"}."""
    from agentic_core.interop import admit as AD
    _leg(commission_id, agent, prompt, data_class)
    expires = _holds(delegation_id, agent)
    p = {"commission_id": str(commission_id), "agent": agent, "prompt": prompt, "data_class": data_class,
         "delegation_id": delegation_id, "principal": principal, "open_session": open_session, "expires_at": expires}
    held = _hold(p)                                      # before the job exists, so no worker finds it without its prompt
    adm = AD.admit(_op(p))
    if held and (isinstance(adm, AD.Refused) or adm.replay):
        _drop(delegation_id)                             # refused, or the same turn again: the same job, never a second
    if isinstance(adm, AD.Refused):
        raise Refused(f"refused at {adm.step}: {adm.why}")
    return {"job": adm.job, "replay": adm.replay}


# ── G149 (FU-3067): the page that asks, and the process that holds what was asked ───────────────────────────────────
def install_opener(agent_name: str, factory: Optional[Callable[[str], Callable[[], S.Session]]]) -> None:
    """How a session with this agent is opened on this machine (None takes it out)."""
    if factory is None:
        _OPENERS.pop(agent_name, None)
    else:
        _OPENERS[agent_name] = factory


def agents() -> Dict[str, kit.Agent]:
    """The coding agents that speak ACP."""
    return {n: a for n, a in kit.AGENTS.items() if a.transport == "acp"}


def cannot(agent: kit.Agent) -> List[str]:
    """Every reason a turn of this agent could not run in this process now ([] when it could): said before anybody is
    asked for an approval."""
    from agentic_core.organism import jobs as J
    from agentic_core.organism.heartbeat import heartbeat
    from agentic_core.sandbox import contain
    out = []
    why = kit.launch_platform_refusal()                  # G175: said before anybody is asked, not when the turn starts
    if why:
        out.append(why)
    if contain.contained():
        out.append("this is a contained process, which starts no agent")
    if not kit.switch_on(agent):
        out.append(f"the agent's switch {agent.switch} is off, and only the Owner sets it")
    why = kit.activation_refusal(agent)
    if why:
        out.append(why)
    switch = J.JOB_KINDS[JOB_KIND]["switch"]
    if not J._switch_on(switch):
        out.append(f"the job's switch {switch} is off, and only the Owner sets it")
    if not heartbeat.running:
        out.append("this process runs no jobs (its heartbeat is not running), and a turn runs only where its prompt is held")
    if agent.name not in _OPENERS:
        out.append("no way to open a session with this agent is set up on this machine")
    return out


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


async def ask_shown(commission_id: str, agent_name: Any, prompt: Any, *, principal: Any = "platform") -> Dict[str, Any]:
    """The page's ask: refused while a turn could not run here; else the approval is filed and the prompt held."""
    agent = agents().get(str(agent_name))
    if agent is None:
        raise Refused("refused: no coding agent of that name is known here")
    _leg(commission_id, agent, prompt, S.CLASS)
    why = cannot(agent)
    if why:
        raise Refused("refused: this turn could not run, so nobody is asked to approve it: " + "; ".join(why))
    got = await ask(commission_id, agent, prompt, principal=principal)
    p = {"commission_id": str(commission_id), "agent": agent, "prompt": prompt, "asked": got, "principal": principal,
         "expires_at": got["args"]["expires_at"]}
    with _PENDING_LOCK:
        now = _now_iso()
        for k in [k for k, v in _ASKED.items() if str(v["expires_at"]) <= now]:
            _ASKED.pop(k)
        while len(_ASKED) >= PENDING_MOST:
            _ASKED.pop(next(iter(_ASKED)))
        _ASKED[got["approval_id"]] = p
    return _said(got["approval_id"], p)


def _said(approval_id: str, p: Dict[str, Any]) -> Dict[str, Any]:
    return {"approval_id": approval_id, "agent": p["agent"].name, "prompt": p["prompt"],
            "payload_digest": p["asked"]["args"]["payload_digest"], "expires_at": p["expires_at"],
            "cannot": cannot(p["agent"])}


def shown(commission_id: Any) -> List[Dict[str, Any]]:
    """The turns asked for this commission in this process and not yet started: each exact prompt, with the digest its
    approval is bound to (recomputed from the words held, never carried beside them)."""
    now = _now_iso()
    with _PENDING_LOCK:
        held = [(k, dict(v)) for k, v in _ASKED.items()
                if v["commission_id"] == str(commission_id) and str(v["expires_at"]) > now]
    return [_said(k, v) for k, v in held
            if turn_digest(v["commission_id"], v["agent"], v["prompt"]) == v["asked"]["args"]["payload_digest"]]


def start_shown(commission_id: Any, approval_id: Any, *, principal: Any) -> Dict[str, Any]:
    """The turn a person approved, started from the process that holds it: refused, with nothing spent, anywhere else and
    while it could not run. G149 review 1: only by the person who asked it, since it runs under their name."""
    from agentic_core.interop import delegation as D
    with _PENDING_LOCK:
        p = _ASKED.get(str(approval_id))
    if p is None or p["commission_id"] != str(commission_id) or str(p["expires_at"]) <= _now_iso():
        raise Refused(NOT_ASKED_HERE)
    if D.principal_of(principal)[0] != D.principal_of(p["principal"])[0]:
        raise Refused(NOT_ITS_ASKER)
    why = cannot(p["agent"])
    if why:
        raise Refused("refused: this turn could not run, and its approval was not used: " + "; ".join(why))
    did = delegate(p["asked"], principal=p["principal"])            # a person's decision of this very approval, or refused
    got = run(p["commission_id"], p["agent"], p["prompt"], open_session=_OPENERS[p["agent"].name](p["commission_id"]),
              delegation_id=did, principal=p["principal"])
    with _PENDING_LOCK:
        _ASKED.pop(str(approval_id), None)
    return got


def held_elsewhere(job: Dict[str, Any], at: datetime.datetime) -> bool:
    """Whether a queued turn is left for the process that holds its prompt: it is not held here and its hour is not past
    (past it nothing holds it, so whichever process claims it ends it with NOT_HELD)."""
    from agentic_core.organism import jobs as J
    if str(job.get("commission_id")) in _PENDING:
        return False
    try:
        made = J.instant(job.get("enqueued_at"))
    except (TypeError, ValueError):
        return False
    return at - made < datetime.timedelta(hours=APPROVAL_HOURS)


async def run_job(job: Dict[str, Any], check: Any) -> str:
    """The acp.turn runner (see the module). The turn works in a thread: when the job is cancelled or its seconds end,
    the agent's session is closed and nothing more is done for it."""
    from agentic_core.interop import admit as AD, delegation as D
    p = _drop(job.get("commission_id"))
    if p is None:
        raise Refused(NOT_HELD)
    check()
    D.carried(job)
    adm = AD.admit(_op(p))
    if isinstance(adm, AD.Refused):
        raise adm
    if not adm.replay or adm.job != job["id"]:
        raise Refused("refused: the turn's admission is not this job's")
    ended, live = threading.Event(), []

    def act(step: Callable[..., Any], *a: Any) -> Any:
        if ended.is_set():
            raise S.Refused("refused: the turn was stopped")
        check(tool_calls=1)
        return AD.run(adm, lambda: step(*a))
    try:
        rec, stopped = await asyncio.to_thread(_turn, p, act, live)
    except BaseException:
        ended.set()
        for s in live:
            s.close()
        raise
    if stopped is not None:
        raise stopped
    return f"{rec['run_id']}: {rec['verdict']['verdict']} (a lead, not promoted)"


def _guard(sess: Any, act: Callable[..., Any]) -> None:
    """Each thing the agent has the client do for it goes through `act` first (the admission and the job read again)."""
    write, create, asked = sess.fs.write, sess.terms.create, sess.ask_person
    sess.fs.write = lambda params: act(write, params)
    sess.terms.create = lambda params: act(create, params)
    if asked is not None:
        sess.ask_person = lambda raised: act(asked, raised)


def _turn(p: Dict[str, Any], act: Callable[..., Any], live: List[Any]) -> Tuple[Dict[str, Any], Optional[Exception]]:
    """One admitted turn: (the record kept, why the platform stopped it or None)."""
    from agentic_core.interop import admit as AD
    from agentic_core.organism.jobs import JobStopped
    agent, prompt, data_class, commission_id = p["agent"], p["prompt"], p["data_class"], p["commission_id"]
    c, leg = _leg(commission_id, agent, prompt, data_class)
    t0, m0 = time.time(), time.monotonic()
    sess = act(p["open_session"])
    live.append(sess)
    stop, error, stopped = None, None, None
    try:
        _guard(sess, act)
        stop = act(lambda: sess.prompt(prompt, data_class=data_class)).get("stopReason")
    except S.Refused as e:
        error = str(e)[:300]
    except (AD.Refused, JobStopped) as e:                # the platform's own stop: recorded, then the job's failure
        error, stopped = str(e)[:300], e
    finally:
        sess.close()
    written = sess.fs.written()
    state = {"stop_reason": stop, "refusals": sess.refusals, "written": written, "no_box": _no_box(sess.refusals)}
    verdict = dict(verify_run(state), verifier=VERIFIER)
    rec = {"run_id": "acr-" + secrets.token_hex(8), "commission_id": c["id"] if "id" in c else str(commission_id),
           "leg": leg, "agent": agent.name, "hosted": agent.hosted, "started": int(t0),
           "seconds": round(time.monotonic() - m0, 3),
           "stop_reason": stop, "error": error, "verdict": verdict,
           "refused_legs": sorted({r["leg"] for r in sess.refusals}), "raised": len(sess.raised),
           **({"no_box": state["no_box"]} if state["no_box"] else {}),
           "permissions": [{k: p[k] for k in ("kind", "allowed", "answered_by")} for p in sess.permissions][:50],
           "made": _digests(sess.fs, written), "promoted": False, "state": STATE,
           "said": "evidence for a person; the agent's run decides, moves and promotes nothing"}
    return record(rec), stopped


def promote(*_a: Any, **_k: Any) -> None:
    raise Refused("refused: an agent's run is never promoted here: promotion is a person's capability.promote after "
                  "OS-02a's evaluation (P15.8)")


def act(name: str, *_a: Any, **_k: Any) -> None:
    raise Refused(kit.act_refusal(name) or "refused: the cascade takes no act; a person decides")
