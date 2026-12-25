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
#  G107 (P18.1; FU-3120) - the AI CEO's delegation names the CBDO and the Business Development Centre: the cascade's
#  CEO directive reads this line, so the plan and the directive say the same chain
PLAN_STRATEGY = ("Concept → Design → Commercialisation, governed by the Board "
                 "(Chief — the Owner's standing charter; no twin model is trained) → AI CEO → C-Suite (the CBDO among "
                 "them) → CoE (the Business Development Centre and its units among them) → BTO.")

#  the three draft objectives a plan is seeded with, in order (each a draft that gates nothing, W695)
SEEDED_OBJECTIVES: Tuple[str, ...] = ("Validate the concept", "Deliver the design", "Launch to market")

#  the C-suite roles whose remit is the same for every entity (CEO and CMO name the entity or its domain). G107 (P18.1;
#  FU-3116; the Owner's decision 11 of 24 Dec: each an AI seat a person may fill) adds the seats the function matrix
#  names: the role records of agentic_core/api/swarm.py read each remit here, and no other file types it again
C_SUITE_REMITS: Dict[str, str] = {
    "CFO": "Financial modelling and capital allocation",
    "CTO": "Technical architecture and system health",
    "CLO": "Legal and regulatory compliance",
    "CBDO": "Business development: market intelligence, opportunities, ventures, partnership records, proposal drafts "
            "and go-to-market, through the Business Development Centre",
    "CRO": "Revenue: the pipeline of the work and, with the CFO, its pricing and packaging; never a forecast of money",
    "CCO": "Customer success and support, and the community the entity serves",
    "CISO": "Security: the threat model, the attack census and the sign-in perimeter",
    "CDAO": "Data and analytics: statistics, lineage and the evidence the entity's records hold",
    "CAIO": "The AI platform and its models: a model is a resource of the platform, never a member of the organisation",
    "CRAO": "Risk and assurance, pooled: the risk register and the second-line checks; independent assurance stays "
            "outside its line",
    "CHRO": "People operations: the organisation's seats, onboarding to a seat, membership, learning pathways and "
            "internal communications; it appoints and dismisses no one",
    "CQO": "Quality: the quality management system, the gates every delivery passes and its nonconformity records",
}

#  the centres of excellence every entity's swarm template names. G107 (P18.1; FU-3116): the centres the function
#  matrix names, each sponsored by one officer (agentic_core/api/swarm.py _COE_RECORDS holds the sponsor and units);
#  Research is the Science centre and Commercial the Revenue centre
COE_UNITS: Tuple[str, ...] = ("Business Development", "Revenue", "Marketing", "Customer", "Product", "Design",
                              "Engineering", "Quality", "Operations", "Security", "Data", "Native AI", "Science",
                              "Integration", "Finance", "Legal", "Compliance", "People Operations", "Knowledge")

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
    "C_SUITE_REMITS": ("the fixed remits of the C-suite seats whose remit is the same for every entity",
                       ("Financial modelling and capital allocation", "Technical architecture and system health",
                        "Legal and regulatory compliance", "through the Business Development Centre",
                        "never a forecast of money", "never a member of the organisation")),
    "COE_UNITS": ("the centres of excellence of every swarm template",
                  ('"Business Development", "Revenue", "Marketing"', "'Business Development', 'Revenue', 'Marketing'")),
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
