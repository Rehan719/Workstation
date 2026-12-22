"""W3306 (AP-07, P17.7; merged round G26) - THE AGENT CARD: built from the fabric's registrations, internal only.

build() makes this platform's A2A Agent Card:
  * skills: ONLY the fabric registrations (agentic_core/api/resource_fabric.py _REGISTRY) the coverage matrix allows
    outward. The matrix is AP-34's (P17.33, merged round G41): docs/PROTOCOL_COVERAGE.json's A2A column, read by
    agentic_core/interop/coverage.py outward("A2A") at each build (a matrix that cannot be read whole allows nothing);
    OUTWARD, when a test sets it, stands in for that list. Even when a registration is listed, one whose data class
    is barred from leaving (data_class.BARRED: religion, care and health, children's education, a customer's import,
    peer material ...) or whose domain is religion, care, children's education or legal (BARRED_PREFIXES) is never
    on a card. A skill is named by the registration's id and its label (the registration's own name: a slot label,
    never a model id);
  * securitySchemes: the peer signature (RFC 9421 over Ed25519, the key the Owner issued at the terminal: G13's
    peer_auth), and securityRequirements naming it;
  * capabilities: streaming read from A2A_LISTEN (exactly "true"; false while off); pushNotifications read from
    A2A_LISTEN and A2A_PUSH both exactly "true" (AP-10, merged round G32: the receiver and push/set are served only
    then; false while either is off); no extended card;
  * supportedInterfaces: the listener's PATHS only. The card names no host, address, port, person, account, entity's
    private data, provider or model id (problems() refuses a card that does; a model-id shape fails the build).
It is served INTERNALLY ONLY: GET /api/v1/interop/a2a/card, an administrator's route (the Owner and the reviewers'
census). Publishing it at /.well-known/agent-card.json, or in any registry, is P17.43: the Owner's go, not built here.
This card carries no signature: signing a published card is the Owner's key's act (P17.43; FU-2453's key).

A PEER'S CARD (read_peer_card) is peer_material (P17.6): read bounded (types.agent_card), kept fenced in the peer's
record (peers.record_metadata), never trusted, never fetched from, never the endpoint (the peer row's is). A signature
on it is checked only as Ed25519 (alg EdDSA) under a key of THAT peer on the Owner's list (G13's keys): any other alg,
or a key of another peer, is not a signature here.

Nothing here listens, connects, fetches or reaches a model."""
from __future__ import annotations

import base64
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.interop.a2a import types as T

NAME = "Workstation"
CARD_VERSION = "1"
SCHEME = "ws_peer_signature"
RPC_PATH = "/interop/v1/a2a/rpc"
REST_PATH = "/interop/v1/a2a"
#  the coverage matrix's outward list (AP-34, P17.33; merged round G41): None reads it from docs/PROTOCOL_COVERAGE.json
#  at each build (agentic_core/interop/coverage.py); a tuple set here (a test's) stands in for it
OUTWARD: Optional[Tuple[str, ...]] = None


def outward_ids() -> Tuple[str, ...]:
    """The registration ids the coverage matrix allows outward on A2A (or OUTWARD when set)."""
    if OUTWARD is not None:
        return tuple(OUTWARD)
    from agentic_core.interop import coverage
    return coverage.outward("A2A", _registrations())
#  a registration in one of these domains is never on a card, whatever OUTWARD says (religion, care and health,
#  children's education, legal)
BARRED_PREFIXES = ("form_rel_", "form_care_", "form_edu_", "form_law_")
BARRED_WORDS = re.compile(r"relig|fiqh|hadith|halal|tafsir|quran|qur'an|recitation|\bcare\b|safeguard|child|pupil|lesson|"
                          r"curricul|legal|\blaw\b|solicitor|court", re.I)
_HOSTISH = re.compile(r"://|\b(?:\d{1,3}\.){3}\d{1,3}\b|\blocalhost\b|\.(?:com|net|org|io|ai|dev|uk|example)\b", re.I)


def _registrations() -> List[Dict[str, Any]]:
    from agentic_core.api import resource_fabric as RF
    return list(RF._REGISTRY)


def outward_refusal(reg: Dict[str, Any], allowed: Optional[Tuple[str, ...]] = None) -> Optional[str]:
    """Why a registration is never on a card, or None."""
    from agentic_core.ai import data_class as dc
    rid = str(reg.get("id") or "")
    if rid not in (allowed if allowed is not None else outward_ids()):
        return "the coverage matrix does not allow it outward"
    if rid.startswith(BARRED_PREFIXES) or BARRED_WORDS.search(" ".join([rid, str(reg.get("name") or "")])):
        return "its domain is religion, care, children's education or legal"
    if reg.get("data_class") in dc.BARRED or reg.get("data_class") is None:
        return "its data class never leaves (or is not declared)"
    return None


def skill(reg: Dict[str, Any]) -> Dict[str, Any]:
    """A registration as a skill: its id and label; its declared modes. No endpoint, model or provider."""
    return {"id": str(reg["id"]), "name": str(reg.get("name") or reg["id"])[:120],
            "description": "a registration of this platform's resource fabric, listed by its id and label",
            "tags": [str(reg.get("resource_class") or "resource")], "inputModes": ["application/json"],
            "outputModes": ["application/json"]}


