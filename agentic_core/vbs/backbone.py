import logging
import asyncio
import uuid
import time
from typing import Any, Callable, Dict, List, Optional
from enum import Enum

logger = logging.getLogger(__name__)

class ProtocolType(Enum):
    """Names only (W3300, AP-01): the backbone registry speaks none of these protocols. Nothing here implements MCP,
    A2A, ACP or ANP; an answer that lists them says so (protocol_answer). The platform's own MCP subset is Phase 14's,
    in agentic_core/mcp/ (W2901 onward), not this registry."""
    MCP = "Model Context Protocol"
    A2A = "Agent-to-Agent"
    ACP = "Agent Communication Protocol"
    ANP = "Agent Network Protocol"

def protocol_answer(implemented: Optional[List[str]] = None) -> Dict[str, Any]:
    """W3300 (AP-01) - the protocols an answer may name, as they are: none implemented, the four names marked not
    built. (Was a bare list of the four names, which implied support for protocols the platform does not speak.)
    W3301 (AP-02; merged round G13) - `implemented` is computed from the compatibility register
    (docs/PROTOCOL_REGISTER.json, agentic_core/interop/versions.implemented: only its `built` rows, which serve; a
    `built_off` row is not implemented for this answer). None are built in this tree, so it is empty. The backbone
    registry itself speaks none of these whatever the register says."""
    if implemented is None:
        from agentic_core.interop import versions as _versions
        implemented = _versions.implemented()
    built = sorted(str(n) for n in implemented)
    return {"implemented": built,
            "named_not_implemented": [p.name for p in ProtocolType if p.name not in built],
            "status": {p.name: ("built" if p.name in built else "not built") for p in ProtocolType},
            "note": "the backbone registry speaks none of these"}


class MycelialBackbone:
    """ARTICLE III.A: VSB (Virtual Systems Bridge) — Mycelial resilience layer.

    W440 truth pass: this is an IN-MEMORY agent registry with simulated transport. No
    authentication exists ("zero-trust auth" was advertising); route_message/_find_failover are
    UNREACHED from any surface and carry the repo's §4.5 archetype (see their comments) — they
    must not be wired as-is.
    """
    def __init__(self):
        self.registry = {} # Agent Cards
        self.active_links = {}
        self.failures = set()
        self.latency_p95 = 0.0

    @staticmethod
    def card_key(agent_id: str, registrant: Optional[str] = None) -> str:
        """W2703 (F07; FU-2210) - where a card is kept: under its registrant's account (the account's id), so one
        account's registration of an agent id never replaces another account's card; with no registrant (sign-in off,
        or the platform's own call) under the agent id itself, as before."""
        return f"{registrant}/{agent_id}" if registrant else agent_id

    async def register_agent(self, agent_id: str, card: Dict[str, Any], registrant: Optional[str] = None) -> bool:
        """DID-labelled registration (the DID is minted here; nothing is verified — no JSON-LD
        processing exists, and re-registration replaces the card). W2703: re-registration replaces only the
        registrant's own card (card_key); the card carries its registrant."""
        did = card.get("did", f"did:vsb:{uuid.uuid4().hex[:8]}")
        self.registry[self.card_key(agent_id, registrant)] = {
            "did": did,
            "capabilities": card.get("capabilities", []),
            "status": "ONLINE",
            "last_seen": time.time(),
            "agent_id": agent_id,
            "registrant": registrant,
        }
        logger.info(f"VSB: Agent {agent_id} registered with DID {did}")
        return True

    async def route_message(self, source: str, target: str, payload: Dict[str, Any], protocol: ProtocolType) -> Dict[str, Any]:
        """UNREACHED (W440: zero callers) and NOT wire-ready — §4.5 archetype: the payload is
        ignored and the latency is a simulated sleep. Fix delivery semantics before ever wiring this.
        W3300 (AP-01): it answered status "DELIVERED" (a constant) without a transport; it now answers "NOT_SENT"."""
        start_time = time.perf_counter()

        if target in self.failures:
            # Dynamic rerouting logic
            logger.warning(f"VSB: Target {target} offline. Initiating rerouting...")
            target = self._find_failover(target)

        # Simulate transport latency
        await asyncio.sleep(0.04)

        elapsed = (time.perf_counter() - start_time) * 1000
        self.latency_p95 = (self.latency_p95 * 0.9) + (elapsed * 0.1)

        logger.info(f"VSB: Message routed via {protocol.value} in {elapsed:.2f}ms")

        return {
            "status": "NOT_SENT",
            "sent": False,
            "reason": "no transport: simulated; the backbone speaks none of the protocols it names",
            "latency_ms": elapsed,
            "protocol": protocol.name,
            "target": target
        }

    def _find_failover(self, failed_target: str) -> str:
        # W440: §4.5 archetype — picks the FIRST agent by dict insertion order (capabilities and
        # status ignored) and fabricates "HYPHAL_NODE_0" for an empty registry. Unreached; must
        # select on real criteria (and refuse honestly when no candidate exists) before wiring.
        for agent_id in self.registry:
            if agent_id != failed_target:
                return agent_id
        return "HYPHAL_NODE_0"

    def simulate_link_failure(self, agent_id: str):
        self.failures.add(agent_id)
        logger.error(f"VSB: Link failure detected for {agent_id}. Topology reconfiguring.")

    def get_backbone_health(self, registrant: Optional[str] = None, everyone: bool = True,
                            shown: Optional[Callable[[Any], bool]] = None) -> Dict[str, Any]:
        # W440 — the old field was named latency_p95: the figure is an EWMA over SIMULATED
        # transport (a 40ms sleep), neither a p95 nor a measurement; and a 0-node registry
        # reported failure_rate 0.0 as if measured. Names now match what the values are.
        #  W2703 review 1 - counted over the cards the caller may reach: every card for an administrator and with
        #  sign-in off (everyone); else the caller's own (registrant), so another account's cards are never counted
        keys = [k for k, c in self.registry.items()
                if everyone or (registrant and isinstance(c, dict) and c.get("registrant") == registrant)]
        #  review 2 of G08 (FU-2644) - `shown` (owner_ids.listed): a card naming a customer business is counted only
        #  for a caller who reaches it, and then so are the failures, over the cards counted
        if shown is not None:
            kept = [k for k in keys if shown({"agent_id": k, "card": self.registry.get(k)})]
            filtered, keys = len(kept) != len(keys), kept
        else:
            filtered = False
        nodes = len(keys)
        failed = (len(self.failures) if everyone and not filtered else
                  len([k for k in keys if k in self.failures]))
        return {
            "latency_ewma_ms": round(self.latency_p95, 2),
            "latency_note": "EWMA over SIMULATED transport (fixed 40ms sleep) — not a measured p95",
            "active_nodes": nodes,
            "failure_rate": (failed / nodes) if nodes else None,
            "failure_rate_basis": (f"failed links / {nodes} registered nodes" if nodes else
                                   "no nodes registered — nothing measured"),
            "scope": "in-memory, this server process since start",
            "protocol_stack": protocol_answer(),
        }
