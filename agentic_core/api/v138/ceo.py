from agentic_core.organism.host_observation import MEMORY_UNIT   # W765 (FU-1133)
from fastapi import APIRouter, HTTPException, Depends, Request
from agentic_core.interop.agui.adapter import respond as agui_respond   # W3313 (G21): the one adapter call
from fastapi.responses import StreamingResponse
import json
import asyncio
import os
import logging
from typing import Dict, Any, List, Optional
from agentic_core.store_paths import DATA_DIR
from pydantic import BaseModel
from agentic_core.ai.ceo.memory_v01 import meeting_log   # W1196 - the avatar and upload memory is retired
from agentic_core.ai.native.orchestrator import orchestrator
from agentic_core.layers.ueg import ueg
from agentic_core.simulation.ese import get_ese_instance
from agentic_core.biomimicry.geospheric.drad import get_drad_instance
from agentic_core.reactor.religion.qep_flagship import qep_flagship_service
from agentic_core.ai.ceo.autonomy_pipelines import autonomy_pipelines
from agentic_core.synthesis.content_production import content_pipeline
from agentic_core.governance.industry_adaptive import governance_verifier
from agentic_core.ai.improvement_engine import improvement_engine

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ceo", tags=["AI CEO"])

from agentic_core.ai.gateway import gateway
from agentic_core.auth.core import get_current_user, request_owner_id
from agentic_core.auth.core import auth_enabled as _auth_on1713, user_can_access as _may1713   # W1713 (FU-1968)
import contextvars as _cv1713
#  W1713 (FU-1968) - whose meeting the chat calls, and on which scope, for the call it makes (a context variable, so
#  two chats at once each post their own); call_meeting reads it when it is not passed the two itself
_MEETING_FOR1713 = _cv1713.ContextVar("w1713_meeting_for", default=(None, None))
from agentic_core.api._ai_provenance import (failed_call_evidence as _failed_call_evidence, reply_evidence as _reply_evidence)   # W727

class ChatRequest(BaseModel):
    message: str
    context: Optional[List[Dict[str, Any]]] = []   # W451 refuter F1: the page's messages carry provenance fields
    scope: str = "workstation"   # W451 — the Board/plan scope the CEO answers for (a vsb_id, or the platform)

