import asyncio
from typing import List, Dict, Any, Optional
from agentic_core.ueg.logger import VSBUEGLogger
from agentic_core.cognitive.inkashaf_engine import InkashafEngine
from agentic_core.cognitive.aqal_engine import AqalEngine
from agentic_core.cognitive.samajh_engine import SamajhEngine
from agentic_core.cognitive.hoshiyari_engine import HoshiyariEngine
from agentic_core.cognitive.soch_engine import SochEngine
from agentic_core.cognitive.iman_engine import ImanEngine

class UltimateCognitiveCascade:
    """
    Recursive Cognitive Cascade Engine.
    Executes all six Urdu cognitive engines in a systems-biology inspired sequence.
    """
    def __init__(self, ueg_logger: Optional[Any] = None):
        self.ueg = ueg_logger or VSBUEGLogger()
        self.inkashaf = InkashafEngine(self.ueg)
        self.aqal = AqalEngine(self.ueg)
        self.samajh = SamajhEngine(self.ueg)
        self.hoshiyari = HoshiyariEngine(self.ueg)
        self.soch = SochEngine(self.ueg)
        self.iman = ImanEngine(self.ueg)

    async def execute_cascade(self, problem: Any) -> Dict[str, Any]:
        # Sequence: Reveal -> Comprehend -> Reflect -> Reason -> Detect -> Align
        # W531 (FU-322) — each engine is RECORDED as it completes, so the count downstream is computed
        # from what happened rather than written as a literal. Before this the report said nothing about
        # which engines ran, so /cascade had nothing to count and reported a hard 6 with a basis sentence
        # beside it. A basis beside a literal does not make the literal a measurement.
        engines_ran: list = []

        patterns = await self.inkashaf.unveil_patterns(problem)
        engines_ran.append("inkashaf")
        understanding = await self.samajh.comprehend(patterns)
        engines_ran.append("samajh")
        hypotheses = await self.soch.reflect(str(understanding))
        engines_ran.append("soch")
        plan = await self.aqal.reason({"goals": hypotheses}, {})
        engines_ran.append("aqal")
        alerts = await self.hoshiyari.detect_anomalies(plan)
        engines_ran.append("hoshiyari")
        final_alignment = await self.iman.validate_values(plan)
        engines_ran.append("iman")

        cascade_report = {
            "patterns": patterns,
            "understanding": understanding,
            "plan": plan,
            "alignment": final_alignment,
            "alerts": alerts,
            # W531 — `engines_ran` is the list; anything reporting a count derives it from here.
            "engines_ran": engines_ran,
            "engines_ran_count": len(engines_ran),
            # W531 — this said "fully_integrated", a superlative over six engines that each return a fixed
            # marker. What happened is that six calls completed; integration is not something this measured.
            "status": "completed",
            #  W730 - computed from what the calls returned: two engines now say NOT ASSESSED and return no
            #  figure, and the sentence that every engine returns a fixed marker stopped being true.
            "status_basis": (lambda _na: (
                f"{len(engines_ran)} engine call(s) completed in sequence. "
                + (f"{len(_na)} returned NOT ASSESSED with no figure ({', '.join(_na)}); " if _na else "")
                + (f"the other {len(engines_ran) - len(_na)} return a fixed marker rather than computing (P3.12), "
                   if len(engines_ran) > len(_na) else "")
                + "so this reports completion and not analysis, and nothing here measures integration"))(
                    [_n for _n, _r in (("hoshiyari", alerts), ("iman", final_alignment))
                     if isinstance(_r, dict) and _r.get("status") == "NOT_ASSESSED"]),
        }

        await self.ueg.log_minimisation_event("cognitive_cascade_completed", {"problem": str(problem)})
        return cascade_report

    #  W1925 (merged round G55; P6.14 clause 1) - "MODEL BEFORE COMMIT". A cascade that would commit to a plan first
    #  works the plan's stated assumptions through the stage-2 simulation (agentic_core/simulation/stage2.py) and hands
    #  the MODELLED figures to the person who decides. This step writes nothing, approves nothing and commits nothing:
    #  `committed` is always False and the decision is a person's. A model that cannot be run is said, with its reason,
    #  and nothing is modelled for it.
    async def model_before_commit(self, model: Any) -> Dict[str, Any]:
        from agentic_core.simulation import stage2
        try:
            #  review 1 (G55): off the event loop - a run inside MAX_WORK takes seconds
            rec = await asyncio.to_thread(stage2.run, model)
        except stage2.Refused as e:
            return {"modelled": None, "refused": str(e), "committed": False, "decided_by": stage2.DECIDED_BY,
                    "said": f"the model was not run ({e}), so nothing was modelled; nothing was committed"}
        await self.ueg.log_minimisation_event("cascade_model_before_commit", {"model_digest": rec["model_digest"]})
        return {"modelled": rec, "summary": stage2.summary(rec), "committed": False,
                "decided_by": stage2.DECIDED_BY,
                "said": "modelled before any commitment; nothing was committed, and a person decides"}