def build(environ: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """This platform's Agent Card (internal). Refused (ValueError) when it would name a model id or a host."""
    env = os.environ if environ is None else environ
    allowed = outward_ids()
    card = {
        "name": NAME,
        "description": ("This platform's A2A interface, served only on its own listener to peers the Owner listed. "
                        "A peer only proposes: every task waits for a person's decision."),
        "version": CARD_VERSION,
        "supportedInterfaces": [{"url": RPC_PATH, "protocolBinding": "JSONRPC", "protocolVersion": T.PROTOCOL_VERSION},
                                {"url": REST_PATH, "protocolBinding": "HTTP+JSON",
                                 "protocolVersion": T.PROTOCOL_VERSION}],
        "capabilities": {"streaming": str(env.get("A2A_LISTEN") or "") == "true",
                         "pushNotifications": str(env.get("A2A_LISTEN") or "") == "true"
                         and str(env.get("A2A_PUSH") or "") == "true",
                         "extendedAgentCard": False},
        "securitySchemes": {SCHEME: {"httpAuthSecurityScheme": {
            "scheme": "Signature",
            "description": ("RFC 9421 HTTP message signature over Ed25519 (alg ed25519), covering @method, @path, "
                            "@query, @authority and content-digest (RFC 9530, sha-256); keyid is a key the Owner "
                            "issued to the caller")}}},
        "securityRequirements": [{"schemes": {SCHEME: {"list": []}}}],
        "defaultInputModes": ["text/plain", "application/json"],
        "defaultOutputModes": ["text/plain", "application/json"],
        "skills": [skill(r) for r in _registrations() if outward_refusal(r, allowed) is None],
    }
    bad = problems(card)
    if bad:
        raise ValueError("refused: the card would " + "; ".join(bad))
    return card


def problems(card: Any) -> List[str]:
    """What a card of ours may never carry: a model-id shape, a host or address, a skill the matrix does not allow
    outward, no security scheme."""
    from agentic_core.model_tag import MODEL_ID
    text = json.dumps(card, ensure_ascii=False)
    out = []
    if MODEL_ID.search(text):
        out.append("name a model id")
    if _HOSTISH.search(text):
        out.append("name a host or an address")
    if not isinstance(card, dict) or not card.get("securitySchemes") or not card.get("securityRequirements"):
        out.append("name no security scheme")
    regs = {r.get("id"): r for r in _registrations()}
    for s in (card.get("skills") or []) if isinstance(card, dict) else []:
        if s.get("id") not in regs or outward_refusal(regs[s["id"]]) is not None:
            out.append("list a skill the coverage matrix does not allow outward")
            break
    return out


# ── a peer's card: data, fenced, signature checked only as Ed25519 under that peer's key ───────────────────────
def _b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def _unb64u(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def signing_input(card: Dict[str, Any], protected: str) -> bytes:
    """The JWS signing input of a card's signature: the protected header, a dot, the card (its signatures left out)
    as canonical JSON (RFC 8785), base64url."""
    from agentic_core.ops import approvals
    body = {k: v for k, v in card.items() if k != "signatures"}
    return (protected + "." + _b64u(approvals.canonical(body).encode("utf-8"))).encode("ascii")


def verify_signature(peer_id: str, card: Dict[str, Any]) -> Dict[str, Any]:
    """{"verified": bool, "why": ...}: a signature verifies only as alg EdDSA under a current key of THIS peer."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric import ed25519
    from agentic_core.interop import peers
    sigs = card.get("signatures") or []
    if not isinstance(sigs, list) or not sigs:
        return {"verified": False, "why": "unsigned"}
    for s in sigs[:4]:
        try:
            header = json.loads(_unb64u(str(s.get("protected"))).decode("utf-8"))
        except (ValueError, UnicodeDecodeError, TypeError, AttributeError):
            continue
        if not isinstance(header, dict) or header.get("alg") != "EdDSA":
            continue
        found = peers.key_lookup(header.get("kid"))
        if found is None or found[0].get("id") != peer_id:
            continue
        try:
            ed25519.Ed25519PublicKey.from_public_bytes(found[1]).verify(
                _unb64u(str(s.get("signature"))), signing_input(card, str(s.get("protected"))))
            return {"verified": True, "why": "an Ed25519 signature under the peer's own key"}
        except (InvalidSignature, ValueError):
            continue
    return {"verified": False, "why": "no signature verifies as EdDSA under this peer's own key"}


def read_peer_card(peer_id: str, raw: bytes) -> Dict[str, Any]:
    """A peer's card read (bounded), its signature checked, kept FENCED as peer_material in the peer's record. Its
    URLs are data: never fetched, never the endpoint. Returns what a person may see: the fenced text and the check."""
    from agentic_core.interop import peers
    card = T.loads(raw)
    norm = T.agent_card(card)
    sig = verify_signature(peer_id, card) if isinstance(card, dict) else {"verified": False, "why": "unsigned"}
    peers.record_metadata(peer_id, "agent_card", json.dumps(norm, ensure_ascii=True, sort_keys=True))
    view = peers.metadata_view(peers.peer(peer_id) or {})
    return {"data_class": "peer_material", "signature": sig, "said_by_the_peer": view.get("said_by_the_peer")}
