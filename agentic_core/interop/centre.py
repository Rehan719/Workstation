"""W3333 (AP-34, P17.33; merged round G41) - THE COLLABORATION CENTRE'S COMPUTED STATES, as the one Centre page's
Collaboration tab reads them.

states() answers, for every spoken namespace of docs/PROTOCOL_REGISTER.json, the eight computed states, each
THREE-VALUED (True, False or None) with its basis, computed now from the register, the switches as they are in this
process, the one grant and delegation ledger (peers, delegations, stops) and the coverage matrix:
  BUILT          the register's status (built or built_off: True; not built, rejected, retired: False)
  CONNECTED      a peer listed for the namespace in a working state (approved or operational); None where the
                 namespace has no peers (it is spoken only inside the platform, or through another namespace's peers)
  ENABLED        its switch(es) exactly "true" in this process; None where it has no switch of its own
  NATIVE         this platform's own code speaks it (the register's our_modules); an SDK is an oracle only
  LIVE           enabled and connected; else "simulated" (the tests' loopback stand-ins): never claimed live
  VERIFIED       its pinned schema files carry their sha256 (read and pinned); None where it pins no file
  AUTHORISED     the Owner's word on its activation item: none is recorded in this tree, so False with the item
  OPERATIONAL    a peer of it computed operational now (peers.state_of); None where it has no peers
and the peers (ids, label, protocols and state; an endpoint as fenced text, NEVER fetched: S-6), the delegations live,
the stops standing, the approvals waiting (peers assessed and waiting for a person's protocol.peer_approve), and the
coverage matrix (coverage.summary). "not run" where nothing ran: a state with no evidence is None, never True.

NO PERCENTAGE, PROGRESS BAR OR SCORE: nothing sums the states. Reads only: nothing here sets a switch, listens,
connects, fetches, sends, makes an account or reaches a model; the scoped stop is the Owner's at the terminal."""
from __future__ import annotations

import datetime
import json
import os
import pathlib
from typing import Any, Dict, List, Optional

API = "collaboration/1"
STATES = ("built", "connected", "enabled", "native", "live", "verified", "authorised", "operational")
WORDS = {True: "true", False: "false", None: "not run"}
#  the namespaces' own switches (each exactly "true" to turn on; all off by default)
SWITCHES = {"A2A": ("A2A_LISTEN", "A2A_OUTBOUND", "A2A_PUSH"), "AG_UI": ("AGUI_LISTEN",), "A2UI": (),
            "MCP": ("MCP_CLIENT", "MCP_APPS", "MCP_HTTP"), "ACP_CLIENT": ("ACP_AGENT",), "ACP_COMMERCE": ("COMMERCE_WEBHOOKS",),
            "AP2": ()}
#  the namespaces a peer record may list (peers.PROTOCOLS)
PEERED = ("A2A", "AG_UI", "ACP_CLIENT", "MCP")
REGISTER = pathlib.Path(__file__).resolve().parents[2] / "docs" / "PROTOCOL_REGISTER.json"
NEVER_FETCHED = "a peer's address and card are shown as text and never fetched by the browser (S-6)"


def fact(value: Optional[bool], basis: str) -> Dict[str, Any]:
    return {"state": WORDS[value], "value": value, "basis": basis}


def _fenced(text: Any) -> Dict[str, str]:
    from agentic_core.migration.centre import fenced
    return fenced(text)


def _peers() -> Optional[List[Dict[str, Any]]]:
    try:
        from agentic_core.interop import peers
        return [r for r in peers.rows() if isinstance(r, dict)]
    except Exception:                                          # noqa: BLE001 - said, never shown as none
        return None


