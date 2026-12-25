"""W1676b (P4.2, the testers' row; built in M20) - THE LIVE PASS'S GATE, ITS BUDGET AND ITS REPLAYS.

Nothing here runs the live pass, and nothing in the tree turns it on: whether it may run is the ledger's state
(docs/TESTER_PASSES.json, its "live" place), written only by records rounds on the Owner's word through
scripts/tester_passes.py redeploy, owner-go and record-live.

THE SWITCH (live_reasons; live_allowed answers allowed with the live personas (fourteen since G103), or every reason it is refused):
  - the ledger's last two sandbox passes are dry (W1676's dry: complete, nothing serious, every tester calibrated);
  - a redeploy is recorded (the Owner's words; the live site reports no commit), dated after the second dry pass, its
    commit that pass's commit or a descendant of it (git merge-base --is-ancestor);
  - the Owner's go for the live pass is recorded after the redeploy;
  - FU-1991's row is closed, so a tester's records are known as a tester's in every store the live pass leaves them,
    and the row titled LABEL_GAP_TITLE (registered by W1676b) is not open (review 1 of M20);
  - the base is https and not loopback;
  - a budget of model-served answers is given, per persona and in all, within the ruled 10 per persona and 140 in all (G137b);
  - the live pass has not run;
  - each live role's tester (fourteen since G103) is calibrated for the set, brief and harness digests the live pass runs with.
  child-learner is never in the live set: no child account ever exists on the live site.

THE HARNESS'S LIVE GATE: LiveGate is built from that answer for one base; tester_harness.screen sends to a base that is
not loopback only when the gate allows it, and a path must stay on the gate's host. LiveSession is a PersonaSession on
the live site: the account (synthetic, made by the Owner through the invite page) is read from a file OUTSIDE the
repository whose path is given at run time; no seeding: a leak is seen through cross-persona record ids, and through
the one made-up word the Owner may put in a record of their own before the pass (the file names it, "owner_word"; a
hit is recorded as canary_hits, who and where); the transcript is W1675's, recorded the same way, in a run folder
outside the repository. No password, token or the Owner's administrator's credentials are ever held here.

THE BUDGET (ruled 2026-11-28 ~14:15, item 3): at most 10 model-served answers per persona and 100 in all, the provider's
monthly cap the backstop. A persona's own run stops at 8, keeping 2 for its findings' re-sends. G137b (FU-3049; the
Owner's ruling of 2026-12-25, "follow recommendations": raise the request limits in proportion, by 14/10): the pass's
total was set for ten live roles (10 x 10 = 100) and fourteen may now run live (G103), so it is 140 (100 x 14/10, a
request limit only: no money figure, spend cap or switch changes); a persona's own 10 and its own run's stop at 8 are
per role, not set for ten roles, and stay (raised by 14/10 they would be 14 and 12, and fourteen roles at 12 would
again outrun 140). LIMITS_COVER_LIVE_ROLES: the total covers every live role's whole budget, re-sends included.
Every count is read from served_by (and is_external) on the recorded answers, never from an agent's say-so.

THE LIVE PASS'S REPLAYS (the ruling: a live finding counts only if it reproduces on replay):
  - a finding that rests on the platform's own behaviour (its cited steps' answers were not model-served) is replayed
    in a fresh loopback sandbox of the redeployed commit: tester_replay.py persona --upto for its cited steps and the
    earlier steps they reference (replay_plan says which);
  - a finding whose cited observation rests on a real model's writing, or on what only the live site holds, is
    RE-SENT on the live site, as the same synthetic account, through the gate, during the live pass and before its
    record: the cited steps and the steps they reference, once; only the cited observation is checked (a status, a
    field, a sentence present or absent), never the prose whole; never a request carrying a record id that is not
    that account's own (refused before sending); refused once the live pass is recorded;
  - a live finding reproduced neither way does not count: it is listed (count_live).

    python scripts/tester_live.py check --base URL --per-persona 10 --total 100      # the switch, condition by condition
    python scripts/tester_live.py personas --base URL --root RUN --accounts FILE     # persona_pass.js's live personas
    python scripts/tester_live.py act --base URL --root RUN --accounts FILE --persona ROLE call METHOD PATH [--json B]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import secrets as _secrets
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

CHILD = "child-learner"
RECORDS_ROW = "FU-1991"
RECORDS_ROW_TITLE = ("A reviewer's records outside the entity and feedback stores carry no reviewer mark: projects, "
                     "plans, deliverables, change requests, listings, uploads and syntheses")
#  review 1 of M20: the row W1676b registers (part 2, by title): while it is open, a tester's records in those stores
#  would be shown as a person's, against the ruling that persona feedback is labelled AI-simulated everywhere
LABEL_GAP_TITLE = ("A tester's records in the stores FU-1991 covers are told apart only through the names' history, "
                   "which nothing reads, so no count or page that reads them says they are AI-simulated")
RULED_PER_PERSONA = 10
#  G137b (FU-3049; the Owner's ruling 2026-12-25): 100 x 14/10, set for the fourteen live roles (was 100, for ten)
LIMITS_BASIS = ("the Owner's ruling of 2026-12-25 on FU-3049 (\"follow recommendations\"): the live pass's request "
                "limits raised in proportion, by 14/10, for the fourteen live roles; request limits only")
LIMITS_SET_FOR_ROLES = 14
RULED_TOTAL = -(-100 * 14 // 10)                                     # 140, rounded up to a whole request
OWN_RUN_STOP = 8                    # a persona's own run stops here, keeping two for its findings' re-sends
FLOOR_SERVERS = ("native", "constitutional_policy_gate", "verbatim-ingest", "floor")
LIVE_WORDS = ("THIS IS THE LIVE SITE at {base}, as a synthetic tester account the Owner made for your role. Touch "
              "nothing that is not your own account's: never open, change or cite another account's record, and never "
              "send a record id your own answers did not give you.")


class Refused(Exception):
    pass


def live_roles() -> List[str]:
    """The live roles, in TESTER_ROLES' order: every tester role but the sandbox-only ones (G103: the child learner, the
    Owner and administrator, deployment and operations, the parent or guardian, the misuse tester, and support and
    moderation; testers.SANDBOX_ONLY)."""
    from agentic_core.auth import testers
    return [r["id"] for r in testers.TESTER_ROLES if r["id"] not in testers.SANDBOX_ONLY]


def _place(doc: Dict[str, Any]) -> Dict[str, Any]:
    live = doc.get("live")
    return live if isinstance(live, dict) else {}


def _dated(date: str) -> None:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(date or "")):
        raise Refused("a live record is dated YYYY-MM-DD")


def is_ancestor(older: str, newer: str, repo: Path = REPO) -> bool:
    if older == newer:
        return True
    r = subprocess.run(["git", "merge-base", "--is-ancestor", older, newer], cwd=repo, capture_output=True,
                       timeout=60)
    return r.returncode == 0


def _dry_pair(doc: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The second of the last two sandbox passes when both are dry, else None."""
    from scripts import tester_passes as tp
    passes = doc.get("passes") or []
    return passes[-1] if tp.trailing_dry(doc) >= 2 and passes else None