class ToolRegistry:
    def __init__(self):
        self.tools = {
            "get_system_vitals": self.get_system_vitals,
            "deploy_agent": self.deploy_agent,
            "check_gaas_compliance": self.check_gaas_compliance,
            "call_meeting": self.call_meeting,
            "discover_tools": self.discover_tools,
            "run_qep_simulation": self.run_qep_simulation,
            "check_qep_fabric_health": self.check_qep_fabric_health,
            "qep_tajwid_coach": self.qep_tajwid_coach,
            "qep_memorization": self.qep_memorization,
            "qep_competitions": self.qep_competitions,
            "qep_ar_vr_immersion": self.qep_ar_vr_immersion,
            "qep_learn_teach": self.qep_learn_teach,
            "qep_community": self.qep_community,
            "qep_analytics": self.qep_analytics,
            #  W1906 review 2 (2026-12-04) - qep_certifications unregistered and removed: certifications() keeps a
            #  record of completion in the learner's own file now (religious_domain/authored_lessons/completion.py),
            #  so a tool naming any learner key was a write into another person's record; a learner asks for their
            #  own at POST /api/v1/qep/courses/{course_id}/completion-record, after their opt-in, under the hold
            "qep_billing_donations": self.qep_billing_donations,
            "qep_guidance_assistant": self.qep_guidance_assistant,
            "qep_swarm_learning": self.qep_swarm_learning,
            #  W798 (FU-1160) - orchestrate_qep_swarm and qep_offline_access unregistered and archived
            #  (_archive/agentic_core/api/v138/ceo_broken_tools.py): the first reported a swarm as active for
            #  work nothing starts, the second called a service method without the argument it requires, and no
            #  dispatch reached either
            #  W778 (FU-1126) - run_introspection / run_retrospection / run_extrospection unregistered and
            #  archived (_archive/agentic_core/api/v138/ceo_fixed_pipelines.py): each returned a fixed analysis
            #  as if a pipeline had run, and no dispatch reached them
            "generate_v10_roadmap": self.generate_v10_roadmap,
            "recursive_improve": self.recursive_improve,
            "produce_scientific_draft": self.produce_scientific_draft,
            "generate_manim_animation": self.generate_manim_animation,
            "render_quarto_lesson": self.render_quarto_lesson,
            "verify_governance_compliance": self.verify_governance_compliance
        }

    async def run_qep_simulation(self, num_agents: int = 100, steps: int = 50):
        """v0.8: Run Evolutionary Simulation Engine (ESE) for Religion Domain."""
        ese = get_ese_instance(num_agents)
        return await ese.run_simulation(steps)

    #  W754 (FU-617, Owner ruling 2026-11-06) - optimize_qep_resources is REMOVED and agentic_core/optimization/aro.py is ARCHIVED (_archive/, reversibly)
    #  Measured first: no route, page or chat path called the tool (the chat calls only get_system_vitals
    #  and call_meeting), and nothing read its 'allocation'. Its objective was linear, so the answer was always
    #  "everything on the largest demand", and two of its four demands were typed constants. An allocator that
    #  allocates nothing is not kept as a capability.

    async def check_qep_fabric_health(self):
        """v0.8: Check Dynamic Reactive Adaptive Fabric (DRAD) health."""
        drad = get_drad_instance()
        return drad.get_fabric_health()

    async def qep_tajwid_coach(self, reference: str):
        """v0.9: AI Tajwīd Coach."""
        return await qep_flagship_service.tajwid_coach(b"", reference)

    async def qep_memorization(self, user_id: str, reference: str):
        """v0.9: Memorization Suite."""
        return await qep_flagship_service.memorization_suite(user_id, reference)

    async def qep_competitions(self):
        """v0.9: Gamified Competitions."""
        return await qep_flagship_service.gamified_competition()

    async def qep_ar_vr_immersion(self, mode: str = "VR"):
        """v0.9: Interactive AI/AR with VC/VR."""
        return await qep_flagship_service.ar_vr_immersion(mode)

    async def qep_learn_teach(self, role: str = "Learner"):
        """v0.9: Learn-Teach Modules."""
        return await qep_flagship_service.learn_teach_module(role)

    async def qep_community(self):
        """v0.9: Social Media & Community."""
        return await qep_flagship_service.community_features()

    async def qep_analytics(self, user_id: str):
        """v0.9: Analytics, Ratings & Reports."""
        return await qep_flagship_service.analytics_reports(user_id)

    async def qep_billing_donations(self):
        """v0.9: Secure Billing & Donations."""
        return await qep_flagship_service.secure_billing_donations()

    async def qep_guidance_assistant(self, query: str):
        """v0.9: AI Agents & Guidance Assistant."""
        return await qep_flagship_service.ai_guidance_assistant(query)

    async def qep_swarm_learning(self):
        """v0.9: Swarm Intelligence for Group Learning."""
        return await qep_flagship_service.swarm_intelligence_learning()

    async def generate_v10_roadmap(self):
        """v0.9: Generate the v1.0 Global Launch Roadmap."""
        return {"roadmap_path": autonomy_pipelines.generate_v10_roadmap()}

    async def recursive_improve(self):
        """v1.0: Start recursive self-improvement loop."""
        asyncio.create_task(improvement_engine.start_optimization_loop())
        return {"status": "EVOLUTION_LOOP_STARTED"}

    async def produce_scientific_draft(self, topic: str, data: str):
        """v1.0: Generate scientific IMRaD manuscript."""
        return {"draft": content_pipeline.produce_scientific_draft(topic, data)}

    async def generate_manim_animation(self, script: str):
        """v1.0: Generate mathematical Manim animation."""
        return content_pipeline.generate_manim_animation(script)

    async def render_quarto_lesson(self, lesson_id: str, format: str = "pdf"):
        """v1.0: Render single-source Quarto document."""
        return content_pipeline.render_quarto_lesson(lesson_id, format)

    async def verify_governance_compliance(self, profile: str, tags: List[str]):
        """v1.0: Run VGA runtime verifier."""
        valid = governance_verifier.verify_action(profile, tags)
        return {"compliant": valid, "profile": profile}

    async def discover_tools(self):
        """v0.1: Tool Discovery logic."""
        available = list(self.tools.keys())
        return {"available_tools": available, "message": "New tools can be registered in the ToolRegistry class."}

    async def call_meeting(self, agenda: str, domains: Optional[List[Any]] = None,
                           owner_id: Optional[str] = None, scope: Optional[str] = None):
        """Deliberate for real, or record nothing.

        W1713 (FU-1968) - every entry it posts carries the owner who called the meeting and the scope of the chat
        that called it, so the record is read back per person and per scope (memory_v01.MeetingLog). The chat names
        both through _MEETING_FOR1713 when it does not pass them.

        W404 - this looped six officer titles and wrote
            "Synthesized position on {agenda} from {agent} perspective."   stance APPROVE
        into the meeting record for every one of them, then reported MEETING_COMPLETE. No officer
        deliberated; the "argument" was a template with the agenda echoed back, and every officer
        always approved. Those rows were then served as genuine governance record by
        GET /api/v138/ceo/meeting/log and rendered as minutes.

        This got worse in W400, not better: the meeting log used to be a broken stub that silently
        discarded everything posted to it, so the fabricated positions went nowhere. Making the log
        real meant they would have started persisting convincingly. Fixing one honesty defect
        exposed another it had been hiding.

        Each officer now states a REAL position from the native fabric, grounded in the agenda, and
        its own stance is taken from what it said. If the fabric cannot answer, nothing is written -
        an empty record is honest, a unanimous invented approval is not.
        """
        agents = ["CEvO", "CGO", "CPEO", "CBO", "CoS", "CEnvO"]
        if owner_id is None and scope is None:
            owner_id, scope = _MEETING_FOR1713.get()      # W1713 - as the chat that called it named them
        #  W1239 - what the meeting's calls declare, read once from the agenda every one of them carries: nothing, when
        #  it names religious content (the Owner's ruling 4 of 2026-11-27), else _CEO_DATA_CLASS
        #  W1241's second review - and from the domains it is given: the chat passes the domain of the entity whose
        #  scope it answers for, as its own call reads it, so a meeting called from the chat of a religion, care or
        #  education entity (or one whose record could not be read) declares nothing, as that chat's own call does.
        #  The meeting hands its officers the agenda and no record.
        _class1239 = _ceo_call_class(list(domains or []), agenda)
        posted, failed, floor_served, refused = [], [], [], []
        from agentic_core.ai import gateway as _w2909_gateway
        for agent in agents:
            prompt = (f"You are the {agent} of an AI C-Suite. State your position on this agenda "
                      "in at most two sentences, then end with exactly one word on its own line: "
                      "APPROVE, OBJECT or ABSTAIN." + chr(10) + chr(10)
                      + f"Agenda: {agenda}")
            try:
                #  W2909 - each officer's call goes through the gate: one the gate refused, or whose reply it could
                #  not check, is minuted as nothing (never a position, never a stance) and named in officers_refused
                res = await _w2909_gateway.governed("complete", f"csuite:{agent}", prompt, timeout=90,
                                                    user_text=(agenda or None),   # W651 (FU-675)
                                                    data_class=_class1239["data_class"])   # W1239 - what it carries
                text = (res or {}).get("output", "").strip()
            except Exception:
                res, text = None, ""
            if (res or {}).get("refused") or (res or {}).get("trusted") is False:
                refused.append(agent)
                continue
            if not text:
                failed.append(agent)
                continue
            # W475 (ledger v4 R3.0) — a stance is the reply's LAST line, and only a model takes one: the floor
            # echoes the instruction sentence ('… APPROVE, OBJECT or ABSTAIN'), which used to be minuted as a position.
            _served = (res or {}).get("served_by") or "native"
            _last = ([ln.strip() for ln in text.splitlines() if ln.strip()] or [""])[-1].upper()
            _named = set(__import__("re").findall(r"\b(APPROVE|OBJECT|ABSTAIN)\b", _last))
            stance = _named.pop() if len(_named) == 1 else ""   # 'I APPROVE.', '**APPROVE**', 'OBJECT!'; the echo names three
            if _served == "native":
                floor_served.append(agent)
                meeting_log.post_argument(agent, f"[floor-served — no position taken] {text[:520]}",
                                          "NO POSITION (floor-served)", served_by=_served,
                                          owner_id=owner_id, scope=scope)      # W1713 (FU-1968)
                continue
            meeting_log.post_argument(agent, text[:600], stance, served_by=_served,
                                      owner_id=owner_id, scope=scope)          # W1713 (FU-1968)
            posted.append(agent)
        return {
            "status": "MEETING_COMPLETE" if posted else "NO_POSITIONS_RECORDED",
            "agenda": agenda,
            "officers_deliberated": posted,
            "officers_floor_served": floor_served,      # W475 — recorded as no position, never as a stance
            "officers_unavailable": failed,
            #  W2909 - the officers whose call the policy gate refused or could not check: nothing was minuted for them
            "officers_refused": refused,
            "log_updated": bool(posted or floor_served),   # (refutation) floor rows are written too
            "note": ("A position is taken only from a model's reply (its last line). A floor-served reply is minuted "
                     "as 'NO POSITION (floor-served)'; nothing is written for an officer whose reply could not be "
                     "obtained."),
        }
    async def get_system_vitals(self):
        """Real host vitals from psutil.

        W404 - this returned {"status": "OPTIMAL", "cpu_load": "12%", "memory_usage": "4.2GB",
        "latency": "18ms"} as literals. Those are measurements by every convention of their names,
        and the chat path injects this dict into the AI CEO's answer whenever the user asks about
        vitals - so the CEO narrated invented numbers back to the Owner as its own observation of
        the running system. psutil was already used for real in api/csuite.py, so the instrument was
        there the whole time.

        latency is NOT reported: nothing measures it, and a plausible millisecond figure is exactly
        the kind of value that reads as measured. Absent beats invented.
        """
        #  W746 - the one host observation: no 0.1 s sleep per call (at most one, while no reading exists), a
        #  stated window, None (never 0) for a figure that could not be read, and the scope named - these are
        #  the MACHINE's figures
        from agentic_core.organism.host_observation import observe as _observe_host
        _h = _observe_host()["host"]
        _cpu, _used, _pct = _h["cpu_percent"], _h["memory_used_bytes"], _h["memory_percent"]
        return {
            "cpu_load_percent": None if _cpu is None else round(_cpu, 1),
            #  W765 (FU-1133) - decimal gigabytes (10^9 bytes), as the CTO route reports; it was binary GiB here
            "memory_used_gb": None if _used is None else round(_used / 1e9, 2),
            "memory_unit": MEMORY_UNIT,
            "memory_percent": None if _pct is None else round(_pct, 1),
            "cpu_window_seconds": _h["cpu_window_seconds"],
            "scope": "the host machine - every program on it, not this platform alone",
            "latency_ms": None,
            "measured_by": "psutil",
            "note": "latency is not measured on this host, so none is reported.",
        }

    async def deploy_agent(self, agent_type: str):
        """Nothing here deploys anything.

        W404 - this returned {"status": "DEPLOYED", "agent_id": ..., "node": "L11-ORBITAL-01"} for
        any input. No deployment occurs, no such node exists, and the AI CEO reported the result to
        the Owner as a completed action.
        """
        return {
            "status": "NOT_IMPLEMENTED",
            "agent_type": agent_type,
            "detail": ("Agent deployment is not implemented on this deployment. Nothing was "
                       "deployed, so nothing is reported as deployed."),
        }

    async def check_gaas_compliance(self, action: str):
        """Run the REAL §11 compliance screen instead of asserting a pass.

        W404 - this returned {"compliant": True, "score": 0.99, "justification": "Action aligns with
        Article 1127 (Autonomous Evolution)."} unconditionally. A compliance verdict with a score and
        a cited article, produced by no check, narrated to the Owner by the AI CEO. The real screen
        (api/compliance.screen_compliance) already gates every delivery elsewhere.
        """
        try:
            from agentic_core.api.compliance import screen_compliance
            verdict = screen_compliance(action)
            return {"compliant": verdict.get("compliant"),
                    "overall": verdict.get("overall"),
                    "verdicts": verdict.get("verdicts"),
                    "screened_by": "agentic_core.api.compliance.screen_compliance"}
        except Exception as exc:
            return {"compliant": None,
                    "detail": "The compliance screen could not run, so no verdict is given: "
                              + str(exc)[:160]}
    async def call_tool(self, tool_name: str, **kwargs):
        """v0.6: Tool execution with logging and feedback loops."""
        if tool_name in self.tools:
            from agentic_core.ai import persons_mark as _pm181
            with _pm181.not_carried():                  # OWNER RULING 2026-12-27 - a tool carries nobody's tick
                result = await self.tools[tool_name](**kwargs)
            # v0.6: Autonomous Feedback Loop
            ueg.log_event("CEO", "ToolRegistry", "TOOL_EXECUTED", {"tool": tool_name, "success": "error" not in result})
            return result

        if tool_name == "domain_weaver":
             from agentic_core.ai import persons_mark as _pm181
             from agentic_core.reactor.domains.weaver import domain_weaver
             with _pm181.not_carried():
                 return await domain_weaver.synthesize(kwargs.get("query", ""), kwargs.get("domains", ["science", "law"]))
        return {"error": f"Tool {tool_name} not found."}