def namespace_states(row: Dict[str, Any], peer_rows: Optional[List[Dict[str, Any]]],
                     env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """The eight states of one register row (see the module's words)."""
    from agentic_core.interop import peers as P
    env = os.environ if env is None else env
    ns, status = row["namespace"], row.get("status")
    out: Dict[str, Dict[str, Any]] = {}
    out["built"] = fact(status in ("built", "built_off"), f"the protocol register's status: {status}")
    mine = None
    if ns in PEERED and peer_rows is not None:
        mine = [r for r in peer_rows if ns in (r.get("protocols") or []) and not r.get("revoked_at")]
    if ns not in PEERED:
        out["connected"] = fact(None, "not run: no peer is listed for this namespace")
    elif mine is None:
        out["connected"] = fact(None, "not run: the peers could not be read whole")
    else:
        working = [r for r in mine if P.state_of(r) in P.WORKING]
        out["connected"] = (fact(True, f"{len(working)} peer(s) approved or operational") if working else
                            fact(False, f"{len(mine)} peer(s) listed and none approved") if mine else
                            fact(False, "no peer is listed"))
    sw = SWITCHES.get(ns, ())
    on = [s for s in sw if env.get(s) == "true"]
    out["enabled"] = (fact(None, "not run: it has no switch of its own") if not sw else
                      fact(True, "switch on: " + ", ".join(on)) if on else
                      fact(False, "every switch off: " + ", ".join(sw)))
    mods = row.get("our_modules") or []
    out["native"] = (fact(True, f"this platform's own code speaks it ({len(mods)} module path(s)); an SDK is an "
                                "oracle only") if mods else fact(False, "no module of this platform speaks it"))
    live = out["enabled"]["value"] is True and out["connected"]["value"] is True
    out["live"] = (fact(True, "its switch is on and a peer is approved") if live else
                   fact(False, "simulated: every exchange so far is a test's loopback stand-in; nothing is live"))
    files = [f for f in row.get("schema_files") or [] if isinstance(f, dict)]
    unread = [f for f in files if not f.get("sha256")]
    from agentic_core.interop import versions as V
    #  G160 (FU-2869, FU-3450): a file its release declares and nobody has vendored is said, never read as pinned
    left = V.declared_left({**row, "schema_files": files})
    out["verified"] = (fact(False, f"{len(left)} of the {row['schema_release']['files_expected']} schema file(s) its release "
                                   "declares are not vendored as declared") if left else
                       fact(None, "not run: it pins no schema file") if not files else
                       fact(False, f"{len(unread)} of its schema file(s) not read and pinned") if unread else
                       fact(True, f"{len(files)} schema file(s) pinned by sha256"))
    item = str(row.get("activation_item") or "none")
    out["authorised"] = fact(False, "no activation is authorised: its item waits for the Owner's word (" +
                             item[:160] + ")")
    if ns not in PEERED:
        out["operational"] = fact(None, "not run: it has no peers")
    elif mine is None:
        out["operational"] = fact(None, "not run: the peers could not be read whole")
    else:
        op = [r for r in mine if P.state_of(r) == "operational"]
        out["operational"] = (fact(True, f"{len(op)} peer(s) operational") if op else
                              fact(False, "no peer is operational: the outbound switch is off or no permitted use "
                                          "is admitted"))
    return {"namespace": ns, "name": row.get("name"), "status": status, "states": out}


def states(env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """The Collaboration Centre (see the module's words). Ids, counts and three-valued words with their basis."""
    from agentic_core.interop import coverage, peers as P
    reg = json.loads(REGISTER.read_text(encoding="utf-8"))
    spoken = [r for r in reg["rows"] if r.get("status") in coverage.SPOKEN]
    pr = _peers()
    out = {"api": API, "namespaces": [namespace_states(r, pr, env) for r in spoken],
           "not_spoken": [{"namespace": r["namespace"], "status": r.get("status")} for r in reg["rows"]
                          if r.get("status") not in coverage.SPOKEN]}
    if pr is None:
        out["peers"] = {"read": False, "basis": "the peers could not be read whole"}
    else:
        rows = []
        for r in pr:
            ep = r.get("endpoint") if isinstance(r.get("endpoint"), dict) else None
            rows.append({"id": r.get("id"), "peer_kind": r.get("peer_kind"), "label": _fenced(r.get("label")),
                         "protocols": list(r.get("protocols") or []), "state": P.state_of(r),
                         "endpoint": _fenced(f"{ep.get('scheme')}://{ep.get('host')}:{ep.get('port')}") if ep
                         else None})
        out["peers"] = {"read": True, "rows": rows, "said": NEVER_FETCHED}
        out["approvals_waiting"] = {"count": sum(1 for r in pr if P.state_of(r) == "assessed"),
                                    "basis": "peers assessed and waiting for a person's protocol.peer_approve "
                                             "(Change Control, W2111)"}
    try:
        from agentic_core.interop import delegation as D, stop as S
        now = datetime.datetime.now(datetime.timezone.utc)
        live = [r for r in D.rows() if D._link_refusal(r, now) is None]
        out["delegations"] = {"read": True, "live": [{"id": r.get("id"), "protocols": list(
            ((r.get("scope") or {}).get("protocols")) or []), "expires_at": r.get("expires_at")} for r in live],
            "basis": "every delegation not revoked, expired or past its deadline, read now"}
        from agentic_core.interop import witness as W          # G149 review 1 (FU-3074) - the limit, where the Owner reads
        standing = [r for r in S.rows() if not r.get("lifted_at")]
        out["stops"] = {"read": True, "standing": [{"id": r.get("id"), "scope": r.get("scope"),
                                                    "at": r.get("made_at")} for r in standing],
                        "said": "a stop is made by anyone the platform lets act and lifted only by the Owner at the "
                                "terminal (python -m agentic_core.interop stop); this page shows them. An older copy of "
                                "the record of stops and ends put back: " + W.state()["said"]}
    except Exception as e:                                     # noqa: BLE001 - said
        #  G149 review 2 (FU-3074) - and why, with what to do, when the store's own fixed sentence says it (no path in it)
        why = "the ledger could not be read whole" + (
            f": {e.problem}" if "What to do" in str(getattr(e, "problem", "")) else "")
        out["delegations"] = {"read": False, "basis": why}
        out["stops"] = {"read": False, "basis": why}
    out["coverage"] = coverage.summary()
    out["links"] = [{"tab": "mcp", "what": "the MCP grants tab (MCP-B04's governance panel)"},
                    {"tab": "migration", "what": "the Command Centre (BM-20)"}]
    return out