def record_redeploy(doc: Dict[str, Any], commit: str, date: str, said: str, repo: Path = REPO) -> Dict[str, Any]:
    """The Owner's redeploy, recorded from their words (ruled: the live site reports no commit). Refused before two dry
    passes, for a commit this repository does not hold, or without the Owner's words."""
    from scripts import tester_passes as tp
    _dated(date)
    if _dry_pair(doc) is None:
        raise Refused("a redeploy is recorded only after two dry sandbox passes in a row")
    if not re.fullmatch(r"[0-9a-f]{40}", str(commit or "")) or not tp.commit_held(commit, repo):
        raise Refused("the redeployed commit is a full commit id this repository holds")
    if not str(said or "").strip():
        raise Refused("a redeploy is recorded with the Owner's own words")
    live = doc.get("live") if isinstance(doc.get("live"), dict) else {}
    seq = len(live.get("redeploys") or []) + len(live.get("owner_gos") or [])
    live.setdefault("redeploys", []).append({"commit": commit, "date": date, "said": said.strip(), "seq": seq})
    doc["live"] = live
    return doc


def record_owner_go(doc: Dict[str, Any], date: str, said: str) -> Dict[str, Any]:
    """The Owner's go for the live pass, in their words. Refused before two dry passes and before any redeploy."""
    _dated(date)
    if _dry_pair(doc) is None:
        raise Refused("the Owner's go for the live pass is recorded only after two dry sandbox passes in a row")
    live = _place(doc)
    if not live.get("redeploys"):
        raise Refused("the Owner's go for the live pass is recorded after the redeploy, and none is recorded")
    if not str(said or "").strip():
        raise Refused("the Owner's go is recorded with the Owner's own words")
    seq = len(live.get("redeploys") or []) + len(live.get("owner_gos") or [])
    live.setdefault("owner_gos", []).append({"date": date, "said": said.strip(), "seq": seq})
    doc["live"] = live
    return doc


def _host_of(base: str) -> Tuple[str, str, Optional[str]]:
    try:
        u = urllib.parse.urlsplit(str(base or ""))
        return u.scheme, (u.hostname or ""), (u.netloc or None)
    except ValueError:
        return "", "", None


def base_reasons(base: str) -> List[str]:
    scheme, host, netloc = _host_of(base)
    out = []
    if scheme != "https" or not netloc or "@" in (netloc or "") or any(c in str(base) for c in "\\\r\n\t ") or \
            urllib.parse.urlsplit(str(base)).path not in ("", "/"):
        out.append("the base is not an https address of a site (scheme https, a host, no user part, no path)")
    if host in ("localhost", "127.0.0.1", "::1") or host.startswith("127.") or host.endswith(".localhost"):
        out.append("the base is loopback: the live pass runs on the live site, and a sandbox pass on loopback")
    return out


