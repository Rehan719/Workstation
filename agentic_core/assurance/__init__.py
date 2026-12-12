"""V07 (W2810, W2815; P13.11, P13.12) - an entity's assurance: what a generated entity inherits from the platform, and
the entity's own evidence, kept apart from the platform's.

  entity.py  THE ONE ENTITY PROFILE (integration I9 of the merged plan): an append-only history per entity in the
             runtime store data_path("vsb_assurance"), never tracked docs. Each entry names the controls the entity
             inherits (by file), what it does NOT inherit (no certification, approval, sign-off, outside document,
             release, calibration, or the platform's review-gate decisions), and the reserved keys later rounds fill
             (mcp_profile here, MCP-A03; the interop genome, the capability reference and the design tokens later).
             Beside the history, the entity's own evidence entries (E0-E3 only). Read through the entity's existing
             record route, so another entity's is answered exactly as an unknown id.

Every file in this package is in docs/PROTECTED_PATHS.json (agentic_core/assurance/**)."""