tool_registry = ToolRegistry()

#  §17.3 (W574, M1 R3.2) — SECTIONS WHOSE GROUNDING COUNT IS ZERO. The answer may describe, advise
#  or reason about anything; what it may not do is print a section of ITEMS under a heading the
#  grounding says is empty, because a reader cannot tell a recited directive from an invented one.
#  Keyed on the grounding FACTS, so a section is only policed when the count for it is actually 0 —
#  this never fires on a scope that has directives.
#  W593 (P2.20 a.iii) — `objectives` joins it. R3.0: `facts` already carries that count, so the "business
#  plan for this scope" heading was checkable and unchecked. "living plan" is deliberately NOT keyed: its
#  only fact is `plan_score`, the canon's PILLAR SCORE, which is not a count of plan content — keying a
#  section on a number that does not measure it would produce a verdict rather than withhold one.
_GROUNDED_SECTIONS = {"directives": "board directives",
                      "objectives": "business plan for this scope"}


def _cited(answer: str, facts: dict) -> dict:
    """W627 (FU-526) - the facts as they leave the server, with what the answer CITES measured, not assumed.

    The chip read "grounded in 1 directive · 1 objective" on an answer that named neither: the counts were of
    what was HANDED IN, emitted whether or not the answer used it. A record counts as cited when its text (a
    directive's first 40 characters, an objective's title) appears in the answer, case-insensitively. That is a
    presence test, not a judgement of whether the answer used it well."""
    low = (answer or "").lower()
    out = {k: v for k, v in facts.items() if not k.startswith("_")}
    dirs = [t for t in facts.get("_directive_texts") or [] if t.strip()]
    objs = [t for t in facts.get("_objective_titles") or [] if t.strip()]
    #  W635 (FU-580) - the engine's own banner and framing lines are not the directive: stripped before the test,
    #  or every floor answer 'names' every floor directive by repeating the same banner
    def _own(t: str) -> str:
        return " ".join(l for l in t.splitlines() if l.strip() and not l.strip().startswith(("_[", "_Acting as", "_Role the prompt asked for", "_Composed for", "#"))).strip()
    dirs = [_own(t) for t in dirs if _own(t)]
    cd = sum(1 for t in dirs if t[:40].lower() in low)
    co = sum(1 for t in objs if t.strip().lower() in low)
    out["cited"] = {"directives": cd, "objectives": co}
    out["cited_basis"] = (f"handed {facts.get('directives') or 0} directive(s) and {facts.get('objectives') or 0} "
                          f"objective(s); the answer names {cd} and {co} of them. A record handed in and not "
                          f"named was not answered from"
                          + (f"; {facts['withheld']}" if facts.get("withheld") else ""))
    return out


def _floor_recital(facts: dict, notice: bool = False) -> str:
    """W801 (FU-982, ledger v17 R3[9]) - ON THE FLOOR, THE HANDED RECORDS ARE RECITED AS STORED.

    The AI CEO is handed the Board's latest directives and the plan's objectives, and the floor's reply framed
    the question and named none of them, so a reader learned nothing the CEO had been given. On the floor the
    stream now ends with the latest directive and the objective titles quoted as stored. It is a recital, not an
    answer, and is counted apart from what the reply itself cited. Empty when nothing was handed."""
    #  the Owner's instruction as typed, where the record holds one; the composed directive otherwise. Each is
    #  flattened to one line, so a stored text with line breaks cannot break the list it is quoted in.
    _said = [" ".join(str(t).split()) for t in facts.get("_instruction_texts") or [] if str(t).strip()]
    dirs = _said or [" ".join(str(t).split()) for t in facts.get("_directive_texts") or [] if str(t).strip()]
    objs = [" ".join(str(t).split()) for t in facts.get("_objective_titles") or [] if str(t).strip()]
    _plan1240 = facts.get("_plan_items")          # W1240 - the plan's open items, or why they are unavailable
    if not dirs and not objs and not _plan1240:
        return ""
    #  W1239 - with no model up, the reply above is the fixed notice and not the floor's frame, and the line says so
    lines = ["", "", "## What the CEO was handed (quoted as stored, not answered from)",
             ("No model answered: the reply above is a fixed notice, so nothing in it was reasoned from these records."
              if notice else
              "The structured floor served the reply above, so nothing in it was reasoned from these records.")]
    if dirs:
        lines.append(f'- Latest Board instruction: "{dirs[0]}"')
    if objs:
        lines.append("- Objectives in the plan: " + "; ".join(objs))
    if _plan1240:
        lines += ["", f"### {PLAN_ITEMS_HEADING}"] + _plan_item_lines(_plan1240)
    return "\n".join(lines) + "\n"


#  W1240 - THE PLAN'S OPEN ITEMS, AS ITS READER GIVES THEM. plan_followups.plan_now is the reader GET /api/v1/plan/
#  followups uses; it is run over the register (about 3 MB) and the delivery plan, so its answer is kept until either
#  file's modification time or size changes. Nothing is ranked or composed here: the next unheld build item and the
#  first open items are taken in the plan's own order, with the slot, title and hold the reader gives each.
_PLAN_ITEMS_SHOWN = 5
_PLAN_ITEMS_CACHE: Dict[str, Any] = {"key": None, "value": None}
PLAN_ITEMS_HEADING = "Plan's open items, quoted as stored, in the plan's own order"