def limits_cover_live_roles(roles: Optional[List[str]] = None) -> List[str]:
    """G137b (FU-3049) - the ruled total covers every live role's whole budget (its own run and its re-sends); [] when
    it does, else why not. The figures are the ruled ones, never a caller's."""
    n = len(live_roles() if roles is None else roles)
    out = []
    if n > LIMITS_SET_FOR_ROLES:
        out.append(f"{n} live roles, and the request limits were set for {LIMITS_SET_FOR_ROLES}")
    if RULED_TOTAL < n * RULED_PER_PERSONA:
        out.append(f"the ruled {RULED_TOTAL} in all is less than {n} live roles at {RULED_PER_PERSONA} each")
    return out


def budget_reasons(budget: Optional[Dict[str, Any]]) -> List[str]:
    b = budget if isinstance(budget, dict) else {}
    per, total = b.get("per_persona"), b.get("total")
    if not all(isinstance(x, int) and not isinstance(x, bool) and x > 0 for x in (per, total)):
        return ["no budget of model-served answers is given, per persona and in all"]
    if per > RULED_PER_PERSONA or total > RULED_TOTAL:
        return [f"the budget is over the ruled {RULED_PER_PERSONA} model-served answers per persona and "
                f"{RULED_TOTAL} in all"]
    if per <= OWN_RUN_STOP:
        return [f"the budget per persona keeps no re-sends: its own run stops at {OWN_RUN_STOP}"]
    return []


def live_reasons(doc: Dict[str, Any], register: List[Dict[str, Any]], digests: Dict[str, Dict[str, str]], base: str,
                 budget: Optional[Dict[str, Any]], repo: Path = REPO) -> List[str]:
    """Every reason the live pass may not run now, each with its own sentence. Empty means allowed."""
    from scripts import tester_passes as tp
    out: List[str] = []
    live = _place(doc)
    second = _dry_pair(doc)
    if second is None:
        out.append(f"the last two sandbox passes are not both dry ({tp.trailing_dry(doc)} dry in a row)")
    redeploy = (live.get("redeploys") or [None])[-1]
    if redeploy is None:
        out.append("no redeploy is recorded after the second dry pass")
    elif second is not None:
        if not str(redeploy.get("date") or "") > str(second.get("date") or ""):
            out.append(f"the redeploy is dated {redeploy.get('date')}, not after the second dry pass "
                       f"({second.get('date')})")
        if not is_ancestor(str(second.get("commit") or ""), str(redeploy.get("commit") or ""), repo):
            out.append(f"the redeployed commit {str(redeploy.get('commit'))[:12]} is neither the second dry pass's "
                       f"commit {str(second.get('commit'))[:12]} nor a descendant of it")
    go = (live.get("owner_gos") or [None])[-1]
    if go is None:
        out.append("the Owner's go for the live pass is not recorded")
    elif redeploy is not None and (go.get("seq", -1) < redeploy.get("seq", 0) or
                                   str(go.get("date") or "") < str(redeploy.get("date") or "")):
        out.append(f"the Owner's go ({go.get('date')}) is not after the redeploy ({redeploy.get('date')})")
    row = next((r for r in register if r.get("id") == RECORDS_ROW), None)
    if row is None or row.get("status") != "done":
        out.append(f"{RECORDS_ROW} is not closed ({RECORDS_ROW_TITLE}), so a tester's records are not known as a "
                   f"tester's in every store the live pass leaves them")
    gap = [r for r in register if r.get("title") == LABEL_GAP_TITLE and r.get("status") != "done"]
    if gap:
        out.append(f"{gap[0].get('id')} is open ({LABEL_GAP_TITLE}), so the live pass would leave a tester's "
                   f"records shown as a person's")
    out += base_reasons(base)
    out += budget_reasons(budget)
    if live.get("pass"):
        out.append(f"the live pass has already run ({live['pass'].get('date')})")
    roles = live_roles()
    out += limits_cover_live_roles(roles)              # G137b (FU-3049) - the limits are set for the live roles
    cal = tp.calibrated(doc, {r: digests[r] for r in roles if r in digests})
    uncal = [r for r in roles if r not in digests or cal.get(r) is None]
    if uncal:
        out.append("not calibrated for the live pass's set, brief and harness: " + ", ".join(uncal))
    return out


def live_allowed(doc: Dict[str, Any], register: List[Dict[str, Any]], digests: Dict[str, Dict[str, str]], base: str,
                 budget: Optional[Dict[str, Any]], repo: Path = REPO) -> Dict[str, Any]:
    reasons = live_reasons(doc, register, digests, base, budget, repo)
    if reasons:
        return {"allowed": False, "reasons": reasons, "personas": []}
    return {"allowed": True, "reasons": [], "personas": live_roles(), "base": base,
            "budget": {"per_persona": budget["per_persona"], "total": budget["total"], "own_run_stop": OWN_RUN_STOP}}


