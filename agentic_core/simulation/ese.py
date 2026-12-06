import logging
import random
from typing import Dict, Any, List, Optional
from datetime import datetime

#  W2704 - MESA IS OPTIONAL, as torch is for its three modules: requirements.txt installs it only below Python 3.13,
#  and this module is imported when the platform starts (app_mvp -> api/v138/ceo.py). Without it the platform starts
#  and only the simulation says it cannot run here, and why
try:
    import mesa
    from mesa import Agent, Model
    from mesa.datacollection import DataCollector
    MESA_AVAILABLE = True
except ImportError:
    mesa = None  # type: ignore
    MESA_AVAILABLE = False
    DataCollector = None  # type: ignore

    class Agent:  # type: ignore[no-redef] - a stand-in so the classes below can be defined; never run
        def __init__(self, model, *a, **k):
            self.model = model

    class Model:  # type: ignore[no-redef]
        def __init__(self, *a, **k):
            pass

MESA_MISSING = ("NOT RUN: the simulation library (mesa) is not installed on this Python, so the evolutionary "
                "simulation cannot run here (requirements.txt installs it on Python 3.11 and 3.12); nothing was "
                "simulated")

logger = logging.getLogger(__name__)

class ReligionAgent(Agent):
    """An agent representing a religious scholar or community member with beliefs."""
    def __init__(self, model, unique_id, initial_belief_score: float, conviction: float):
        super().__init__(model)
        self.belief_score = initial_belief_score # 0.0 to 1.0
        self.conviction = conviction # Resistance to change (0.0 to 1.0)
        self.influence = random.uniform(0.1, 0.5)

    def step(self):
        # Interact with neighbors/random agents to simulate idea diffusion
        other_agent = self.model.random.choice(self.model.agents)
        if other_agent == self:
            return

        # Simple probabilistic belief adjustment
        delta = (other_agent.belief_score - self.belief_score) * (1 - self.conviction) * other_agent.influence
        self.belief_score += delta
        self.belief_score = max(0.0, min(1.0, self.belief_score))

class EvolutionarySimulationEngine(Model):
    """
    QEP - ESE: Evolutionary Simulation Engine.
    Models theological debates, belief diffusion, and hypothetical scenarios.
    """
    def __init__(self, num_agents: int = 100, initial_belief_mean: float = 0.5):
        super().__init__()
        self.num_agents = num_agents

        for i in range(self.num_agents):
            ReligionAgent(
                self,
                i,
                initial_belief_score=random.gauss(initial_belief_mean, 0.1),
                conviction=random.uniform(0.05, 0.2)
            )
            # v1.0: Mesa 3.x compliant. Agents are automatically registered.

        self.datacollector = DataCollector(
            model_reporters={"AvgBelief": lambda m: sum([a.belief_score for a in m.agents]) / len(m.agents)},
            agent_reporters={"Belief": "belief_score"}
        )

    def step(self):
        self.datacollector.collect(self)
        self.agents.shuffle_do("step")

    async def run_simulation(self, steps: int = 50) -> Dict[str, Any]:
        """Runs the simulation and returns results."""
        start_time = datetime.utcnow().isoformat()
        for _ in range(steps):
            self.step()

        model_vars = self.datacollector.get_model_vars_dataframe()

        return {
            "engine": "ESE",
            "timestamp": datetime.utcnow().isoformat(),
            "start_time": start_time,
            "steps_completed": steps,
            "final_avg_belief": float(model_vars["AvgBelief"].iloc[-1]),
            "history": model_vars["AvgBelief"].tolist()
        }

def get_ese_instance(num_agents: int = 100) -> EvolutionarySimulationEngine:
    if not MESA_AVAILABLE:
        raise RuntimeError(MESA_MISSING)
    return EvolutionarySimulationEngine(num_agents=num_agents)
