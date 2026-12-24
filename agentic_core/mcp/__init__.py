"""W2901 (MCP-A01, P14.1) - Phase 14, Interoperability (MCP): the platform's own subset of the Model Context Protocol.

"MCP" is the protocol's name and stays in code; everywhere else the platform's own words are kept (resource, contract,
registration digest, admission, row, hold, grant, principal, approval, job). What this round builds:
  exclusions.py  what no MCP surface lists or projects: the fifteen kept forms, six privileged resources, and any
                 registration whose data class the Owner's rulings keep on the platform; derived, pinned, re-derived
  servers.py     docs/MCP_SERVERS.json read strictly: a module name never an argv, no address, no credential value, no
                 admission, tool names of [a-z0-9_], and a pinned description a person wrote at appraisal
The contract fields every registration carries (version keyed to the schema digest, namespace, side-effect, data and
trust class) are agentic_core/api/instrument_cell.py contract()'s, pinned in docs/FABRIC_CONTRACTS.json.

RULES THAT HOLD FOR EVERY FILE HERE (test_w2901_):
  * agentic_core/ imports neither official MCP package (`mcp`, `mcp_types`): the types are a dev-only test oracle.
  * Admission is the docs/PERMITTED_USE.json row only (agentic_core/ai/use_register.py mcp_admitted): no change-control
    record, an `integration_add` among them (LOW, auto-approved), is ever read as admission.
  * Nothing here opens a connection outward or reaches a model. The server (MCP-A03) and the client (MCP-A04) are later
    rounds; both start held, with admission false. ONE module listens, remote.py (G95, P14.10), and it is off: only
    its own command starts it, on loopback, and it refuses while MCP_HTTP or sign-in is off or its row is held.
Every file in this package is in docs/PROTECTED_PATHS.json (agentic_core/mcp/**)."""