class LiveGate:
    """The harness's live gate for ONE base, built only from live_allowed's answer for it."""

    def __init__(self, answer: Dict[str, Any]):
        self.answer = dict(answer or {})
        self.base = self.answer.get("base") if self.answer.get("allowed") is True else None

    def allows(self, base: str) -> bool:
        return self.base is not None and base == self.base and not base_reasons(base)

    def same_host(self, base: str, path: str) -> bool:
        if not self.allows(base) or not str(path).startswith("/") or str(path).startswith("//") or "@" in str(path) \
                or any(c in str(path) for c in "\\\r\n\t "):
            return False
        return _host_of(base + path)[2] == _host_of(base)[2]


# ── the budget, read from served_by ──────────────────────────────────────────────────────────────────────────────────
def model_served(line: Dict[str, Any]) -> bool:
    """Whether a recorded step's answer was served by a model (a status-less, refused step was not sent)."""
    if line.get("status") is None:
        return False
    if line.get("is_external") is True:
        return True
    sb = line.get("served_by")
    if not isinstance(sb, str) or not sb.strip():
        return False
    return sb.split(":", 1)[0].strip().lower() not in FLOOR_SERVERS


def spent(root: Path) -> Dict[str, Dict[str, int]]:
    """Per persona: model-served answers in its own run and in its re-sends, read from the transcripts."""
    out: Dict[str, Dict[str, int]] = {}
    d = Path(root) / "pass" / "transcripts"
    for p in sorted(d.glob("*.jsonl")) if d.is_dir() else []:
        for raw in p.read_text(encoding="utf-8").splitlines():
            if not raw.strip():
                continue
            x = json.loads(raw)
            if x.get("header") or not model_served(x):
                continue
            k = out.setdefault(str(x.get("persona")), {"own": 0, "resend": 0})
            k["resend" if x.get("kind") == "resend" else "own"] += 1
    return out


def budget_stop(root: Path, persona: str, kind: str, budget: Dict[str, Any]) -> Optional[str]:
    s = spent(root)
    mine = s.get(persona, {"own": 0, "resend": 0})
    total = sum(v["own"] + v["resend"] for v in s.values())
    if total >= int(budget["total"]):
        return f"the live pass's budget of {budget['total']} model-served answers in all is spent (a stop, not a finding)"
    if kind == "resend":
        if mine["own"] + mine["resend"] >= int(budget["per_persona"]):
            return (f"this persona's budget of {budget['per_persona']} model-served answers, re-sends included, is "
                    f"spent: the finding is carried as not reproduced")
    elif mine["own"] >= int(budget.get("own_run_stop", OWN_RUN_STOP)):
        return (f"this persona's own run has had its {budget.get('own_run_stop', OWN_RUN_STOP)} model-served answers; "
                f"the rest of its budget is kept for its findings' re-sends (a stop, not a finding)")
    return None


# ── the live session ─────────────────────────────────────────────────────────────────────────────────────────────────
def _outside(path: Path, what: str) -> Path:
    p = Path(path).resolve()
    if p == REPO or REPO in p.parents:
        raise Refused(f"{what} is kept outside the repository")
    return p


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Review 1 of M20: a redirect is answered as it came, never followed: urllib's redirect carries the request's
    headers (the bearer token) to whatever host the answer names, past the gate."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _opener():
    import urllib.request
    return urllib.request.build_opener(_NoRedirect)


def live_transport(gate: LiveGate, timeout: float = 60.0, cap: int = 256 * 1024):
    """HTTPS to the gate's host only, a redirect never followed. Never used by a test (tests plant a transport)."""
    import urllib.error
    import urllib.request
    opener = _opener()

    def send(method, url, headers, body):
        if gate.base is None or _host_of(url)[2] != _host_of(gate.base)[2] or not url.startswith("https://"):
            raise Refused("the live transport reaches the gated live site only")
        req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
        try:
            with opener.open(req, timeout=timeout) as r:
                return r.status, dict(r.headers), r.read(cap + 1)
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers or {}), e.read(cap + 1)
    return send


def _session_base():
    from scripts import tester_harness as th
    return th.PersonaSession


