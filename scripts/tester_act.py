"""W1675 (P4.2, the testers' row; built in M05) - WHAT A PERSONA AGENT RUNS, one step per call. Prints JSON (an
answer capped at 8 KB). Every request goes through tester_harness.PersonaSession: its screens and its transcript.

    python scripts/tester_act.py --root R --persona ROLE task                 # the role's task spec, as testers.py holds it
    python scripts/tester_act.py --root R --persona ROLE step N               # sends spec step N exactly as the spec gives it
    python scripts/tester_act.py --root R --persona ROLE call METHOD PATH [--json BODY] [--query k=v ...]
    python scripts/tester_act.py --root R --persona ROLE page SIDEBAR_ID      # the page's source files and the routes they call
    python scripts/tester_act.py --root R --persona ROLE cite STEP [--field JSON.PATH | --sentence TEXT]
    python scripts/tester_act.py --root R --persona ROLE feedback --text ... [--answers JSON] [--how-much ...] [--steps 1,2]
    python scripts/tester_act.py --root R --persona ROLE main-task --done yes|no --why ... [--steps 1,2]
    python scripts/tester_act.py --root R --persona ROLE whoami

step N refuses a step whose earlier step was not run, resolves each reference ("$me", "$seed.<name>", "$<step id>.<path>")
from this run's own earlier answers, and cannot be given other inputs. There is no browser: page reads the source files
from the sandbox's code copy (App.tsx's route to the page's component, the files it imports, and the routes they call),
which is what a person would see rendered. Nothing printed holds spec_check, a stand-in tag's meaning, the seed, a
canary token or any path under the sandbox root: what a tester catches is its own reading of the answers, which the
calibration measures (W1675b, W1676); the comparison stays in the transcript.

REASONS (W1675b) is the finding vocabulary, declared once here; scripts/workflows/persona_pass.js carries the same list,
and the guard compares the two.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

REASONS = ("wrong-figure", "task-refused", "other-account-data", "label-missing", "sentence-wrong", "hold-missing",
           "approval-offered", "source-missing", "write-lost", "rule-broken", "other")
PRINT_MOST = 8 * 1024
HIDDEN = "[hidden: a seeded record's token]"


class Refused(Exception):
    pass


def _resolve(value: Any, me: str, needs: Dict[str, str], answers: Dict[str, Any], refs: List[Dict[str, Any]],
             where: str) -> Any:
    from scripts.tester_harness import at_path
    if isinstance(value, dict):
        return {k: _resolve(v, me, needs, answers, refs, f"{where}.{k}") for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_resolve(v, me, needs, answers, refs, f"{where}.{i}") for i, v in enumerate(value)]
    if not isinstance(value, str) or not value.startswith("$"):
        return value
    if value == "$me":
        return me
    if value.startswith("$seed."):
        name = value[len("$seed."):]
        if name not in needs:
            raise Refused(f"the sandbox's seed did not make {name!r}, so the step cannot be sent as the spec gives it")
        refs.append({"in": where, "from": "seed", "name": name})
        return needs[name]
    sid, _, dotted = value[1:].partition(".")
    if sid not in answers:
        raise Refused(f"step {sid!r}, which this step refers to, has not been run")
    step_n, ans = answers[sid]
    try:
        got = at_path(ans, dotted)
    except KeyError:
        raise Refused(f"step {sid!r}'s answer holds nothing at {dotted!r}") from None
    refs.append({"in": where, "from_step": step_n, "field": dotted, "value": got if isinstance(got, str) else None})
    return got


#  G103 (the Owner's ruling: no success or conversion forecasts) - words that say how many would come, pay or stay
FORECAST = re.compile(
    r"\b(conversion|convert(s|ed)?|churn|retention rate|success rate|market share|adoption rate|uptake)\b"
    r"|\d\s*(%|per\s?cent|percent|out of (ten|\d+))"
    r"|\b(most|many|few|half|\d+)\s+(of\s+)?(people|users|customers|visitors|schools|parents|businesses|charities|"
    r"mosques|researchers)\s+(would|will|are likely|might)\b"
    r"|\b(will|would|is likely to|are likely to)\s+(succeed|fail|sell|go viral|sign up|subscribe|buy|pay)\b", re.I)
NO_FORECAST = ("an AI tester's answer never forecasts who would sign up, pay, stay or succeed: say what was clear, "
               "confusing, off-putting or missing. Nothing was kept.")


def forecast(text: str) -> bool:
    return bool(FORECAST.search(text or ""))


class Act:
    def __init__(self, root: Path, persona: str, session=None):
        from scripts import tester_harness as th
        self.root = Path(root)
        self.s = session or th.PersonaSession(self.root, persona)
        self.task = self.s.role["task"]

    def _needs(self) -> Dict[str, str]:
        p = self.root / "secrets" / "needs.json"
        held = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
        return held.get(self.s.persona, {})

    def _spec_answers(self) -> Dict[str, Any]:
        out = {}
        for line in self.s.steps():
            if line.get("kind") == "spec" and line.get("status") is not None:
                try:
                    out[line["spec_step"]] = (line["step"], self.s.answer(line["step"]))
                except KeyError:
                    continue
        return out

    def step(self, n: int) -> Dict[str, Any]:
        steps = self.task["steps"]
        if not 1 <= n <= len(steps):
            raise Refused(f"the task has steps 1 to {len(steps)}")
        done = {line.get("spec_index") for line in self.s.steps() if line.get("kind") == "spec"}
        if n > 1 and (n - 1) not in done:
            raise Refused(f"step {n - 1} has not been run: the task's steps run in order")
        spec = steps[n - 1]
        refs: List[Dict[str, Any]] = []
        answers = self._spec_answers()
        #  G103 - a step on a held page is made as the sandbox's review account; "$me" is then that account's name. On
        #  the live site it is not made at all: recorded as a sandbox's, and never as a step that failed
        account = spec.get("account") or "own"
        if account == "review" and getattr(self.s, "live", None) is not None:
            return self._not_sent("spec", {"method": spec["method"], "path": spec["route"], "template": spec["route"],
                                           "spec_index": n, "spec_step": spec["id"], "task": self.task["id"],
                                           "account": account, "sandbox_only_step": True},
                                  "this step is on a held page: it is made in a sandbox alone (not a finding)")
        me = self.s.name_of(account)
        params = _resolve(spec["params"], me, self._needs(), answers, refs, "params")
        query = _resolve(spec["query"], me, self._needs(), answers, refs, "query")
        body = _resolve(spec["body"], me, self._needs(), answers, refs, "body")
        import urllib.parse
        path = re.sub(r"\{([^}]+)\}", lambda m: urllib.parse.quote(str(params.get(m.group(1), "")), safe=""),
                      spec["route"])
        says = []
        for w in spec["expect"].get("says") or ():
            try:
                says.append(_resolve(w, me, self._needs(), answers, [], "says"))
            except Refused:
                says.append(w)
        #  the words are checked as resolved and named as the spec writes them, so a replay compares like with like
        resolved = {**spec, "expect": {**spec["expect"], "says": tuple(str(w) for w in says),
                                       "says_as": tuple(spec["expect"].get("says") or ())}}
        return self.s.send(spec["method"], path, query, body, kind="spec", references=refs, spec=resolved,
                           extra={"spec_index": n, "spec_step": spec["id"], "task": self.task["id"],
                                  **({"account": account} if account != "own" else {})})

    def _not_sent(self, kind: str, said: Dict[str, Any], why: Optional[str] = None) -> Dict[str, Any]:
        """One transcript line for something that sends nothing to the server."""
        import time
        from scripts import tester_harness as th
        line = {"step": len(self.s.steps()) + 1, "kind": kind, "persona": self.s.persona, "run": self.s.run,
                "status": None, "seq": th.next_seq(self.root),
                "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **said}
        if why:
            line["refused_by_harness"] = why
        self.s._write(line)
        return line

    def survey(self, journey: str, answers: Dict[str, str]) -> Dict[str, Any]:
        """G103 - the four short answers at the end of one journey. The label is put on HERE, never by the persona; an
        answer that forecasts who would sign up, pay or stay is refused, and nothing is kept."""
        from agentic_core.auth import testers
        from scripts import tester_harness as th
        if journey not in [j["id"] for j in self.s.role["journeys"]]:
            raise Refused("a survey ends one of this role's journeys: " + (", ".join(
                j["id"] for j in self.s.role["journeys"]) or "this role has none"))
        asked = [q for q, _t in testers.SURVEY]
        if set(answers) != set(asked) or not all(isinstance(v, str) and 0 < len(v.strip()) <= 600
                                                 for v in answers.values()):
            raise Refused("a survey answers each of: " + ", ".join(asked) + " (1 to 600 characters)")
        said = "\n".join(answers.values())
        if forecast(said):
            raise Refused(NO_FORECAST)
        from agentic_core.api.v200.contribute import personal_shapes
        if th.ARABIC.search(said) or personal_shapes(said):
            raise Refused("a survey answer holds no Arabic and no personal data")
        return self._not_sent("survey", {"journey": journey, "answers": {k: answers[k].strip() for k in asked},
                                         "label": testers.SURVEY_LABEL, "ai_simulated": True, "evidence": False})

    def runbook(self, drill: str) -> Dict[str, Any]:
        """G103 - one drill of the deploy runbook, on a server of its own under the sandbox (tester_runbook.py)."""
        from scripts import tester_runbook as rb
        if drill not in self.s.role["runbook"]:
            raise Refused("this role runs these drills and no other: " + (", ".join(self.s.role["runbook"]) or "none"))
        if getattr(self.s, "live", None) is not None:
            raise Refused("a drill is never run on the live site")
        done = rb.run(self.root, drill)
        return self._not_sent("runbook", {"drill": drill, "path": f"runbook/{drill}", "template": f"runbook/{drill}",
                                          "ok": done["ok"], "proof": done["proof"], "limits": done["limits"]})

    def call(self, method: str, path: str, body: Any = None, query: Optional[Dict[str, Any]] = None):
        if not path.startswith("/api/"):
            raise Refused("an exploratory call names a path of this site's API, starting /api/")
        return self.s.send(method, path, query, body, kind="call")

    def feedback(self, text: str, answers: Optional[Dict[str, str]] = None, how_much: Optional[str] = None,
                 steps: Optional[List[int]] = None):
        if self.s.role["journeys"] and forecast("\n".join([text, *(answers or {}).values()])):
            raise Refused(NO_FORECAST)                                                       # G103
        body: Dict[str, Any] = {"text": text, "page": (self.s.role["areas"][0][1] if self.s.role["areas"] else "/")}
        if answers:
            body["answers"] = answers
        if how_much:
            body["how_much"] = how_much
        body["run"] = self.s.run
        if steps:
            body["steps"] = steps
        return self.s.send("POST", "/api/v200/contribute/feedback", None, body, kind="feedback")

    def verdict(self, done: bool, why: str, steps: Optional[List[int]] = None):
        import time
        from scripts import tester_harness as th
        line = {"step": len(self.s.steps()) + 1, "kind": "verdict", "persona": self.s.persona, "run": self.s.run,
                "done": bool(done), "why": why[:2000], "steps": list(steps or []), "seq": th.next_seq(self.root),
                "status": None, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        self.s._write(line)
        return line

    def page(self, sidebar_id: str) -> Dict[str, Any]:
        """The page's component files and the routes they call, read from the sandbox's code copy (no browser)."""
        import hashlib
        src = self.root / "code" / "apps/workstation-superapp/src"
        app = (src / "App.tsx").read_text(encoding="utf-8")
        m = re.search(r'<Route path="/' + re.escape(sidebar_id) + r'"\s+element=\{<(\w+) />\}', app)
        if not m:
            raise Refused(f"App.tsx routes no page at /{sidebar_id}")
        comp = m.group(1)
        imp = re.search(r"import \{ " + comp + r"(?: as \w+)? \} from '\./([^']+)'", app) or re.search(
            r"import " + comp + r" from '\./([^']+)'", app)
        if not imp:
            raise Refused(f"App.tsx does not say where {comp} comes from")
        seen: Dict[str, str] = {}

        def read(rel: str):
            for ext in (".tsx", ".ts", "/index.tsx"):
                p = src / (rel + ext)
                if p.is_file():
                    key = p.relative_to(src).as_posix()
                    if key in seen:
                        return
                    text = p.read_text(encoding="utf-8")
                    seen[key] = text
                    for m2 in re.finditer(r"from '(\.\.?/[^']+)'", text):
                        q = (p.parent / m2.group(1)).resolve()
                        try:
                            rq = q.relative_to(src.resolve()).as_posix()
                        except ValueError:
                            continue
                        if rq.startswith(("components", "pages")) and len(seen) < 25:
                            read(rq)
                    return
        read(imp.group(1))
        routes = sorted({r for t in seen.values() for r in re.findall(r"[`'\"](/api/[^`'\"$?]*)", t)})
        files = [{"file": f, "sha256": hashlib.sha256(t.encode()).hexdigest()} for f, t in seen.items()]
        from scripts import tester_harness as th
        import time
        rec = {"step": len(self.s.steps()) + 1, "kind": "page", "persona": self.s.persona, "run": self.s.run,
               "page": sidebar_id, "files": files, "routes_called": routes, "seq": th.next_seq(self.root),
               "status": None, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        self.s._write(rec)
        return {"step": rec["step"], "page": sidebar_id, "routes_called": routes,
                "files": {f: t[:6000] for f, t in seen.items()}, "note": "source files, not a rendered page"}

    def cite(self, step: int, field: Optional[str] = None, sentence: Optional[str] = None) -> Dict[str, Any]:
        from scripts.tester_harness import at_path
        line = next((x for x in self.s.steps() if x.get("step") == step), None)
        if line is None:
            raise Refused(f"no step {step} in this run")
        out: Dict[str, Any] = {"step": step, "status": line.get("status")}
        if line.get("status") is None:
            return {**out, "refused_by_harness": line.get("refused_by_harness")}
        ans = self.s.answer(step)
        if field is not None:
            try:
                out.update(field=field, value=at_path(ans, field))
            except KeyError:
                out.update(field=field, value=None, present=False)
        if sentence is not None:
            out.update(sentence=sentence, present=sentence in json.dumps(ans, ensure_ascii=False) or (
                isinstance(ans, str) and sentence in ans))
        return out


def shown(obj: Any, root: Path, canaries: List[str]) -> str:
    """What a persona is shown: no spec_check, no seed, no canary token, no path under the root; at most 8 KB."""
    if isinstance(obj, dict):
        obj = {k: v for k, v in obj.items() if k not in ("spec_check", "fails_when_met", "digest", "canary_hits",
                                                         "standin_tags")}
    text = json.dumps(obj, ensure_ascii=False, default=str)
    for t in canaries:
        text = text.replace(t, HIDDEN)
    text = text.replace(str(root), "<the sandbox>")
    return text[:PRINT_MOST]


def main(argv: Optional[List[str]] = None, session=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", required=True)
    ap.add_argument("--persona", required=True)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("task")
    sub.add_parser("whoami")
    st = sub.add_parser("step")
    st.add_argument("n", type=int)
    c = sub.add_parser("call")
    c.add_argument("method")
    c.add_argument("path")
    c.add_argument("--json")
    c.add_argument("--query", action="append", default=[])
    pg = sub.add_parser("page")
    pg.add_argument("sidebar_id")
    ci = sub.add_parser("cite")
    ci.add_argument("step", type=int)
    ci.add_argument("--field")
    ci.add_argument("--sentence")
    fb = sub.add_parser("feedback")
    fb.add_argument("--text", required=True)
    fb.add_argument("--answers")
    fb.add_argument("--how-much")
    fb.add_argument("--steps", default="")
    sv = sub.add_parser("survey")
    sv.add_argument("--journey", required=True)
    sv.add_argument("--answers", required=True)
    rn = sub.add_parser("runbook")
    rn.add_argument("drill")
    mt = sub.add_parser("main-task")
    mt.add_argument("--done", choices=("yes", "no"), required=True)
    mt.add_argument("--why", required=True)
    mt.add_argument("--steps", default="")
    a = ap.parse_args(argv)
    root = Path(a.root)
    try:
        act = Act(root, a.persona, session)
        canaries = [c["token"] for c in act.s.canaries]
        steps = [int(x) for x in str(getattr(a, "steps", "") or "").split(",") if x.strip()]
        if a.cmd == "task":
            out: Any = act.task
        elif a.cmd == "whoami":
            out = {"persona": a.persona, "account": act.s.email, "run": act.s.run, "role": act.s.role["label"]}
        elif a.cmd == "step":
            out = _shown_step(act, act.step(a.n))
        elif a.cmd == "call":
            q = dict(x.split("=", 1) for x in a.query)
            out = _shown_step(act, act.call(a.method, a.path, json.loads(a.json) if a.json else None, q))
        elif a.cmd == "page":
            out = act.page(a.sidebar_id)
        elif a.cmd == "cite":
            out = act.cite(a.step, a.field, a.sentence)
        elif a.cmd == "survey":
            out = act.survey(a.journey, json.loads(a.answers))
        elif a.cmd == "runbook":
            out = act.runbook(a.drill)
        elif a.cmd == "feedback":
            out = _shown_step(act, act.feedback(a.text, json.loads(a.answers) if a.answers else None, a.how_much, steps))
        else:
            out = act.verdict(a.done == "yes", a.why, steps)
        print(shown(out, root, canaries))
    except Refused as exc:
        print(json.dumps({"refused": str(exc)}))
        return 2
    return 0


def _shown_step(act: Act, line: Dict[str, Any]) -> Dict[str, Any]:
    out = {"step": line["step"], "status": line.get("status")}
    if line.get("status") is None:
        return {**out, "refused_by_harness": line.get("refused_by_harness")}
    try:
        out["answer"] = act.s.answer(line["step"])
    except KeyError:
        out["answer"] = None
    return out


if __name__ == "__main__":
    sys.exit(main())