def _plan_open_items() -> Dict[str, Any]:
    """W1240 - {available: True, next_unheld, open_items, open_total, basis}, or {available: False, reason}.

    next_unheld is plan_now's next_unheld (the first open build item no hold keeps open), as {slot, title}; open_items
    are the first _PLAN_ITEMS_SHOWN of plan_now's open_items, each {slot, title, held_until} (held_until only while the
    item it names is open). A missing file or an unreadable plan is said as unavailable, never as an empty list."""
    from agentic_core import plan_followups as _fu
    try:
        _key = tuple((str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in (_fu.REGISTER, _fu.PROMPT))
    except OSError as exc:
        _name = os.path.basename(str(exc.filename or "")) or "a plan document"
        return {"available": False,
                "reason": (f"{_name} is not in this server's files" if isinstance(exc, FileNotFoundError) else
                           f"{_name} could not be read ({exc.strerror or type(exc).__name__})")}
    if _PLAN_ITEMS_CACHE["key"] == _key:
        return _PLAN_ITEMS_CACHE["value"]
    try:
        _now = _fu.plan_now(_fu.load(_fu.REGISTER), _fu.read_doc(_fu.PROMPT))
    except Exception as exc:                                  # noqa: BLE001 - said as unavailable, with why
        _value: Dict[str, Any] = {"available": False,
                                  "reason": f"the plan could not be read ({type(exc).__name__}: {str(exc)[:120]})"}
    else:
        if not _now.get("readable"):
            _value = {"available": False, "reason": "the delivery plan holds no item its reader can read"}
        else:
            _nu = _now.get("next_unheld")
            _value = {"available": True,
                      "next_unheld": {"slot": _nu["slot"], "title": _nu["title"]} if _nu else None,
                      "open_items": [{"slot": o["slot"], "title": o["title"],
                                      "held_until": o["held_until"] if o.get("held") else None}
                                     for o in (_now.get("open_items") or [])[:_PLAN_ITEMS_SHOWN]],
                      "open_total": len(_now.get("open_items") or []),
                      "basis": ("read with plan_followups.plan_now from docs/FOLLOWUPS.json and "
                                "docs/FABLE_DELIVERY_PROMPT.md, in the plan's own order; each title as that reader "
                                "gives it (the item's line without a leading bracketed note, to its first sentence, "
                                "at most 110 characters); nothing is ranked")}
    _PLAN_ITEMS_CACHE.update(key=_key, value=_value)
    return _value


def _plan_item_lines(plan: Dict[str, Any]) -> List[str]:
    """W1240 - the plan's items as "- " lines, quoted as stored: the next unheld build item, then the first open items."""
    if not plan.get("available"):
        return [f"- unavailable: {plan.get('reason')}"]
    def _q(it):
        _t = " ".join(str(it.get("title") or "").split())
        return f'{it["slot"]} "{_t}"' if _t else f"{it['slot']} (its line names no title)"
    out = [f"- next unheld build item: {_q(plan['next_unheld'])}" if plan.get("next_unheld") else
           "- next unheld build item: none (every open build item is held, or none is open)"]
    _shown = plan.get("open_items") or []
    out.append(f"- the first {len(_shown)} of {plan.get('open_total', len(_shown))} open items:")
    for it in _shown:
        out.append(f"- {_q(it)}" + (f" (held until {it['held_until']})" if it.get("held_until") else ""))
    #  G181 - these are the build plan's own lines, from the tree; the ordinary-words rule reads past them. The Board's
    #  directives, the business plan and the question are typed by people and are read whole.
    from agentic_core.ai import placed_text
    placed_text.plan_lines_are_ours(out)
    return out


def _plan_items_recited(plan: Optional[Dict[str, Any]]) -> Optional[int]:
    """W1240 - how many distinct plan items the lines quote; None when the plan was unavailable."""
    if not plan or not plan.get("available"):
        return None
    _slots = {it["slot"] for it in plan.get("open_items") or []}
    if plan.get("next_unheld"):
        _slots.add(plan["next_unheld"]["slot"])
    return len(_slots)


#  W1239 - whether the chat asks for an external model: the stream_meta call passes this value, and
#  _model_for_this_call reads it, so the two cannot disagree. The switch (AI_ALLOW_EXTERNAL) is read, never set.
#  W1241 - IT ASKS (OWNER RULING 2026-11-22: an external small model, with the Owner's own key and a spend cap set at
#  the provider). It changes nothing until the Owner acts: the switch is off by default, and no provider's key is set
#  by this repository. What the call carries is declared below (_CEO_DATA_CLASS, W1239).
#  OWNER RULING 2026-12-27 - and only for a message the person ticked as OK to send (_unticked181, below).
_CEO_PREFERS_EXTERNAL = True
#  W1239 - WHAT THE CHAT'S CALLS CARRY, DECLARED: the question typed (or the meeting's agenda), with the platform's
#  instructions and records composed around it, which is person_entered (agentic_core/ai/data_class.py), a class that
#  is not barred. A call that declares no class is never sent out (W899). A call that carries what stays on the
#  platform declares nothing (_ceo_call_class, below).
_CEO_DATA_CLASS = "person_entered"
#  W1239 - WHAT STAYS ON THE PLATFORM, WHATEVER THE CHAT WOULD DECLARE. The Owner's ruling 4 of 2026-11-27: religion
#  and care stay on the floor even with the external switch on, and children's education stays on the floor. What the
#  chat hands a model can carry either: a Board directive records the domain it was deliberated in, and the platform's
#  own scope is handed the latest directives of every entity; an entity's scope is handed that entity's plan; the
#  question, the meeting's agenda and the C-Suite's debate are free text. So a call declares _CEO_DATA_CLASS only when
#  no record it carries is of a domain kept here and the religious-content screen flags nothing it sends; otherwise it
#  declares nothing, and a call that declares nothing is never sent out (agentic_core/ai/data_class.py). Care is kept
#  by its domain, and W1682 - (FU-1947) since this round a record's domain is read by the one rule (by its whole name
#  or its own words) and the rule's children's-stage and care-and-health screens read what a call carries too
#  (_ceo_call_class). A screen can flag, never clear.
#  W1508 - the table is the one per-domain rule's view (ai/data_class.kept_in_domains): the chat carries no person's
#  confirmation, so education is kept in with religion and care
from agentic_core.ai import data_class as _dc1508
_CEO_KEPT_IN_DOMAINS = _dc1508.kept_in_domains()


def _scope_domain(scope: str) -> Optional[str]:
    """W1239 - the domain of the entity whose scope the chat answers for: "" for the platform's own scope, and None
    when the entity's record could not be read, which keeps the call on the platform."""
    if scope == "workstation":
        return ""
    try:
        from agentic_core.api.vsb import _load_vsb
        return str((_load_vsb(scope) or {}).get("domain") or "")
    except Exception:                              # noqa: BLE001 - not read is not known to be clear
        return None


def _ceo_call_class(domains: List[Any], *texts: Any) -> Dict[str, Any]:
    """W1239 - what one call declares: {"data_class", "kept", "basis"}. data_class is _CEO_DATA_CLASS, or None when the
    call carries what stays on the platform; kept is then why, in plain words for the reader (None otherwise); basis
    is the record's sentence either way.

    domains are those of the records the call carries (each handed-in directive's, and its scope's entity's; None for
    one that could not be read). texts are what it sends. The screen is the religious-content screen
    (subject_screen.screen_religious_content) where the tree holds it, else the curriculum screen (screen_subject); a
    screen that raises keeps the call on the platform."""
    def _kept(why: str) -> Dict[str, Any]:
        return {"data_class": None, "kept": why,
                "basis": f"nothing is declared, so no external provider is sent this call: {why}"}
    if any(d is None for d in domains):
        return _kept("the domain of a record it carries could not be read, so it is kept on the platform")
    #  W1682 - (FU-1947) a record's domain is read by the one rule (kept_in): by its whole name or its own words, so a
    #  record of "elderly care" or "religious studies" is kept as one of "care" or "religion" is
    _in = sorted({str(d).strip().lower() for d in domains if _dc1508.kept_in(d)})
    if _in:
        return _kept(f"it carries records of the {' and '.join(_in)} domain{'s' if len(_in) > 1 else ''}, and "
                     + "; ".join(dict.fromkeys(_dc1508.kept_in(d) for d in _in)))
    try:
        from agentic_core.religious_domain import subject_screen as _ss
        _scr = (getattr(_ss, "screen_religious_content", None) or _ss.screen_subject)(*texts)
    except Exception as exc:                       # noqa: BLE001 - a screen that could not run keeps the call in
        return _kept(f"the religious-content screen could not be run ({type(exc).__name__}), so it is kept on the "
                     "platform")
    if _scr.get("flagged"):
        _named = ", ".join(list(_scr.get("matched") or [])[:3]) or "Arabic-script text"
        return _kept(f"what it carries names religious content ({_named}), and religious content is not sent "
                     "outside the platform")
    #  W1682 - (FU-1947) AND THE ONE RULE'S OTHER SCREENS (data_class.domain_class): a child or a children's stage of
    #  education, and care or health material, named in what the call carries or in a record's domain ("healthcare").
    #  The chat declared person_entered over what the religious-content screen alone had read
    _rule1682 = _dc1508.domain_class(_CEO_DATA_CLASS, None, *texts, *[str(d) for d in domains if d])
    if _rule1682["data_class"] is None:
        _w1682 = str(_rule1682.get("kept_in") or "the one rule keeps what it carries on the platform").split(": ", 1)[-1]
        return _kept(_w1682.replace(". It was served on the platform; nothing was refused", "").replace(
            "what it sends ", "what it carries ", 1))
    return {"data_class": _CEO_DATA_CLASS, "kept": None,
            "basis": (f"declared {_CEO_DATA_CLASS}: no record it carries is of a domain kept on the platform, and the "
                      "one rule's screens (religious content, a child or a children's stage of education, care and "
                      "health material) flagged nothing it sends, which is not a finding that it holds none of them: a "
                      "screen can flag, never clear")}


def _ceo_stays(now: Dict[str, Any], prof: Optional[str], minutes: Any, domains: List[Any], text: str) -> tuple:
    """(what this call declares, why it stays where only the minutes keep it, else None). NOW is the class of all the call
    carries. The minutes are handed only while no external model is counted, so with the switch on they are not there: the
    rest is read again without them. A reason found there holds in both states, and is the one given."""
    def _with_profile(c):
        #  W1682 - (FU-1941) the saved profile the gateway puts before this prompt is read by the same rule
        return {"data_class": None, "kept": prof,
                "basis": f"nothing is declared, so no external provider is sent this call: {prof}"} \
            if prof and c["data_class"] is not None else c
    if now["data_class"] is not None or not minutes or str(minutes) not in text:
        return _with_profile(now), None
    rest = _with_profile(_ceo_call_class(domains, text.replace(str(minutes), "")))
    return (rest, None) if rest["data_class"] is None else (now, now["kept"])


def _model_for_this_call() -> dict:
    """W1239 - whether a model can answer this chat, read before the call with the helpers the gateway's rules rest on.

    A local model is up when the local runtime answers with a model pulled (model_resource.ollama_up and local_models,
    both off under AI_DISABLE_LOCAL) and its breaker is closed. An external model is counted for this call only when
    the switch is on (model_resource.external_allowed), this chat asks for one (_CEO_PREFERS_EXTERNAL) and a
    provider's key is set. This decides only whether the stream holds its tokens: what is tried is the gateway's to
    decide, and a model's reply is shown whole whenever one served, so a race, or a rule that sends the call out
    without its asking, shows the reply late, never loses it. The basis says each fact, not a cause. The switch is
    read here and never set."""
    from agentic_core.ai.native import model_resource as _mr
    from agentic_core.organism.self_healing import self_healer as _sh
    _disabled = os.getenv("AI_DISABLE_LOCAL", "").lower() in ("1", "true", "yes")
    _up = bool(_mr.ollama_up())
    _listed = _mr.local_models() if _up else []
    _open = bool(_sh.is_open("ollama"))
    local = _up and bool(_listed) and not _open
    _switch = bool(_mr.external_allowed())
    _keyed = bool(getattr(gateway, "anthropic_key", None) or getattr(gateway, "openai_key", None))
    external = _switch and _CEO_PREFERS_EXTERNAL and _keyed
    if _disabled:
        _lw = "the local model is turned off on this server (AI_DISABLE_LOCAL)"
    elif not _up:
        _lw = "no local model answered: the local runtime is not reachable here, or holds no model"
    elif not _listed:
        _lw = "the local runtime lists no model"
    elif _open:
        _lw = "the local model's breaker is open after failed calls"
    else:
        _lw = f"the local runtime lists {len(_listed)} model(s)"
    _ew = ("the external-AI switch is off" if not _switch else
           "the external-AI switch is on; "
           + ("this chat asks for an external model" if _CEO_PREFERS_EXTERNAL else
              "this chat does not ask for an external model")
           + ("; a provider's key is set" if _keyed else "; no provider's key is set"))
    return {"local": local, "external": bool(external), "basis": f"{_lw}; {_ew}"}


def _no_model_notice(facts: dict, recited: bool, kept: Optional[str] = None, slow: bool = False,
                     unticked: Optional[str] = None, minutes: Optional[str] = None) -> str:
    """W1239 - WHAT THE CHAT SAYS WHEN NO MODEL CAN ANSWER: a fixed notice in plain words, in place of the structured
    floor's frame. On a server with no model the floor filled "## Assessment / ## Priorities / ## Next actions" with
    the request's most frequent words and said "WITHHELD — no domain was declared": a frame that answered nothing that
    was asked. The notice says no model is connected, so this is not an answer; what the CEO holds from its records;
    and how a model is added, which is the Owner's decision either way. When the message carried what stays on the
    platform (kept, from _ceo_call_class), it says no model here can answer this message, since an external model may
    be connected and is not sent it, and it ends with why the message stays. minutes: why it stays where only the minutes of
    earlier meetings keep it. They are read with no message that may go out, so the notice says what holds now and what would
    hold with the switch on (_ceo_stays)."""
    d, o = int(facts.get("directives") or 0), int(facts.get("objectives") or 0)
    unread = [str(u) for u in facts.get("_unread") or []]
    if unread:
        held = (f"they could not all be read here ({' and '.join(unread)} could not be read), so what it holds is "
                f"not known in full")
    elif facts.get("withheld"):
        held = ("not the platform's own plan or the Owner's directives, instructions and decisions, which are for the Owner "
                "and administrators; a chat about your own entity is handed that entity's")
    elif d or o:
        held = (f"{d} Board directive{'' if d == 1 else 's'} and {o} business-plan objective{'' if o == 1 else 's'} "
                f"for this scope" + ("; what it was handed is quoted below as stored" if recited else ""))
    elif facts.get("scope", "workstation") == "workstation":
        held = "none recorded on this server (no Board directive and no business-plan objective for this scope)"
    else:
        #  an entity's scope is handed only that entity's records, so its none is the scope's, not the server's
        held = "none recorded for this entity's scope (no Board directive and no business-plan objective)"
    #  W2708 (an adviser demo's laptop dry run) - a local model that was there but did not answer in time is said as that,
    #  never as "no AI model is connected"
    said = (("No AI model on this server can answer this message, so this is not an answer to your question.\n\n"
             if kept or unticked else
             "The local AI model on this server did not answer in time (it is busy or slow here), so this is not an "
             "answer to your question.\n\n" if slow else
             "No AI model is connected on this server, so this is not an answer to your question.\n\n")
            + f"What the CEO holds from its records: {held}.\n\n"
            "A model can be added in one of two ways, and each is the Owner's decision: a local model, run on a "
            "machine large enough to hold one, or an external model, used with the Owner's own key and the "
            "external-AI switch turned on. The Owner has chosen the second (2026-11-22): this chat asks for an "
            "external model, and the gateway tries one once the Owner's key is set and the Owner turns the switch "
            "on.\n")
    #  W1239 - a message that carries what stays on the platform says so, whatever the switch says (ruling 4)
    return said + (f"\nThis message stays on the platform whatever the external-AI switch says, so no external "
                   f"model is sent it: {kept}.\n" if kept else
                   f"\nThis message stays on the platform now: the minutes of earlier C-Suite meetings are read with it, and "
                   f"{minutes}. No minutes are read with a message that may go to an external model: with the external-AI "
                   "switch on and the Owner's key set, this message could be sent to one without them, if you tick it as OK "
                   "to send.\n" if minutes else
                   #  OWNER RULING 2026-12-27 - "Yes, tick each request"
                   f"\nNo external model was sent this message: {unticked}. An external model is asked only for a "
                   "message you tick as OK to send.\n" if unticked else "")


def _ungrounded_sections(answer: str, facts: dict) -> list:
    """Headings the answer filled with items while the grounding counted none. Empty when clean."""
    out = []
    lines = (answer or "").splitlines()
    for fact_key, heading in _GROUNDED_SECTIONS.items():
        if facts.get(fact_key) not in (0, None):
            continue
        inside, items = False, 0
        for raw in lines:
            line = raw.strip()
            if line.startswith("#"):
                inside = heading in line.lower().lstrip("# ").strip()
                continue
            if inside and line.startswith(("- ", "* ", "• ")):
                #  "- none recorded for this scope" is the grounding's own line, not an item
                if "none recorded" in line.lower() or "none " == line[2:7].lower():
                    continue
                items += 1
        if items:
            #  No separate `grounded` key: the basis below already states the grounded count in
            #  words, and a second copy that no surface renders is a key qualifying nothing.
            out.append({
                "section": heading, "items": items,
                "basis": (f"the answer prints {items} item(s) under \"{heading}\" while the grounding "
                          f"for this scope holds {facts.get(fact_key) or 0} — nothing here was "
                          f"recited from a record, so it must not be read as one"),
            })
    return out


def _ceo_grounding(prompt: str, scope: str, owner_id: Optional[str], debate: bool = True,
                   unowned: bool = False, user: Optional[dict] = None) -> tuple:
    """W451 (P1.3, ledger 1.3) — the AI CEO answers from the §5 chain, not from a persona: the
    Board's directives for this scope, the living plan's adherence and phases, the scope's business
    plan, and the REAL C-Suite meeting log. Returns (grounding_text, facts) — facts travel in the
    final SSE event so the page can say what the answer was grounded in."""
    facts: Dict[str, Any] = {"scope": scope, "directives": 0, "objectives": 0, "plan_score": None,
                             "debate_entries": 0}
    parts: List[str] = []
    #  WHAT IS READ INTO THE PROMPT IS WHAT THE ASKER MAY READ (G186, FU-3517; W3542, the coordinator's decision of 2026-12-27).
    #  The platform's Board and its business plan are an administrator's (words_owner.platform_records_open names the rules), on
    #  the platform's own model too, and the answer says so (business_plan.PLATFORM_KEPT). An entity's scope is opened by its own
    #  route (ceo_chat) and holds that entity's records only.
    from agentic_core.ai import words_owner as _wo186
    from agentic_core.api.business_plan import PLATFORM_KEPT as _kept181
    _asker186 = _wo186.asker(user)
    _withheld181 = scope == "workstation" and not unowned and not _wo186.platform_records_open(user)
    if _withheld181:
        facts["withheld"] = _kept181
    try:
        from agentic_core.api import board as _board
        rows = [] if _withheld181 else [
                r for r in _board._load()
                if r.get("business_plan_scope") == scope or (scope == "workstation" and r.get("kind") == "board_directive")]
        if _asker186 is not None:                # an administrator reads no customer business's row without a grant (W3104)
            from agentic_core.auth.owner_ids import listed_rows as _listed186
            rows = _listed186(_asker186, rows)
        facts["directives"] = len(rows)
        #  W627 (FU-526) - the texts handed in, kept so the answer can be MEASURED against them (popped
        #  before the facts leave the server; see _cited)
        #  W650 - THE 240 CHARACTERS ARE THE DIRECTIVE'S, NOT THE ENGINE'S FRAMING. A floor-served directive
        #  opens with the engine's banner and its role line, and the cut was taken from the raw text: most of
        #  the budget went on framing. When W650 made the role line say more, the content fell outside the
        #  cut entirely (a guard caught it). The engine's own strip removes its banner and role line first.
        def _directive_text(r) -> str:
            raw = str(r.get('chief_directive') or r.get('resolution') or r.get('instruction') or r.get('topic') or '')
            try:
                from agentic_core.ai.native.engine import _strip_carried
                raw = _strip_carried(raw).strip() or raw
            except Exception:
                pass
            return raw[:240]
        facts["_directive_texts"] = [_directive_text(r) for r in rows[-3:][::-1]]
        #  W801 (FU-982 R3[9]) - the Owner's own words, kept apart from the composed directive, for the floor's recital
        facts["_instruction_texts"] = [str(r.get("instruction") or "").strip()[:240] for r in rows[-3:][::-1]]
        #  W1239 - the domain each handed-in directive was deliberated in, read for what the call may declare
        facts["_domains"] = [str(r.get("domain") or "") for r in rows[-3:]]
        if rows:
            parts.append("## Board directives (most recent first)\n" + "\n".join(
                f"- {_directive_text(r)}" for r in rows[-3:][::-1]))
        else:
            parts.append("## Board directives\n- " + (_kept181 if _withheld181 else "none recorded for this scope"))
    except Exception:
        parts.append("## Board directives\n- unavailable")
        facts["_unread"] = list(facts.get("_unread") or []) + ["the Board's directives"]   # W1239 - not "none"
    try:
        from agentic_core.api import living_plan as _lp
        # refuter F4 — get_plan is an async route; read the scorecard the plan module itself scores from
        _pillars = list(_lp._PILLARS)
        strong = [p["pillar"] for p in _pillars if p.get("status") == "strong"]
        partial = [p["pillar"] for p in _pillars if p.get("status") == "partial"]
        facts["plan_score"] = round(len(strong) / len(_pillars), 2) if _pillars else None
        parts.append("## Living plan (the canon's own scorecard)\n"
                     f"- strong: {', '.join(strong) or 'none'}\n- partial: {', '.join(partial) or 'none'}")
    except Exception:
        parts.append("## Living plan\n- unavailable")
    try:
        from agentic_core.api import business_plan as _bp
        bp = {} if _withheld181 else _bp._load(scope)
        objs = bp.get("objectives") or []
        facts["objectives"] = len(objs)
        facts["_objective_titles"] = [str(o.get("title") or "") for o in objs[:5] if isinstance(o, dict)]
        parts.append(f"## Business plan for this scope\n- {_kept181}" if _withheld181 else
                     "## Business plan for this scope\n"
                     f"- executive summary: {str(bp.get('executive_summary') or 'not set')[:300]}\n"
                     f"- mission: {str(bp.get('mission') or 'not set')[:160]}\n"
                     + ("- objectives: " + "; ".join(f"{o.get('title')} ({o.get('status')}, {o.get('progress_pct', 0)}%)"
                                                     for o in objs[:5]) if objs else "- objectives: none yet"))
    except Exception:
        parts.append("## Business plan\n- unavailable")
        facts["_unread"] = list(facts.get("_unread") or []) + ["the business plan"]        # W1239 - not "none"
    #  W1240 - the plan's open items, quoted as stored, in the plan's own order (or why they are unavailable)
    _plan1240 = _plan_open_items()
    facts["_plan_items"] = _plan1240
    facts["plan_items"] = _plan_items_recited(_plan1240)
    facts["plan_items_basis"] = _plan1240.get("basis") or f"unavailable: {_plan1240.get('reason')}"
    parts.append(f"## {PLAN_ITEMS_HEADING}\n" + "\n".join(_plan_item_lines(_plan1240)))
    #  W1241's second review - debate is False for a call that may go to an external model: the log is not handed
    #  then, and the grounding says so (generate_ceo_stream says why)
    try:
        if not debate:
            parts.append("## Recent C-Suite debate\n- not handed to a call that may go to an external model")
        else:
            #  W1713 (FU-1968) - only this scope's entries, and of them this person's (with sign-in off, the single
            #  user's: every owner); an entry with no owner only when UNOWNED (an administrator's chat)
            _own1713 = owner_id if _auth_on1713() else None
            facts["debate_entries"] = len(meeting_log.entries_for(scope, _own1713, unowned or not _auth_on1713()))
            _minuted1241 = meeting_log.get_recent_debate(scope=scope, owner_id=_own1713,
                                                          unowned=unowned or not _auth_on1713())
            parts.append("## Recent C-Suite debate (real meeting log)\n"
                         + (_minuted1241 if _minuted1241 and _minuted1241.strip() else "- none held yet"))
    except Exception:
        parts.append("## Recent C-Suite debate\n- unavailable")
    #  W593 (P2.20 a.iii) — THE GROUNDING IS CONTEXT, NOT A LIST OF SECTIONS TO WRITE. Every part above is
    #  built in "## Heading" form, and the native floor's `_sections` reads "## " headings out of its own
    #  prompt and writes a section for each: measured, the answer came back with all three grounding
    #  headings carrying ONE identical scaffold body. The prompt legitimately asks for sections at the end
    #  ("Respond with: ## Assessment …"), so the mechanism is right and the misuse is here. Converting at
    #  the JOIN rather than at the seven appends keeps it to one place, and leaves the requested sections
    #  as the only headings the resource sees.
    def _demote_embedded_headings(_text: str) -> str:
        """A stored record's own "## " headings may not become sections the floor is asked to write.

        W593 (second pass) — converting the seven labels above was the AUTHOR's half of R3.0. This is the
        DATA's half: the bodies are stored board directives, plan pillars and the meeting log, and in a
        running system those hold earlier floor compositions carrying "## Understanding" and "## Terms
        most frequent in your request". `_sections` reads "## " out of the prompt, so a stored document
        steered the floor's section list and the answer came back writing those sections too - R3.0's
        exact symptom, reached through data rather than through this function's own text. Found by the
        full suite; it cannot reproduce on an empty store, which is why the guard needed the real one.

        DEMOTED, NOT STRIPPED: the heading's text is real content from a real record, so it becomes a
        bold line - the same thing to a reader, and invisible to `_sections`.
        """
        if "## " not in _text:
            return _text
        _out = []
        for _ln in _text.split("\n"):
            _s = _ln.lstrip()
            #  W650 - A HEADING THAT FOLLOWS A LIST MARKER IS A HEADING TOO. Each directive is rendered as
            #  "- <text>", so a directive whose content STARTS with a heading arrives as "- ## Understanding".
            #  That line does not start with "#", so it was left as it was - and `_sections` matches "## "
            #  anywhere a line begins with it after optional space, not after a dash, so it was harmless there
            #  but it was neither demoted nor stripped. It is demoted like any other, the marker kept.
            _bullet = "- " if _s.startswith("- ") else ""
            _core = _s[len(_bullet):].lstrip()
            if _core.startswith("#"):
                _hashes = len(_core) - len(_core.lstrip("#"))
                _title = _core[_hashes:].strip()
                _out.append(f"{_bullet}**{_title}**" if _title else _ln)
            else:
                _out.append(_ln)
        return "\n".join(_out)

    _labelled = []
    for _p in parts:
        if _p.startswith("## "):
            _head, _, _rest = _p.partition("\n")
            _rest = _demote_embedded_headings(_rest)
            _labelled.append(f"{_head[3:].strip()}:\n{_rest}" if _rest else f"{_head[3:].strip()}:")
        else:
            _labelled.append(_demote_embedded_headings(_p))
        if debate and _p.startswith("## Recent C-Suite debate"):
            facts["_minutes"] = _labelled[-1]           # read apart by _ceo_stays: no call that may go out carries them
        #  OWNER RULING 2026-12-27 - the Board's directives are earlier requests' words: not sent outside on this
        #  person's tick (ai/persons_mark.py)
        if facts["directives"] and _p.startswith("## Board directives"):
            from agentic_core.ai import persons_mark as _pm181
            _pm181.leave_off(_labelled[-1])
    return "\n\n".join(_labelled), facts


async def generate_ceo_stream(prompt: str, scope: str, owner_id: Optional[str], admin: bool = False,
                              user: Optional[dict] = None):
    """W451 (P1.3) — the AI CEO chat on the OWNED fabric. It used to open its own client stream to a
    hard-coded local model as a space-opera persona (invented constitutional articles and debates),
    ignoring AI_DISABLE_LOCAL, the breaker, guardrails, tenant memory and provenance; registered a
    lambda 'tool' on cue and narrated it; and when the model was slow streamed a canned offline
    advisory one character at a time under a green pill (the record is in AUTONOMOUS_PROGRESS W451). Now:
    gateway.stream_meta — in-house first, breaker-gated, learning-loop recorded, tenant-scoped —
    grounded in the Board's directives, the living plan and the business plan; the final event
    names WHO served it and what it was grounded in. The floor's structured answer is an honest
    answer; it is labelled as the floor by the page."""
    # real tool context, when asked for it (measured vitals; a real per-officer meeting)
    #  W1682 - (FU-1941) THE SAVED PROFILE THE GATEWAY PUTS BEFORE THIS CHAT'S PROMPT, read by the one rule before any
    #  call of the chat is made (W1682's second review: before the meeting it may call too, whose officers' calls carry
    #  no profile, so that a chat whose profile is flagged keeps every call of it on the platform, as its notice says)
    from agentic_core.ai.user_context import load_preamble as _load_preamble1682
    _prof1682 = _dc1508.profile_kept_in(_load_preamble1682(owner_id))
    tool_output = None
    try:
        low = prompt.lower()
        if "vitals" in low:
            tool_output = await tool_registry.call_tool("get_system_vitals")
        elif "meeting" in low or "debate" in low:
            #  W1241's second review - the meeting reads the domain of the entity whose scope this chat answers for
            #  W1682 (its second review) - and a meeting called from a chat whose saved profile is flagged is kept here
            with _dc1508.kept_here(_prof1682):
                #  W1713 (FU-1968) - the meeting's entries are this person's, on this chat's scope
                from agentic_core.config import single_user_owner as _suo1713
                _tok1713 = _MEETING_FOR1713.set((owner_id if _auth_on1713() else _suo1713()["owner_id"], scope))
                try:
                    tool_output = await tool_registry.call_tool("call_meeting", agenda=prompt, domains=[_scope_domain(scope)])
                finally:
                    _MEETING_FOR1713.reset(_tok1713)
    except Exception:
        tool_output = None
    #  W1239 - whether a model can answer this chat (read here, before the grounding, since W1241's second review)
    _model1239 = _model_for_this_call()
    #  W1241's second review - NO MINUTED DEBATE ON A CALL THAT MAY GO OUT. The grounding hands the C-Suite's recent
    #  debate only while no external model can be counted for this call (the switch off, or no provider's key set).
    #  The meeting log is the platform's, one for every scope and every person, and it holds the minutes of meetings
    #  kept on the platform (one called from the chat of a religion, care or education entity, or on an agenda the
    #  screen flags), while the class below is read from this call's scope, the directives it is handed and its text.
    grounding, facts = _ceo_grounding(prompt, scope, owner_id, debate=not _model1239["external"],
                                      unowned=admin, user=user)       # W1713 - an administrator's chat, the old entries too
    full_prompt = (
        # W574 (M1 R3.7) — this said "the owner's digital-twin Chief". No twin model is trained
        # (§17.4 Mode 2 is planned, P3.4); the Chief is the Owner's standing charter and stored
        # instructions. The disclaimer had reached the payloads and the pages and stopped short of
        # the prompts, which is the second-writer class — and a prompt shapes what the answer claims.
        "You are the AI CEO of this Workstation IDBO enterprise. You report to the Board, chaired by the "
        "Chief — the Owner's standing charter and last instructions, not a trained digital twin; you "
        "direct the C-Suite, the Centres of Excellence and Build-to-Order. "
        "Answer from the grounding below and the question only — never invent directives, articles, debates "
        "or figures; where the grounding is silent, say so plainly.\n\n"
        f"{grounding}\n\n"
        #  W593 (P2.20 a.iii) — context in LABEL form, so the floor does not treat it as a section to write.
        #  `Question` is one of the engine's content labels, so labelling it also makes the floor's terms
        #  come from the USER'S QUESTION rather than from whatever text the prompt happens to carry.
        + (f"Tool output: {json.dumps(tool_output)[:1200]}\n\n" if tool_output else "")
        + f"Question: {prompt}\n\n"
        "Respond with:\n## Assessment\n## Priorities\n## Next actions"
    )
    # W574 (M1 R3.2) — THE ANSWER IS CHECKED AGAINST ITS OWN GROUNDING. The grounding handed in is
    # correct ("## Board directives\n- none recorded for this scope") and the prompt says never to
    # invent directives, yet the floor returned a "## Board directives" section carrying three
    # generic bullets while the same response reported grounding.directives = 0. An instruction in a
    # prompt is not a guarantee, so the output is MEASURED rather than trusted: a section the
    # grounding says is empty may not come back with content under it.
    _answer: list = []
    #  W1239 - WITH NO MODEL UP, THE FLOOR'S FRAME IS NOT SHOWN. Its tokens are held; when the floor served, a fixed
    #  notice is streamed in their place, and served_by stays native (the amber badge). If a model served after all
    #  (a race with the check, or a rule that sends the call out without its asking), its held reply is shown whole.
    #  With a model up nothing here changes. _model1239 is read above the grounding (W1241's second review).
    #  W1239 - WHAT THIS CALL DECLARES, read from what it carries (the Owner's ruling 4 of 2026-11-27). The name the
    #  stream_meta call passes is bound here, for this call only: the module's _CEO_DATA_CLASS when nothing it carries
    #  is kept on the platform, else None, which declares nothing, so no external provider is sent it. An external
    #  model is counted for this call only when the call may go to one.
    _class1239 = _ceo_call_class(list(facts.get("_domains") or []) + [_scope_domain(scope)], full_prompt)
    #  W1682 - (FU-1941) AND THE SAVED PROFILE THE GATEWAY PUTS BEFORE THIS PROMPT, read by the same rule (above, before
    #  the meeting): a call whose profile it flags declares nothing, so the chat holds the floor's frame and its notice
    #  says why, naming no word of the profile (the gateway keeps the call on the platform either way)
    _class1239, _minutes1239 = _ceo_stays(_class1239, _prof1682, facts.pop("_minutes", None),
                                          list(facts.get("_domains") or []) + [_scope_domain(scope)], full_prompt)
    _CEO_DATA_CLASS = _class1239["data_class"]
    #  OWNER RULING 2026-12-27 (ai/persons_mark.py) - and only when the person ticked this message: without the tick an
    #  external model is not counted for this call, and the notice says so
    from agentic_core.ai import persons_mark as _pm181
    _unticked181 = _pm181.missing() if _model1239["external"] and _CEO_DATA_CLASS is not None else None
    _may_go181 = _model1239["external"] and _CEO_DATA_CLASS is not None and _unticked181 is None
    _hold1239 = not (_model1239["local"] or _may_go181)
    _held1239: list = []
    #  W1241 - NO RECALL ON A CALL THAT MAY GO OUT (W1241's review). With recall on, the gateway puts the person's
    #  recalled interactions before the prompt (gateway._augment), and what it recalls was stored from earlier calls,
    #  a kept one's prompt among them (a call the floor served is stored as "User: <its prompt>"). The class above is
    #  read from this call's own records and text alone, so the chat recalls only while its call cannot go to an
    #  external model: the switch off, no provider's key set, or nothing declared.
    _recall1241 = not _may_go181
    try:
        async for ev in gateway.stream_meta(full_prompt, agent="ai-ceo", owner_id=owner_id, augment=_recall1241,
                                            user_text=(prompt or None),     # W640 - the question typed
                                            prefer_external=_CEO_PREFERS_EXTERNAL,    # W1239 - the one value
                                            data_class=_CEO_DATA_CLASS):              # W1239 - what it carries
            if "token" in ev:
                if _hold1239:
                    _held1239.append(str(ev["token"]))
                    continue
                _answer.append(str(ev["token"]))
                yield f"data: {json.dumps({'content': ev['token'], 'done': False})}\n\n"
            elif ev.get("done"):
                _notice1239 = _hold1239 and ev.get("served_by") == "native"
                if _hold1239 and not _notice1239 and _held1239:
                    _answer.extend(_held1239)
                    yield f"data: {json.dumps({'content': ''.join(_held1239), 'done': False})}\n\n"
                #  W801 (FU-982 R3[9]) - on the floor, what the CEO was handed, quoted as stored, after the reply
                _recital801 = _floor_recital(facts, notice=_notice1239) if ev.get("served_by") == "native" else ""
                if _notice1239:
                    import time as _t2708
                    from agentic_core.ai.native import model_resource as _mr2708
                    _said1239 = _no_model_notice(facts, recited=bool(_recital801), unticked=_unticked181,
                                                 kept=None if _minutes1239 else _class1239["kept"], minutes=_minutes1239,
                                                 slow=_mr2708.local_slow_since(_t2708.monotonic() - 120.0))   # W2708
                    _answer = [_said1239]
                    yield f"data: {json.dumps({'content': _said1239, 'done': False})}\n\n"
                if _recital801:
                    yield f"data: {json.dumps({'content': _recital801, 'done': False})}\n\n"
                _grounding801 = _cited("".join(_answer), facts)
                if _recital801:
                    _grounding801["recited"] = {"directives": 1 if (facts.get("_instruction_texts")
                                                                     or facts.get("_directive_texts")) else 0,
                                                "objectives": len([t for t in facts.get("_objective_titles") or []
                                                                   if str(t).strip()]),
                                                #  W1240 - the plan's items quoted; null when they were unavailable
                                                "plan_items": _plan_items_recited(facts.get("_plan_items"))}
                    _grounding801["recited_basis"] = ("quoted as stored after the floor's reply; a recited record "
                                                      "was not answered from, and `cited` counts only what the "
                                                      "reply itself named. The plan's open items are quoted from the "
                                                      "plan's reader in the plan's own order; none is ranked")
                yield "data: " + json.dumps({**_reply_evidence(ev.get('served_by')), 
                    "content": "", "done": True,
                    "served_by": ev.get("served_by"), "is_external": bool(ev.get("is_external")),
                    "guardrail_passed": ev.get("guardrail_passed"), "profile_applied": ev.get("profile_applied"),
                    "model_tokens": ev.get("model_tokens"), "model_tokens_basis": ev.get("model_tokens_basis"),   # W776 (FU-1105)
                    "grounding": _grounding801,
                    "grounding_conflicts": _ungrounded_sections("".join(_answer), facts),
                    #  W1239 - the class declared for what the call carried, and what each provider's check decided
                    "data_class": ev.get("data_class"),
                    #  W2002/W2003 - each outside provider considered, why one was skipped, and the call's money
                    "outside_call": ev.get("outside_call"),
                    #  W1239 - why nothing was declared, when the call carried what stays on the platform (ruling 4)
                    **({"kept_on_platform": _class1239["basis"]} if _CEO_DATA_CLASS is None else {}),
                    #  W1239 - the notice was said in place of the floor's frame, and why
                    **({"no_model": {"local": False, "external_for_this_call": False,
                                     "basis": _model1239["basis"] + (f"; this call declares nothing: {_class1239['kept']}"
                                                                     if _class1239["kept"] else ""),
                                     "said": "a fixed notice in place of the structured floor's frame"}}
                       if _notice1239 else {}),
                }) + "\n\n"
    except Exception as exc:
        # honest terminal frame — never a canned answer, never a silent stop
        yield "data: " + json.dumps({**_failed_call_evidence(), "content": "", "done": True, "served_by": None, "is_external": False,
                                     "error": f"the owned fabric raised: {str(exc)[:160]}",
                                     "grounding": _cited("", facts)}) + "\n\n"

def _meeting_entries_for(user) -> list:
    """W1713 (FU-1968) - the entries of the debate record this reader may see: a person their own, an administrator
    all; an entry with no owner (written before W1713) is an administrator's only. With sign-in off, all of them."""
    from agentic_core.auth import owner_ids as _oi2707r1     # W2707 review 1 - an entry's owner by the account id
    return [e for e in meeting_log.log if isinstance(e, dict) and _oi2707r1.may_reach(user, e)]


@router.get("/meeting/log")
async def get_meeting_log(user: dict | None = Depends(get_current_user)):
    user = user if isinstance(user, dict) else None        # W1713 - the signed-in person, read as such
    return _meeting_entries_for(user)

@router.get("/meeting/minutes")
async def get_meeting_minutes(user: dict | None = Depends(get_current_user)):
    """v0.2: Export meeting minutes as Markdown. W1713 (FU-1968): the minutes of this reader's own entries."""
    from fastapi.responses import Response
    user = user if isinstance(user, dict) else None        # W1713 - the signed-in person, read as such
    content = meeting_log.export_minutes(_meeting_entries_for(user))
    return Response(content=content, media_type="text/markdown")

@router.post("/chat")
async def ceo_chat(req: ChatRequest, user: dict | None = Depends(get_current_user), request: Request = None):
    """W451 — the AI CEO chat on the owned fabric (SSE): `data: {content, done}` tokens, then a final
    `{done: true, served_by, is_external, grounding}` frame. Tenant-scoped memory via the gateway."""
    owner_id = request_owner_id(user if isinstance(user, dict) else None, None)
    scope = (req.scope or "workstation").strip() or "workstation"
    if scope != "workstation":
        # refuter F6 — the grounding summarises a scope's private directives and plan into the model
        # input: the caller must own that VSB (404, never a hint that it exists)
        from agentic_core.api.vsb import _load_vsb
        from agentic_core.auth import owner_ids as _oi2703     # W2703 - an entity's owner is its account id
        _v = _load_vsb(scope)
        if not _v or not _oi2703.may(user if isinstance(user, dict) else None, _v):
            raise HTTPException(status_code=404, detail=f"scope {scope} not found")
        from agentic_core.api.vsb import _read_as186
        _read_as186(user if isinstance(user, dict) else None, _v)
    #  W1744 (M18; FU-1906 part b) - AN ASK FOR A RESERVED DOCUMENT IS ANSWERED WITH WHERE HELP IS, before anything runs
    from agentic_core.legal import specialist as _sp1744
    _help1744 = _sp1744.reserved_help(("the message", req.message))
    if _help1744:
        _done1744 = {k: v for k, v in _sp1744.reserved_help_answer(_help1744, "content").items() if k != "content"}

        async def _said1744():
            yield f"data: {json.dumps({'content': _help1744['said'], 'done': False})}\n\n"
            yield f"data: {json.dumps({**_done1744, 'done': True})}\n\n"
        return agui_respond(request, _said1744(), route="/api/v138/ceo/chat", user=user)
    _admin1713 = isinstance(user, dict) and user.get("role") == "admin"     # W1713 - the old entries are theirs
    return agui_respond(request, generate_ceo_stream(req.message, scope, owner_id, admin=_admin1713, user=user),
                        route="/api/v138/ceo/chat", user=user)

@router.get("/vitals")
async def get_vitals():
    return await tool_registry.get_system_vitals()