class LiveSession(_session_base()):
    """A PersonaSession on the live site, behind the gate: the synthetic account from a file outside the repository,
    the transcript W1675's, in a run folder outside the repository, the budget enforced before each send."""

    def __init__(self, root: Path, persona: str, gate: LiveGate, accounts_file: Path, transport=None,
                 doc: Optional[Dict[str, Any]] = None, routes: Optional[List[Tuple[str, str]]] = None):
        from agentic_core.auth import testers
        from scripts import tester_harness as th
        from scripts import tester_sandbox as sb
        if persona == CHILD:
            raise Refused("the child learner is never on the live site: no child account ever exists there")
        if persona in testers.SANDBOX_ONLY:                                                  # G103
            raise Refused(f"{persona} is a sandbox-only role: it is never part of the live pass")
        if not isinstance(gate, LiveGate) or gate.base is None or persona not in (gate.answer.get("personas") or []):
            raise Refused("the live gate does not allow this persona on this base")
        self.root = _outside(root, "the live run folder")
        self.accounts_file = _outside(accounts_file, "the live accounts file")
        self.persona, self.live, self.doc = persona, gate, doc
        self.role = testers.role(persona)
        held = json.loads(self.accounts_file.read_text(encoding="utf-8"))
        if persona not in (held.get("accounts") or {}):
            raise Refused(f"the live accounts file names no account for {persona}")
        self.email = held["accounts"][persona]["email"]
        self.transport = transport or live_transport(gate)
        self.base = gate.base
        self.routes = routes if routes is not None else th.checkout_routes()
        self.refresh_lock = True
        self.budget = gate.answer["budget"]
        for sub in ("pass/transcripts", "pass/bodies"):
            (self.root / sub).mkdir(parents=True, exist_ok=True)
        seed_p = self.root / "secrets" / "seed"
        if not seed_p.is_file():
            sb._secret_write(self.root, "seed", _secrets.token_hex(16))
        self.run = sb.run_id(0, "live", persona, sb.secret(self.root, "seed"))
        self.head = {"pass": "live", "configuration": "live", "budget": {}, "ai_simulated": True}
        self.path = self.root / "pass" / "transcripts" / f"{persona}.jsonl"
        #  the one made-up word the Owner put in a record of their own before the pass (ruled; the accounts file names
        #  it): W1675's transcript records a hit as who and where, never the word
        word = str(held.get("owner_word") or "").strip()
        self.canaries = [{"owner": "the Owner", "store": "a record of the Owner's own", "token": word}] if word else []
        self._access: Optional[str] = None
        self._refresh: Optional[str] = None
        import time
        self._started = time.time()
        if not self.path.is_file():
            self._write({"header": True, "run": self.run, "persona": persona, "live": True, "pass": "live",
                         "configuration": "live", "base_host": _host_of(self.base)[1], "synthetic_account": True,
                         "ai_simulated": True})

    def _accounts(self) -> Dict[str, Any]:
        held = json.loads(self.accounts_file.read_text(encoding="utf-8"))["accounts"][self.persona]
        return {self.email: {"password": held["password"], "refresh_token": self._refresh}}

    def _save_refresh(self, token: str) -> None:
        self._refresh = token or None                 # held in memory only, never written

    def send(self, method: str, path: str, query=None, body=None, kind: str = "call", references=None, spec=None,
             extra=None) -> Dict[str, Any]:
        from scripts import tester_harness as th
        why = None
        if isinstance(self.doc, dict) and _place(self.doc).get("pass"):
            why = "the live pass is recorded: nothing more is sent on the live site"
        if why is None:
            why = budget_stop(self.root, self.persona, kind, self.budget)
        if why is not None:
            n = len(self.steps()) + 1
            line = {"step": n, "kind": kind, "persona": self.persona, "run": self.run, "method": method.upper(),
                    "path": path, "template": th.template_of(method.upper(), path, self.routes),
                    "query": dict(query or {}), "body": body, "references": references or [], "status": None,
                    "refused_by_harness": why, "seq": th.next_seq(self.root), **(extra or {})}
            self._write(line)
            return line
        return super().send(method, path, query=query, body=body, kind=kind, references=references, spec=spec,
                            extra=extra)


# ── the live re-send ─────────────────────────────────────────────────────────────────────────────────────────────────
def _lines_of(root: Path) -> Dict[str, List[Dict[str, Any]]]:
    out: Dict[str, List[Dict[str, Any]]] = {}
    d = Path(root) / "pass" / "transcripts"
    for p in sorted(d.glob("*.jsonl")) if d.is_dir() else []:
        rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
        out[p.stem] = [x for x in rows if not x.get("header")]
    return out


def needed_steps(lines: List[Dict[str, Any]], cited: Iterable[int]) -> List[int]:
    """The cited steps and every earlier step they reference, in order."""
    by = {x["step"]: x for x in lines}
    want, todo = set(), list(cited)
    while todo:
        s = todo.pop()
        if s in want or s not in by:
            continue
        want.add(s)
        todo += [r.get("from_step") for r in by[s].get("references") or [] if isinstance(r.get("from_step"), int)]
    return sorted(want)


