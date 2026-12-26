"""
§17.1 — the CANONICAL Workstation IDBO taxonomy (W311).

ONE module owns the Realm × Domain definitions; every other module imports from here instead of
re-declaring its own variant (the audit found drifted literals — five-realm lists, wrong names).
The Whole Vision §2: 4 Realms × 6 Domains.
"""
from __future__ import annotations

REALMS: tuple[str, ...] = ("enterprise", "learning", "developing", "scholarship")
DOMAINS: tuple[str, ...] = ("religion", "science", "education", "law", "employment", "care")
#  §17.1's THIRD AXIS — how work runs (W594, Owner ruling 2026-10-05b R4: build the axis, not "design
#  intent"). The grid is 4 Realms × 6 Domains × 4 Products, and until now the Products axis had no code
#  realisation at all: no constant, nothing feeding Genesis. The four facilities already exist in the
#  fabric (§7) — the Laboratory runs as the Forge `laboratory` stage and the Synthesis Lab — so what was
#  missing was the axis itself, declared the same way as the other two rather than in a new shape.
#  THE 96-CELL PICKER IS DEFERRED by the same ruling: a constant is not a grid, and the labels below say
#  what each product IS rather than implying a surface that selects between them.
PRODUCTS: tuple[str, ...] = ("reactor", "incubator", "factory", "laboratory")
PRODUCT_LABELS: dict[str, str] = {
    "reactor": "Reactor — rapid AI generation",
    "incubator": "Incubator — iterative development",
    "factory": "Factory — production-grade delivery",
    "laboratory": "Laboratory — experimental and research",
}


def normalise_product(value: str, default: str = "reactor") -> str:
    """A product name, or the default. Mirrors `normalise_realm`'s signature so the three axes behave
    alike - a caller that knows one of them knows all three, and a default is passed rather than baked in."""
    v = str(value or "").strip().lower()
    return v if v in PRODUCTS else default

REALM_LABELS: dict[str, str] = {
    "enterprise": "Enterprise", "learning": "Learning",
    "developing": "Developing", "scholarship": "Scholarship",
}
DOMAIN_LABELS: dict[str, str] = {
    "religion": "Religion", "science": "Science", "education": "Education",
    "law": "Law", "employment": "Employment", "care": "Care",
}


# §17.1 (W427) — REALM WITH TEETH. Realm was validated, stored, echoed and displayed across ~46
# files while NOTHING branched on it: `deliverables._generate` took no realm at all, and not one of
# Genesis's eight stage prompts mentioned it. One of three axes of the product grid changed no
# decision anywhere.
#
# The Owner's approved scope is deliberately NARROW — realm changes the DEPTH and REGISTER of what
# is generated, not the structure. No per-realm routes, no per-realm stores, no forked journey.
#
# Two hard constraints, both measured against the owned native floor and both easy to get wrong:
#   · NEVER open with "You are …" / "As a …". engine.py:90 `_role` takes the FIRST match of
#     r"(?:You are|As)\s+(?:the|a|an)\s+…", and this text is PREPENDED — so a persona sentence here
#     would REPLACE the caller's own role and silently rewrite what the engine thinks it is doing.
#     Every directive below is imperative ("Write for …"), never a persona.
#   · One `Label: value` per line, and no value may contain a second `Label:`. engine.py:81 `_field`
#     reads to end of line and caps at 140 chars, so `Realm: x · Domain: y` fuses into one value.
REALM_REGISTER: dict[str, str] = {
    "enterprise": (
        "Write for a commercial operator who has to act on this. Lead with the decision and its "
        "cost, keep evidence tight, and prefer the numbers the request gives, timelines and owners over "
        "explanation of fundamentals."
    ),
    "learning": (
        "Write for someone building understanding. Define each term where it first appears, work "
        "from the familiar to the unfamiliar, and show the reasoning rather than only the "
        "conclusion. Prefer one worked example over three abstract ones."
    ),
    "developing": (
        #  OWNER RULING 2026-10-10 (FU-656): BOTH meanings stand - innovation / technical work (the
        #  vision's) and a resource-constrained setting (this register's until W654).
        "Write for someone building something new, with technical work to do and limited means to do it. "
        "Be specific about how it is built and what is being tried for the first time. Write for a "
        "resource-constrained setting: assume limited capital, intermittent "
        "infrastructure and thin specialist staffing; prefer what can be run and maintained "
        "locally, name what each step actually requires, and offer a low-resource path first."
    ),
    "scholarship": (
        "Write for a scholarly reader. State claims precisely, separate what is established from "
        "what is inferred, name the limits of the evidence and the competing readings, and prefer "
        "accuracy and qualification over confident summary."
    ),
}


def realm_directive(realm: str) -> str:
    """The DEPTH + REGISTER instruction for a realm — safe to prepend to any generation prompt.

    Routes through `normalise_realm`, so an unknown realm falls back to the canonical default
    rather than silently contributing nothing.
    """
    return REALM_REGISTER[normalise_realm(realm)]


def is_realm(value: str) -> bool:
    return str(value).strip().lower() in REALMS


def is_domain(value: str) -> bool:
    return str(value).strip().lower() in DOMAINS


def normalise_realm(value: str, default: str = "enterprise") -> str:
    v = str(value or "").strip().lower()
    return v if v in REALMS else default


def domain_label(value: str) -> str:
    """P3.30 (ledger v16 R5.7) - HOW A DOMAIN VALUE IS SHOWN. `normalise_domain` deliberately lets a free-text
    value through ("not a straitjacket"), so an entity can carry `enterprise` - a realm's name - where one of
    the six domains is expected, and a page printed it as if it were one. Nothing is rejected here: a member
    is shown by its label, and anything else is shown as itself and named as outside the six.
    apps/workstation-superapp/src/lib/taxonomy.ts `domainLabel` mirrors this; a guard holds the two together."""
    v = str(value or "").strip().lower()
    if not v:
        return "no domain recorded"
    return DOMAIN_LABELS[v] if v in DOMAINS else f"{v} — general (outside the six domains)"


def normalise_domain(value: str, default: str = "enterprise") -> str:
    """Domains normalise to themselves; anything else passes through unchanged when it is a
    genuine free-text domain (e.g. 'enterprise' used as a general workspace) — the taxonomy is
    canonical for the 6 named Domains, not a straitjacket on general-purpose flows."""
    v = str(value or "").strip().lower()
    return v if v in DOMAINS else (v or default)
