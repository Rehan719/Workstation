# Vendored protocol schemas (W3301, AP-02; merged round G13)

This folder holds the protocol schemas the compatibility register (`docs/PROTOCOL_REGISTER.json`) names, one folder
per namespace and version: `<namespace>/<version>/<file>.json`. Vendored so far: ACP_CLIENT and AG_UI (Sitting 1,
18 December 2026), A2A, A2UI and ACP_COMMERCE (sitting G, 23 December 2026). MCP's is pending.

Only the Owner fills it, at a sitting, with `python scripts/protocol_register.py vendor` at the Owner's own terminal,
from a file the Owner copied out of the project's own repository at a pinned commit, with the sha256 the Owner read
there. The script refuses a file whose sha256 is not that one, a file that is not JSON, and a file that carries a
model-name shape, and it writes the sha256 (the file's bytes, CRLF read as LF), the commit and the date into the
register. Nothing is fetched by the platform.

Until a schema is here and its sha256 is the register's, everything that needs it refuses
(`agentic_core/interop/versions.py`, `schema()`), and `python scripts/protocol_register.py check` names it as pending.
A file here that the register does not name fails the check.