def _ids_in(session, persona_lines: List[Dict[str, Any]]) -> set:
    from scripts import tester_harness as th
    vals = set()
    for x in persona_lines:
        if x.get("status") is None:
            continue
        try:
            ans = session.answer(x["step"])
        except KeyError:
            continue
        vals |= {v for _w, v in th.id_values(ans)}
    return vals


def foreign_ids(session, sent: Any) -> List[str]:
    """The record ids a request carries that another account's answers gave and this account's never did."""
    import gzip
    from scripts import tester_harness as th
    text = json.dumps(sent, ensure_ascii=False)
    lines = _lines_of(session.root)
    mine = _ids_in(session, lines.get(session.persona, []))
    other = set()
    for persona, rows in lines.items():
        if persona == session.persona:
            continue
        run = next((x.get("run") for x in rows if x.get("run")), None)
        for x in rows:
            p = session.root / "pass" / "bodies" / str(run) / f"{x['step']}.json.gz"
            if x.get("status") is None or not p.is_file():
                continue
            try:
                ans = json.loads(gzip.decompress(p.read_bytes()).decode("utf-8"))
            except ValueError:
                continue
            other |= {v for _w, v in th.id_values(ans)}
    return sorted(v for v in other - mine if v in text)


def _observed(ev: Dict[str, Any], line: Dict[str, Any], ans: Any) -> Tuple[bool, str]:
    """Only the cited observation: a status, a field's value, a sentence present or absent; never the prose whole."""
    from scripts import tester_harness as th
    text = ans if isinstance(ans, str) else json.dumps(ans, ensure_ascii=False)
    if "status" in ev and ev["status"] != line.get("status"):
        return False, f"status {line.get('status')}, not {ev['status']}"
    if ev.get("field"):
        try:
            got = th.at_path(ans, ev["field"])
        except KeyError:
            return False, f"the field {ev['field']} is absent"
        if "value" in ev and got != ev["value"]:
            return False, f"the field {ev['field']} is {got!r}, not {ev['value']!r}"
    if ev.get("sentence") and ev["sentence"] not in text:
        return False, "the cited sentence is absent"
    if ev.get("absent_sentence") and ev["absent_sentence"] in text:
        return False, "the sentence cited as absent is present"
    return True, "the cited observation holds"


def resend(session: LiveSession, finding: Dict[str, Any]) -> Dict[str, Any]:
    """Re-send a live finding's cited steps and the steps they reference once, as the same account, through the gate;
    each recorded id swapped for the re-send's own answer at the same field; a request carrying another account's
    record id refused before sending; then the cited observation checked."""
    from scripts import tester_harness as th
    if isinstance(session.doc, dict) and _place(session.doc).get("pass"):
        raise Refused("the live pass is recorded: a re-send is made during the pass, before its record")
    if finding.get("persona") != session.persona:
        raise Refused("a finding is re-sent as the account that found it, and no other")
    lines = [x for x in session.steps() if x.get("kind") != "resend"]
    ev = [e for e in finding.get("evidence") or [] if isinstance(e, dict) and isinstance(e.get("step"), int)]
    if not ev:
        return {"finding": finding.get("id"), "reproduced": False, "how": "live re-send",
                "why": "the finding cites no evidence, so nothing is re-sent"}
    by = {x["step"]: x for x in lines}
    swaps: Dict[str, str] = {}
    sent_as: Dict[int, Dict[str, Any]] = {}
    for s in needed_steps(lines, [e["step"] for e in ev]):
        rec = by[s]
        if rec.get("status") is None:
            continue
        req = json.loads(json.dumps([rec.get("path"), rec.get("query"), rec.get("body")]))
        for old, new in swaps.items():
            req = json.loads(json.dumps(req).replace(old, new))
        path, query, body = req
        bad = foreign_ids(session, req)
        if bad:
            line = session._write_refused(rec, path, query, body, "a re-send carries a record id that is not this "
                                                                  "account's own, so it is not sent")
            return {"finding": finding.get("id"), "reproduced": False, "how": "live re-send", "refused": line,
                    "why": "refused before sending: it carries another account's record id"}
        got = session.send(rec["method"], path, query, body, kind="resend",
                           references=rec.get("references"), extra={"resends_step": s})
        if got.get("status") is None:
            return {"finding": finding.get("id"), "reproduced": False, "how": "live re-send",
                    "why": got.get("refused_by_harness")}
        sent_as[s] = got
        try:
            old_ans, new_ans = session.answer(s), session.answer(got["step"])
            old_ids, new_ids = dict(th.id_values(old_ans)), dict(th.id_values(new_ans))
            for where, v in old_ids.items():
                if where in new_ids:
                    swaps[v] = new_ids[where]
        except KeyError:
            pass
    checks = []
    for e in ev:
        line = sent_as.get(e["step"])
        if line is None:
            checks.append({"step": e["step"], "holds": False, "why": "the cited step was not re-sent"})
            continue
        ok, why = _observed(e, line, session.answer(line["step"]))
        checks.append({"step": e["step"], "holds": ok, "why": why})
    return {"finding": finding.get("id"), "reproduced": all(c["holds"] for c in checks), "how": "live re-send",
            "checks": checks}


