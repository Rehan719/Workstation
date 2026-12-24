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

Merged round G85 (FU-2866, FU-2867): two files here may be MADE from another rather than copied, each named in the
register with `derived_from` (`agentic_core/interop/derive.py`). MCP 2026-07-28's `schema.json` is the published file
with its example values that carry model-name shapes removed, on the Owner's ruling of 23 Dec 2026 (decision sheet A4):
the published file is pinned by its sha256 before it is read, both sha256 are recorded, anything left with a model-name
shape is refused, and the published file itself is never stored here (`check --upstream FILE` re-derives the stored one
from it). A2A 1.0.1's `a2a.proto` is copied as published and `a2a_from_proto.json` is generated from it by the pinned generator
`agentic_core/interop/proto_schema.py`, which every check runs again; both are pending. `a2a.json` is NOT generated: it
is the published bundle the Owner vendored by hand at sitting G (G93's landing, W3425); the generated schema is checked
against it once the proto is vendored (FU-2867). Sitting 2, act 6 of `docs/OWNER_SITTINGS.md` gives
the commands.
