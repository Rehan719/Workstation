"""W3322 (AP-23; P17.22 clause 6; AP-25 folded in; merged round G27) - THE ENGINEERING CASCADE'S ACP LEGS.

ATS, the labs, QMS and Change Control reach a coding agent through the commission chain (N03-N08): a commission of the
platform's scope, IN PROGRESS (its builder's state: a person's Change Control decision authorised it, W2004), whose
source is one of the leg's kinds (LEGS), is worked by ONE ACP session (session.py) with the agent the kit names. The
cascade builds nothing else: the agents' evaluation is OS-02a's, the commission's moves are N03's, and a commission's
end is a person's (W3000).

run(commission_id, agent, prompt, open_session=...):
  1. the commission is read now (api/commissions.read_all): unknown, of an entity's scope (an entity's commission is
     never code: ENTITY_NO_CODE), not in progress, or of a source no leg serves - refused, nothing started;
  2. the session is opened by the caller's opener (session.open_session in the box; a stand-in in a test), one prompt
     sent, the session closed whatever happens;
  3. THE ENVIRONMENT VERIFIER'S VERDICT (verify_run, in the lab verifiers' form: PASS or FAIL with why, read from the
     run's end state - its stop reason, every refusal the client recorded, what it left in the work folder - never a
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

import secrets
import time
from typing import Any, Callable, Dict, List, Optional

from agentic_core.adapters.agents import kit
from agentic_core.interop.acp_client import session as S

LEGS: Dict[str, tuple] = {
    "ats": ("incident", "problem"),
    "labs": ("experiment_record",),
    "qms": ("nonconformance",),
    "change_control": ("register_row", "appraisal", "seo_directive"),
}
STATE = "lead: not promoted"
PASS, FAIL = "PASS", "FAIL"
VERIFIER = "agentic_core/interop/acp_client/cascade.py:verify_run"
RUNS_MOST = 500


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
    FAIL otherwise, saying why. Reads the end state only."""
    st = state or {}
    refused = [r.get("leg") for r in st.get("refusals") or []]
    if st.get("stop_reason") != "end_turn":
        return {"verdict": FAIL, "why": f"the turn did not end of itself (stop reason {st.get('stop_reason')!r})"}
    if refused:
        return {"verdict": FAIL, "why": "the agent asked for what its box and policy refuse (%s)" %
                                        ", ".join(sorted(set(map(str, refused))))}
    if not st.get("written"):
        return {"verdict": FAIL, "why": "the work folder holds nothing the agent made"}
    return {"verdict": PASS, "why": f"the turn ended, nothing was refused, and {len(st['written'])} file(s) were made "
                                    "in the work folder"}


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
                       "refusals": [{"leg": x} for x in rec.get("refused_legs") or []],
                       "written": [m.get("file") for m in rec.get("made") or [] if isinstance(m, dict)]})


def run(commission_id: str, agent: kit.Agent, prompt: str, *, open_session: Callable[[], S.Session],
        data_class: str = S.CLASS) -> Dict[str, Any]:
    """One ACP leg (see the module). Returns the record kept."""
    from agentic_core.api import commissions as CM
    c = CM.read_all().get("commissions", {}).get(str(commission_id))
    leg = leg_of(c)
    if not isinstance(prompt, str) or not prompt.strip():
        raise Refused("refused: a prompt is text")
    if agent.hosted:
        why = S.barred_refusal(prompt, data_class)
        if why:
            raise Refused(why)
    t0, m0 = time.time(), time.monotonic()
    sess = open_session()
    stop, error = None, None
    try:
        stop = sess.prompt(prompt, data_class=data_class).get("stopReason")
    except S.Refused as e:
        error = str(e)[:300]
    finally:
        sess.close()
    written = sess.fs.written()
    state = {"stop_reason": stop, "refusals": sess.refusals, "written": written}
    verdict = dict(verify_run(state), verifier=VERIFIER)
    rec = {"run_id": "acr-" + secrets.token_hex(8), "commission_id": c["id"] if "id" in c else str(commission_id),
           "leg": leg, "agent": agent.name, "hosted": agent.hosted, "started": int(t0),
           "seconds": round(time.monotonic() - m0, 3),
           "stop_reason": stop, "error": error, "verdict": verdict,
           "refused_legs": sorted({r["leg"] for r in sess.refusals}), "raised": len(sess.raised),
           "permissions": [{k: p[k] for k in ("kind", "allowed", "answered_by")} for p in sess.permissions][:50],
           "made": _digests(sess.fs, written), "promoted": False, "state": STATE,
           "said": "evidence for a person; the agent's run decides, moves and promotes nothing"}
    return record(rec)


def promote(*_a: Any, **_k: Any) -> None:
    raise Refused("refused: an agent's run is never promoted here: promotion is a person's capability.promote after "
                  "OS-02a's evaluation (P15.8)")


def act(name: str, *_a: Any, **_k: Any) -> None:
    raise Refused(kit.act_refusal(name) or "refused: the cascade takes no act; a person decides")