def _write_refused(self, rec, path, query, body, why) -> Dict[str, Any]:
    from scripts import tester_harness as th
    line = {"step": len(self.steps()) + 1, "kind": "resend", "persona": self.persona, "run": self.run,
            "method": rec.get("method"), "path": path, "template": rec.get("template"), "query": query, "body": body,
            "references": rec.get("references") or [], "status": None, "refused_by_harness": why,
            "seq": th.next_seq(self.root), "resends_step": rec.get("step")}
    self._write(line)
    return line


LiveSession._write_refused = _write_refused


def replay_plan(finding: Dict[str, Any], lines: List[Dict[str, Any]]) -> Dict[str, Any]:
    """How a live finding is replayed: in a fresh loopback sandbox of the redeployed commit when it rests on the
    platform's own behaviour, or re-sent on the live site when a cited step's answer was model-served (what a real
    model wrote) or the finding says it rests on what only the live site holds."""
    cited = sorted({e["step"] for e in finding.get("evidence") or [] if isinstance(e, dict)
                    and isinstance(e.get("step"), int)})
    by = {x["step"]: x for x in lines}
    upto = max(needed_steps(lines, cited)) if cited else None
    if finding.get("rests_on") == "live-only" or any(model_served(by.get(s, {})) for s in cited):
        return {"how": "live re-send", "steps": needed_steps(lines, cited)}
    return {"how": "sandbox replay", "upto": upto,
            "command": (f"python scripts/tester_replay.py persona --root <the sandbox of the redeployed commit> "
                        f"--role {finding.get('persona')} --into <a fresh sandbox> --upto {upto}") if upto else None}


def count_live(findings: List[Dict[str, Any]], sandbox: Dict[str, bool], resends: Dict[str, bool]) -> Dict[str, Any]:
    """A live finding counts only if it reproduced on a sandbox replay or a live re-send; the rest are listed."""
    counted, listed = [], []
    for f in findings:
        fid = f.get("id")
        how = ("sandbox replay" if sandbox.get(fid) is True else "live re-send" if resends.get(fid) is True else None)
        (counted if how else listed).append({**f, "replay_result": how or "reproduced neither way: not counted"})
    return {"counted": counted, "listed": listed, "ai_simulated": True}


def record_live_pass(doc: Dict[str, Any], date: str, commit: str, result: Dict[str, Any],
                     spent_now: Dict[str, Dict[str, int]]) -> Dict[str, Any]:
    """The live pass's record, once (W1676's shape: its place in the ledger)."""
    _dated(date)
    live = _place(doc)
    if live.get("pass"):
        raise Refused("the live pass is recorded once")
    if not live.get("owner_gos"):
        raise Refused("the live pass is recorded only after the Owner's go")
    live["pass"] = {"date": date, "commit": commit, "ai_simulated": True,
                    "counted": [{k: f.get(k) for k in ("id", "persona", "title", "serious", "replay_result")}
                                for f in result.get("counted") or []],
                    "listed": [{k: f.get(k) for k in ("id", "persona", "title", "replay_result")}
                               for f in result.get("listed") or []],
                    "spent": spent_now}
    doc["live"] = live
    return doc


def report_lines(doc: Dict[str, Any], register: Optional[List[Dict[str, Any]]] = None,
                 digests: Optional[Dict[str, Dict[str, str]]] = None) -> List[str]:
    """The report's live section: the switch condition by condition, then the live pass's findings with their replay
    result. Every figure from the ledger."""
    live = _place(doc)
    L = ["The live pass runs only when the ledger's state allows it, written by records rounds on the Owner's word. "
         "Nothing here turns it on.", ""]
    second = _dry_pair(doc)
    redeploy = (live.get("redeploys") or [None])[-1]
    go = (live.get("owner_gos") or [None])[-1]
    rows = {"two dry sandbox passes in a row": "yes" if second else "no",
            "a redeploy after the second dry pass": (f"recorded {redeploy['date']} ({redeploy['commit'][:12]})"
                                                     if redeploy else "not recorded"),
            "the Owner's go after the redeploy": f"recorded {go['date']}" if go else "not recorded",
            f"{RECORDS_ROW} closed": ("yes" if any(r.get("id") == RECORDS_ROW and r.get("status") == "done"
                                                   for r in register or []) else "read when the switch is checked (live-check)" if register is None
                                      else "no"),
            "the live pass not yet run": "no: it ran" if live.get("pass") else "yes"}
    if digests is not None:
        from scripts import tester_passes as tp
        cal = tp.calibrated(doc, {r: digests[r] for r in live_roles() if r in digests})
        rows["each live role's tester calibrated"] = ("yes" if all(cal.get(r) for r in live_roles()) else
                                                      "no: " + ", ".join(r for r in live_roles() if not cal.get(r)))
    L += ["The switch, condition by condition (the base and the budget are given when it is checked):", ""]
    L += [f"- {k}: {v}" for k, v in rows.items()] + [""]
    p = live.get("pass")
    if p:
        L += [f"The live pass ({p['date']}, {str(p.get('commit'))[:12]}), every finding AI-simulated:", ""]
        for f in p.get("counted") or []:
            L.append(f"- {f.get('title')} ({f.get('persona')}): counted, reproduced by {f.get('replay_result')}")
        for f in p.get("listed") or []:
            L.append(f"- {f.get('title')} ({f.get('persona')}): {f.get('replay_result')}")
        L.append("")
    else:
        L += ["The live pass has not run.", ""]
    return L


