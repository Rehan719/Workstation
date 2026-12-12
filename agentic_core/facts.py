"""ONE SOURCE PER FACT, FOR THE HOTSPOT (W1830, merged round G14; P5.10 clause 3).

"In the two files most named across editions, each stated fact has one source that every surface reads." FU-991 names
them: agentic_core/api/vsb.py (42 standing findings) and the establishment route's file agentic_core/api/genesis.py
(34), with its page apps/workstation-superapp/src/pages/synthesis/GenesisJourney.tsx (31). Measured at this round's
base, each fact below was typed in more than one of them; it is now typed here once, and every surface reads it.

The page cannot import Python, so scripts/fact_census.py renders the page's copy (lib/facts.generated.ts) from this
module, and its check fails when that copy differs, when a surface of docs/FACT_CENSUS.json types a fact's words again
instead of reading them, or when a fact here has no entry there (test_g14_records holds it).

Nothing here is computed: these are the platform's own fixed statements. A fact that is a figure read from a store
(a price, a count, a status) is read from that store, never copied here.
"""
from __future__ import annotations

from typing import Dict, Tuple

#  how every entity's opening plan states its strategy (the establish template; the Chief is a standing charter)
PLAN_STRATEGY = ("Concept → Design → Commercialisation, governed by the Board "
                 "(Chief — the Owner's standing charter; no twin model is trained) → AI CEO → C-Suite → CoE → BTO.")

#  the three draft objectives a plan is seeded with, in order (each a draft that gates nothing, W695)
SEEDED_OBJECTIVES: Tuple[str, ...] = ("Validate the concept", "Deliver the design", "Launch to market")

#  the C-suite roles whose remit is the same for every entity (CEO and CMO name the entity or its domain)
C_SUITE_REMITS: Dict[str, str] = {
    "CFO": "Financial modelling and capital allocation",
    "CTO": "Technical architecture and system health",
    "CLO": "Legal and regulatory compliance",
}

#  the centres of excellence every entity's swarm template names
COE_UNITS: Tuple[str, ...] = ("Research", "Design", "Engineering", "Science", "Commercial", "Compliance")

#  what an entity's record says when the living roster refused its registration
NOT_ON_ROSTER_NOTE = ("not registered on the living roster — the organism does not tend this entity "
                      "until the roster reads whole and it is registered")

#  the concept stage's three sections: the prompt asks for them, the verifier checks them, the page heads them
CONCEPT_SECTIONS: Tuple[str, ...] = ("Problem Understanding", "Optimal Solution Concept", "Why This Concept Wins")

#  name -> (what it states, the words whose presence on a surface means the fact is typed there again)
FACTS: Dict[str, Tuple[str, Tuple[str, ...]]] = {
    "PLAN_STRATEGY": ("the strategy line every opening plan carries",
                      ("no twin model is trained) → AI CEO",)),
    "SEEDED_OBJECTIVES": ("the three draft objectives a plan is seeded with",
                          ('"Validate the concept"', "'Validate the concept'", '"Launch to market"')),
    "C_SUITE_REMITS": ("the fixed remits of the CFO, CTO and CLO",
                       ("Financial modelling and capital allocation", "Technical architecture and system health",
                        "Legal and regulatory compliance")),
    "COE_UNITS": ("the centres of excellence of every swarm template",
                  ('"Research", "Design", "Engineering"', "'Research', 'Design', 'Engineering'")),
    "NOT_ON_ROSTER_NOTE": ("what a record says when the living roster refused it",
                           ("the organism does not tend this entity",)),
    "CONCEPT_SECTIONS": ("the concept stage's three section headings",
                         ("Optimal Solution Concept", "Why This Concept Wins")),
}


def value(name: str):
    return globals()[name]


def for_page() -> Dict[str, object]:
    """What the page reads: every fact, by name, as JSON values (tuples as lists)."""
    out: Dict[str, object] = {}
    for name in FACTS:
        v = value(name)
        out[name] = list(v) if isinstance(v, tuple) else (dict(v) if isinstance(v, dict) else v)
    return out
