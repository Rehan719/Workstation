"""
Federation Mesh API — surfaces Workstation's OWN multi-instance federation mesh
(`agentic_core.mesh`) into the live platform: peer discovery, reputation-weighted BFT consensus,
and health/heartbeat. Previously developed but entirely unwired (0 importers); now reachable and a
first-class Resource-Fabric resource — leveraging an existing in-house capability.

Honest by construction: in a single-node deployment there are NO real remote peers, so discovery
returns simulated nodes (clearly flagged `simulated: true`).

W3300 (AP-01): six of the nine mesh subpackages (aggregator, federation, ledger, negotiation,
recirculation, treaty) hold only an empty `__init__.py`. The answer lists as modules only the
subpackages that hold code and names the rest under `not_built`, by walking the package; the treaty
ledger is not built (its code was archived). `operational` is computed: false while no configured,
non-simulated peer has answered a health check, which none can on a single instance.

  GET /api/v1/mesh/status — the federation mesh's live posture + capabilities
"""
from __future__ import annotations

import ast
from pathlib import Path

from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/mesh", tags=["federation-mesh"])

_NODE = "workstation-node-0"


class _NoChainWrite:
    """W1737 (FU-1870, the read census) - THIS READ WRITES NOTHING TO THE EVENT CHAIN. The status read's simulated
    discovery logged a "peer_discovery" minimisation event on every call (ueg_audit.log grew by one entry a read).
    The read hands the discovery this logger, which records nothing; a discovery run for its own sake still logs."""

    async def log_minimisation_event(self, *_a, **_k) -> str:
        return ""

    async def log_event(self, *_a, **_k) -> str:
        return ""


_MESH_DIR = Path(__file__).resolve().parent.parent / "mesh"

#  W3300 (AP-01) - the basis of `operational` today. True needs a configured, non-simulated peer that answered a
#  health check; no such peer can exist until a private mesh is built (the Owner's ruling of 2026-08-31, Option A:
#  cross-instance federation stays honestly simulated until a second instance exists).
_SINGLE_INSTANCE_BASIS = ("single instance; peers simulated (Owner ruling 2026-08-31, Option A): no configured, "
                          "non-simulated peer answered a health check")


def _has_code(pkg: Path) -> bool:
    """A subpackage counts as built only if some .py file in it holds a statement other than a docstring. An
    `__init__.py` with no code (or no file at all) counts as empty."""
    for f in sorted(pkg.rglob("*.py")):
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue
        body = list(tree.body)
        if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
                and isinstance(body[0].value.value, str):
            body = body[1:]
        if body:
            return True
    return False


def mesh_modules(root: Path | None = None) -> tuple[list[str], list[str]]:
    """W3300 - (built, not_built), computed by walking `agentic_core/mesh`, never typed."""
    root = root or _MESH_DIR
    built, empty = [], []
    for d in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(("_", "."))):
        (built if _has_code(d) else empty).append(d.name)
    return built, empty


def _real_peers_answered() -> list[str]:
    """W3300 - the configured, non-simulated peers that answered a health check in the last interval. G94 (W3311,
    P17.12): the private mesh's (interop/mesh_private.answered): peers the Owner configured with a URL that is not this
    machine's loopback and a key, operational now, with MESH_PRIVATE on. It is off, so the answer is empty; anything
    that cannot be read is no peer."""
    try:
        from agentic_core.interop import mesh_private
        return mesh_private.answered()
    except Exception:                                    # noqa: BLE001 - a status never claims a peer it could not read
        return []


def _operational() -> dict:
    answered = _real_peers_answered()
    if answered:
        return {"value": True, "basis": f"{len(answered)} configured peer(s) answered a health check"}
    return {"value": False, "basis": _SINGLE_INSTANCE_BASIS}


@router.get("/status")
async def mesh_status():
    #  W3300 (AP-01; was "operational": True, a typed module list naming four modules whose packages are empty, and
    #  the treaty ledger "available with the optional ML stack") - each module is reported as it is: built (it holds
    #  code) or not built (its package is empty); `operational` is computed, never a constant.
    built, not_built = mesh_modules()
    operational = _operational()
    out = {
        "node_id": _NODE,
        "operational": operational,
        "posture": ("private mesh of configured instances; peer discovery simulated" if operational["value"] else
                    "single instance; federation simulated"),
        "modules": built,
        "not_built": not_built,
        "treaty_ledger": "not built (the package is empty)",
    }
    # Reputation-weighted BFT consensus + health (torch-free, real classes).
    try:
        from agentic_core.mesh.health.monitor import MeshHealthMonitor
        from agentic_core.mesh.consensus.consensus import MeshConsensus
        health = MeshHealthMonitor()
        consensus = MeshConsensus(_NODE, health)
        out["consensus"] = {"type": "reputation-weighted BFT", "supermajority": "2/3 + 1",
                            "timeout_s": consensus.timeout}
        out["health"] = {"heartbeat_interval_s": health.heartbeat_interval,
                         "self_reputation": round(health.get_reputation(_NODE), 3)}
    except Exception:
        #  W3300 (AP-01) - a fixed sentence, never the exception's own text (it echoed the first 120 characters)
        out["consensus_error"] = "the consensus and health classes could not be loaded"
    # Peer discovery (simulated in a single-node deployment — honestly flagged).
    try:
        from agentic_core.mesh.discovery.discovery import MeshDiscovery, PeerID
        peers = await MeshDiscovery(PeerID(_NODE), ueg_logger=_NoChainWrite()).discover_peers("vsb-federation",
                                                                                                limit=5)
        out["discovery"] = {"topic": "vsb-federation", "peers": [str(p) for p in peers],
                            "simulated": True,
                            "note": "single-node deployment — peers are simulated until real remote "
                                    "instances join the mesh."}
    except Exception:
        #  W3300 (AP-01) - a fixed sentence, never the exception's own text (it echoed the first 120 characters)
        out["discovery"] = {"peers": [], "simulated": True, "error": "peer discovery could not be run"}
    return out
