"""W3329 (AP-30, P17.29; merged round G36) - THE FIVE ROLES of an AP2 flow, in simulation.

  Shopping Agent       an internal agent ("agent:<name>"): it PROPOSES a cart (mandates.propose_cart) and, in a
                       human-not-present flow in simulation only, asks the deterministic closer to close a hop inside a
                       person's open mandate. It never signs a mandate, completes a checkout, decides or pays.
  Merchant             an entity of this platform (vsb-<10 hex>): it receives the open mandate presented with key
                       binding (its audience) and verifies the chain (mandates.verify_chain).
  Credential Provider  SIMULATED (credential() below): a synthetic credential bound to one closed leaf, never a card,
                       an account or any real instrument.
  Processor            a FIXTURE: the synthetic balances of the commerce store (interop/commerce/records.json), charged
                       once per closed leaf (flows.py).
  Trusted Surface      the deterministic page /payments/trusted (TrustedPayment.tsx; never A2UI, no model text) and
                       its routes (agentic_core/api/ap2_surface.py): a person's request shown with fixed words, ids,
                       amounts and the digest; with sign-in on a person decides through Change Control; with it off the
                       Owner decides at the console and the page decides nothing.
Nothing here connects, signs or moves money."""
from __future__ import annotations

import secrets
from typing import Any, Dict

SHOPPING_AGENT, MERCHANT, CREDENTIAL_PROVIDER, PROCESSOR, TRUSTED = (
    "shopping_agent", "merchant", "credential_provider", "processor", "trusted_surface")
ROLES: Dict[str, Dict[str, str]] = {
    SHOPPING_AGENT: {"name": "Shopping Agent", "is": "an internal agent (agent:<name>)",
                     "may": "propose a cart; in simulation, ask the deterministic closer to close a hop inside a "
                            "person's open mandate",
                     "never": "sign a mandate, complete a checkout, decide or pay"},
    MERCHANT: {"name": "Merchant", "is": "an entity of this platform",
               "may": "receive the open mandate presented to it and verify the chain",
               "never": "widen a mandate or charge outside it"},
    CREDENTIAL_PROVIDER: {"name": "Credential Provider", "is": "simulated",
                          "may": "issue a synthetic credential bound to one closed leaf",
                          "never": "hold or issue a real instrument"},
    PROCESSOR: {"name": "Processor", "is": "a fixture (synthetic balances)",
                "may": "charge a synthetic balance once per closed leaf", "never": "move real money"},
    TRUSTED: {"name": "Trusted Surface", "is": "the deterministic page /payments/trusted and its routes",
                      "may": "show a person's request with fixed words, ids, amounts and the digest; sign a person's "
                             "approved open mandate",
                      "never": "show model text or A2UI; decide with sign-in off"},
}
CREDENTIAL_PREFIX = "cp_syn_"


class Refused(ValueError):
    def __init__(self, why: str, status: int = 403):
        super().__init__(why)
        self.status = status


def shopping_agent(principal: Any) -> str:
    """The Shopping Agent's label: an internal agent principal, and nothing else (a person, a model, a peer, a loop)."""
    from agentic_core.interop import delegation
    if not isinstance(principal, str) or not delegation.AGENT.match(principal):
        raise Refused("refused: the Shopping Agent is an internal agent (agent:<name>)")
    return principal


def merchant(entity: Any) -> str:
    """The Merchant: an entity of this platform that exists now."""
    from agentic_core.interop.commerce import checkout
    why = checkout.merchant_refusal(entity)
    if why:
        raise Refused(why, 404)
    return entity


def credential(leaf_sha256: Any, person: Any) -> Dict[str, Any]:
    """The simulated Credential Provider: a synthetic credential bound to one closed leaf and its person."""
    if not isinstance(leaf_sha256, str) or len(leaf_sha256) != 64 or not isinstance(person, str):
        raise Refused("refused: a credential is bound to one closed leaf and its person", 422)
    return {"credential": CREDENTIAL_PREFIX + secrets.token_hex(8), "leaf_sha256": leaf_sha256, "person": person,
            "simulated": True, "instrument": "none: synthetic"}