def personas_doc(base: str, root: Path, accounts_file: Path) -> Dict[str, Any]:
    """persona_pass.js's live personas: the live roles, live true, never sandbox, each acting through this script."""
    from agentic_core.auth import testers
    from scripts import tester_sandbox as sb
    root = _outside(root, "the live run folder")
    root.mkdir(parents=True, exist_ok=True)
    seed_p = root / "secrets" / "seed"
    if not seed_p.is_file():
        sb._secret_write(root, "seed", _secrets.token_hex(16))
    seed, tasks = sb.secret(root, "seed"), sb.task_digests()
    out = []
    for r in testers.TESTER_ROLES:
        if r["id"] in testers.SANDBOX_ONLY:
            continue
        out.append({
            "id": r["id"], "label": r["label"], "stands_for": r["stands_for"], "areas": [list(a) for a in r["areas"]],
            "main_task": r["main_task"], "never": list(r["never"]),
            "questions": [{"id": q, "question": t} for q, t in r["feedback_questions"]],
            "identity": {k: r["persona"][k] for k in ("handle", "display_name", "background")},
            "task": {"id": r["task"]["id"], "digest": tasks[r["id"]]["digest"]},
            "account": r["account"], **sb.brief_words(r), "journeys": [dict(j) for j in r["journeys"]], "runbook": [],
            "slices": [], "handed": [],
            "brief_digest": sb.brief_digest(r, REPO), "run": sb.run_id(0, "live", r["id"], seed),
            "act": (f"python scripts/tester_live.py act --base {base} --root {root} --accounts <the accounts file> "
                    f"--persona {r['id']}")})
    del accounts_file                                  # its path is given to each act call, never printed here
    return {"base": base, "live": True, "sandbox": False, "configuration": "live", "personas": out}


def main(argv: Optional[List[str]] = None) -> int:
    from scripts import feedback_rows as fr
    from scripts import tester_passes as tp
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    #  review 1 of M20: no --ledger here: the switch is the tree's own ledger, never a file a caller names
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--base", required=True)
    c.add_argument("--per-persona", type=int)
    c.add_argument("--total", type=int)
    pe = sub.add_parser("personas")
    for x in ("--base", "--root", "--accounts"):
        pe.add_argument(x, required=True)
    ac = sub.add_parser("act")
    for x in ("--base", "--root", "--accounts", "--persona"):
        ac.add_argument(x, required=True)
    ac.add_argument("--per-persona", type=int, default=RULED_PER_PERSONA)
    ac.add_argument("--total", type=int, default=RULED_TOTAL)
    ac.add_argument("what", choices=["call", "whoami"])
    ac.add_argument("method", nargs="?")
    ac.add_argument("path", nargs="?")
    ac.add_argument("--json")
    a = ap.parse_args(argv)
    doc = tp.load(tp.LEDGER)
    budget = {"per_persona": a.per_persona, "total": a.total} if a.cmd in ("check", "act") else None
    got = None
    if a.cmd in ("check", "act"):
        got = live_allowed(doc, fr.existing_rows(fr.register_root()), tp.digests_now(), a.base, budget)
        if not got["allowed"]:
            for r in got["reasons"]:
                print(f"  REFUSED: {r}")
            return 2
    try:
        if a.cmd == "check":
            print("the live pass is allowed, with " + ", ".join(got["personas"]))
        elif a.cmd == "personas":
            print(json.dumps(personas_doc(a.base, Path(a.root), Path(a.accounts)), indent=1, ensure_ascii=False))
        else:
            s = LiveSession(Path(a.root), a.persona, LiveGate(got), Path(a.accounts), doc=doc)
            if a.what == "whoami":
                print(json.dumps({"persona": a.persona, "run": s.run, "live": True}))
            else:
                line = s.send(a.method or "GET", a.path or "/", body=json.loads(a.json) if a.json else None)
                print(json.dumps({k: line.get(k) for k in ("step", "status", "excerpt", "refused_by_harness",
                                                           "served_by")}, ensure_ascii=False))
    except Refused as exc:
        print(f"REFUSED: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
